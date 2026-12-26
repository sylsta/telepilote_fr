# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The UAS geographical zones of the SIA, read from their ED-269 file.

The French aeronautical information service (SIA) publishes the UAS
geographical zones for free, in the shop of its website ("produits
numériques en libre disposition"), as a ZIP file holding one JSON file
``UASZones_<effective date>_<production time stamp>.json`` in the common
European format (EUROCAE ED-269). A new file comes with each AIRAC cycle:
each one is the reference for 28 days.

The shop cannot be reached by a program reliably, so the user downloads
the ZIP file and Télépilote FR imports it (:func:`read_dataset`), turning
it into GeoJSON (:func:`to_geojson`) that QGIS opens directly.

ED-269 structure (as published by the SIA)
------------------------------------------
The file is UTF-8 **with a byte order mark**. Its top level holds
``title`` (``"UASZoneVersion 2022-12-01"``), ``description`` and
``features``. Each feature (zone) holds ``identifier``, ``name``,
``restriction`` (``PROHIBITED``, ``REQ_AUTHORISATION`` or
``CONDITIONAL``), ``restrictionConditions``, ``reason`` (a list:
``AIR_TRAFFIC``, ``NATURE``, ``NOISE``, ``OTHER``...), ``otherReasonInfo``,
``message`` (the text for pilots), ``applicability`` (a list of
``{"permanent": "YES" | "NO"}``; activation times are not given),
``zoneAuthority`` (a list) and ``geometry``: a list of airspace volumes,
each with ``lowerLimit``/``upperLimit`` (metres, ``uomDimensions`` "M"),
``lowerVerticalReference``/``upperVerticalReference`` (``AGL`` above the
ground, ``AMSL`` above the sea) and a ``horizontalProjection`` that is a
GeoJSON ``Polygon`` (longitude, latitude) or a ``Circle`` (``center``
longitude/latitude, ``radius`` in metres). The ED-269 format also allows feet
("FT"): they are converted, never read as metres.

Conversion
----------
One GeoJSON feature per volume (a zone with several volumes, e.g. steps
of increasing floor, gives several features with the same identifier),
circles turned into 72-sided polygons. Lists become text, so that every
attribute can be read and filtered in QGIS.

The data is for geo-awareness only: it has no activation times, no NOTAM
and no AIP supplements (see the documentation).

Pure Python, unit tested.
"""

from __future__ import annotations

import json
import math
import re
import zipfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

#: Length of an AIRAC cycle: a dataset is the reference for that many days.
AIRAC_DAYS = 28

#: Number of sides of the polygons replacing circles.
CIRCLE_SIDES = 72

#: Mean radius of the Earth, in metres (spherical approximation, more than
#: precise enough for circles of a few kilometres).
EARTH_RADIUS_M = 6_371_008.8

_FILE_DATE = re.compile(r"UASZones_(\d{4}-\d{2}-\d{2})")
_TITLE_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


class SiaFormatError(ValueError):
    """The file is not a UAS geographical zones dataset this version reads."""


@dataclass
class Dataset:
    """A UAS geographical zones dataset.

    :ivar effective: date from which the dataset is the reference.
    :ivar data: the decoded ED-269 document.
    :ivar source_name: name of the JSON file in the archive.
    """

    effective: date
    data: dict[str, Any]
    source_name: str

    @property
    def zone_count(self) -> int:
        return len(self.data.get("features") or [])

    @property
    def last_day(self) -> date:
        """Last day the dataset is the reference (end of the AIRAC cycle)."""
        return self.effective + timedelta(days=AIRAC_DAYS - 1)


# ----------------------------------------------------------------------
# Reading
# ----------------------------------------------------------------------
def _effective_date(name: str, data: dict[str, Any]) -> date:
    """Effective date from the file name, or else from the title."""
    for text in (name, str(data.get("title") or "")):
        match = _FILE_DATE.search(text) or _TITLE_DATE.search(text)
        if match:
            try:
                return date.fromisoformat(match.group(1))
            except ValueError:
                continue
    raise SiaFormatError("No effective date in the file name or title")


def parse(raw: bytes, name: str = "") -> Dataset:
    """Decode an ED-269 JSON document (with or without byte order mark).

    :raises SiaFormatError: not JSON, or no list of zones.
    """
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise SiaFormatError(f"Not a JSON file: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("features"), list):
        raise SiaFormatError('No list of zones ("features") in the file')
    return Dataset(_effective_date(name, data), data, name)


def read_dataset(path: Path) -> Dataset:
    """Read a dataset from the ZIP file of the SIA, or from its JSON file.

    :raises SiaFormatError: no ``UASZones_*.json`` in the archive, or an
        unreadable document.
    :raises OSError: the file cannot be read.
    """
    path = Path(path)
    if path.suffix.lower() != ".zip":
        return parse(path.read_bytes(), path.name)
    try:
        with zipfile.ZipFile(path) as archive:
            names = sorted(
                n
                for n in archive.namelist()
                if Path(n).name.startswith("UASZones") and n.lower().endswith(".json")
            )
            if not names:
                raise SiaFormatError("No UASZones_*.json file in the archive")
            return parse(archive.read(names[-1]), Path(names[-1]).name)
    except zipfile.BadZipFile as exc:
        raise SiaFormatError(f"Not a ZIP file: {exc}") from exc


# ----------------------------------------------------------------------
# Validity
# ----------------------------------------------------------------------
#: Status of a dataset on a given day.
FUTURE, CURRENT, OUTDATED = "future", "current", "outdated"


def status(effective: date, today: date | None = None) -> str:
    """:data:`FUTURE`, :data:`CURRENT` or :data:`OUTDATED` on ``today``."""
    today = today or date.today()
    if today < effective:
        return FUTURE
    if today <= effective + timedelta(days=AIRAC_DAYS - 1):
        return CURRENT
    return OUTDATED


# ----------------------------------------------------------------------
# Conversion
# ----------------------------------------------------------------------
def circle_ring(lon: float, lat: float, radius_m: float, sides: int = CIRCLE_SIDES):
    """Closed ring of ``sides`` points around (``lon``, ``lat``).

    Each point is computed on the sphere (destination point at ``radius_m``
    and bearing ``360 / sides × i``), so the shape is right at any
    latitude.
    """
    phi1, lambda1 = math.radians(lat), math.radians(lon)
    delta = radius_m / EARTH_RADIUS_M
    ring = []
    for i in range(sides):
        theta = 2 * math.pi * i / sides
        phi2 = math.asin(
            math.sin(phi1) * math.cos(delta)
            + math.cos(phi1) * math.sin(delta) * math.cos(theta)
        )
        lambda2 = lambda1 + math.atan2(
            math.sin(theta) * math.sin(delta) * math.cos(phi1),
            math.cos(delta) - math.sin(phi1) * math.sin(phi2),
        )
        ring.append([round(math.degrees(lambda2), 7), round(math.degrees(phi2), 7)])
    ring.append(ring[0])
    return ring


def _geometry(projection: Any, metres: float = 1.0) -> dict[str, Any] | None:
    """GeoJSON geometry of a horizontal projection (``None`` if unusable)."""
    if not isinstance(projection, dict):
        return None
    kind = projection.get("type")
    if kind in ("Polygon", "MultiPolygon") and projection.get("coordinates"):
        return {"type": kind, "coordinates": projection["coordinates"]}
    if kind == "Circle":
        center, radius = projection.get("center"), projection.get("radius")
        try:
            lon, lat = float(center[0]), float(center[1])
            radius = float(radius) * metres
        except (TypeError, ValueError, IndexError):
            return None
        if radius <= 0:
            return None
        return {"type": "Polygon", "coordinates": [circle_ring(lon, lat, radius)]}
    return None


#: Metres in one unit of ``uomDimensions`` (metres when it is not said).
_METRES = {"FT": 0.3048}


def _number(value: Any, metres: float = 1.0) -> float | None:
    try:
        return float(value) * metres
    except (TypeError, ValueError):
        return None


def _limit_text(value: float | None, reference: str) -> str:
    if value is None:
        return "?"
    shown = f"{value:.0f}" if value == round(value) else f"{value:.1f}"
    return f"{shown} m {reference}".strip()


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(_text(v) for v in value if _text(v))
    return str(value).strip()


def to_geojson(dataset: Dataset) -> tuple[dict[str, Any], int]:
    """The zones as a GeoJSON ``FeatureCollection`` (WGS 84).

    :return: the collection, and the number of volumes skipped because
        their geometry could not be read.
    """
    features, skipped = [], 0
    effective = dataset.effective.isoformat()
    for zone in dataset.data.get("features") or []:
        if not isinstance(zone, dict):
            skipped += 1
            continue
        authorities = zone.get("zoneAuthority") or []
        authority = (
            authorities[0] if authorities and isinstance(authorities[0], dict) else {}
        )
        applicability = zone.get("applicability") or []
        permanent = (
            _text(applicability[0].get("permanent"))
            if applicability and isinstance(applicability[0], dict)
            else ""
        )
        common = {
            "identifier": _text(zone.get("identifier")),
            "name": _text(zone.get("name")),
            "restriction": _text(zone.get("restriction")),
            "conditions": _text(zone.get("restrictionConditions")),
            "reasons": _text(zone.get("reason")),
            "other_reason": _text(zone.get("otherReasonInfo")),
            "message": _text(zone.get("message")),
            "permanent": permanent,
            "authority": _text(authority.get("name")),
            "authority_site": _text(authority.get("siteURL")),
            "country": _text(zone.get("country")),
            "effective": effective,
        }
        volumes = zone.get("geometry") or []
        for index, volume in enumerate(volumes if isinstance(volumes, list) else []):
            unit = (
                _text(volume.get("uomDimensions")) if isinstance(volume, dict) else ""
            )
            metres = _METRES.get(unit.upper(), 1.0)
            geometry = (
                _geometry(volume.get("horizontalProjection"), metres)
                if isinstance(volume, dict)
                else None
            )
            if geometry is None:
                skipped += 1
                continue
            lower = _number(volume.get("lowerLimit"), metres)
            upper = _number(volume.get("upperLimit"), metres)
            lower_ref = _text(volume.get("lowerVerticalReference"))
            upper_ref = _text(volume.get("upperVerticalReference"))
            properties = dict(common)
            properties.update(
                {
                    "volume": index + 1,
                    "lower_m": lower,
                    "lower_ref": lower_ref,
                    "upper_m": upper,
                    "upper_ref": upper_ref,
                    "limits": f"{_limit_text(lower, lower_ref)} – "
                    f"{_limit_text(upper, upper_ref)}",
                }
            )
            features.append(
                {"type": "Feature", "properties": properties, "geometry": geometry}
            )
    collection = {
        "type": "FeatureCollection",
        "name": f"UASZones_{effective}",
        "features": features,
    }
    return collection, skipped


def write_geojson(dataset: Dataset, folder: Path) -> tuple[Path, int, int]:
    """Write the zones of ``dataset`` to ``folder/UASZones_<date>.geojson``.

    The file is written through a temporary file, then renamed, so that a
    layer open in QGIS never reads half a file.

    :return: the file, the number of features written and of volumes
        skipped.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    collection, skipped = to_geojson(dataset)
    target = folder / f"UASZones_{dataset.effective.isoformat()}.geojson"
    temporary = target.with_suffix(".geojson.tmp")
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(collection, handle, ensure_ascii=False)
    temporary.replace(target)
    return target, len(collection["features"]), skipped


def imported_files(folder: Path) -> list[tuple[date, Path]]:
    """``[(effective date, file), ...]`` already imported, oldest first."""
    found = []
    for path in Path(folder).glob("UASZones_*.geojson"):
        match = _FILE_DATE.search(path.name)
        if match:
            try:
                found.append((date.fromisoformat(match.group(1)), path))
            except ValueError:
                continue
    return sorted(found)


def best_file(folder: Path, today: date | None = None) -> tuple[date, Path] | None:
    """The imported dataset to use on ``today``.

    The most recent one already in force; if none is in force yet (only a
    future cycle was imported), the earliest future one.
    """
    files = imported_files(folder)
    if not files:
        return None
    today = today or date.today()
    in_force = [item for item in files if item[0] <= today]
    return in_force[-1] if in_force else files[0]
