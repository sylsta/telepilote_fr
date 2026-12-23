# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""LiDAR HD elevation models of an area: tiles, estimate, downloads.

The IGN publishes the elevation models of the LiDAR HD programme (terrain
MNT, surface MNS, height MNH, at 0.5 m) in tiles of 1 × 1 km in Lambert-93,
on the kilometre grid. The tile index is a WFS layer of the Géoplateforme,
``IGNF_LIDAR-HD_METADONNEE:metadata``: one object per tile, with
``coordonnees_nw`` (the kilometres of its north-west corner, "0771-6280")
and the address of each product (``url_mnt``, ``url_mns``, ``url_mnh``: a
WMS GetMap of the tile as a 2000 × 2000 px GeoTIFF; ``url_npl``: the point
cloud, a COPC LAZ file). A tile missing from the index is not published
yet (the programme covers France progressively).

The RGE ALTI (terrain model at 1 m, the reference where LiDAR HD is not
published yet; no longer updated since 2024) is downloaded on the same
grid: each 1 km tile is asked from the raster WMS of the Géoplateforme
(``ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES``, style "normal": the raw
altitudes) as a 1000 × 1000 px GeoTIFF; it needs no index. At 5 m, the
same tile is asked as 200 × 200 px: the service resamples the 1 m model
(close to, but not, the official RGE ALTI 5 m product, delivered as
archives), 25 times lighter, for large areas.

This module is pure Python (no QGIS): the tile grid, the estimate, the
address of the index request and the reading of its answer, the name of
the files, and the description of a download kept on disk
(``download.json`` in its folder of the personal library). The download
itself runs in a QGIS task (gui/lidar_download.py).
"""

from __future__ import annotations

import json
import math
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from Telepilot_FR.core.atomic_file import replacing
from Telepilot_FR.core.item import now_iso, slugify

#: LiDAR HD products downloaded by tile, in the order of the page: the
#: three models, then the point cloud (COPC LAZ, "npl").
POINT_CLOUD = "npl"
PRODUCTS: tuple[str, ...] = ("mnt", "mns", "mnh", POINT_CLOUD)

#: The RGE ALTI at 1 m and at 5 m, downloaded on the same grid; the BD
#: TOPO of the area (one GeoPackage of the BD TOPO layers of the
#: catalogue); and every product.
RGE_ALTI = "rgealti"
RGE_ALTI_5M = "rgealti5"
BD_TOPO = "bdtopo"
ALL_PRODUCTS: tuple[str, ...] = (*PRODUCTS, RGE_ALTI, RGE_ALTI_5M, BD_TOPO)

#: Catalogue ids of the BD TOPO layers written to the GeoPackage.
BD_TOPO_IDS: tuple[str, ...] = (
    "buildings",
    "power_lines",
    "point_structures",
    "linear_structures",
    "aerodromes",
    "runways",
    "residential_areas",
    "sensitive_sites",
)
BD_TOPO_FILE = "bdtopo/bdtopo.gpkg"

#: Raster WMS of the Géoplateforme and layer of the RGE ALTI at 1 m.
RGE_ALTI_WMS = "https://data.geopf.fr/wms-r/wms"
RGE_ALTI_LAYER = "ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES"
#: Pixels of a 1 km tile, by RGE ALTI product (1 m and 5 m a pixel).
RGE_ALTI_PIXELS = {RGE_ALTI: 1_000, RGE_ALTI_5M: 200}

#: Field of the tile index holding the address of each product.
URL_FIELDS = {product: f"url_{product}" for product in PRODUCTS}

#: WFS of the Géoplateforme and layer of the LiDAR HD tile index.
INDEX_WFS = "https://data.geopf.fr/wfs/ows"
INDEX_LAYER = "IGNF_LIDAR-HD_METADONNEE:metadata"

#: Side of a tile, in metres (Lambert-93).
TILE_SIZE_M = 1_000

#: Weight of one tile of one product, for the estimate: 2000 × 2000
#: pixels of 32-bit floats, uncompressed, as the WMS GetMap returns it.
TILE_BYTES = 2_000 * 2_000 * 4

#: Weight of a point cloud tile, for the estimate: the IGN gives 500 MB
#: to 2 GB a km²; 1 GB is counted (the thresholds stop the large areas).
POINT_CLOUD_BYTES = 1_000_000_000

#: Weight of one tile by product (the RGE ALTI: 1000 × 1000 floats).
TILE_BYTES_BY_PRODUCT = {
    **{product: TILE_BYTES for product in PRODUCTS},
    POINT_CLOUD: POINT_CLOUD_BYTES,
    # BD TOPO: a guess per km² (dense towns weigh more), estimate only.
    BD_TOPO: 2_000_000,
    **{product: pixels * pixels * 4 for product, pixels in RGE_ALTI_PIXELS.items()},
}

#: Most tiles asked from the index in one request (the WFS pages beyond).
MAX_INDEX_FEATURES = 1_000

#: Default thresholds of a download (bytes): above the first the user
#: confirms, above the second it is refused (Settings > Downloads).
WARN_BYTES = 1 * 2**30
MAX_BYTES = 5 * 2**30

#: Folder of the downloads in the personal library, and the description
#: file of each download.
DOWNLOADS_FOLDER = "downloads"
RECORD_FILE = "download.json"
RECORD_FORMAT = "telepilote_fr/lidar-download"
RECORD_VERSION = 1

#: Statuses of an estimate.
PLAN_OK, PLAN_WARN, PLAN_TOO_BIG, PLAN_EMPTY = "ok", "warn", "too_big", "empty"


# ----------------------------------------------------------------------
# Tiles of an area
# ----------------------------------------------------------------------
def tile_names(xmin: float, ymin: float, xmax: float, ymax: float) -> list[str]:
    """Names of the tiles covering a Lambert-93 rectangle, west to east and
    north to south, as the IGN names them: the kilometres of the north-west
    corner, ``"0771_6280"`` for the tile from x 771 to 772 km and y 6279 to
    6280 km.
    """
    if xmax < xmin or ymax < ymin:
        return []
    size = TILE_SIZE_M
    first_x = math.floor(xmin / size)
    last_x = max(first_x, math.ceil(xmax / size) - 1)
    # Rows by their northern edge (in km).
    first_north = math.floor(ymin / size) + 1
    last_north = max(first_north, math.ceil(ymax / size))
    return [
        f"{x:04d}_{north:04d}"
        for north in range(last_north, first_north - 1, -1)
        for x in range(first_x, last_x + 1)
    ]


@dataclass
class Plan:
    """Estimate of a download: tiles at most, bytes at most.

    ``held`` gives, by product, the tiles of the area that are already in the
    download being completed: they are not asked again, nor counted.
    """

    tiles: int
    products: tuple[str, ...]
    held: dict[str, int] = field(default_factory=dict)

    def missing(self, product: str) -> int:
        """Tiles of ``product`` still to download."""
        return max(0, self.tiles - self.held.get(product, 0))

    @property
    def files(self) -> int:
        return sum(self.missing(p) for p in self.products)

    @property
    def bytes(self) -> int:
        return sum(self.missing(p) * TILE_BYTES_BY_PRODUCT[p] for p in self.products)

    def status(self, warn: int = WARN_BYTES, limit: int = MAX_BYTES) -> str:
        """:data:`PLAN_EMPTY`, :data:`PLAN_OK`, :data:`PLAN_WARN` (ask) or
        :data:`PLAN_TOO_BIG`."""
        if not self.files:
            return PLAN_EMPTY
        if self.bytes > limit:
            return PLAN_TOO_BIG
        if self.bytes > warn:
            return PLAN_WARN
        return PLAN_OK


def plan(box_l93, products, existing: Download | None = None) -> Plan:
    """Estimate for a Lambert-93 box ``(xmin, ymin, xmax, ymax)``: every
    tile of the grid counted, the published ones being known only once the
    index is read (an upper bound).

    :param existing: the download being completed: its files are not counted.
    """
    wanted = tuple(p for p in ALL_PRODUCTS if p in set(products))
    grid = tile_names(*box_l93)
    held = {}
    if existing is not None:
        for product in wanted:
            if product == BD_TOPO:
                # One file for the whole area, not one per tile.
                held[product] = len(grid) if bd_topo_covers(existing, box_l93) else 0
            else:
                held[product] = len(tiles_held(existing, product) & set(grid))
    return Plan(len(grid), wanted, held)


# ----------------------------------------------------------------------
# Completing a download
# ----------------------------------------------------------------------
#: The name of a tile inside the name of its file (IGN and RGE ALTI alike).
_TILE_IN_NAME = re.compile(r"(?<!\d)\d{4}_\d{4}(?!\d)")


def tiles_held(download: Download, product: str) -> set[str]:
    """Names of the tiles of ``product`` that ``download`` lists and that are
    still on the disk."""
    held = set()
    for relative in download.files.get(product, []):
        found = _TILE_IN_NAME.search(Path(relative).name)
        if found and download.path(relative).is_file():
            held.add(found.group())
    return held


def boxes_overlap(a, b) -> bool:
    """Whether two boxes share some ground (touching sides do not count)."""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def grid_box(box) -> tuple[float, float, float, float]:
    """The box of the whole tiles that hold ``box``: the ground covered by the
    rasters of a download, larger than the area it was asked for."""
    size = TILE_SIZE_M
    return (
        math.floor(box[0] / size) * size,
        math.floor(box[1] / size) * size,
        math.ceil(box[2] / size) * size,
        math.ceil(box[3] / size) * size,
    )


def box_union(a, b) -> tuple[float, float, float, float]:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def box_holds(outer, inner, tolerance: float = 1.0) -> bool:
    """Whether ``inner`` is inside ``outer``, to within ``tolerance`` metres
    (the same area reprojected twice does not give the very same numbers)."""
    return (
        outer[0] - tolerance <= inner[0]
        and outer[1] - tolerance <= inner[1]
        and outer[2] + tolerance >= inner[2]
        and outer[3] + tolerance >= inner[3]
    )


def bd_topo_covers(download: Download, box) -> bool:
    """Whether the BD TOPO of ``download`` is complete and covers ``box``."""
    files = download.files.get(BD_TOPO, [])
    return bool(
        files
        and download.path(files[0]).is_file()
        and download.bd_topo_box
        and box_holds(download.bd_topo_box, box)
    )


def download_to_complete(downloads, name: str, box) -> Download | None:
    """The download that a new one named ``name`` over ``box`` completes: the
    first of ``downloads`` (newest first) with this name whose area shares
    some ground with ``box``. The same name for another place (the default
    name of the day, typically) makes a download of its own.
    """
    wanted = name.strip().casefold()
    for download in downloads:
        if (
            download.name.strip().casefold() == wanted
            and download.box_l93
            and boxes_overlap(download.box_l93, box)
        ):
            return download
    return None


def tile_box(name: str) -> tuple[float, float, float, float]:
    """Lambert-93 box ``(xmin, ymin, xmax, ymax)`` of the tile ``name``."""
    x_km, north_km = (int(v) for v in name.split("_"))
    size = TILE_SIZE_M
    return (x_km * size, (north_km - 1) * size, (x_km + 1) * size, north_km * size)


def rge_alti_url(name: str, product: str = RGE_ALTI) -> str:
    """WMS GetMap of the RGE ALTI on the tile ``name``: raw altitudes
    (style "normal") as a GeoTIFF in Lambert-93, 1000 × 1000 px (1 m) or
    200 × 200 px (5 m, ``product`` :data:`RGE_ALTI_5M`)."""
    pixels = RGE_ALTI_PIXELS[product]
    step = "1M" if product == RGE_ALTI else "5M"
    xmin, ymin, xmax, ymax = tile_box(name)
    params = [
        ("SERVICE", "WMS"),
        ("VERSION", "1.3.0"),
        ("REQUEST", "GetMap"),
        ("LAYERS", RGE_ALTI_LAYER),
        ("STYLES", "normal"),
        ("CRS", "EPSG:2154"),
        ("BBOX", f"{xmin:.0f},{ymin:.0f},{xmax:.0f},{ymax:.0f}"),
        ("WIDTH", str(pixels)),
        ("HEIGHT", str(pixels)),
        ("FORMAT", "image/geotiff"),
        ("EXCEPTIONS", "text/xml"),
        ("FILENAME", f"RGEALTI_{name}_{step}_LAMB93.tif"),
    ]
    return RGE_ALTI_WMS + "?" + "&".join(f"{k}={v}" for k, v in params)


# ----------------------------------------------------------------------
# Tile index (WFS)
# ----------------------------------------------------------------------
def index_url(box_l93, start: int = 0) -> str:
    """WFS GetFeature of the tiles of a Lambert-93 box, as GeoJSON.

    The box is given in EPSG:2154, whose axis order is easting, northing;
    ``start`` pages beyond :data:`MAX_INDEX_FEATURES` tiles.
    """
    xmin, ymin, xmax, ymax = box_l93
    params = [
        ("SERVICE", "WFS"),
        ("VERSION", "2.0.0"),
        ("REQUEST", "GetFeature"),
        ("TYPENAMES", INDEX_LAYER),
        ("SRSNAME", "EPSG:2154"),
        ("BBOX", f"{xmin:.2f},{ymin:.2f},{xmax:.2f},{ymax:.2f},EPSG:2154"),
        ("COUNT", str(MAX_INDEX_FEATURES)),
        ("STARTINDEX", str(start)),
        ("OUTPUTFORMAT", "application/json"),
    ]
    return INDEX_WFS + "?" + "&".join(f"{k}={v}" for k, v in params)


@dataclass
class Tile:
    """One published tile: its name and the address of each product."""

    name: str
    urls: dict[str, str] = field(default_factory=dict)
    points_url: str = ""


def parse_index(data: Any) -> list[Tile]:
    """Tiles of an index answer (a GeoJSON FeatureCollection), by name.

    A feature without a usable name is skipped; a product without an
    address is left out of its tile.
    """
    features = data.get("features") if isinstance(data, dict) else None
    tiles: dict[str, Tile] = {}
    for feature in features or []:
        props = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(props, dict):
            continue
        name = str(props.get("coordonnees_nw") or "").replace("-", "_")
        if not name:
            continue
        urls = {
            product: str(props[name_field])
            for product, name_field in URL_FIELDS.items()
            if props.get(name_field)
        }
        tiles[name] = Tile(name, urls, str(props.get("url_npl") or ""))
    return [tiles[name] for name in sorted(tiles)]


def file_name(url: str, fallback: str) -> str:
    """Name of the file of ``url``: its FILENAME parameter (the WMS
    addresses of the index give one), or the last part of its path."""
    parsed = urlparse(url)
    query = {k.upper(): v for k, v in parse_qs(parsed.query).items()}
    given = query.get("FILENAME")
    name = given[0] if given else Path(parsed.path).name
    name = Path(name).name  # never a path
    return name or fallback


# ----------------------------------------------------------------------
# Downloads kept on disk
# ----------------------------------------------------------------------
@dataclass
class Download:
    """A download of the personal library (``download.json``)."""

    name: str
    folder: Path
    box_l93: tuple[float, float, float, float] | None = None
    created: str = ""
    #: Files of each product, relative to the folder.
    files: dict[str, list[str]] = field(default_factory=dict)
    #: Virtual raster of each product (all its tiles), relative to the folder.
    vrts: dict[str, str] = field(default_factory=dict)
    #: Tiles of the grid not published (yet) in the index.
    missing: list[str] = field(default_factory=list)
    #: Area of the BD TOPO, None if a layer of it could not be downloaded:
    #: not the area of the download once it has been completed.
    bd_topo_box: tuple[float, float, float, float] | None = None

    def path(self, relative: str) -> Path:
        return self.folder / relative


def downloads_root(personal_root: Path) -> Path:
    return Path(personal_root) / DOWNLOADS_FOLDER


def new_download_folder(personal_root: Path, name: str) -> Path:
    """Folder for a new download named ``name`` (never overwrites)."""
    root = downloads_root(personal_root)
    base = slugify(name, fallback="lidar")
    folder, n = root / base, 2
    while folder.exists():
        folder, n = root / f"{base}-{n}", n + 1
    return folder


def write_download(download: Download) -> Path:
    data = {
        "format": RECORD_FORMAT,
        "version": RECORD_VERSION,
        "name": download.name,
        "created": download.created or now_iso(),
        "source": "IGN – LiDAR HD",
        "box_l93": list(download.box_l93) if download.box_l93 else None,
        "files": {k: list(v) for k, v in download.files.items()},
        "vrts": dict(download.vrts),
        "missing": list(download.missing),
    }
    if download.files.get(BD_TOPO):
        box = download.bd_topo_box
        data["bdtopo_box"] = list(box) if box else None
    path = download.folder / RECORD_FILE
    # A download being completed already has one: replaced whole or not at all.
    with replacing(path) as temporary:
        temporary.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf-8"
        )
    return path


def _box(value) -> tuple[float, float, float, float] | None:
    try:
        box = tuple(float(v) for v in value) if value else None
    except (TypeError, ValueError):
        return None
    return box if box and len(box) == 4 else None


def read_download(folder: Path) -> Download | None:
    """The download of ``folder``, or None if it holds no valid record."""
    folder = Path(folder)
    try:
        data = json.loads((folder / RECORD_FILE).read_text("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("format") != RECORD_FORMAT:
        return None
    try:
        return _read_record(folder, data)
    except (AttributeError, TypeError, ValueError):
        return None  # edited by hand: not listed, the others are


def _read_record(folder: Path, data: dict) -> Download:
    box = _box(data.get("box_l93"))
    files = data.get("files") if isinstance(data.get("files"), dict) else {}
    vrts = data.get("vrts") if isinstance(data.get("vrts"), dict) else {}
    return Download(
        name=str(data.get("name") or folder.name),
        folder=folder,
        box_l93=box,
        # The downloads of earlier versions: the BD TOPO of their area.
        bd_topo_box=_box(data["bdtopo_box"]) if "bdtopo_box" in data else box,
        created=str(data.get("created") or ""),
        files={str(k): [str(f) for f in v] for k, v in files.items()},
        vrts={str(k): str(v) for k, v in vrts.items()},
        missing=[str(t) for t in data.get("missing") or []],
    )


def downloads(personal_root: Path) -> list[Download]:
    """The downloads of the personal library, newest first."""
    root = downloads_root(personal_root)
    if not root.is_dir():
        return []
    found = [read_download(f) for f in root.iterdir() if f.is_dir()]
    return sorted((d for d in found if d), key=lambda d: d.created, reverse=True)


def download_size(download: Download) -> int:
    """Bytes taken on disk by ``download``."""
    return sum(f.stat().st_size for f in download.folder.rglob("*") if f.is_file())


def delete_download(personal_root: Path, download: Download) -> bool:
    """Delete the folder of ``download``: only a folder of the downloads of
    the personal library holding a ``download.json``."""
    root = downloads_root(personal_root).resolve()
    folder = Path(download.folder).resolve()
    if folder.parent != root or not (folder / RECORD_FILE).is_file():
        return False
    shutil.rmtree(folder)
    return True
