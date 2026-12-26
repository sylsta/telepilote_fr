# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Offline areas with QGIS: download, switch of the project, extents.

core/offline.py plans what an area needs; this module does it:

* :class:`DownloadTask` downloads, in a QGIS background task (shown in
  the task bar, cancellable), the tiles of the image layers into MBTiles
  files and the objects of the WFS layers into GeoPackages, then writes
  ``offline.json``. A cancelled download leaves nothing behind;
* :func:`go_offline` points the catalogue layers of the project to the
  local copies of an area, and :func:`go_online` back to their services.
  The layers keep their place in the layer tree, their style, opacity and
  visibility scale: only their data source changes. The online source is
  kept in a custom property of each layer (:data:`ONLINE_SOURCE_PROPERTY`),
  and the area in use in the project file, so that a project saved
  offline is still offline when reopened in the field, and can be put
  back online later;
* :func:`canvas_box` and :func:`flypath_box` give the extent to prepare:
  the map view, or the layers of the FlyPath mission in the project.

FlyPath is only *read*: its layers sit in a group carrying the custom
property ``flypath_group`` (FlyPath's preview_layers.py); nothing of it
is changed, and anything unexpected gives "no FlyPath mission".
"""

from __future__ import annotations

import json
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsBlockingNetworkRequest,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsLayerTreeGroup,
    QgsLayerTreeLayer,
    QgsMultiBandColorRenderer,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsSingleBandColorDataRenderer,
    QgsTask,
    QgsVectorFileWriter,
)
from qgis.PyQt.QtCore import QCoreApplication, QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import offline
from Telepilot_FR.gui import layer_loader
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

#: Custom property of a layer switched offline: JSON ``[source, provider]``
#: of its online data source.
ONLINE_SOURCE_PROPERTY = "telepilote_fr/online_source"

#: Entry of the project file holding the folder of the area in use.
PROJECT_SCOPE = "telepilote_fr"
PROJECT_AREA_KEY = "offline_area"

#: Share of the tiles of a layer that must arrive for the layer to count
#: as downloaded (a few missing tiles are usual: sea, outside France).
MIN_TILE_SHARE = 0.5

WEB_MERCATOR = "EPSG:3857"


# ----------------------------------------------------------------------
# Network
# ----------------------------------------------------------------------
def http_get(url: str, kinds: tuple[str, ...] = ("image/",)) -> bytes | None:
    """Content of ``url`` if it is an image answered with HTTP 200.

    ``kinds``: the accepted beginnings of the content type (images by
    default; the LiDAR HD tile index is asked as JSON).

    QgsBlockingNetworkRequest goes through QGIS's network manager (proxy,
    SSL settings, user agent) and may be used from a background task.
    Anything else than an image (an XML exception of the WMTS service, an
    HTML error page) counts as missing.
    """
    request = QgsBlockingNetworkRequest()
    error = request.get(QNetworkRequest(QUrl(url)))
    if error != qenum(QgsBlockingNetworkRequest, "ErrorCode.NoError"):
        return None
    reply = request.reply()
    status = reply.attribute(
        qenum(QNetworkRequest, "Attribute.HttpStatusCodeAttribute")
    )
    content_type = bytes(reply.rawHeader(b"Content-Type")).decode("latin-1")
    if status != 200 or not content_type.lower().startswith(kinds):
        return None
    return bytes(reply.content())


# ----------------------------------------------------------------------
# Download
# ----------------------------------------------------------------------
@dataclass
class DownloadResult:
    """What a :class:`DownloadTask` did (read in its ``finished``)."""

    area: offline.Area | None = None
    cancelled: bool = False
    #: ``(catalogue id, reason)`` of the layers not downloaded.
    failed: list[tuple[str, str]] = field(default_factory=list)
    #: ``(catalogue id, tiles received, tiles asked)`` of the layers kept
    #: with holes.
    incomplete: list[tuple[str, int, int]] = field(default_factory=list)


class DownloadTask(QgsTask):
    """Download the layers of an area in the background.

    :param name: name of the area, given by the user.
    :param folder: new folder of the area (core.offline.new_area_folder).
    :param area_plan: what to download (core.offline.plan).
    :param on_done: ``on_done(DownloadResult)``, called in the main thread
        when the task ends (finished, failed or cancelled).
    :param fetch: ``fetch(url) -> bytes | None`` for the tiles
        (:func:`http_get`; the tests give their own).
    :param layer_factory: ``layer_factory(source) -> layer`` for the object
        layers (the catalogue layer, built as the Layers tab does).
    :param transform_context: coordinate transform context of the project.
    :param pause: seconds between two requests (politeness towards the
        services, see core.offline.REQUESTS_PER_SECOND); 0 in the tests.
    """

    def __init__(
        self,
        name: str,
        folder: Path,
        area_plan: offline.AreaPlan,
        on_done: Callable[[DownloadResult], None] | None = None,
        fetch: Callable[[str], bytes | None] | None = None,
        layer_factory=None,
        transform_context: QgsCoordinateTransformContext | None = None,
        pause: float = 1.0 / offline.REQUESTS_PER_SECOND,
        rtk_range_km: float | None = None,
    ):
        super().__init__(
            QCoreApplication.translate(
                "Offline", "Télépilote FR: offline area {}"
            ).format(name)
        )
        self.name = name
        self.folder = Path(folder)
        self.plan = area_plan
        self.result = DownloadResult()
        self._on_done = on_done
        self._fetch = fetch or http_get
        self._layer_factory = layer_factory or _catalogue_layer
        self._context = transform_context or QgsProject.instance().transformContext()
        self._pause = pause
        # Read here, in the main thread (QgsSettings), for run().
        self._rtk_range_km = (
            preferences.rtk_range_km() if rtk_range_km is None else rtk_range_km
        )
        self._done_requests = 0
        self._total_requests = max(1, sum(lp.requests for lp in area_plan.layers))
        self._last_request = 0.0

    # -- QgsTask --------------------------------------------------------
    def run(self) -> bool:
        """Download every layer (background thread: no widget here)."""
        files: dict[str, str] = {}
        for layer_plan in self.plan.layers:
            if self.isCanceled():
                return self._cancel()
            source = catalog.BY_ID[layer_plan.id]
            try:
                if layer_plan.kind in (catalog.WMTS, catalog.WMS):
                    # A WMS is cut into Web Mercator tiles too.
                    ok, reason = self._download_tiles(source, layer_plan)
                else:
                    ok, reason = self._download_objects(source)
            except Exception as exc:  # noqa: BLE001 - reported, never raised
                ok, reason = False, str(exc)
            if self.isCanceled():
                return self._cancel()
            if ok:
                files[source.id] = offline.file_name(source)
            else:
                self.result.failed.append((source.id, reason))
                (self.folder / offline.file_name(source)).unlink(missing_ok=True)
        area = offline.Area(
            name=self.name,
            folder=self.folder,
            box=self.plan.box,
            layers=files,
            failed=[layer_id for layer_id, _ in self.result.failed],
        )
        offline.write_area(area)
        self.result.area = offline.read_area(self.folder)
        return bool(files)

    def finished(self, result: bool) -> None:  # noqa: ARG002 - QgsTask API
        """Main thread: hand the result over."""
        if self._on_done is not None:
            self._on_done(self.result)

    # -- helpers ----------------------------------------------------------
    def _cancel(self) -> bool:
        """Remove the partial area: a cancelled download leaves nothing."""
        self.result.cancelled = True
        shutil.rmtree(self.folder, ignore_errors=True)
        return False

    def _step(self) -> None:
        """One request done: progress, and the pause between requests."""
        self._done_requests += 1
        self.setProgress(min(100.0, 100.0 * self._done_requests / self._total_requests))
        if self._pause:
            wait = self._last_request + self._pause - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()

    def _download_tiles(self, source, layer_plan) -> tuple[bool, str]:
        path = self.folder / offline.file_name(source)
        stored = 0
        with offline.MBTilesWriter(
            path, layer_loader.title_of(source), source.fmt, self.plan.box,
            layer_plan.zooms,
        ) as writer:  # fmt: skip
            for z, x, y in offline.tiles(self.plan.box, layer_plan.zooms):
                if self.isCanceled():
                    return False, "cancelled"
                data = self._fetch(offline.tile_url(source, z, x, y))
                self._step()
                if data:
                    writer.put(z, x, y, data)
                    stored += 1
        if layer_plan.tiles and stored < MIN_TILE_SHARE * layer_plan.tiles:
            return False, QCoreApplication.translate(
                "Offline", "{} tiles of {} received"
            ).format(stored, layer_plan.tiles)
        if stored < layer_plan.tiles:
            self.result.incomplete.append((source.id, stored, layer_plan.tiles))
        return True, ""

    def _download_objects(self, source) -> tuple[bool, str]:
        layer = self._layer_factory(source)
        if layer is None or not layer.isValid():
            return False, QCoreApplication.translate(
                "Offline", "the service did not answer"
            )
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WEB_MERCATOR), layer.crs(), self._context
        )
        box = offline.object_box(source, self.plan.box, self._rtk_range_km)
        extent = transform.transformBoundingBox(
            QgsRectangle(box.xmin, box.ymin, box.xmax, box.ymax)
        )
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = source.id
        options.fileEncoding = "UTF-8"
        # Only the objects of the area: for a WFS layer restricted to the
        # requested extent, only this extent is asked from the service.
        options.filterExtent = extent
        path = self.folder / offline.file_name(source)
        self.folder.mkdir(parents=True, exist_ok=True)
        error, message, *_ = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer, str(path), self._context, options
        )
        for _ in range(5):  # a few requests: counted for the progress bar
            self._step()
        if error != qenum(QgsVectorFileWriter, "WriterError.NoError"):
            return False, message or QCoreApplication.translate(
                "Offline", "could not write the objects"
            )
        return True, ""


def _catalogue_layer(source):
    """The QGIS layer of an object layer of the catalogue."""
    layer, _ = layer_loader.make_layer(source, Path())
    return layer


# ----------------------------------------------------------------------
# Switching the project
# ----------------------------------------------------------------------
@dataclass
class SwitchReport:
    """What :func:`go_offline` / :func:`go_online` did (layer titles)."""

    switched: list[str] = field(default_factory=list)
    #: Catalogue layers of the project without a local copy in the area.
    missing: list[str] = field(default_factory=list)


def current_area(project=None) -> offline.Area | None:
    """The area the project uses offline, if any."""
    project = project or QgsProject.instance()
    folder, ok = project.readEntry(PROJECT_SCOPE, PROJECT_AREA_KEY, "")
    return offline.read_area(Path(folder)) if ok and folder else None


def is_offline(layer) -> bool:
    """The layer was switched to a local copy."""
    return bool(layer.customProperty(ONLINE_SOURCE_PROPERTY))


def go_offline(project, area: offline.Area) -> SwitchReport:
    """Point the catalogue layers of ``project`` to the copies of ``area``.

    Layers already offline (another area) are switched to this one; their
    online source, saved the first time, is kept. The UAS zones are a
    local file already and are left as they are.
    """
    report = SwitchReport()
    for layer_id, layer in layer_loader.layer_ids_in(project).items():
        source = catalog.BY_ID.get(layer_id)
        if source is None or source.kind == catalog.SIA:
            continue
        path = area.path_of(layer_id)
        if path is None:
            report.missing.append(layer.name())
            continue
        if not is_offline(layer):
            online = [layer.source(), layer.providerType()]
            layer.setCustomProperty(ONLINE_SOURCE_PROPERTY, json.dumps(online))
        if source.kind in (catalog.WMTS, catalog.WMS):
            _set_raster_source(layer, str(path), "gdal")
        else:
            _set_vector_source(layer, f"{path}|layername={layer_id}", "ogr")
        report.switched.append(layer.name())
    project.writeEntry(PROJECT_SCOPE, PROJECT_AREA_KEY, str(area.folder))
    return report


def go_online(project) -> SwitchReport:
    """Point the layers switched offline back to their services."""
    report = SwitchReport()
    for layer in project.mapLayers().values():
        raw = layer.customProperty(ONLINE_SOURCE_PROPERTY)
        if not raw:
            continue
        try:
            source, provider = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if isinstance(layer, QgsRasterLayer):
            _set_raster_source(layer, source, provider)
        else:
            _set_vector_source(layer, source, provider)
        layer.removeCustomProperty(ONLINE_SOURCE_PROPERTY)
        report.switched.append(layer.name())
    project.removeEntry(PROJECT_SCOPE, PROJECT_AREA_KEY)
    return report


def _set_vector_source(layer, source: str, provider: str) -> None:
    """New data source, same style (renderer, labels, scale) and name."""
    layer.setDataSource(source, layer.name(), provider)
    layer.triggerRepaint()


def _set_raster_source(layer, source: str, provider: str) -> None:
    """New data source for an image layer, with a renderer that fits it.

    A WMTS layer gives one band of ready-made colours; an MBTiles file read
    by GDAL gives red, green, blue (and alpha) bands. The renderer is made
    again for the new data, and the opacity carried over.
    """
    opacity = layer.opacity()
    layer.setDataSource(source, layer.name(), provider)
    provider_ = layer.dataProvider()
    if provider_ is not None and layer.isValid():
        argb = (
            qenum(Qgis, "DataType.ARGB32"),
            qenum(Qgis, "DataType.ARGB32_Premultiplied"),
        )
        if provider_.bandCount() >= 3 and provider_.dataType(1) not in argb:
            renderer = QgsMultiBandColorRenderer(provider_, 1, 2, 3)
            if provider_.bandCount() >= 4:
                renderer.setAlphaBand(4)
        else:
            renderer = QgsSingleBandColorDataRenderer(provider_, 1)
        layer.setRenderer(renderer)
    layer.setOpacity(opacity)
    layer.triggerRepaint()


# ----------------------------------------------------------------------
# Extents
# ----------------------------------------------------------------------
def to_box(rect: QgsRectangle, crs, project) -> offline.Box | None:
    """``rect`` (in ``crs``) as a Web Mercator box, or None if unknown.

    A rectangle of zero size (a single take-off point) is fine: the margin
    of the area makes it a square.
    """
    if rect is None or rect.isNull() or not crs.isValid():
        return None
    transform = QgsCoordinateTransform(
        crs, QgsCoordinateReferenceSystem(WEB_MERCATOR), project
    )
    try:
        out = transform.transformBoundingBox(rect)
    except Exception:  # noqa: BLE001 - QgsCsException: outside the CRS
        return None
    try:
        return offline.Box(
            out.xMinimum(), out.yMinimum(), out.xMaximum(), out.yMaximum()
        )
    except ValueError:
        return None


def canvas_box(canvas, project=None) -> offline.Box | None:
    """Extent of the map view, in Web Mercator."""
    if canvas is None:
        return None
    crs = canvas.mapSettings().destinationCrs()
    return to_box(canvas.extent(), crs, project or QgsProject.instance())


def flypath_group(project):
    """FlyPath's group in the layer tree, if any."""
    stack = list(project.layerTreeRoot().children())
    while stack:
        node = stack.pop()
        if isinstance(node, QgsLayerTreeGroup):
            if node.customProperty("flypath_group") is True:
                return node
            stack.extend(node.children())
    return None


def flypath_box(project=None) -> offline.Box | None:
    """Extent of the FlyPath mission shown in the project, in Web Mercator.

    The union of the layers of FlyPath's group (flight path, waypoints,
    survey area...), or None if FlyPath shows no mission.
    """
    project = project or QgsProject.instance()
    try:
        group = flypath_group(project)
        if group is None:
            return None
        union = None
        for node in group.findLayers():
            layer = node.layer() if isinstance(node, QgsLayerTreeLayer) else None
            if layer is None or not layer.isValid():
                continue
            box = to_box(layer.extent(), layer.crs(), project)
            if box is None:
                continue
            union = box if union is None else offline.Box(
                min(union.xmin, box.xmin), min(union.ymin, box.ymin),
                max(union.xmax, box.xmax), max(union.ymax, box.ymax),
            )  # fmt: skip
        return union
    except (AttributeError, RuntimeError, TypeError):
        return None
