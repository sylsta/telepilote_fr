# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The tallest obstacle, read in small models written for the tests."""

import numpy
import pytest
from osgeo import gdal, osr
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsPointXY,
    QgsProject,
)

from Telepilot_FR.core import lidar
from Telepilot_FR.core.zone import FlightZone, Takeoff
from Telepilot_FR.gui import obstacle_block, obstacle_reader

LEFT, TOP, CELL, SIDE = 770000.0, 6280200.0, 1.0, 200


def _model(path, array):
    out = gdal.GetDriverByName("GTiff").Create(
        str(path), SIDE, SIDE, 1, gdal.GDT_Float32
    )
    out.SetGeoTransform((LEFT, CELL, 0, TOP, 0, -CELL))
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(2154)
    out.SetProjection(crs.ExportToWkt())
    out.GetRasterBand(1).SetNoDataValue(-9999)
    out.GetRasterBand(1).WriteArray(array)
    out.FlushCache()
    return str(path)


@pytest.fixture
def models(tmp_path):
    height = numpy.zeros((SIDE, SIDE), dtype="float32")
    height[100, 50] = 18.0  # a tree in the area
    height[10, 190] = 40.0  # a mast outside it
    ground = numpy.full((SIDE, SIDE), 100.0, dtype="float32")
    ground[100:, :] = 80.0  # the south is lower
    return {
        "mnh": _model(tmp_path / "mnh.tif", height),
        "mnt": _model(tmp_path / "mnt.tif", ground),
        "mns": _model(tmp_path / "mns.tif", ground + height),
    }


def _ring(x0, y0, x1, y1):
    """A rectangle given in metres from the north-west corner of the models."""
    return [(LEFT + x, TOP - y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def test_highest_inside_the_outline(models):
    value, x, y, covered = obstacle_reader.highest(
        [models["mnh"]], _ring(20, 20, 120, 150)
    )
    assert (value, x, y) == (18.0, LEFT + 50.5, TOP - 100.5)
    assert covered == pytest.approx(1.0)


def test_partly_covered_and_outside(models):
    found = obstacle_reader.highest([models["mnh"]], _ring(100, 20, 300, 150))
    assert found[3] == pytest.approx(0.5)
    assert obstacle_reader.highest([models["mnh"]], _ring(300, 20, 400, 150)) is None
    with pytest.raises(obstacle_reader.AreaTooLargeError):
        obstacle_reader.highest([models["mnh"]], _ring(0, 0, 6000, 6000))


def _lonlat(x, y):
    point = QgsCoordinateTransform(
        QgsCoordinateReferenceSystem("EPSG:2154"),
        QgsCoordinateReferenceSystem("EPSG:4326"),
        QgsProject.instance(),
    ).transform(QgsPointXY(x, y))
    return point.x(), point.y()


def test_block(qgis_app, models, tmp_path, monkeypatch):
    download = lidar.Download(
        "a",
        tmp_path,
        box_l93=(LEFT, TOP - SIDE, LEFT + SIDE, TOP),
        vrts={"mnh": "mnh.tif", "mnt": "mnt.tif", "mns": "mns.tif"},
    )
    monkeypatch.setattr(obstacle_block.lidar, "downloads", lambda root: [download])
    outline = [_lonlat(x, y) for x, y in _ring(20, 20, 120, 150)]
    # On the higher ground, in the north: 100 m against a top of 100 m (the
    # tree stands on the lower ground).
    lon, lat = _lonlat(LEFT + 40, TOP - 40)
    zone = FlightZone(
        name="Z", outline=outline, takeoffs=[Takeoff(lon, lat)], max_height_m=25
    )
    place = [outline, zone, None]
    block = obstacle_block.ObstacleBlock(
        lambda: tuple(place),
        runner=lambda request, done: done(obstacle_block.read(request), ""),
    )
    assert block.compute()
    assert block.found.highest.value == 18.0
    assert [t.height_m for t in block.found.takeoffs] == [0.0]
    warnings, lines = block.texts()
    assert "28" in lines[1] and len(warnings) == 1  # over the 25 m of the zone
    assert block.sheet_part()[2] == warnings
    # Another place: the result is removed.
    place[0] = outline[:3]
    block.refresh()
    assert block.found is None and block.sheet_part() is None
