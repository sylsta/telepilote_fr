# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The terrain model of a place for other plugins, without the network."""

import types

import pytest
from qgis.core import QgsProject
from qgis.PyQt.QtCore import QCoreApplication
from qt_helpers import destroy
from test_lidar_download import _fetch, _index

from Telepilot_FR import api
from Telepilot_FR.core import lidar
from Telepilot_FR.gui import download_page
from Telepilot_FR.gui.download_page import DownloadPage
from Telepilot_FR.gui.lidar_download import LidarDownloadTask

PLACE = [(3.8767, 43.6108), (3.8780, 43.6115)]


@pytest.fixture
def page(qgis_app, personal_root, monkeypatch):
    page = DownloadPage(task_manager=False)
    monkeypatch.setattr(
        api,
        "_plugin",
        types.SimpleNamespace(zone_page=types.SimpleNamespace(data=page)),
    )
    yield page
    page.shutdown()
    destroy(page)
    QgsProject.instance().clear()
    QCoreApplication.processEvents()


def test_nothing_then_downloaded_then_given(page, tmp_path, monkeypatch):
    assert api.terrain_model(PLACE) is None and api.terrain_layer(PLACE) is None
    tiles = page_tiles(PLACE)
    size = api.terrain_download_size(PLACE)
    assert size == len(tiles) * (16_000_000 + 4_000_000)

    made = []

    def task(*args, **kwargs):
        made.append(
            LidarDownloadTask(
                *args,
                fetch=_fetch_any(tmp_path),
                fetch_index=lambda _url: _index(tiles[:1]),  # LiDAR HD in part
                pause=0,
                **kwargs,
            )
        )
        return made[-1]

    monkeypatch.setattr(download_page, "LidarDownloadTask", task)
    done = []
    assert api.download_terrain(PLACE, "Vignes", done.append)
    assert not api.download_terrain(PLACE, "Again", done.append)  # one at a time
    assert api.terrain_download_size(PLACE) is None
    made[0].finished(made[0].run())
    assert done == [True]
    assert QgsProject.instance().mapLayers() == {}  # only when asked
    model = api.terrain_model(PLACE)
    assert model.name == "Vignes"
    assert model.product == ("mnt" if len(tiles) == 1 else lidar.RGE_ALTI)
    layer = api.terrain_layer(PLACE)
    assert layer.isValid() and layer.bandCount() == 1
    node = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
    assert not node.itemVisibilityChecked()
    assert api.terrain_layer(PLACE) is layer  # not added twice


def page_tiles(points):
    from Telepilot_FR.core import terrain_models
    from Telepilot_FR.gui import terrain_layers

    box = terrain_layers.place_box(points, terrain_models.DOWNLOAD_MARGIN_M)
    return lidar.tile_names(*box)


def _fetch_any(tmp_path):
    """RGE ALTI files are named RGEALTI_0770_6280_1M_LAMB93.tif."""
    fetch = _fetch(tmp_path)

    def get(url):
        return fetch(url.replace("RGEALTI_", ""))

    return get


def test_outside_metropolitan_france_or_not_loaded(page, monkeypatch):
    assert api.terrain_download_size([(55.5, -21.1)]) is None  # La Réunion
    assert not api.download_terrain([(55.5, -21.1)], "x", print)
    assert api.terrain_model([]) is None
    monkeypatch.setattr(api, "_plugin", None)
    assert api.terrain_download_size(PLACE) is None
    assert not api.download_terrain(PLACE, "x", print)
