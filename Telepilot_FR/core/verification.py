# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The checks at a take-off point, or over the area of a mission.

Pure Python (no QGIS), so that the whole run is tested without QGIS and
without network: :func:`run` (a point) and :func:`run_area` (an area) are
given a ``fetch(url) -> bytes`` function (the page passes one that asks
through QGIS's network manager, in a background task; the tests pass
canned answers).

A point is checked as an area of no size (:class:`Area`): an object
"touches" the point when it contains it, and touches an area when it
overlaps it; distances are measured from the point, or from the edge of
the area (0 inside it).

What is asked, all at the point (or over the area) or around it:

* the UAS geographical zones of the SIA: the GeoJSON imported in the
  Layers tab (local, no request), the volumes containing the point;
* the drone restrictions of the open category, the ZICAD and the protected
  areas: the objects of the Géoplateforme WFS around the point, then those
  containing it;
* the public forests of the ONF containing the point (or meeting the
  area);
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
from Telepilot_FR.core.offline import lonlat_to_mercator, mercator_to_lonlat
from Telepilot_FR.core.sun import SunTimes, sun_times

#: Identifiers of the checks, in the order of the page.
SIA = "sia"
RESTRICTIONS = "restrictions"
ZICAD = "zicad"
PROTECTED = "protected"
FOREST = "forest"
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
    FOREST,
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
#: Pages asked at most (see all_features).
MAX_PAGES = 10

#: Most objects of a list kept in a result (the nearest).
MAX_LISTED = 8

#: Largest side of an area checked, in metres on the ground: beyond, the
#: requests would bring too many objects to be read whole.
AREA_MAX_SIDE_M = 10_000

#: Feature types of the Géoplateforme WFS read by the checks.
RESTRICTIONS_TYPE = catalog.BY_ID["drone_restrictions_objects"].layer
ZICAD_TYPE = catalog.BY_ID["zicad"].layer
RESIDENTIAL_TYPE = catalog.BY_ID["residential_areas"].layer
SENSITIVE_TYPE = catalog.BY_ID["sensitive_sites"].layer
POWER_LINES_TYPE = catalog.BY_ID["power_lines"].layer
POINT_STRUCTURES_TYPE = catalog.BY_ID["point_structures"].layer
FOREST_TYPE = catalog.BY_ID["public_forests"].layer

#: Protected areas: kind (the catalogue id without "protected_") → feature
#: type, in the order of the catalogue.
PROTECTED_TYPES: dict[str, str] = {
    source.id.split("_", 1)[1]: source.layer
    for source in catalog.CATALOG
    if source.theme == "protected"
}

Fetch = Callable[[str], bytes]


@dataclass(frozen=True)
class Area:
    """A rectangle in Web Mercator metres; a point is a rectangle of no
    size. A polygon (a flight zone, core/zone.py) is its outline, with its
    bounding rectangle: the objects are then those meeting the outline,
    and the distances are measured from it."""

    xmin: float
    ymin: float
    xmax: float
    ymax: float
    #: Outline of a polygon, Web Mercator ``(x, y)`` vertices (not closed);
    #: empty for a rectangle or a point.
    outline: tuple[tuple[float, float], ...] = ()

    @classmethod
    def point(cls, lon: float, lat: float) -> Area:
        x, y = lonlat_to_mercator(lon, lat)
        return cls(x, y, x, y)

    @classmethod
    def polygon(cls, lonlats) -> Area:
        """The polygon of these ``(lon, lat)`` vertices (WGS 84 degrees,
        three at least; a closing vertex equal to the first is dropped).

        :raises ValueError: fewer than three distinct vertices.
        """
        ring = [lonlat_to_mercator(float(lon), float(lat)) for lon, lat in lonlats]
        if len(ring) > 1 and ring[0] == ring[-1]:
            ring = ring[:-1]
        if len(set(ring)) < 3:
            raise ValueError("A polygon needs three vertices at least")
        xs, ys = zip(*ring)
        return cls(min(xs), min(ys), max(xs), max(ys), tuple(ring))

    @property
    def is_polygon(self) -> bool:
        return bool(self.outline)

    def outline_lonlat(self) -> list[tuple[float, float]]:
        """The outline in degrees (empty for a rectangle)."""
        return [mercator_to_lonlat(x, y) for x, y in self.outline]

    @property
    def is_point(self) -> bool:
        return self.xmin == self.xmax and self.ymin == self.ymax

    def centre(self) -> tuple[float, float]:
        """Longitude and latitude of the centre."""
        return mercator_to_lonlat(
            (self.xmin + self.xmax) / 2, (self.ymin + self.ymax) / 2
        )

    def lonlat(self) -> tuple[float, float, float, float]:
        """The rectangle in degrees (Web Mercator keeps it a rectangle)."""
        west, south = mercator_to_lonlat(self.xmin, self.ymin)
        east, north = mercator_to_lonlat(self.xmax, self.ymax)
        return west, south, east, north

    def grown(self, ground_m: float) -> tuple[float, float, float, float]:
        """The rectangle grown by ``ground_m`` metres on the ground."""
        half = ground_m / ground_scale(self.centre()[1])
        return (self.xmin - half, self.ymin - half, self.xmax + half, self.ymax + half)

    def sides_m(self) -> tuple[float, float]:
        """Width and height on the ground, in metres."""
        scale = ground_scale(self.centre()[1])
        return (self.xmax - self.xmin) * scale, (self.ymax - self.ymin) * scale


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
    """All the checks at a point, or over an area.

    :ivar lon: longitude of the point, or of the centre of the area (WGS 84
        degrees).
    :ivar lat: its latitude.
    :ivar day: the day of the sun times.
    :ivar results: one :class:`Result` per check, in :data:`ORDER`.
    :ivar sun: the sun times at the point that day.
    :ivar sia_cycle: effective date of the SIA cycle read, if any.
    :ivar sia_status: :data:`sia.CURRENT`, :data:`sia.FUTURE`,
        :data:`sia.OUTDATED`, or "" if no SIA data.
    :ivar zone_id: the flight zone checked (its take-off point or its
        polygon), "" if none.
    """

    lon: float
    lat: float
    day: date
    results: tuple[Result, ...]
    sun: SunTimes
    sia_cycle: date | None = None
    sia_status: str = ""
    #: The area checked (Web Mercator), or None for a point.
    area: Area | None = None
    #: Contacts of the communes (core/contacts.py), added by the caller.
    contacts: Any = None
    #: Address nearest to the point, or to the centre of the area
    #: (core/geocoding.py: Nearest), added by the caller too.
    nearest: Any = None
    #: The flight zone checked (core/zone.py), if any, set by the caller:
    #: its identifier and name, kept with the flight logged from the report.
    zone_id: str = ""
    zone_name: str = ""

    @property
    def is_area(self) -> bool:
        return self.area is not None

    def result(self, check: str) -> Result:
        return next(r for r in self.results if r.check == check)

    def worst(self) -> str:
        return checks.worst(r.finding.status for r in self.results)

    @property
    def unanswered(self) -> bool:
        """No online service answered (no network in the field): what the file
        of the SIA and the sun say is all there is."""
        return all(
            r.finding.status == checks.UNKNOWN
            for r in self.results
            if r.check not in (SIA, SUN)
        )


# ----------------------------------------------------------------------
# Requests
# ----------------------------------------------------------------------
def ground_scale(lat: float) -> float:
    """Metres on the ground per Web Mercator metre at ``lat``."""
    return math.cos(math.radians(lat))


def wfs_box_url(
    feature_type: str, bounds: tuple[float, float, float, float], start: int = 0
) -> str:
    """GetFeature of the objects of ``feature_type`` in ``bounds`` (Web
    Mercator ``xmin, ymin, xmax, ymax``), as GeoJSON, from object ``start``."""
    box = ",".join(f"{v:.2f}" for v in bounds)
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
    if start:
        params["STARTINDEX"] = str(start)
    return f"{catalog.GEOPF_WFS}?{urlencode(params, safe=':,')}"


def centipede_bases_url() -> str:
    """The Centipède bases, whole (GeoJSON, WGS 84), as the Layers tab."""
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
def all_features(
    fetch: Fetch, feature_type: str, bounds: tuple[float, float, float, float]
) -> tuple[list[dict[str, Any]], bool]:
    """``(objects, truncated)`` of ``feature_type`` in ``bounds``.

    Asked page after page: a 10 km area may hold more than one page of
    residential areas (701 around Montpellier, 26 December 2026), and the
    nearest one is not always in the first. ``truncated`` when there are
    still more after :data:`MAX_PAGES`.
    """
    found: list[dict[str, Any]] = []
    for page in range(MAX_PAGES):
        got = features(
            fetch(wfs_box_url(feature_type, bounds, start=page * MAX_OBJECTS))
        )
        found += got
        if len(got) < MAX_OBJECTS:
            return found, False
    return found, True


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


def line_parts(geometry: Mapping[str, Any]) -> Iterable[list[list[float]]]:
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
            yield from line_parts(part)


def point_parts(geometry: Mapping[str, Any]) -> Iterable[list[float]]:
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if kind == "Point":
        yield coordinates
    elif kind == "MultiPoint":
        yield from coordinates
    elif kind == "GeometryCollection":
        for part in geometry.get("geometries") or []:
            yield from point_parts(part)


def distance(geometry: Mapping[str, Any] | None, x: float, y: float) -> float | None:
    """Planar distance from the point to the geometry, 0 inside a polygon,
    ``None`` for an empty geometry."""
    if not geometry:
        return None
    if contains(geometry, x, y):
        return 0.0
    best = None
    for point in point_parts(geometry):
        if len(point) >= 2:
            d = math.hypot(point[0] - x, point[1] - y)
            best = d if best is None else min(best, d)
    for line in line_parts(geometry):
        for a, b in zip(line, line[1:]):
            d = _segment_distance(x, y, a[0], a[1], b[0], b[1])
            best = d if best is None else min(best, d)
        if len(line) == 1:
            d = math.hypot(line[0][0] - x, line[0][1] - y)
            best = d if best is None else min(best, d)
    return best


Rect = tuple[float, float, float, float]


def _in_rect(x: float, y: float, rect: Rect) -> bool:
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


def _corners(rect: Rect) -> list[tuple[float, float]]:
    xmin, ymin, xmax, ymax = rect
    if xmin == xmax and ymin == ymax:
        return [(xmin, ymin)]
    return [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)]


def _edges(rect: Rect):
    corners = _corners(rect)
    if len(corners) == 1:
        return []
    return list(zip(corners, corners[1:] + corners[:1]))


def _orientation(ax, ay, bx, by, cx, cy) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _segments_cross(a, b, c, d) -> bool:
    """True if segment ab meets segment cd (touching counts)."""
    d1 = _orientation(c[0], c[1], d[0], d[1], a[0], a[1])
    d2 = _orientation(c[0], c[1], d[0], d[1], b[0], b[1])
    d3 = _orientation(a[0], a[1], b[0], b[1], c[0], c[1])
    d4 = _orientation(a[0], a[1], b[0], b[1], d[0], d[1])
    if ((d1 > 0) != (d2 > 0) and d1 != 0 and d2 != 0) and (
        (d3 > 0) != (d4 > 0) and d3 != 0 and d4 != 0
    ):
        return True

    def on(p, q, r):  # r on segment pq, knowing the three are aligned
        return min(p[0], q[0]) <= r[0] <= max(p[0], q[0]) and min(p[1], q[1]) <= r[
            1
        ] <= max(p[1], q[1])

    return (
        (d1 == 0 and on(c, d, a))
        or (d2 == 0 and on(c, d, b))
        or (d3 == 0 and on(a, b, c))
        or (d4 == 0 and on(a, b, d))
    )


def touches(geometry: Mapping[str, Any] | None, rect: Rect) -> bool:
    """True if the geometry meets the rectangle ``(xmin, ymin, xmax, ymax)``:
    a vertex inside it, a corner of it inside a polygon, or crossing edges.
    For a rectangle of no size: the polygon contains the point."""
    if not geometry:
        return False
    for point in point_parts(geometry):
        if len(point) >= 2 and _in_rect(point[0], point[1], rect):
            return True
    edges = _edges(rect)
    for line in line_parts(geometry):
        for vertex in line:
            if _in_rect(vertex[0], vertex[1], rect):
                return True
        for a, b in zip(line, line[1:]):
            for c, d in edges:
                if _segments_cross(a, b, c, d):
                    return True
    return any(contains(geometry, x, y) for x, y in _corners(rect))


def _in_outline(x: float, y: float, outline) -> bool:
    return _in_ring([list(v) for v in outline], x, y)


def _outline_edges(outline):
    vertices = list(outline)
    return list(zip(vertices, vertices[1:] + vertices[:1]))


def inside_outline(x: float, y: float, outline) -> bool:
    """True if the Web Mercator point (x, y) is inside ``outline``
    (Web Mercator vertices, not closed)."""
    return _in_outline(x, y, outline)


def outline_edge_distance(x: float, y: float, outline) -> float:
    """Distance from the Web Mercator point (x, y) to the edge of
    ``outline``, in Web Mercator metres (times :func:`ground_scale` for
    metres on the ground)."""
    return min(
        _segment_distance(x, y, ax, ay, bx, by)
        for (ax, ay), (bx, by) in _outline_edges(outline)
    )


def meets_outline(geometry: Mapping[str, Any] | None, outline) -> bool:
    """True if the geometry meets the polygon of ``outline`` (vertices in
    the same coordinates): a vertex of it inside the polygon, a vertex of
    the polygon inside it, or crossing edges."""
    if not geometry or not outline:
        return False
    for point in point_parts(geometry):
        if len(point) >= 2 and _in_outline(point[0], point[1], outline):
            return True
    edges = _outline_edges(outline)
    for line in line_parts(geometry):
        for vertex in line:
            if _in_outline(vertex[0], vertex[1], outline):
                return True
        for a, b in zip(line, line[1:]):
            for c, d in edges:
                if _segments_cross(a, b, c, d):
                    return True
    return any(contains(geometry, x, y) for x, y in outline)


def outline_distance(geometry: Mapping[str, Any] | None, outline) -> float | None:
    """Planar distance from the polygon of ``outline`` to the geometry, 0
    if they meet, ``None`` for an empty geometry."""
    if not geometry:
        return None
    if meets_outline(geometry, outline):
        return 0.0
    edges = _outline_edges(outline)
    best = None

    def keep(d):
        nonlocal best
        best = d if best is None else min(best, d)

    for point in point_parts(geometry):
        if len(point) >= 2:
            for c, d in edges:
                keep(_segment_distance(point[0], point[1], c[0], c[1], d[0], d[1]))
    for line in line_parts(geometry):
        for vertex in line:
            for c, d in edges:
                keep(_segment_distance(vertex[0], vertex[1], c[0], c[1], d[0], d[1]))
        for a, b in zip(line, line[1:]):
            for x, y in outline:
                keep(_segment_distance(x, y, a[0], a[1], b[0], b[1]))
    return best


def _point_rect_distance(x: float, y: float, rect: Rect) -> float:
    dx = max(rect[0] - x, 0.0, x - rect[2])
    dy = max(rect[1] - y, 0.0, y - rect[3])
    return math.hypot(dx, dy)


def rect_distance(geometry: Mapping[str, Any] | None, rect: Rect) -> float | None:
    """Planar distance from the rectangle to the geometry, 0 if they meet,
    ``None`` for an empty geometry. (Between two shapes that do not meet,
    the shortest distance joins a vertex of one to an edge of the other.)"""
    if not geometry:
        return None
    if touches(geometry, rect):
        return 0.0
    best = None
    for point in point_parts(geometry):
        if len(point) >= 2:
            d = _point_rect_distance(point[0], point[1], rect)
            best = d if best is None else min(best, d)
    for line in line_parts(geometry):
        for vertex in line:
            d = _point_rect_distance(vertex[0], vertex[1], rect)
            best = d if best is None else min(best, d)
        for a, b in zip(line, line[1:]):
            for x, y in _corners(rect):
                d = _segment_distance(x, y, a[0], a[1], b[0], b[1])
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
class Asker:
    """Asks the Géoplateforme over one area (or point)."""

    def __init__(self, fetch: Fetch, area: Area):
        self.fetch = fetch
        self.area = area
        self.rect = (area.xmin, area.ymin, area.xmax, area.ymax)
        self.scale = ground_scale(area.centre()[1])

    def meets(self, geometry) -> bool:
        """The object meets the point, the rectangle or the polygon."""
        if self.area.outline:
            return meets_outline(geometry, self.area.outline)
        return touches(geometry, self.rect)

    def distance(self, geometry) -> float | None:
        """Planar distance from the point, rectangle or polygon."""
        if self.area.outline:
            return outline_distance(geometry, self.area.outline)
        return rect_distance(geometry, self.rect)

    def objects(self, feature_type: str, margin_m: float):
        """``(features, truncated)`` in the area grown by ``margin_m``;
        raises on a failed request."""
        return all_features(self.fetch, feature_type, self.area.grown(margin_m))

    def touching(self, feature_type: str):
        """Properties of the objects containing the point, or meeting the
        area."""
        found, truncated = self.objects(feature_type, CONTAINS_BOX_M)
        inside = [
            f.get("properties") or {} for f in found if self.meets(f.get("geometry"))
        ]
        return inside, truncated

    def around(self, feature_type: str, radius_m: float):
        """``(feature, distance in m)`` within ``radius_m`` of the point or
        of the edge of the area (0 inside), nearest first."""
        found, truncated = self.objects(feature_type, radius_m)
        near = []
        for f in found:
            d = self.distance(f.get("geometry"))
            if d is not None and d * self.scale <= radius_m:
                near.append((f.get("properties") or {}, d * self.scale))
        near.sort(key=lambda item: item[1])
        return near, truncated


def _unknown(check: str, exc: Exception, sources: tuple[str, ...]) -> Result:
    return Result(
        check, checks.Finding(checks.UNKNOWN), str(exc) or type(exc).__name__, sources
    )


def _sia(area: Area, folder: Path | None, day: date):
    """SIA volumes containing the point or meeting the area, from the
    imported GeoJSON (in degrees)."""
    best = sia.best_file(folder, day) if folder is not None else None
    if best is None:
        return Result(SIA, checks.sia_zones(None)), None, ""
    effective, path = best
    sources = (path.name,)
    try:
        with open(path, encoding="utf-8") as handle:
            collection = json.load(handle)
        outline = area.outline_lonlat()

        def meets(geometry) -> bool:
            if outline:
                return meets_outline(geometry, outline)
            return touches(geometry, area.lonlat())

        zones = [
            f.get("properties") or {}
            for f in collection.get("features") or []
            if meets(f.get("geometry"))
        ]
    except (OSError, ValueError, AttributeError) as exc:
        return _unknown(SIA, exc, sources), effective, sia.status(effective, day)
    status = sia.status(effective, day)
    result = Result(SIA, checks.sia_zones(zones), sources=sources)
    return _aged(result, status), effective, status


def _aged(result: Result, status: str) -> Result:
    """No zone found in a cycle that is not the one in force: something to
    read (the current cycle is to be imported), not "nothing found"."""
    finding = result.finding
    if finding.items or finding.status not in (checks.CLEAR, checks.NOTE):
        return result
    wanted = checks.CLEAR if status == sia.CURRENT else checks.NOTE
    return replace(result, finding=replace(finding, status=wanted))


def _certain(result: Result) -> Result:
    """ "Nothing found" is not said when objects are missing from the answer:
    the check is then unknown."""
    if not result.truncated or result.finding.status != checks.CLEAR:
        return result
    return _unknown(
        result.check, ValueError(f"> {MAX_PAGES * MAX_OBJECTS}"), result.sources
    )


def label_of(properties: Mapping[str, Any], *names: str) -> str:
    parts = [str(properties.get(n)).strip() for n in names if properties.get(n)]
    return " – ".join(p for p in parts if p and p != "None")


def _listed(near, label_fields: tuple[str, ...], kind: str = "") -> list[dict]:
    return [
        {
            "label": label_of(properties, *label_fields) or kind,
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
    return _run(Area.point(lon, lat), fetch, sia_folder, day, progress)


class AreaTooLargeError(ValueError):
    """The area is larger than :data:`AREA_MAX_SIDE_M` on a side."""


def run_area(
    area: Area,
    fetch: Fetch,
    sia_folder: Path | None = None,
    day: date | None = None,
    progress: Callable[[str], None] | None = None,
) -> Report:
    """All the checks over ``area`` (Web Mercator): the objects meeting it,
    and those within the distances of the checks around its edge; the sun
    and the nearest Centipède base at its centre.

    :raises AreaTooLargeError: a side over :data:`AREA_MAX_SIDE_M`.
    """
    if max(area.sides_m()) > AREA_MAX_SIDE_M:
        raise AreaTooLargeError(f"{max(area.sides_m()) / 1000:.1f} km")
    return _run(area, fetch, sia_folder, day, progress)


def with_day(report: Report, sia_folder: Path | None, day: date) -> Report:
    """The same report for another day, without asking the services: the sun,
    and the UAS zones when another cycle is in force that day (the imported
    file is read again)."""
    area = report.area or Area.point(report.lon, report.lat)
    best = sia.best_file(sia_folder, day) if sia_folder is not None else None
    if best is not None and best[0] == report.sia_cycle:
        cycle, cycle_status = best[0], sia.status(best[0], day)
        zones = _aged(report.result(SIA), cycle_status)
    else:
        zones, cycle, cycle_status = _sia(area, sia_folder, day)
    changed = {
        SIA: zones,
        SUN: Result(SUN, checks.Finding(checks.CLEAR, facts={"day": day.isoformat()})),
    }
    return replace(
        report,
        day=day,
        results=tuple(changed.get(r.check, r) for r in report.results),
        sun=sun_times(day, report.lat, report.lon),
        sia_cycle=cycle,
        sia_status=cycle_status,
    )


def _run(area: Area, fetch, sia_folder, day, progress) -> Report:
    day = day or date.today()
    lon, lat = area.centre()
    ask = Asker(fetch, area)
    step = progress or (lambda _check: None)
    results: list[Result] = []

    step(SIA)
    sia_result, cycle, cycle_status = _sia(area, sia_folder, day)
    results.append(sia_result)

    for check, feature_type, interpret in (
        (RESTRICTIONS, RESTRICTIONS_TYPE, checks.drone_restrictions),
        (ZICAD, ZICAD_TYPE, checks.zicad),
    ):
        step(check)
        try:
            inside, truncated = ask.touching(feature_type)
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
            inside, truncated = ask.touching(feature_type)
            found[kind] = None if truncated and not inside else inside
            if truncated:
                errors.append(f"{feature_type}: > {MAX_PAGES * MAX_OBJECTS}")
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

    step(FOREST)
    try:
        inside, truncated = ask.touching(FOREST_TYPE)
        results.append(
            Result(
                FOREST,
                checks.public_forests(inside),
                sources=(FOREST_TYPE,),
                truncated=truncated,
            )
        )
    except Exception as exc:  # noqa: BLE001
        results.append(_unknown(FOREST, exc, (FOREST_TYPE,)))

    step(RESIDENTIAL)
    try:
        near, truncated = ask.around(RESIDENTIAL_TYPE, checks.RESIDENTIAL_SEARCH_M)
        finding = checks.residential(near[0][1] if near else None)
        if near:
            name = label_of(near[0][0], "toponyme", "nature")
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
                checks.nearby(_listed(near, ("nature", "toponyme")), len(near)),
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
                checks.nearby(listed[:MAX_LISTED], len(lines) + len(points)),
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
            point = list(point_parts(f.get("geometry") or {}))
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
    return Report(
        lon,
        lat,
        day,
        tuple(_certain(result) for result in results),
        times,
        cycle,
        cycle_status,
        None if area.is_point else area,
    )
