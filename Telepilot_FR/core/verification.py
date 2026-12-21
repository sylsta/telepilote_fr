# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The checks of the Verification page at a take-off point.

Pure Python (no QGIS), so that the whole run is tested without QGIS and
without network: :func:`run` is given a ``fetch(url) -> bytes`` function
(the page passes one that asks through QGIS's network manager, in a
background task; the tests pass canned answers).

What is asked, all at the point or around it:

* the UAS geographical zones of the SIA: the GeoJSON imported in the
  Download page (local, no request), the volumes containing the point;
* the drone restrictions of the open category, the ZICAD and the protected
  areas: the objects of the Géoplateforme WFS around the point, then those
  containing it;
* the residential areas, the activity or interest areas and the obstacles
  of the BD TOPO around the point, with their distance;
* the Centipède RTK bases (whole list, about 2,000 points) and their
  position control, for the nearest active base;
* the sun (computed: core/sun.py).

Géoplateforme objects are asked in Web Mercator (EPSG:3857), a projected
CRS with no axis order question, in a square box around the point
(``BBOX``); the box only narrows what is downloaded: whether the point is
inside an object, and at which distance it is, is computed here, on the
geometry. Web Mercator lengths are divided by ``1 / cos(latitude)`` to be
metres on the ground, exact enough over a few kilometres.

Each check gives a :class:`~Telepilot_FR.core.checks.Finding`; a request
that fails gives ``UNKNOWN`` with the error, never ``CLEAR``.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from Telepilot_FR.core import checks, sia
from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core.offline import lonlat_to_mercator
from Telepilot_FR.core.sun import SunTimes, sun_times

#: Identifiers of the checks, in the order of the page.
SIA = "sia"
RESTRICTIONS = "restrictions"
ZICAD = "zicad"
PROTECTED = "protected"
RESIDENTIAL = "residential"
SENSITIVE = "sensitive"
OBSTACLES = "obstacles"
CENTIPEDE = "centipede"
SUN = "sun"
ORDER = (
    SIA,
    RESTRICTIONS,
    ZICAD,
    PROTECTED,
    RESIDENTIAL,
    SENSITIVE,
    OBSTACLES,
    CENTIPEDE,
    SUN,
)

#: Half side (m on the ground) of the box asked around the point for the
#: objects that must contain it: small, a few metres, to download only
#: the objects around the point.
CONTAINS_BOX_M = 10

#: Most objects asked in one request: beyond, the box is too crowded to be
#: read whole, and the nearest ones may be missed (said in the result).
MAX_OBJECTS = 500

#: Most objects of a list kept in a result (the nearest).
MAX_LISTED = 8

#: Feature types of the Géoplateforme WFS read by the checks.
RESTRICTIONS_TYPE = catalog.BY_ID["drone_restrictions_objects"].layer
ZICAD_TYPE = catalog.BY_ID["zicad"].layer
RESIDENTIAL_TYPE = catalog.BY_ID["residential_areas"].layer
SENSITIVE_TYPE = catalog.BY_ID["sensitive_sites"].layer
POWER_LINES_TYPE = catalog.BY_ID["power_lines"].layer
POINT_STRUCTURES_TYPE = catalog.BY_ID["point_structures"].layer

#: Protected areas: kind (the catalogue id without "protected_") → feature
#: type, in the order of the catalogue.
PROTECTED_TYPES: dict[str, str] = {
    source.id.split("_", 1)[1]: source.layer
    for source in catalog.CATALOG
    if source.theme == "protected"
}

Fetch = Callable[[str], bytes]


@dataclass(frozen=True)
class Result:
    """One check: its :class:`~Telepilot_FR.core.checks.Finding`, the error
    if its data could not be read, and where its data come from.

    :ivar check: one of :data:`ORDER`.
    :ivar finding: the statuses and facts.
    :ivar error: why the data could not be read ("" if they could).
    :ivar sources: the feature types or files read.
    :ivar truncated: True if a request returned :data:`MAX_OBJECTS`
        objects: there may be more, the nearest may be missing.
    """

    check: str
    finding: checks.Finding
    error: str = ""
    sources: tuple[str, ...] = ()
    truncated: bool = False


@dataclass(frozen=True)
class Report:
    """All the checks at a point.

    :ivar lon: longitude of the point (WGS 84 degrees).
    :ivar lat: latitude of the point.
    :ivar day: the day of the sun times.
    :ivar results: one :class:`Result` per check, in :data:`ORDER`.
    :ivar sun: the sun times at the point that day.
    :ivar sia_cycle: effective date of the SIA cycle read, if any.
    :ivar sia_status: :data:`sia.CURRENT`, :data:`sia.FUTURE`,
        :data:`sia.OUTDATED`, or "" if no SIA data.
    """

    lon: float
    lat: float
    day: date
    results: tuple[Result, ...]
    sun: SunTimes
    sia_cycle: date | None = None
    sia_status: str = ""

    def result(self, check: str) -> Result:
        return next(r for r in self.results if r.check == check)

    def worst(self) -> str:
        return checks.worst(r.finding.status for r in self.results)


# ----------------------------------------------------------------------
# Requests
# ----------------------------------------------------------------------
def ground_scale(lat: float) -> float:
    """Metres on the ground per Web Mercator metre at ``lat``."""
    return math.cos(math.radians(lat))


def wfs_url(feature_type: str, lon: float, lat: float, half_side_m: float) -> str:
    """GetFeature of the Géoplateforme WFS: the objects of ``feature_type``
    in a square of ``half_side_m`` (on the ground) around the point, in
    Web Mercator, as GeoJSON."""
    x, y = lonlat_to_mercator(lon, lat)
    half = half_side_m / ground_scale(lat)
    box = ",".join(f"{v:.2f}" for v in (x - half, y - half, x + half, y + half))
    params = {
        "SERVICE": "WFS",
        "VERSION": "2.0.0",
        "REQUEST": "GetFeature",
        "TYPENAMES": feature_type,
        "SRSNAME": "EPSG:3857",
        "BBOX": f"{box},EPSG:3857",
        "OUTPUTFORMAT": "application/json",
        "COUNT": str(MAX_OBJECTS),
    }
    return f"{catalog.GEOPF_WFS}?{urlencode(params, safe=':,')}"


def centipede_bases_url() -> str:
    """The Centipède bases, whole (GeoJSON, WGS 84), as the Layers page."""
    return catalog.qgis_uri(catalog.BY_ID["centipede"])[0].split("|")[0]


def centipede_control_url() -> str:
    """The position control of the Centipède bases, whole (GeoJSON)."""
    params = {
        "SERVICE": "WFS",
        "VERSION": "1.0.0",
        "REQUEST": "GetFeature",
        "TYPENAME": catalog.BY_ID["centipede_control"].layer,
        "OUTPUTFORMAT": "GeoJSON",
    }
    return f"{catalog.CENTIPEDE_CONTROL_WFS}?{urlencode(params)}"


def features(content: bytes) -> list[dict[str, Any]]:
    """The features of a GeoJSON answer.

    :raises ValueError: not a GeoJSON ``FeatureCollection`` (an error page
        or an OGC exception, whose first words are given).
    """
    try:
        data = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        start = content[:120].decode("utf-8", "replace").strip()
        raise ValueError(start or str(exc)) from exc
    if not isinstance(data, dict) or not isinstance(data.get("features"), list):
        raise ValueError(str(data)[:120])
    return [f for f in data["features"] if isinstance(f, dict)]


# ----------------------------------------------------------------------
# Geometry (planar: Web Mercator metres or degrees, as given)
# ----------------------------------------------------------------------
def _rings(geometry: Mapping[str, Any] | None) -> list[list[list[list[float]]]]:
    """Polygons of a geometry as lists of rings (outer first)."""
    if not geometry:
        return []
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if kind == "Polygon":
        return [coordinates]
    if kind == "MultiPolygon":
        return list(coordinates)
    if kind == "GeometryCollection":
        return [p for g in geometry.get("geometries") or [] for p in _rings(g)]
    return []


def _in_ring(ring: list[list[float]], x: float, y: float) -> bool:
    """Even-odd rule (ray casting to +x)."""
    inside = False
    count = len(ring)
    for i in range(count):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[i - 1][0], ring[i - 1][1]
        if (y1 > y) != (y2 > y):
            cross = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < cross:
                inside = not inside
    return inside


def contains(geometry: Mapping[str, Any] | None, x: float, y: float) -> bool:
    """True if the (Multi)Polygon contains the point (holes excluded)."""
    for polygon in _rings(geometry):
        if (
            polygon
            and _in_ring(polygon[0], x, y)
            and not any(_in_ring(hole, x, y) for hole in polygon[1:])
        ):
            return True
    return False


def _segment_distance(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = (
        0.0
        if length == 0
        else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
    )
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _lines(geometry: Mapping[str, Any]) -> Iterable[list[list[float]]]:
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if kind == "LineString":
        yield coordinates
    elif kind == "MultiLineString":
        yield from coordinates
    elif kind in ("Polygon", "MultiPolygon"):
        for polygon in _rings(geometry):
            yield from polygon
    elif kind == "GeometryCollection":
        for part in geometry.get("geometries") or []:
            yield from _lines(part)


def _points(geometry: Mapping[str, Any]) -> Iterable[list[float]]:
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if kind == "Point":
        yield coordinates
    elif kind == "MultiPoint":
        yield from coordinates
    elif kind == "GeometryCollection":
        for part in geometry.get("geometries") or []:
            yield from _points(part)


def distance(geometry: Mapping[str, Any] | None, x: float, y: float) -> float | None:
    """Planar distance from the point to the geometry, 0 inside a polygon,
    ``None`` for an empty geometry."""
    if not geometry:
        return None
    if contains(geometry, x, y):
        return 0.0
    best = None
    for point in _points(geometry):
        if len(point) >= 2:
            d = math.hypot(point[0] - x, point[1] - y)
            best = d if best is None else min(best, d)
    for line in _lines(geometry):
        for a, b in zip(line, line[1:]):
            d = _segment_distance(x, y, a[0], a[1], b[0], b[1])
            best = d if best is None else min(best, d)
        if len(line) == 1:
            d = math.hypot(line[0][0] - x, line[0][1] - y)
            best = d if best is None else min(best, d)
    return best


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great circle distance (km) on the mean Earth sphere."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * sia.EARTH_RADIUS_M / 1000 * math.asin(min(1.0, math.sqrt(a)))


# ----------------------------------------------------------------------
# The run
# ----------------------------------------------------------------------
class _Asker:
    """Asks the Géoplateforme around one point, remembering what it read."""

    def __init__(self, fetch: Fetch, lon: float, lat: float):
        self.fetch = fetch
        self.lon, self.lat = lon, lat
        self.x, self.y = lonlat_to_mercator(lon, lat)
        self.scale = ground_scale(lat)

    def objects(self, feature_type: str, half_side_m: float):
        """``(features, truncated)``; raises on a failed request."""
        found = features(
            self.fetch(wfs_url(feature_type, self.lon, self.lat, half_side_m))
        )
        return found, len(found) >= MAX_OBJECTS

    def containing(self, feature_type: str):
        found, truncated = self.objects(feature_type, CONTAINS_BOX_M)
        inside = [
            f.get("properties") or {}
            for f in found
            if contains(f.get("geometry"), self.x, self.y)
        ]
        return inside, truncated

    def around(self, feature_type: str, radius_m: float):
        """``(feature, distance in m)`` within ``radius_m``, nearest first."""
        found, truncated = self.objects(feature_type, radius_m)
        near = []
        for f in found:
            d = distance(f.get("geometry"), self.x, self.y)
            if d is not None and d * self.scale <= radius_m:
                near.append((f.get("properties") or {}, d * self.scale))
        near.sort(key=lambda item: item[1])
        return near, truncated


def _unknown(check: str, exc: Exception, sources: tuple[str, ...]) -> Result:
    return Result(
        check, checks.Finding(checks.UNKNOWN), str(exc) or type(exc).__name__, sources
    )


def _sia(lon: float, lat: float, folder: Path | None, day: date):
    """SIA volumes containing the point, from the imported GeoJSON."""
    best = sia.best_file(folder, day) if folder is not None else None
    if best is None:
        return Result(SIA, checks.sia_zones(None)), None, ""
    effective, path = best
    sources = (path.name,)
    try:
        with open(path, encoding="utf-8") as handle:
            collection = json.load(handle)
        zones = [
            f.get("properties") or {}
            for f in collection.get("features") or []
            if contains(f.get("geometry"), lon, lat)
        ]
    except (OSError, ValueError, AttributeError) as exc:
        return _unknown(SIA, exc, sources), effective, sia.status(effective, day)
    return (
        Result(SIA, checks.sia_zones(zones), sources=sources),
        effective,
        sia.status(effective, day),
    )


def _label(properties: Mapping[str, Any], *names: str) -> str:
    parts = [str(properties.get(n)).strip() for n in names if properties.get(n)]
    return " – ".join(p for p in parts if p and p != "None")


def _listed(near, label_fields: tuple[str, ...], kind: str = "") -> list[dict]:
    return [
        {
            "label": _label(properties, *label_fields) or kind,
            "kind": kind,
            "distance_m": round(d),
            "height_m": properties.get("hauteur"),
        }
        for properties, d in near[:MAX_LISTED]
    ]


def run(
    lon: float,
    lat: float,
    fetch: Fetch,
    sia_folder: Path | None = None,
    day: date | None = None,
    progress: Callable[[str], None] | None = None,
) -> Report:
    """All the checks at (lon, lat), WGS 84 degrees.

    :param fetch: ``fetch(url) -> bytes``; raises on a network error.
    :param sia_folder: folder of the imported SIA zones (None: none).
    :param day: day of the sun times and of the SIA cycle (today).
    :param progress: called with the id of each check before it is run.
    """
    day = day or date.today()
    ask = _Asker(fetch, lon, lat)
    step = progress or (lambda _check: None)
    results: list[Result] = []

    step(SIA)
    sia_result, cycle, cycle_status = _sia(lon, lat, sia_folder, day)
    results.append(sia_result)

    for check, feature_type, interpret in (
        (RESTRICTIONS, RESTRICTIONS_TYPE, checks.drone_restrictions),
        (ZICAD, ZICAD_TYPE, checks.zicad),
    ):
        step(check)
        try:
            inside, truncated = ask.containing(feature_type)
            results.append(
                Result(
                    check,
                    interpret(inside),
                    sources=(feature_type,),
                    truncated=truncated,
                )
            )
        except Exception as exc:  # noqa: BLE001 - any failure: unknown
            results.append(_unknown(check, exc, (feature_type,)))

    step(PROTECTED)
    found: dict[str, list | None] = {}
    errors = []
    for kind, feature_type in PROTECTED_TYPES.items():
        try:
            found[kind] = ask.containing(feature_type)[0]
        except Exception as exc:  # noqa: BLE001
            found[kind] = None
            errors.append(f"{feature_type}: {exc}")
    results.append(
        Result(
            PROTECTED,
            checks.protected_areas(found),
            "; ".join(errors),
            tuple(PROTECTED_TYPES.values()),
        )
    )

    step(RESIDENTIAL)
    try:
        near, truncated = ask.around(RESIDENTIAL_TYPE, checks.RESIDENTIAL_SEARCH_M)
        finding = checks.residential(near[0][1] if near else None)
        if near:
            name = _label(near[0][0], "toponyme", "nature")
            finding = replace(finding, facts={**finding.facts, "name": name})
        results.append(
            Result(
                RESIDENTIAL, finding, sources=(RESIDENTIAL_TYPE,), truncated=truncated
            )
        )
    except Exception as exc:  # noqa: BLE001
        results.append(_unknown(RESIDENTIAL, exc, (RESIDENTIAL_TYPE,)))

    step(SENSITIVE)
    try:
        near, truncated = ask.around(SENSITIVE_TYPE, checks.NEARBY_M)
        results.append(
            Result(
                SENSITIVE,
                checks.nearby(_listed(near, ("nature", "toponyme"))),
                sources=(SENSITIVE_TYPE,),
                truncated=truncated,
            )
        )
    except Exception as exc:  # noqa: BLE001
        results.append(_unknown(SENSITIVE, exc, (SENSITIVE_TYPE,)))

    step(OBSTACLES)
    try:
        lines, cut1 = ask.around(POWER_LINES_TYPE, checks.NEARBY_M)
        points, cut2 = ask.around(POINT_STRUCTURES_TYPE, checks.NEARBY_M)
        listed = _listed(lines, ("voltage",), "power_line") + _listed(
            points, ("nature", "toponyme"), "structure"
        )
        listed.sort(key=lambda item: item["distance_m"])
        results.append(
            Result(
                OBSTACLES,
                checks.nearby(listed[:MAX_LISTED]),
                sources=(POWER_LINES_TYPE, POINT_STRUCTURES_TYPE),
                truncated=cut1 or cut2,
            )
        )
    except Exception as exc:  # noqa: BLE001
        results.append(
            _unknown(OBSTACLES, exc, (POWER_LINES_TYPE, POINT_STRUCTURES_TYPE))
        )

    step(CENTIPEDE)
    sources = ("basesrtk", "antenna_position_control_2")
    try:
        bases = []
        for f in features(fetch(centipede_bases_url())):
            point = list(_points(f.get("geometry") or {}))
            if point and len(point[0]) >= 2:
                properties = dict(f.get("properties") or {})
                properties["distance_km"] = haversine_km(
                    lon, lat, point[0][0], point[0][1]
                )
                bases.append(properties)
        try:
            controls = {
                str((f.get("properties") or {}).get("mount_point")): f.get("properties")
                or {}
                for f in features(fetch(centipede_control_url()))
            }
            error = ""
        except Exception as exc:  # noqa: BLE001 - the bases are enough
            controls, error = {}, str(exc)
        results.append(
            Result(CENTIPEDE, checks.centipede(bases, controls), error, sources)
        )
    except Exception as exc:  # noqa: BLE001
        results.append(_unknown(CENTIPEDE, exc, sources))

    step(SUN)
    times = sun_times(day, lat, lon)
    results.append(
        Result(SUN, checks.Finding(checks.CLEAR, facts={"day": day.isoformat()}))
    )
    return Report(lon, lat, day, tuple(results), times, cycle, cycle_status)
