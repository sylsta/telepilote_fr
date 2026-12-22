# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The terrain model of a place, as a layer of the project.

For other plugins (``Telepilot_FR.api``: ``terrain_model``,
``terrain_layer``); which model covers a place is decided by
core/terrain_models.py, the download is made by the Data section
(gui/download_page.py).
"""

from __future__ import annotations

from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
)

from Telepilot_FR.core import lidar, terrain_models
from Telepilot_FR.gui.area_picker import LAMBERT_93
from Telepilot_FR.gui.download_page import downloads_group, product_title
from Telepilot_FR.toolbelt import preferences


def place_box(points, margin_m: float, project=None):
    """The Lambert-93 box of ``(lon, lat)`` points grown by ``margin_m``;
    None without a point, or outside metropolitan France."""
    points = [QgsPointXY(lon, lat) for lon, lat in points]
    if not points:
        return None
    shape = QgsGeometry.fromMultiPointXY(points)
    try:
        shape.transform(
            QgsCoordinateTransform(
                QgsCoordinateReferenceSystem("EPSG:4326"),
                QgsCoordinateReferenceSystem(LAMBERT_93),
                project or QgsProject.instance(),
            )
        )
    except Exception:  # noqa: BLE001 - QgsCsException: outside the CRS
        return None
    rect = shape.boundingBox()
    box = (rect.xMinimum(), rect.yMinimum(), rect.xMaximum(), rect.yMaximum())
    if not terrain_models.in_lambert93(box):
        return None
    return terrain_models.grown(box, margin_m)


def model_of(points, project=None) -> terrain_models.TerrainModel | None:
    """The finest ground model downloaded that covers these points."""
    box = place_box(points, terrain_models.COVER_MARGIN_M, project)
    if box is None:
        return None
    return terrain_models.best_model(lidar.downloads(preferences.personal_root()), box)


def _same_file(layer, path: Path) -> bool:
    return isinstance(layer, QgsRasterLayer) and Path(layer.source()) == path


def layer_of(points, project=None) -> QgsRasterLayer | None:
    """The layer of :func:`model_of`: the one of the project if it is already
    there, else added to the group of the models, not drawn over the map."""
    project = project or QgsProject.instance()
    model = model_of(points, project)
    if model is None:
        return None
    for layer in project.mapLayers().values():
        if _same_file(layer, model.path):
            return layer
    layer = QgsRasterLayer(
        str(model.path), f"{product_title(model.product)} – {model.name}", "gdal"
    )
    if not layer.isValid():
        return None
    root = project.layerTreeRoot()
    name = downloads_group()
    group = root.findGroup(name) or root.insertGroup(0, name)
    project.addMapLayer(layer, False)
    # Used for its values: shown, it would hide the map.
    group.addLayer(layer).setItemVisibilityChecked(False)
    return layer
