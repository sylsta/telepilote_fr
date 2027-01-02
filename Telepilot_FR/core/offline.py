# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Preparing the layers of a flight area for use without network.

In the field there is often no network. Before leaving, the user prepares
an *area* (the extent of the map, or of a FlyPath mission, plus a margin):
the online layers of the project are downloaded for that area into a
folder of the personal library, and the project can then be switched to
those local copies and back (gui/offline_*.py).

This module is the part that needs no QGIS, unit tested:

* the Web Mercator tile arithmetic (the Géoplateforme WMTS uses the usual
  "PM" pyramid: 256 px tiles, zoom 0 = the whole world in one tile, rows
  counted from the top, exactly as the XYZ tiles of web maps);
* which zoom levels are kept for each layer (:func:`zoom_levels`), and the
  estimate of the volume and duration of a download (:func:`plan`), with
  the thresholds above which the user is warned (:data:`WARN_BYTES`) or
  refused (:data:`MAX_BYTES`);
* the GetTile address of a tile (:func:`tile_url`);
* the MBTiles file in which the tiles of one layer are stored
  (:class:`MBTilesWriter`): a SQLite file GDAL (hence QGIS) reads without
  network;
* the description of a prepared area, ``offline.json`` in its folder
  (:class:`Area`, :func:`write_area`, :func:`read_area`, :func:`areas`).

Layout of the offline folder of the personal library::

    <personal library>/offline/
    └── <area slug>/
        ├── offline.json            what was prepared, when, for which extent
        ├── plan_ign.mbtiles        one MBTiles file per image layer
        ├── orthophotos.mbtiles
        └── power_lines.gpkg        one GeoPackage per object layer (WFS)

The UAS zones of the SIA are already a local file: nothing to download.
OpenStreetMap is never downloaded: its tile usage policy forbids bulk
downloading (https://operations.osmfoundation.org/policies/tiles/).

Volumes: the aerial photographs weigh far more than everything else (each
zoom level multiplies the number of tiles by about four). They go up to
zoom 18 (about 0.6 m per pixel in France) for an area of at most
:data:`PHOTO_Z18_MAX_SIDE_M` a side, to zoom 17 beyond (four times less),
unless the user forces zoom 18. The other layers stop at the zoom where
they stop being useful (:data:`MAX_ZOOM`). The volumes are estimates from
average tile weights (:data:`TILE_BYTES`): they are shown before
downloading so that the user can shrink the area if needed.
"""

from __future__ import annotations

import json
import math
import shutil
import sqlite3
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core.item import now_iso, slugify

# ----------------------------------------------------------------------
# Web Mercator tiles
# ----------------------------------------------------------------------

#: Half the side of the Web Mercator square (EPSG:3857), in metres.
HALF_WORLD = 20037508.342789244

#: Latitude limit of Web Mercator, in degrees.
MAX_LATITUDE = 85.0511287798066

#: Scale denominator of zoom 0 at 0.28 mm per pixel (OGC WMTS); the scale
#: of zoom z is SCALE_Z0 / 2**z (1:559,082,264 at zoom 0, about 1:17,000
#: at zoom 15).
SCALE_Z0 = 559082264.0287178


@dataclass(frozen=True)
class Box:
    """Rectangle in Web Mercator (EPSG:3857) metres."""

    xmin: float
    ymin: float
    xmax: float
    ymax: float

    def __post_init__(self):
        if self.xmax < self.xmin or self.ymax < self.ymin:
            raise ValueError(f"Empty box: {self}")

    @property
    def center_latitude(self) -> float:
        """Latitude of the centre of the box, in degrees."""
        return mercator_to_lonlat(0.0, (self.ymin + self.ymax) / 2)[1]

    def ground_size(self) -> tuple[float, float]:
        """``(width, height)`` on the ground, in metres.

        Web Mercator stretches distances by ``1 / cos(latitude)``: a box
        of 10 km on the ground in France is about 14.5 km wide in EPSG:3857
        metres. The centre latitude is used for the whole box, which is
        exact enough for areas of a few tens of kilometres.
        """
        factor = math.cos(math.radians(self.center_latitude))
        return (self.xmax - self.xmin) * factor, (self.ymax - self.ymin) * factor

    def buffered(self, ground_metres: float) -> Box:
        """The box grown by ``ground_metres`` (on the ground) on each side."""
        margin = ground_metres / math.cos(math.radians(self.center_latitude))
        return Box(
            max(-HALF_WORLD, self.xmin - margin),
            max(-HALF_WORLD, self.ymin - margin),
            min(HALF_WORLD, self.xmax + margin),
            min(HALF_WORLD, self.ymax + margin),
        )

    def holds(self, other: Box) -> bool:
        """``other`` is whole inside this one."""
        return (
            self.xmin <= other.xmin
            and self.ymin <= other.ymin
            and self.xmax >= other.xmax
            and self.ymax >= other.ymax
        )

    def lonlat_bounds(self) -> tuple[float, float, float, float]:
        """``(west, south, east, north)`` in degrees (MBTiles ``bounds``)."""
        west, south = mercator_to_lonlat(self.xmin, self.ymin)
        east, north = mercator_to_lonlat(self.xmax, self.ymax)
        return west, south, east, north

    def as_list(self) -> list[float]:
        return [self.xmin, self.ymin, self.xmax, self.ymax]


def lonlat_to_mercator(lon: float, lat: float) -> tuple[float, float]:
    """Degrees (WGS 84) to Web Mercator metres."""
    lat = max(-MAX_LATITUDE, min(MAX_LATITUDE, lat))
    x = lon * HALF_WORLD / 180.0
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * HALF_WORLD / math.pi
    return x, y


def mercator_to_lonlat(x: float, y: float) -> tuple[float, float]:
    """Web Mercator metres to degrees (WGS 84)."""
    lon = x * 180.0 / HALF_WORLD
    lat = math.degrees(2 * math.atan(math.exp(y * math.pi / HALF_WORLD)) - math.pi / 2)
    return lon, lat


def scale_of_zoom(z: int) -> float:
    """Scale denominator of zoom level ``z``."""
    return SCALE_Z0 / 2**z


def tile_range(box: Box, z: int) -> tuple[int, int, int, int]:
    """``(x first, x last, y first, y last)`` of the tiles of zoom ``z``
    covering ``box`` (XYZ numbering: rows from the top, inclusive bounds).
    """
    n = 2**z
    size = 2 * HALF_WORLD / n

    def column(x: float) -> int:
        return min(n - 1, max(0, int((x + HALF_WORLD) // size)))

    def row(y: float) -> int:
        return min(n - 1, max(0, int((HALF_WORLD - y) // size)))

    return column(box.xmin), column(box.xmax), row(box.ymax), row(box.ymin)


def tile_count(box: Box, z: int) -> int:
    """Number of tiles of zoom ``z`` covering ``box``."""
    x0, x1, y0, y1 = tile_range(box, z)
    return (x1 - x0 + 1) * (y1 - y0 + 1)


def tiles(box: Box, zooms: Iterable[int]) -> Iterator[tuple[int, int, int]]:
    """Every ``(z, x, y)`` tile covering ``box`` at the given zoom levels."""
    for z in zooms:
        x0, x1, y0, y1 = tile_range(box, z)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                yield z, x, y


# ----------------------------------------------------------------------
# What is downloaded for each layer
# ----------------------------------------------------------------------

#: Lowest zoom level downloaded: zoom 8 is about 1:2,200,000, a whole
#: region on screen, enough to find one's way to the area.
MIN_ZOOM = 8

#: Highest zoom level downloaded, by catalogue id, for an area of at most
#: :data:`LARGE_AREA_SIDE_M` a side; :data:`DEFAULT_MAX_ZOOM` for the
#: others (regulation, protected areas: their tiles bring nothing more
#: beyond, and their tile matrix sets often stop at 16 anyway). For a
#: larger area, one zoom level less (:func:`max_zoom`). The aerial
#: photographs are decided by :func:`photo_max_zoom`.
MAX_ZOOM: dict[str, int] = {
    "plan_ign": 17,
    "cadastre_map": 17,
    "contours": 16,
}
DEFAULT_MAX_ZOOM = 16

#: Largest side of an area (on the ground) for which the aerial photographs
#: go up to zoom 18; zoom 17 beyond, unless forced.
PHOTO_Z18_MAX_SIDE_M = 10_000

#: Largest side of an area (on the ground) for which the layers of
#: MAX_ZOOM go to their highest zoom; one level less beyond (a quarter of
#: the tiles of the highest level). The tiles of the highest level are
#: three quarters of the tiles of a layer: a large area at full detail
#: weighs as much as the aerial photographs.
LARGE_AREA_SIDE_M = 10_000

#: Average weight of a tile, in bytes, by catalogue id, used for the
#: estimates only. Measured orders of magnitude: aerial photographs in
#: JPEG are the heaviest; the Plan IGN and the relief are full images in
#: PNG; the regulatory and protected area layers are mostly transparent.
TILE_BYTES: dict[str, int] = {
    "orthophotos": 25_000,
    "plan_ign": 15_000,
    "cadastre_map": 10_000,
    "shading": 8_000,
    "contours": 8_000,
    "lidar_dtm": 8_000,
    "lidar_dsm": 8_000,
    "lidar_chm": 8_000,
}
DEFAULT_TILE_BYTES = 3_000

#: Guess of the weight of one object layer (WFS) for an area, in bytes:
#: a few hundred kilobytes for most, a few megabytes for the buildings of
#: a town. Only used for the estimate.
VECTOR_BYTES = 2_000_000

#: Requests per second asked from the services while downloading: well
#: below the 30 per second allowed by the Géoplateforme, to stay a polite
#: client (the estimate of the duration uses it too).
REQUESTS_PER_SECOND = 10

#: Above this estimate the user is asked to confirm (250 MiB).
WARN_BYTES = 250 * 1024**2
#: Above this estimate the download is refused: shrink the area (1 GiB).
MAX_BYTES = 1024**3

#: Ground margin added around the chosen extent, in metres.
DEFAULT_MARGIN_M = 1_000

#: Statuses of a plan (see :meth:`AreaPlan.status`).
PLAN_OK, PLAN_WARN, PLAN_TOO_BIG = "ok", "warn", "too_big"


def matrix_zooms(tile_matrix_set: str) -> tuple[int, int]:
    """``(lowest, highest)`` zoom of a Géoplateforme tile matrix set.

    Its name says it: ``PM_6_16`` holds the zoom levels 6 to 16 of the PM
    pyramid. ``PM`` alone (no bounds) is taken as 0 to 19.
    """
    parts = tile_matrix_set.split("_")
    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        return int(parts[1]), int(parts[2])
    return 0, 19


def photo_max_zoom(box: Box, force_z18: bool = False) -> int:
    """Highest zoom of the aerial photographs for ``box``."""
    if force_z18:
        return 18
    return 18 if max(box.ground_size()) <= PHOTO_Z18_MAX_SIDE_M else 17


def max_zoom(source: catalog.LayerSource, box: Box, force_z18: bool = False) -> int:
    """Highest zoom downloaded for an image layer and an area.

    Aerial photographs: :func:`photo_max_zoom`. The layers of
    :data:`MAX_ZOOM` (Plan IGN, cadastral map, contour lines): their
    maximum for an area of at most :data:`LARGE_AREA_SIDE_M` a side, one
    level less beyond (never below :data:`DEFAULT_MAX_ZOOM`). The others:
    :data:`DEFAULT_MAX_ZOOM`.
    """
    if source.id == "orthophotos":
        return photo_max_zoom(box, force_z18)
    top = MAX_ZOOM.get(source.id, DEFAULT_MAX_ZOOM)
    if max(box.ground_size()) > LARGE_AREA_SIDE_M:
        top = max(DEFAULT_MAX_ZOOM, top - 1)
    return top


def zoom_levels(source: catalog.LayerSource, box: Box, force_z18: bool = False):
    """Zoom levels downloaded for an image layer, lowest first.

    From :data:`MIN_ZOOM` to the layer's maximum (:func:`max_zoom`),
    within its tile matrix set, and without the zoom levels at which QGIS
    would not draw it anyway (its visibility scale: zoom levels whose scale
    is more than twice its ``min_scale``).
    """
    lowest, highest = matrix_zooms(source.tile_matrix_set)
    top = max_zoom(source, box, force_z18)
    zooms = range(max(MIN_ZOOM, lowest), min(top, highest) + 1)
    if source.min_scale:
        zooms = [z for z in zooms if scale_of_zoom(z) <= 2 * source.min_scale]
    return list(zooms)


@dataclass
class LayerPlan:
    """What is downloaded for one layer of the area."""

    id: str
    kind: str
    zooms: list[int] = field(default_factory=list)
    tiles: int = 0
    bytes: int = 0

    @property
    def requests(self) -> int:
        """Requests to the service: one per tile, a few for objects."""
        return self.tiles if self.kind in (catalog.WMTS, catalog.WMS) else 5


@dataclass
class AreaPlan:
    """What is downloaded for an area, with the estimates."""

    box: Box
    layers: list[LayerPlan] = field(default_factory=list)
    #: Catalogue ids that need no download (the UAS zones, a local file).
    local: list[str] = field(default_factory=list)
    #: Catalogue ids never taken offline: OpenStreetMap, whose tile usage
    #: policy forbids bulk downloading (they stay online).
    excluded: list[str] = field(default_factory=list)

    @property
    def tiles(self) -> int:
        return sum(layer.tiles for layer in self.layers)

    @property
    def bytes(self) -> int:
        return sum(layer.bytes for layer in self.layers)

    @property
    def seconds(self) -> int:
        """Estimated duration of the download."""
        requests = sum(layer.requests for layer in self.layers)
        return math.ceil(requests / REQUESTS_PER_SECOND)

    def status(self, warn: int = WARN_BYTES, limit: int = MAX_BYTES) -> str:
        """:data:`PLAN_OK`, :data:`PLAN_WARN` (ask) or :data:`PLAN_TOO_BIG`."""
        if self.bytes > limit:
            return PLAN_TOO_BIG
        if self.bytes > warn:
            return PLAN_WARN
        return PLAN_OK


def plan(ids: Iterable[str], box: Box, force_z18: bool = False) -> AreaPlan:
    """Plan the download of the catalogue layers ``ids`` for ``box``.

    Unknown ids are ignored (a layer of the project that is not from the
    catalogue is never taken offline).
    """
    result = AreaPlan(box=box)
    for layer_id in ids:
        source = catalog.BY_ID.get(layer_id)
        if source is None:
            continue
        if source.kind == catalog.SIA:
            result.local.append(layer_id)
        elif source.kind == catalog.XYZ:
            result.excluded.append(layer_id)
        elif source.kind in (catalog.WMTS, catalog.WMS):
            zooms = zoom_levels(source, box, force_z18)
            count = sum(tile_count(box, z) for z in zooms)
            weight = TILE_BYTES.get(layer_id, DEFAULT_TILE_BYTES)
            result.layers.append(
                LayerPlan(layer_id, source.kind, zooms, count, count * weight)
            )
        else:
            result.layers.append(LayerPlan(layer_id, source.kind, bytes=VECTOR_BYTES))
    return result


def object_box(
    source: catalog.LayerSource,
    box: Box,
    range_km: float = catalog.DEFAULT_RTK_RANGE_KM,
) -> Box:
    """Extent of the objects of ``source`` taken offline for ``box``.

    The area itself, except for the range of the Centipède bases: a base
    up to ``range_km`` outside the area has its circle on it, so the area
    is grown by the range. In Web Mercator a distance on the ground is
    stretched by 1 / cos(latitude), taken at the pole-most edge of the
    area (the larger stretch: the margin is never too short).
    """
    if source.vector_style != catalog.STYLE_RTK_BASE:
        return box
    _, south, _, north = box.lonlat_bounds()
    latitude = min(85.0, max(abs(south), abs(north)) + 1.0)
    margin = range_km * 1000 / math.cos(math.radians(latitude))
    return Box(
        max(-HALF_WORLD, box.xmin - margin),
        max(-HALF_WORLD, box.ymin - margin),
        min(HALF_WORLD, box.xmax + margin),
        min(HALF_WORLD, box.ymax + margin),
    )


def tile_url(source: catalog.LayerSource, z: int, x: int, y: int) -> str:
    """Address of one tile of ``source``: WMTS GetTile (KVP), or WMS GetMap
    of the tile's bounds (:func:`_getmap_url`).

    On the Géoplateforme the tile matrices of a ``PM_a_b`` set are named by
    their zoom level ("6", "7"...), and TILEROW counts from the top, as
    :func:`tile_range` does.
    """
    if source.kind == catalog.WMS:
        return _getmap_url(source, z, x, y)
    if source.kind != catalog.WMTS:
        raise ValueError(f"Not a WMTS or WMS layer: {source.id}")
    params = [
        ("SERVICE", "WMTS"),
        ("REQUEST", "GetTile"),
        ("VERSION", "1.0.0"),
        ("LAYER", source.layer),
        # Some style names hold spaces ("CORINE Land Cover").
        ("STYLE", quote(source.style)),
        ("TILEMATRIXSET", source.tile_matrix_set),
        ("TILEMATRIX", str(z)),
        ("TILEROW", str(y)),
        ("TILECOL", str(x)),
        ("FORMAT", source.fmt),
    ]
    return source.url + "?" + "&".join(f"{k}={v}" for k, v in params)


def tile_bounds(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    """``(xmin, ymin, xmax, ymax)`` in EPSG:3857 of the XYZ tile ``z/x/y``
    (rows counted from the top, as :func:`tile_range` does).
    """
    size = 2 * HALF_WORLD / 2**z
    xmin = -HALF_WORLD + x * size
    ymax = HALF_WORLD - y * size
    return xmin, ymax - size, xmin + size, ymax


def _getmap_url(source: catalog.LayerSource, z: int, x: int, y: int) -> str:
    """WMS 1.3.0 GetMap address of one 256 × 256 tile of ``source``.

    A WMS has no tiles of its own: the area is cut into the tiles of the
    Web Mercator pyramid, each asked as one image of its bounds, so that it
    goes into the same MBTiles file as a WMTS layer. In EPSG:3857 the axis
    order of WMS 1.3.0 is east, north: the BBOX is xmin, ymin, xmax, ymax.
    Labels drawn by the service may be cut at the edges of the tiles.
    """
    bbox = ",".join(f"{value:.2f}" for value in tile_bounds(z, x, y))
    params = [
        ("SERVICE", "WMS"),
        ("VERSION", "1.3.0"),
        ("REQUEST", "GetMap"),
        ("LAYERS", source.layer),
        ("STYLES", "" if source.style == "normal" else source.style),
        ("CRS", "EPSG:3857"),
        ("BBOX", bbox),
        ("WIDTH", "256"),
        ("HEIGHT", "256"),
        ("FORMAT", source.fmt),
        ("TRANSPARENT", "TRUE"),
    ]
    return source.url + "?" + "&".join(f"{k}={v}" for k, v in params)


# ----------------------------------------------------------------------
# MBTiles
# ----------------------------------------------------------------------


class MBTilesWriter:
    """Write the tiles of one layer into an MBTiles file (SQLite).

    MBTiles 1.3: a ``metadata`` table (name, format, bounds, zoom range)
    and a ``tiles`` table whose rows are counted from the *bottom* (TMS),
    unlike the XYZ/WMTS rows: :meth:`put` flips them. GDAL's MBTiles
    driver reads such a file as a raster layer, each zoom level being an
    overview; missing tiles are transparent.

    Usable as a context manager; the file is complete once closed.
    """

    def __init__(self, path: Path, name: str, fmt: str, box: Box, zooms: list[int]):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.unlink()  # a new download replaces the old file entirely
        self.path = path
        self._db = sqlite3.connect(str(path))
        self._db.executescript(
            """
            CREATE TABLE metadata (name TEXT, value TEXT);
            CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER,
                                tile_row INTEGER, tile_data BLOB);
            CREATE UNIQUE INDEX tile_index
                ON tiles (zoom_level, tile_column, tile_row);
            """
        )
        west, south, east, north = box.lonlat_bounds()
        metadata = {
            "name": name,
            "type": "baselayer",
            "version": "1",
            "description": name,
            # "jpg" or "png", as the specification spells them.
            "format": "jpg" if "jpeg" in fmt else "png",
            "bounds": f"{west:.6f},{south:.6f},{east:.6f},{north:.6f}",
            "minzoom": str(min(zooms)) if zooms else "0",
            "maxzoom": str(max(zooms)) if zooms else "0",
        }
        self._db.executemany("INSERT INTO metadata VALUES (?, ?)", metadata.items())
        self.count = 0

    def put(self, z: int, x: int, y: int, data: bytes) -> None:
        """Store the XYZ tile ``(z, x, y)``."""
        tms_row = 2**z - 1 - y
        self._db.execute(
            "INSERT OR REPLACE INTO tiles VALUES (?, ?, ?, ?)",
            (z, x, tms_row, sqlite3.Binary(data)),
        )
        self.count += 1

    def close(self) -> None:
        self._db.commit()
        self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def read_tile(path: Path, z: int, x: int, y: int) -> bytes | None:
    """The XYZ tile ``(z, x, y)`` of an MBTiles file (tests, checks)."""
    with sqlite3.connect(str(path)) as db:
        row = db.execute(
            "SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=?"
            " AND tile_row=?",
            (z, x, 2**z - 1 - y),
        ).fetchone()
    return bytes(row[0]) if row else None


# ----------------------------------------------------------------------
# Prepared areas
# ----------------------------------------------------------------------

#: File describing a prepared area, in its folder.
AREA_FILE = "offline.json"
#: Value of the "format" key of that file.
AREA_FORMAT = "telepilote-offline"
AREA_VERSION = 1

#: Age (days) from which a prepared area is reported as old: one AIRAC
#: cycle, the rhythm of the aeronautical information. The regulatory
#: layers may have changed since.
STALE_DAYS = 28


def file_name(source: catalog.LayerSource) -> str:
    """Name of the local copy of a layer in the area folder."""
    suffix = ".mbtiles" if source.kind in (catalog.WMTS, catalog.WMS) else ".gpkg"
    return source.id + suffix


@dataclass
class Area:
    """A prepared area, as described by its ``offline.json``.

    :ivar name: name given by the user.
    :ivar folder: its folder (not written in the file).
    :ivar created: when it was downloaded (ISO 8601, UTC).
    :ivar box: extent, margin included.
    :ivar layers: ``{catalogue id: file name}`` of the local copies.
    :ivar failed: catalogue ids that could not be downloaded.
    """

    name: str
    folder: Path
    created: str = ""
    box: Box | None = None
    layers: dict[str, str] = field(default_factory=dict)
    failed: list[str] = field(default_factory=list)

    def path_of(self, layer_id: str) -> Path | None:
        """Local copy of a layer, if it was downloaded and is still there."""
        name = self.layers.get(layer_id)
        if not name:
            return None
        path = self.folder / name
        return path if path.is_file() else None

    def age_days(self, today: date | None = None) -> int | None:
        """Days since the download (None if unknown)."""
        try:
            created = datetime.fromisoformat(self.created.replace("Z", "+00:00"))
        except ValueError:
            return None
        return ((today or date.today()) - created.date()).days

    def is_stale(self, today: date | None = None) -> bool:
        age = self.age_days(today)
        return age is not None and age >= STALE_DAYS


def offline_root(personal_root: Path) -> Path:
    """``<personal library>/offline``."""
    return Path(personal_root) / "offline"


def new_area_folder(personal_root: Path, name: str) -> Path:
    """Folder for a new area named ``name`` (a free slug: never overwrites)."""
    root = offline_root(personal_root)
    base = slugify(name, fallback="area")
    folder, n = root / base, 2
    while folder.exists():
        folder, n = root / f"{base}-{n}", n + 1
    return folder


def write_area(area: Area) -> Path:
    """Write ``offline.json`` in the area folder; return its path."""
    data: dict[str, Any] = {
        "format": AREA_FORMAT,
        "version": AREA_VERSION,
        "name": area.name,
        "created": area.created or now_iso(),
        "box_3857": area.box.as_list() if area.box else None,
        "layers": dict(area.layers),
        "failed": list(area.failed),
    }
    area.folder.mkdir(parents=True, exist_ok=True)
    path = area.folder / AREA_FILE
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf-8")
    return path


def read_area(folder: Path) -> Area | None:
    """The area of ``folder``, or None if it holds no valid description."""
    folder = Path(folder)
    try:
        data = json.loads((folder / AREA_FILE).read_text("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("format") != AREA_FORMAT:
        return None
    box = data.get("box_3857")
    try:
        box = Box(*map(float, box)) if box else None
    except (TypeError, ValueError):
        box = None
    layers = data.get("layers")
    return Area(
        name=str(data.get("name") or folder.name),
        folder=folder,
        created=str(data.get("created") or ""),
        box=box,
        layers={str(k): str(v) for k, v in layers.items()}
        if isinstance(layers, dict)
        else {},
        failed=[str(i) for i in data.get("failed") or []],
    )


def areas(personal_root: Path) -> list[Area]:
    """The prepared areas of the personal library, newest first."""
    root = offline_root(personal_root)
    if not root.is_dir():
        return []
    found = [read_area(folder) for folder in root.iterdir() if folder.is_dir()]
    return sorted((a for a in found if a), key=lambda a: a.created, reverse=True)


def area_size(area: Area) -> int:
    """Bytes taken on disk by the files of ``area``."""
    return sum(f.stat().st_size for f in area.folder.rglob("*") if f.is_file())


def delete_area(personal_root: Path, area: Area) -> bool:
    """Delete the folder of ``area`` (all its files).

    Only a folder of the offline root of the personal library that holds
    an ``offline.json`` is ever deleted: a wrong path (a damaged file, a
    folder chosen by mistake) cannot remove anything else.

    :return: True if the folder was deleted.
    """
    root = offline_root(personal_root).resolve()
    folder = Path(area.folder).resolve()
    if folder.parent != root or not (folder / AREA_FILE).is_file():
        return False
    shutil.rmtree(folder)
    return True
