# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The terrain model downloaded that covers a place.

The models of the Data section (core/lidar.py) are kept in the personal
library. Another plugin that follows the ground (FlyPath through FlyPath Plus)
asks for the one of its area: :func:`best_model` finds it, the finest first.

Only models of the **ground** are given (MNT LiDAR HD, RGE ALTI), never the
surface model (MNS): a drone following the tree tops is not what "height above
the ground" means.

A download may lack tiles (not published, or refused by the service): it
covers a place only when it holds the file of every tile of it, which carry
the name of the tile. Pure Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from Telepilot_FR.core import lidar

#: Ground models, the finest first.
PRODUCTS = ("mnt", lidar.RGE_ALTI, lidar.RGE_ALTI_5M)

#: Products downloaded when no model covers the place: the RGE ALTI, light,
#: stands in where the LiDAR HD is not published yet.
DOWNLOADED = ("mnt", lidar.RGE_ALTI)

#: Metres around the place that a model must cover (the turns of a flight go
#: beyond its area), and that a download takes (the take-off point too).
COVER_MARGIN_M = 100
DOWNLOAD_MARGIN_M = 500

#: Where Lambert-93, the projection of the tiles, is used (metropolitan
#: France with a margin).
LAMBERT93_BOX = (0.0, 6_000_000.0, 1_300_000.0, 7_200_000.0)


class TerrainModel(NamedTuple):
    """A ground model on the disk."""

    name: str  # of the download
    product: str  # one of PRODUCTS
    path: Path  # its virtual raster


def in_lambert93(box) -> bool:
    """Whether the Lambert-93 box is where that projection is used."""
    west, south, east, north = LAMBERT93_BOX
    return box[0] >= west and box[1] >= south and box[2] <= east and box[3] <= north


def grown(box, margin_m: float) -> tuple[float, float, float, float]:
    xmin, ymin, xmax, ymax = box
    return xmin - margin_m, ymin - margin_m, xmax + margin_m, ymax + margin_m


def covers(download: lidar.Download, product: str, box) -> bool:
    """Whether ``download`` holds the model ``product`` of every tile of the
    Lambert-93 ``box``, and its virtual raster."""
    vrt = download.vrts.get(product)
    if not vrt or not download.path(vrt).is_file():
        return False
    names = [Path(file).name for file in download.files.get(product, [])]
    tiles = lidar.tile_names(*box)
    return bool(tiles) and all(any(tile in name for name in names) for tile in tiles)


def best_model(downloads: Iterable[lidar.Download], box) -> TerrainModel | None:
    """The finest ground model covering ``box`` (Lambert-93), from the first
    download that has it."""
    downloads = list(downloads)
    for product in PRODUCTS:
        for download in downloads:
            if covers(download, product, box):
                return TerrainModel(
                    download.name, product, download.path(download.vrts[product])
                )
    return None
