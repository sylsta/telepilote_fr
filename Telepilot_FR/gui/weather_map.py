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
* the colour scales of the temperature and the rain go **from the lowest to
  the highest value of each raster**, so that the differences over the area
  show (a colour does not mean the same value from one map to another: read
  the legend); those of the visibility are **fixed**. Rain below 0.1 mm and
  visibility above 10 km are very pale green (:data:`FINE_COLOUR`), so that
  a pale map is a fine one;
* half transparent (the opacity chosen by the user is kept), placed under
  the wind arrows in the group *Weather* of the layer tree.
"""

from __future__ import annotations

import time as clock
from pathlib import Path

from qgis.core import (
    QgsColorRampShader,
    QgsCoordinateReferenceSystem,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsSingleBandPseudoColorRenderer,
)
from qgis.PyQt.QtCore import QCoreApplication, QLocale
from qgis.PyQt.QtGui import QColor

from Telepilot_FR.core import arome, wind
from Telepilot_FR.gui import layer_tree
from Telepilot_FR.gui.layer_loader import find_by_property
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

#: Custom property marking these layers in a project; its value is the kind.
LAYER_PROPERTY = "telepilote_fr_weather_map"
#: Days the rasters are kept.
KEPT_DAYS = 30
#: Opacity of a new layer.
OPACITY = 0.6

#: Colour of the cells with nothing to report (dry, good visibility): very
#: pale green, to tell them from a map not drawn.
FINE_COLOUR = "210,238,205"
#: Below this (mm in the hour) a cell is dry.
DRY_MM = 0.1
#: Above this (metres) the visibility is good.
GOOD_VISIBILITY_M = 10_000

#: Colours of the temperature, from the lowest to the highest of the map.
TEMPERATURE_COLOURS = (
    "49,54,149",
    "69,117,180",
    "145,191,219",
    "254,224,139",
    "253,174,97",
    "244,109,67",
    "215,48,39",
)
#: Colours of the rain, from just wet to the highest of the map.
PRECIPITATION_COLOURS = (
    "158,202,225",
    "66,146,198",
    "8,69,148",
    "129,15,124",
    "200,30,40",
)
#: Upper bound (mm in the hour) and colour of the classes of precipitation;
PRECIPITATION_CLASSES = (
    (DRY_MM, FINE_COLOUR),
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
    (float("inf"), FINE_COLOUR),
)


def _number(value: float) -> str:
    """A number as the locale of QGIS writes it (0,5 in French)."""
    return QLocale().toString(float(value), "g", 3)


def _colour(text: str) -> QColor:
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


def _range_label(low: float, high: float, unit: str) -> str:
    return QCoreApplication.translate("WeatherMap", "{} to {} {}").format(
        _number(low), _number(high), unit
    )


def _classes(low: float, high: float, colours, scale: float, unit: str) -> list:
    """Items of a discrete shader: one class of equal width per colour from
    ``low`` to ``high``. ``scale`` converts the values to the unit of the
    legend."""
    if high - low <= 0:
        colours = colours[:1]
    items, lower = [], low
    for index, colour in enumerate(colours, 1):
        upper = low + (high - low) * index / len(colours)
        label = _range_label(lower / scale, upper / scale, unit)
        # The last class takes everything above: no hole from rounding.
        value = float("inf") if index == len(colours) else upper
        items.append(QgsColorRampShader.ColorRampItem(value, _colour(colour), label))
        lower = upper
    return items


def _precipitation_items(high: float) -> list:
    """Up to the highest of the map; a dry map keeps the fixed classes, for a
    legend with its colours."""
    if high <= DRY_MM:
        return _class_items(PRECIPITATION_CLASSES, 1, "mm")
    dry = QgsColorRampShader.ColorRampItem(
        DRY_MM,
        _colour(FINE_COLOUR),
        QCoreApplication.translate("WeatherMap", "Up to {} {}").format(
            _number(DRY_MM), "mm"
        ),
    )
    return [dry, *_classes(DRY_MM, high, PRECIPITATION_COLOURS, 1, "mm")]


def _temperature_items(low: float, high: float) -> list:
    colours = TEMPERATURE_COLOURS if high > low else TEMPERATURE_COLOURS[:1]
    items = []
    for index, colour in enumerate(colours):
        value = low + (high - low) * index / max(1, len(colours) - 1)
        label = f"{_number(round(value, 1))} °C"
        items.append(QgsColorRampShader.ColorRampItem(value, _colour(colour), label))
    return items


def renderer(provider, kind: str) -> QgsSingleBandPseudoColorRenderer:
    """The colour scale of a map: temperature and rain up to the values of its
    raster, visibility in fixed classes."""
    statistics = provider.bandStatistics(1)
    low, high = statistics.minimumValue, statistics.maximumValue
    if kind == arome.KIND_TEMPERATURE:
        items = _temperature_items(low, high)
        ramp_type = qenum(QgsColorRampShader, "Type.Interpolated")
    else:
        if kind == arome.KIND_PRECIPITATION:
            items = _precipitation_items(high)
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
        layer_tree.group(project, layer_tree.AROME).addLayer(layer)
    else:
        if layer.renderer() is not None:
            opacity = layer.renderer().opacity()
        layer.setDataSource(str(path), layer_name(kind, time), "gdal")
        if not layer.isValid():
            return None
        layer.setName(layer_name(kind, time))
    layer.setRenderer(renderer(layer.dataProvider(), kind))
    layer.renderer().setOpacity(opacity)
    if add:  # asked for: shown instead of the other maps
        layer_tree.show(project, layer)
    layer.triggerRepaint()
    layer.legendChanged.emit()  # its values changed with the raster
    return layer
