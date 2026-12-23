# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Read the height and surface models downloaded over an outline
(core/obstacle_height.py). GDAL and NumPy, shipped with QGIS; everything here
may run in a background task: it takes plain values only."""

from __future__ import annotations

import math

from Telepilot_FR.core import obstacle_height

#: Rows read at a time.
STRIP = 512

#: Heights under this are holes of a model, whatever its "no data" value.
LOWEST_VALID = -500.0


class AreaTooLargeError(Exception):
    """The rectangle around the outline is larger than MAX_BOX_KM2."""


def highest(paths, ring, beyond: float = 0.0, lowest: bool = False):
    """``(value, x, y, covered)``: the highest value of the models ``paths``
    (same projection and cell size) inside the polygon ``ring`` (vertices in
    that projection, metres), where it is, and the share of the polygon that
    has a value; None if none has.

    :param beyond: metres looked at around the polygon.
    :param lowest: the lowest value instead.

    :raises AreaTooLargeError: more than :data:`obstacle_height.MAX_BOX_KM2`.
    """
    import numpy
    from osgeo import gdal, ogr

    if not paths or len(ring) < 3:
        return None
    shape = ogr.Geometry(ogr.wkbLinearRing)
    for x, y in [*ring, ring[0]]:
        shape.AddPoint_2D(float(x), float(y))
    polygon = ogr.Geometry(ogr.wkbPolygon)
    polygon.AddGeometry(shape)
    if beyond:
        polygon = polygon.Buffer(beyond)
    west, east, south, north = polygon.GetEnvelope()
    xs, ys = (west, east), (south, north)
    if (max(xs) - min(xs)) * (max(ys) - min(ys)) > obstacle_height.MAX_BOX_KM2 * 1e6:
        raise AreaTooLargeError
    # One raster for all the downloads: overlapping ones are not counted
    # twice, and two halves of the area add up.
    models = gdal.BuildVRT("", [str(path) for path in paths])
    if models is None:
        return None
    band = models.GetRasterBand(1)
    nodata = band.GetNoDataValue()
    left, width, _rx, top, _ry, height = models.GetGeoTransform()
    cell = width
    # The window of the polygon, on the grid of the models (it may reach
    # beyond them: those cells have no value).
    first_col = math.floor((min(xs) - left) / cell)
    last_col = math.ceil((max(xs) - left) / cell)
    first_row = math.floor((max(ys) - top) / height)
    last_row = math.ceil((min(ys) - top) / height)
    columns = max(1, last_col - first_col)

    vector = ogr.GetDriverByName("Memory").CreateDataSource("area")
    layer = vector.CreateLayer("area", geom_type=ogr.wkbUnknown)
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetGeometry(polygon)
    layer.CreateFeature(feature)

    best = None
    inside_count = valid_count = 0
    for row in range(first_row, last_row, STRIP):
        rows = min(STRIP, last_row - row)
        mask = gdal.GetDriverByName("MEM").Create("", columns, rows, 1, gdal.GDT_Byte)
        mask.SetGeoTransform(
            (left + first_col * cell, cell, 0, top + row * height, 0, height)
        )
        gdal.RasterizeLayer(mask, [1], layer, burn_values=[1])
        inside = mask.GetRasterBand(1).ReadAsArray().astype(bool)
        inside_count += int(inside.sum())
        values = numpy.full((rows, columns), numpy.nan, dtype="float32")
        col0, col1 = max(0, first_col), min(models.RasterXSize, first_col + columns)
        row0, row1 = max(0, row), min(models.RasterYSize, row + rows)
        if col1 > col0 and row1 > row0:
            read = band.ReadAsArray(col0, row0, col1 - col0, row1 - row0)
            values[row0 - row : row1 - row, col0 - first_col : col1 - first_col] = read
        valid = inside & numpy.isfinite(values) & (values > LOWEST_VALID)
        if nodata is not None:
            valid &= values != numpy.float32(nodata)
        count = int(valid.sum())
        if not count:
            continue
        valid_count += count
        kept = numpy.where(valid, values, numpy.inf if lowest else -numpy.inf)
        found = int(kept.argmin() if lowest else kept.argmax())
        r, c = numpy.unravel_index(found, kept.shape)
        value = float(kept[r, c])
        if best is None or (value < best[0] if lowest else value > best[0]):
            best = (
                value,
                left + (first_col + int(c) + 0.5) * cell,
                top + (row + int(r) + 0.5) * height,
            )
    if best is None or not inside_count:
        return None
    return (*best, valid_count / inside_count)


def value_at(paths, x: float, y: float) -> float | None:
    """The value of the first of ``paths`` having one at ``(x, y)``."""
    from osgeo import gdal

    for path in paths:
        model = gdal.Open(str(path))
        if model is None:
            continue
        left, width, _rx, top, _ry, height = model.GetGeoTransform()
        col = math.floor((x - left) / width)
        row = math.floor((y - top) / height)
        if not (0 <= col < model.RasterXSize and 0 <= row < model.RasterYSize):
            continue
        band = model.GetRasterBand(1)
        value = float(band.ReadAsArray(col, row, 1, 1)[0, 0])
        if value > LOWEST_VALID and value != band.GetNoDataValue():
            return value
    return None
