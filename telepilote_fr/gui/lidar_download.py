# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Download the LiDAR HD elevation models of an area, in the background.

:class:`LidarDownloadTask` (a QgsTask) reads the tile index of the area
(core/lidar.py), downloads each tile of each product asked (GeoTIFF,
0.5 m), one request at a time at the pace of the services, then assembles
the tiles of each product into a virtual raster (VRT) with GDAL, so that
the area is one layer per product. The RGE ALTI is asked tile by tile on
the same grid, without the index (core.lidar.rge_alti_url). The point
clouds (COPC LAZ, 500 MB to 2 GB a tile) are written to the disk as they
arrive (:func:`download_to_file`), never held in memory, and are not
assembled: each tile is one point cloud layer. The BD TOPO of the area is
written to one GeoPackage, one table per BD TOPO layer of the catalogue,
asked from the WFS for the area only. Its description is written
(``download.json``) only at the end: a download cancelled or failed
leaves nothing behind.
"""

from __future__ import annotations

import json
import shutil
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsRectangle,
    QgsTask,
    QgsVectorFileWriter,
)
from qgis.PyQt.QtCore import QCoreApplication

from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.core import lidar, offline
from telepilote_fr.gui import layer_loader
from telepilote_fr.gui.offline import http_get
from telepilote_fr.toolbelt.compat import qenum


def catalogue_layer(source):
    """The QGIS layer of a catalogue entry (as the Layers page builds it)."""
    layer, _ = layer_loader.make_layer(source, Path())
    return layer


#: Content types accepted for the tile index (GeoJSON).
JSON_KINDS = ("application/json", "application/geo+json", "application/vnd.geo+json")


def fetch_json(url: str):
    """The JSON of ``url``, or None (network error, not JSON)."""
    data = http_get(url, JSON_KINDS)
    if data is None:
        return None
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None


#: Size of the pieces of a point cloud written to the disk.
CHUNK_BYTES = 1 << 20


def download_to_file(url: str, path: Path, cancelled: Callable[[], bool]):
    """Write ``url`` to ``path`` piece by piece; ``(True, "")`` when done.

    For the point clouds: too large to be held in memory, hence Python's
    own HTTP client, which streams (it follows the proxy of the
    environment, not the one of the QGIS settings). ``cancelled()`` is
    checked between two pieces; a partial file is removed.
    """
    request = urllib.request.Request(url, headers={"User-Agent": "telepilote_fr"})
    try:
        # One line, not the parenthesised form (Python 3.10 and later).
        opened = urllib.request.urlopen(request, timeout=60)  # noqa: S310
        with opened as response, path.open("wb") as out:
            while True:
                if cancelled():
                    raise InterruptedError
                piece = response.read(CHUNK_BYTES)
                if not piece:
                    break
                out.write(piece)
    except InterruptedError:
        path.unlink(missing_ok=True)
        return False, "cancelled"
    except OSError as exc:  # URLError, HTTPError, timeout, disk
        path.unlink(missing_ok=True)
        return False, str(exc)
    return True, ""


def build_vrt(path: Path, files: list[Path]) -> bool:
    """Assemble ``files`` into the virtual raster ``path`` (GDAL)."""
    from osgeo import gdal  # shipped with QGIS

    dataset = gdal.BuildVRT(str(path), [str(f) for f in files])
    if dataset is None:
        return False
    dataset = None  # written when closed
    return path.is_file()


@dataclass
class LidarResult:
    """What a :class:`LidarDownloadTask` did (read in its ``finished``)."""

    download: lidar.Download | None = None
    cancelled: bool = False
    #: The tile index could not be read (network, service).
    index_failed: bool = False
    #: ``(file name, reason)`` of the tiles not downloaded.
    failed: list[tuple[str, str]] = field(default_factory=list)


class LidarDownloadTask(QgsTask):
    """Download the LiDAR HD models of an area.

    :param name: name of the download, given by the user.
    :param folder: new folder (core.lidar.new_download_folder).
    :param box_l93: the area, ``(xmin, ymin, xmax, ymax)`` in Lambert-93.
    :param products: products asked, among core.lidar.PRODUCTS.
    :param on_done: ``on_done(LidarResult)``, called in the main thread.
    :param fetch: ``fetch(url) -> bytes | None`` for the tiles (images;
        :func:`http_get` by default, the tests give their own).
    :param fetch_index: ``fetch_index(url) -> dict | None`` for the index.
    :param fetch_file: ``fetch_file(url, path, cancelled) -> (ok, reason)``
        for the point clouds (:func:`download_to_file` by default).
    :param layer_factory: ``layer_factory(source) -> layer`` for the BD
        TOPO layers (:func:`catalogue_layer` by default).
    :param transform_context: coordinate transform context of the project.
    :param pause: seconds between two requests; 0 in the tests.
    """

    def __init__(
        self,
        name: str,
        folder: Path,
        box_l93,
        products,
        on_done: Callable[[LidarResult], None] | None = None,
        fetch: Callable[[str], bytes | None] | None = None,
        fetch_index: Callable[[str], object] | None = None,
        pause: float = 1.0 / offline.REQUESTS_PER_SECOND,
        fetch_file=None,
        layer_factory=None,
        transform_context: QgsCoordinateTransformContext | None = None,
    ):
        super().__init__(
            QCoreApplication.translate(
                "LidarDownload", "Télépilote FR: LiDAR HD {}"
            ).format(name)
        )
        self.name = name
        self.folder = Path(folder)
        self.box_l93 = tuple(box_l93)
        self.products = tuple(p for p in lidar.ALL_PRODUCTS if p in set(products))
        self.result = LidarResult()
        self._on_done = on_done
        self._fetch = fetch or http_get
        self._fetch_index = fetch_index or fetch_json
        self._fetch_file = fetch_file or download_to_file
        self._layer_factory = layer_factory or catalogue_layer
        self._context = transform_context or QgsCoordinateTransformContext()
        self._pause = pause
        self._last_request = 0.0
        self._steps = 1

    # -- QgsTask --------------------------------------------------------
    def run(self) -> bool:
        grid = lidar.tile_names(*self.box_l93)
        record = lidar.Download(
            name=self.name, folder=self.folder, box_l93=self.box_l93
        )
        # (product, tile name, address) of every file to get.
        jobs: list[tuple[str, str, str]] = []
        if any(p in lidar.PRODUCTS for p in self.products):
            tiles = self._read_index()
            if tiles is None:
                self.result.index_failed = True
                return False
            published = {t.name for t in tiles}
            record.missing = [n for n in grid if n not in published]
            jobs += [
                (product, tile.name, tile.urls[product])
                for product in self.products
                for tile in tiles
                if product in tile.urls
            ]
        for product in (lidar.RGE_ALTI, lidar.RGE_ALTI_5M):
            if product in self.products:
                jobs += [(product, n, lidar.rge_alti_url(n, product)) for n in grid]
        if self.isCanceled():
            return self._cancel()
        # Steps of the progress bar: the files, then the BD TOPO tables.
        steps = len(jobs) + (
            len(lidar.BD_TOPO_IDS) if lidar.BD_TOPO in self.products else 0
        )
        self._steps = max(1, steps)
        for done, (product, tile_name, url) in enumerate(jobs, start=1):
            if self.isCanceled():
                return self._cancel()
            name = lidar.file_name(url, f"{tile_name}_{product}.tif")
            target = self.folder / product / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if product == lidar.POINT_CLOUD:
                ok, reason = self._fetch_file(url, target, self.isCanceled)
                self._wait()
                self.setProgress(100.0 * done / self._steps)
                if self.isCanceled():
                    return self._cancel()
                if not ok:
                    self.result.failed.append((name, reason))
                    continue
                record.files.setdefault(product, []).append(f"{product}/{name}")
                continue
            data = self._get(url)
            self.setProgress(100.0 * done / self._steps)
            if not data:
                self.result.failed.append(
                    (
                        name,
                        QCoreApplication.translate(
                            "LidarDownload", "the service did not answer"
                        ),
                    )
                )
                continue
            target.write_bytes(data)
            record.files.setdefault(product, []).append(f"{product}/{name}")
        if lidar.BD_TOPO in self.products:
            self._download_bd_topo(record)
        if self.isCanceled():
            return self._cancel()
        if not record.files:
            shutil.rmtree(self.folder, ignore_errors=True)
            return False
        for product, files in record.files.items():
            if product in (lidar.POINT_CLOUD, lidar.BD_TOPO):
                continue  # not rasters (gui/download_page.py adds them)
            vrt = f"{product}.vrt"
            if build_vrt(self.folder / vrt, [self.folder / f for f in files]):
                record.vrts[product] = vrt
        lidar.write_download(record)
        self.result.download = lidar.read_download(self.folder)
        return True

    def finished(self, result: bool) -> None:  # noqa: ARG002 - QgsTask API
        if self._on_done is not None:
            self._on_done(self.result)

    # -- helpers ----------------------------------------------------------
    def _download_bd_topo(self, record: lidar.Download) -> None:
        """Write the BD TOPO layers of the area into one GeoPackage, one
        table per catalogue id; a layer that fails is reported."""
        path = self.folder / lidar.BD_TOPO_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        xmin, ymin, xmax, ymax = self.box_l93
        written = False
        done = self._steps - len(lidar.BD_TOPO_IDS)
        for layer_id in lidar.BD_TOPO_IDS:
            if self.isCanceled():
                return
            done += 1
            self.setProgress(100.0 * done / self._steps)
            source = catalog.BY_ID[layer_id]
            layer = self._layer_factory(source)
            self._wait()
            if layer is None or not layer.isValid():
                self.result.failed.append(
                    (
                        layer_loader.title_of(source),
                        QCoreApplication.translate(
                            "LidarDownload", "the service did not answer"
                        ),
                    )
                )
                continue
            transform = QgsCoordinateTransform(
                QgsCoordinateReferenceSystem("EPSG:2154"), layer.crs(), self._context
            )
            extent = transform.transformBoundingBox(
                QgsRectangle(xmin, ymin, xmax, ymax)
            )
            options = QgsVectorFileWriter.SaveVectorOptions()
            options.driverName = "GPKG"
            options.layerName = layer_id
            options.fileEncoding = "UTF-8"
            # Only the objects of the area (asked for this extent only).
            options.filterExtent = extent
            if written:
                # One file: the next tables are added to it.
                options.actionOnExistingFile = qenum(
                    QgsVectorFileWriter, "ActionOnExistingFile.CreateOrOverwriteLayer"
                )
            error, message, *_ = QgsVectorFileWriter.writeAsVectorFormatV3(
                layer, str(path), self._context, options
            )
            if error != qenum(QgsVectorFileWriter, "WriterError.NoError"):
                self.result.failed.append(
                    (layer_loader.title_of(source), message or "GeoPackage")
                )
                continue
            written = True
        if written:
            record.files[lidar.BD_TOPO] = [lidar.BD_TOPO_FILE]

    def _read_index(self) -> list[lidar.Tile] | None:
        """Every published tile of the area (the index pages beyond
        core.lidar.MAX_INDEX_FEATURES)."""
        tiles: list[lidar.Tile] = []
        start = 0
        while True:
            data = self._fetch_index(lidar.index_url(self.box_l93, start))
            self._wait()
            if not isinstance(data, dict):
                return None
            page = lidar.parse_index(data)
            tiles.extend(page)
            count = len(data.get("features") or [])
            if count < lidar.MAX_INDEX_FEATURES or self.isCanceled():
                break
            start += count
        unique = {t.name: t for t in tiles}
        return [unique[n] for n in sorted(unique)]

    def _get(self, url: str) -> bytes | None:
        data = self._fetch(url)
        self._wait()
        return data

    def _wait(self) -> None:
        """Keep the pace of the services between two requests."""
        if self._pause:
            wait = self._last_request + self._pause - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()

    def _cancel(self) -> bool:
        """A cancelled download leaves nothing."""
        self.result.cancelled = True
        shutil.rmtree(self.folder, ignore_errors=True)
        return False
