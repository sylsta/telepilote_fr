# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The coloured AROME maps: temperature, precipitation and visibility.

One raster layer per map, made from the GeoTIFF of Météo-France
(core/arome.py, gui/arome_loader.py):

* the raster is written in ``<profile>/telepilote_fr/weather``: a project
  saved with the layer finds it again. A file is named after what it holds
  (map, hour, run of the model, area), so it is never rewritten with other
  data; files older than :data:`KEPT_DAYS` days are removed;
* the layer is recognised by its custom property :data:`LAYER_PROPERTY`
  (value: the kind of map), so another hour updates it;
* **fixed** colour scales, to compare hours and days: rain below 0.1 mm and
  visibility above 10 km are transparent, so that an empty map is a fine
  one;
* half transparent (the opacity chosen by the user is kept), placed under
  the wind arrows in the group *Weather* of the layer tree.
"""

from __future__ import annotations

import time as clock
from pathlib import Path

from qgis.core import (
    QgsColorRampShader,
    QgsCoordinateReferenceSystem,
    QgsLayerTreeLayer,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsSingleBandPseudoColorRenderer,
)
from qgis.PyQt.QtCore import QCoreApplication, QLocale
from qgis.PyQt.QtGui import QColor

from Telepilot_FR.core import arome, wind
from Telepilot_FR.gui import wind_map
from Telepilot_FR.gui.layer_loader import find_by_property
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

#: Custom property marking these layers in a project; its value is the kind.
LAYER_PROPERTY = "telepilote_fr_weather_map"
#: Days the rasters are kept.
KEPT_DAYS = 30
#: Opacity of a new layer.
OPACITY = 0.6

#: Below this (mm in the hour) a cell is dry: transparent.
DRY_MM = 0.1
#: Above this (metres) the visibility is good: transparent.
GOOD_VISIBILITY_M = 10_000

#: Temperature (°C) and colour, interpolated in between.
TEMPERATURE_STOPS = (
    (-10, "49,54,149"),
    (-5, "69,117,180"),
    (0, "145,191,219"),
    (5, "209,229,240"),
    (10, "166,217,106"),
    (15, "254,224,139"),
    (20, "253,174,97"),
    (25, "244,109,67"),
    (30, "215,48,39"),
    (35, "165,0,38"),
    (40, "103,0,31"),
)
#: Upper bound (mm in the hour) and colour of the classes of precipitation;
#: None: no colour.
PRECIPITATION_CLASSES = (
    (DRY_MM, None),
    (0.5, "158,202,225"),
    (2, "66,146,198"),
    (5, "8,69,148"),
    (10, "129,15,124"),
    (float("inf"), "200,30,40"),
)
#: Upper bound (metres) and colour of the classes of visibility.
VISIBILITY_CLASSES = (
    (1000, "200,30,40"),
    (3000, "230,130,0"),
    (5000, "240,200,0"),
    (GOOD_VISIBILITY_M, "160,160,160"),
    (float("inf"), None),
)


def _number(value: float) -> str:
    """A number as the locale of QGIS writes it (0,5 in French)."""
    return QLocale().toString(float(value), "g", 3)


def _colour(text: str | None) -> QColor:
    if text is None:
        return QColor(0, 0, 0, 0)
    return QColor(*(int(part) for part in text.split(",")))


def _class_items(classes, scale: float, unit: str) -> list:
    """Items of a discrete shader: a value takes the colour of the first
    class whose upper bound it does not exceed. ``scale`` converts the
    bounds to the unit of the legend."""
    items, lower = [], None
    for upper, colour in classes:
        if lower is None:
            label = QCoreApplication.translate("WeatherMap", "Up to {} {}").format(
                _number(upper / scale), unit
            )
        elif upper == float("inf"):
            label = QCoreApplication.translate("WeatherMap", "Above {} {}").format(
                _number(lower / scale), unit
            )
        else:
            label = QCoreApplication.translate("WeatherMap", "{} to {} {}").format(
                _number(lower / scale), _number(upper / scale), unit
            )
        items.append(QgsColorRampShader.ColorRampItem(upper, _colour(colour), label))
        lower = upper
    return items


def renderer(provider, kind: str) -> QgsSingleBandPseudoColorRenderer:
    """The fixed colour scale of a map."""
    if kind == arome.KIND_TEMPERATURE:
        low, high = TEMPERATURE_STOPS[0][0], TEMPERATURE_STOPS[-1][0]
        ramp_type = qenum(QgsColorRampShader, "Type.Interpolated")
        items = [
            QgsColorRampShader.ColorRampItem(value, _colour(colour), f"{value} °C")
            for value, colour in TEMPERATURE_STOPS
        ]
    else:
        if kind == arome.KIND_PRECIPITATION:
            items = _class_items(PRECIPITATION_CLASSES, 1, "mm")
        else:
            items = _class_items(VISIBILITY_CLASSES, 1000, "km")
        low, high = 0, items[-2].value
        ramp_type = qenum(QgsColorRampShader, "Type.Discrete")
    ramp = QgsColorRampShader(low, high)
    ramp.setColorRampType(ramp_type)
    ramp.setColorRampItemList(items)
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(ramp)
    return QgsSingleBandPseudoColorRenderer(provider, 1, shader)


def layer_name(kind: str, time: str) -> str:
    """``Temperature at 2 m – 22 16:00 – AROME``: the hour as in the
    table."""
    names = {
        arome.KIND_TEMPERATURE: QCoreApplication.translate(
            "WeatherMap", "Temperature at 2 m – {} – AROME"
        ),
        arome.KIND_PRECIPITATION: QCoreApplication.translate(
            "WeatherMap", "Precipitation in 1 h – {} – AROME"
        ),
        arome.KIND_VISIBILITY: QCoreApplication.translate(
            "WeatherMap", "Lowest visibility in 1 h – {} – AROME"
        ),
    }
    return names[kind].format(wind.Hour(time).label)


def folder() -> Path:
    return preferences.personal_root() / "weather"


def raster_path(kind: str, valid, run, area) -> Path:
    """File of one raster, named after what it holds."""
    corners = "_".join(f"{value:.2f}" for value in area)
    return folder() / f"{kind}_{valid:%Y%m%dT%H%M}_run{run:%Y%m%dT%H%M}_{corners}.tif"


def write_raster(path: Path, values, geotransform) -> None:
    """Write ``values`` (rows from north to south) as a GeoTIFF in WGS 84.

    A file already there holds the same data (:func:`raster_path`): it is
    kept, with a new date (:func:`purge`). Rewriting it would fail on
    Windows while a layer has it open.

    :raises OSError: if it cannot be written.
    """
    # Imported here, like in gui/arome_loader.py.
    import numpy
    from osgeo import gdal

    if path.exists():
        path.touch()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    array = numpy.array(values, dtype="float32")
    x0, dx, rx, y0, ry, dy = geotransform
    if x0 > 180:  # longitudes counted from 360
        x0 -= 360
    part = path.with_suffix(".part")
    dataset = gdal.GetDriverByName("GTiff").Create(
        str(part), array.shape[1], array.shape[0], 1, gdal.GDT_Float32
    )
    if dataset is None:
        raise OSError(f"Cannot write {path}")
    dataset.SetGeoTransform((x0, dx, rx, y0, ry, dy))
    dataset.SetProjection(QgsCoordinateReferenceSystem("EPSG:4326").toWkt())
    dataset.GetRasterBand(1).WriteArray(array)
    dataset = None
    part.replace(path)


def purge(days: int = KEPT_DAYS) -> None:
    """Remove the rasters (and their side files) not written for ``days``."""
    oldest = clock.time() - days * 86400
    for file in folder().glob("*.tif*"):
        try:
            if file.stat().st_mtime < oldest:
                file.unlink()
        except OSError:  # open elsewhere: next time
            pass


def find_layer(kind: str, project=None):
    """The layer of this map in the project, or None."""
    return find_by_property(project or QgsProject.instance(), LAYER_PROPERTY, kind)


def _position(project, group) -> int:
    """Where a new layer goes in the group *Weather*: at the top, but under
    the wind arrows."""
    wind_layer = wind_map.find_layer(project)
    if wind_layer is not None:
        for index, node in enumerate(group.children()):
            if isinstance(node, QgsLayerTreeLayer) and node.layerId() == (
                wind_layer.id()
            ):
                return index + 1
    return 0


def show(kind: str, path: Path, time: str, project=None, add=True):
    """Put the raster of ``path`` in the layer of this map: the existing one
    is updated, or a new one added when ``add`` is True.

    :return: the layer, or None (none in the project and ``add`` False, or
        the raster cannot be read).
    """
    project = project or QgsProject.instance()
    layer = find_layer(kind, project)
    opacity = OPACITY
    if layer is None:
        if not add:
            return None
        layer = QgsRasterLayer(str(path), layer_name(kind, time), "gdal")
        if not layer.isValid():
            return None
        layer.setCustomProperty(LAYER_PROPERTY, kind)
        project.addMapLayer(layer, False)
        group = wind_map.weather_group(project)
        group.insertLayer(_position(project, group), layer)
    else:
        if layer.renderer() is not None:
            opacity = layer.renderer().opacity()
        layer.setDataSource(str(path), layer_name(kind, time), "gdal")
        if not layer.isValid():
            return None
        layer.setName(layer_name(kind, time))
    layer.setRenderer(renderer(layer.dataProvider(), kind))
    layer.renderer().setOpacity(opacity)
    layer.triggerRepaint()
    return layer
