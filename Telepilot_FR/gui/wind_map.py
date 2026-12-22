# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The wind map: a layer of arrows on a grid around the take-off point.

Made for the hour chosen in the table of the Weather section and the height
chosen next to it, from the Open-Meteo forecasts of a grid (core/wind.py:
:func:`grid_points`, :func:`grid_url`, :func:`grid_at`) or, with a key of
Météo-France, from the cells of the AROME model (core/arome.py):

* one point per point of the grid, in a temporary layer of the project
  (in memory, like the layers of FlyPath: gone when the project is
  closed), recognised by its custom property :data:`LAYER_PROPERTY` so
  that another hour or height updates it instead of adding another; it is
  in the group *Weather* (:func:`weather_group`), with the coloured maps;
* an arrow pointing to where the wind goes (the direction of the forecast
  is where it comes from: turned by 180°), longer for a stronger wind;
* its colour by class (core/wind.py :func:`level`): green below 75 % of
  the indicative limit of the settings, orange up to it, red above (the
  gusts count at 10 m);
* the speed as label, with the gusts at 10 m.

Each arrow is the forecast of a model cell (1.5 to 2.5 km for AROME): two
neighbouring arrows may be the same cell, and the relief or the obstacles
finer than a cell are not in it.
"""

from __future__ import annotations

from qgis.core import (
    Qgis,
    QgsFeature,
    QgsGeometry,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPointXY,
    QgsProject,
    QgsProperty,
    QgsRuleBasedRenderer,
    QgsTextFormat,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtGui import QColor

from Telepilot_FR.core import wind
from Telepilot_FR.gui.layer_loader import find_by_property
from Telepilot_FR.gui.layer_styles import halo

#: Custom property marking the wind layer of the plugin in a project.
LAYER_PROPERTY = "telepilote_fr_wind_map"
#: Custom property marking the group of the weather layers.
GROUP_PROPERTY = "telepilote_fr_weather"
#: Custom property: the limit the classes of the layer were made with.
LIMIT_PROPERTY = "telepilote_fr_wind_limit"

#: Colours of the classes: calm, near the limit, above it.
COLOURS = {
    wind.CALM: "40,140,60,255",
    wind.NEAR: "230,130,0,255",
    wind.OVER: "200,30,40,255",
}

#: Size of an arrow (mm): SIZE_MIN for no wind, plus SIZE_PER_KMH a km/h,
#: SIZE_MAX at most.
SIZE_MIN = 4.0
SIZE_PER_KMH = 0.15
SIZE_MAX = 12.0


def class_labels(limit: float) -> dict[int, str]:
    """Legend texts of the classes, with their bounds in km/h."""
    calm = round(limit * wind.CALM_SHARE)
    return {
        wind.CALM: QCoreApplication.translate("WindMap", "Up to {} km/h").format(calm),
        wind.NEAR: QCoreApplication.translate("WindMap", "{} to {} km/h").format(
            calm, round(limit)
        ),
        wind.OVER: QCoreApplication.translate("WindMap", "Above {} km/h").format(
            round(limit)
        ),
    }


def layer_name(time: str, height: int, source: str = "") -> str:
    """``Wind – 21 14:00 – 120 m``: the hour as in the table, followed by
    ``source`` when given (``… – AROME``)."""
    label = wind.Hour(time).label
    name = QCoreApplication.translate("WindMap", "Wind – {} – {} m").format(
        label, height
    )
    return f"{name} – {source}" if source else name


#: The layer, in memory (fields in the address: no QVariant types, which
#: differ between Qt5 and Qt6).
LAYER_URI = (
    "Point?crs=EPSG:4326&field=speed_kmh:double&field=gusts_kmh:double"
    "&field=direction_deg:double&field=level:integer&field=height_m:integer"
    "&field=time:string(20)&field=label:string(40)"
)


def _arrow(colour: str) -> QgsMarkerSymbol:
    """An arrow pointing to where the wind goes, sized by the speed."""
    symbol = QgsMarkerSymbol.createSimple(
        {
            "name": "arrow",
            "color": colour,
            "outline_color": "255,255,255,230",
            "outline_width": "0.3",
            "size": str(SIZE_MIN),
        }
    )
    # The arrow shape points up (north) at 0°; the forecast gives where
    # the wind comes from: turned by 180° to show where it goes. Set on the
    # symbol (QgsMarkerSymbol API), not through a Python reference to its
    # symbol layer.
    symbol.setDataDefinedAngle(
        QgsProperty.fromExpression('("direction_deg" + 180) % 360')
    )
    symbol.setDataDefinedSize(
        QgsProperty.fromExpression(
            f'min({SIZE_MAX}, {SIZE_MIN} + {SIZE_PER_KMH} * coalesce("speed_kmh", 0))'
        )
    )
    return symbol


def renderer(limit: float) -> QgsRuleBasedRenderer:
    """One rule per class, with its colour and its legend text."""
    labels = class_labels(limit)
    root = QgsRuleBasedRenderer.Rule(None)
    for level, colour in COLOURS.items():
        root.appendChild(
            QgsRuleBasedRenderer.Rule(
                _arrow(colour), 0, 0, f'"level" = {level}', labels[level]
            )
        )
    return QgsRuleBasedRenderer(root)


def labeling() -> QgsVectorLayerSimpleLabeling:
    """The speed (and the gusts at 10 m) under each arrow, with a halo."""
    settings = QgsPalLayerSettings()
    settings.fieldName = "label"
    settings.placement = Qgis.LabelPlacement.OverPoint
    settings.quadOffset = Qgis.LabelQuadrantPosition.Below
    # Below the arrow (a positive offset goes down, in millimetres).
    settings.yOffset = 3.0
    text = QgsTextFormat()
    text.setSize(8)
    text.setColor(QColor(30, 30, 30))
    halo(text)
    settings.setFormat(text)
    return QgsVectorLayerSimpleLabeling(settings)


def cell_label(cell: wind.GridCell, height: int) -> str:
    """``18 km/h`` or, at 10 m, ``18 (gusts 30)``."""
    if cell.speed is None:
        return ""
    if height == 10 and cell.gusts is not None:
        return QCoreApplication.translate("WindMap", "{} (gusts {})").format(
            round(cell.speed), round(cell.gusts)
        )
    return QCoreApplication.translate("WindMap", "{} km/h").format(round(cell.speed))


def weather_group(project):
    """The group *Weather* of the layer tree, holding the arrows and the
    coloured maps (gui/weather_map.py): made once at the top of the tree,
    then found wherever the user moved it and whatever its name."""
    root = project.layerTreeRoot()
    group = next(
        (g for g in root.findGroups(True) if g.customProperty(GROUP_PROPERTY)), None
    )
    if group is None:
        group = root.insertGroup(0, QCoreApplication.translate("WindMap", "Weather"))
        group.setCustomProperty(GROUP_PROPERTY, True)
    return group


def find_layer(project=None):
    """The wind layer of the plugin in the project, or None."""
    return find_by_property(project or QgsProject.instance(), LAYER_PROPERTY)


def show(
    cells, time: str, height: int, limit: float, project=None, add=True, source=""
):
    """Put the arrows of ``cells`` in the wind layer of the project: the
    existing one is updated (name, features, classes), or a new one is
    added at the top of the group *Weather* when ``add`` is True.

    :return: the layer, or None (none in the project and ``add`` False).
    """
    project = project or QgsProject.instance()
    layer = find_layer(project)
    if layer is None:
        if not add:
            return None
        layer = QgsVectorLayer(LAYER_URI, layer_name(time, height, source), "memory")
        layer.setCustomProperty(LAYER_PROPERTY, True)
        layer.setLabeling(labeling())
        layer.setLabelsEnabled(True)
        project.addMapLayer(layer, False)
        weather_group(project).insertLayer(0, layer)
    layer.setName(layer_name(time, height, source))
    # The classes depend on the limit only: the renderer is made once, and
    # again only when the limit of the settings changed.
    if layer.customProperty(LIMIT_PROPERTY) != float(limit):
        layer.setRenderer(renderer(limit))
        layer.setCustomProperty(LIMIT_PROPERTY, float(limit))
    provider = layer.dataProvider()
    provider.truncate()
    features = []
    for cell in cells:
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(cell.lon, cell.lat)))
        feature.setAttributes(
            [
                cell.speed,
                cell.gusts,
                cell.direction,
                cell.level,
                height,
                time,
                cell_label(cell, height),
            ]
        )
        features.append(feature)
    provider.addFeatures(features)
    layer.updateExtents()
    layer.triggerRepaint()
    return layer
