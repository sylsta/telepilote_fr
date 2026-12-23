# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The offline area of the Mission tab as a layer of the project.

An outline drawn on the canvas (a rubber band) cannot be told from the
data: it is not listed with the layers and cannot be unticked. While the
Offline section is shown, its area, margin included, is therefore a layer of
its own (gui/area_picker.py), made and removed with the display:

* in memory, without the "temporary layer" question when QGIS closes;
* neither adding nor removing it marks the project as modified;
* found again by its custom property, never added twice.
"""

from __future__ import annotations

import contextlib

from qgis.core import (
    QgsFeature,
    QgsFillSymbol,
    QgsGeometry,
    QgsRectangle,
    QgsVectorLayer,
)

from Telepilot_FR.gui import layer_tree
from Telepilot_FR.gui.layer_loader import find_by_property

#: Custom property of the layer.
LAYER_PROPERTY = "telepilote_fr_offline_area"


def find(project):
    """The layer of the offline area in ``project``, or None."""
    return find_by_property(project, LAYER_PROPERTY)


def show(project, rect: QgsRectangle, name: str, colour) -> QgsVectorLayer:
    """Draw ``rect`` (Web Mercator) in the layer of the offline area, made at
    the top of the layer tree if there is none; ``colour``: RGB of its dashed
    outline. A layer already there keeps its name, its style and whether it
    is ticked."""
    layer = find(project)
    if layer is None:
        layer = QgsVectorLayer("Polygon?crs=EPSG:3857", name, "memory")
        layer.setCustomProperty(LAYER_PROPERTY, True)
        # Rebuilt from the tab: nothing to keep when QGIS closes.
        layer.setCustomProperty("skipMemoryLayersCheck", 1)
        red, green, blue = colour
        layer.renderer().setSymbol(
            QgsFillSymbol.createSimple(
                {
                    "style": "no",
                    "outline_color": f"{red},{green},{blue},255",
                    "outline_style": "dash",
                    "outline_width": "0.6",
                }
            )
        )
        with _without_marking(project):
            project.addMapLayer(layer, False)
            layer_tree.insert_layer(project, layer, layer_tree.OFFLINE_AREA)
    feature = QgsFeature()
    feature.setGeometry(QgsGeometry.fromRect(rect))
    provider = layer.dataProvider()
    provider.truncate()
    provider.addFeatures([feature])
    layer.updateExtents()
    layer.triggerRepaint()
    return layer


def remove(project) -> None:
    """Take the layer of the offline area out of ``project``, if there."""
    layer = find(project)
    if layer is not None:
        with _without_marking(project):
            project.removeMapLayer(layer.id())
            layer_tree.drop_empty(project, layer_tree.FLIGHTS)


@contextlib.contextmanager
def _without_marking(project):
    """A display, not a change of the project: QGIS must not ask to save it."""
    dirty = project.isDirty()
    try:
        yield
    finally:
        project.setDirty(dirty)
