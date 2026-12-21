# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Wind page, without network: Open-Meteo answers come from a fake."""

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsPointXY, QgsProject, QgsRectangle
from qgis.gui import QgsMapCanvas
from qt_helpers import destroy

from Telepilot_FR.core import offline, wind
from Telepilot_FR.gui.wind_page import WindPage
from Telepilot_FR.toolbelt import preferences

LON, LAT = 3.88, 43.61


def _answer(hours=4):
    """An Open-Meteo answer from the current hour of Paris on."""
    start = datetime.now(ZoneInfo("Europe/Paris")).replace(
        minute=0, second=0, microsecond=0, tzinfo=None
    )
    times = [
        (start + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(hours)
    ]
    return {
        "latitude": LAT,
        "longitude": LON,
        "elevation": 27.0,
        "timezone": "Europe/Paris",
        "hourly": {
            "time": times,
            "wind_speed_10m": [12.0, 20.0, 15.0, None][:hours],
            "wind_speed_80m": [18.0, 30.0, 22.0, 25.0][:hours],
            "wind_speed_120m": [21.0, 39.0, 25.0, 27.0][:hours],
            "wind_gusts_10m": [25.0, 45.0, 30.0, 31.0][:hours],
            "wind_direction_10m": [225, 270, 0, None][:hours],
            "wind_direction_120m": [230, 275, 10, 20][:hours],
        },
    }


class FakeService:
    def __init__(self, answer):
        self.answer = answer
        self.urls = []

    def __call__(self, url, done):
        self.urls.append(url)
        content = None if self.answer is None else json.dumps(self.answer).encode()
        done(content, "" if content else "Host not found")


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


@pytest.fixture
def canvas():
    canvas = QgsMapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    x, y = offline.lonlat_to_mercator(LON, LAT)
    canvas.setExtent(QgsRectangle(x - 1000, y - 1000, x + 1000, y + 1000))
    yield canvas
    destroy(canvas)


def test_refresh_shows_the_forecast(qgis_app, personal_root, project, canvas):
    service = FakeService(_answer())
    page = WindPage(project=project, canvas=canvas, fetch=service)
    try:
        assert page.forecast is None and page.table.rowCount() == 0
        # Free service, no key: the warning is there.
        assert page.licence_label.isVisibleTo(page)
        assert page.refresh()
        # The centre of the map, the free server, km/h.
        assert len(service.urls) == 1
        assert service.urls[0].startswith(wind.FREE_URL)
        assert "latitude=43.61" in service.urls[0]
        assert page.point() == pytest.approx((LON, LAT), abs=1e-4)
        assert page.table.rowCount() == 4
        assert page.table.item(0, 1).text() == "12"
        assert page.table.item(0, 5).text() == "↗ SW"
        # Above the indicative limit (36 km/h by default): bold.
        assert page.table.item(1, 4).font().bold()
        assert not page.table.item(0, 4).font().bold()
        assert "Received" in page.status_label.text()
        # Kept for use without network: a new page shows it again.
        again = WindPage(project=project, canvas=canvas, fetch=FakeService(None))
        assert again.forecast is not None and again.table.rowCount() == 4
        destroy(again)
    finally:
        destroy(page)


def test_errors_keep_the_previous_forecast(qgis_app, personal_root, project, canvas):
    service = FakeService(_answer())
    page = WindPage(project=project, canvas=canvas, fetch=service)
    try:
        page.refresh()
        service.answer = {"error": True, "reason": "Latitude must be in range"}
        page.refresh()
        assert "Latitude must be in range" in page.status_label.text()
        assert page.table.rowCount() == 4  # the previous one, still shown
        service.answer = None  # no network
        page.refresh()
        assert "Host not found" in page.status_label.text()
    finally:
        destroy(page)


def test_turned_off_and_limit(qgis_app, personal_root, project, canvas):
    preferences.set_wind_enabled(False)
    service = FakeService(_answer())
    page = WindPage(project=project, canvas=canvas, fetch=service)
    try:
        assert not page.refresh() and service.urls == []
        assert page.off_label.isVisibleTo(page)
        assert not page.refresh_button.isEnabled()
        preferences.set_wind_enabled(True)
        preferences.set_wind_limit_kmh(0)  # no limit: nothing highlighted
        page.refresh_state()
        assert page.refresh()
        assert not page.table.item(1, 4).font().bold()
    finally:
        destroy(page)


def test_points(qgis_app, personal_root, project, canvas):
    page = WindPage(project=project, canvas=canvas, fetch=FakeService(_answer()))
    try:
        # A point clicked on the map (map CRS).
        x, y = offline.lonlat_to_mercator(2.35, 48.85)
        page._picked(QgsPointXY(x, y))
        assert page.point() == pytest.approx((2.35, 48.85), abs=1e-4)
        assert "48.8500° N" in page.point_label.text()
        # No FlyPath mission: the point does not change.
        assert not page.use_flypath()
        assert page.point() == pytest.approx((2.35, 48.85), abs=1e-4)
        # The marker is on the map while the page is shown.
        page.show()
        assert page.marker.isVisible()
        page.hide()
        assert not page.marker.isVisible()
        page.shutdown()
        assert page.marker is None
    finally:
        destroy(page)


class GridService(FakeService):
    """The answer of one point, repeated for each point of a grid."""

    def __call__(self, url, done):
        self.urls.append(url)
        count = url.split("latitude=")[1].split("&")[0].count(",") + 1
        answer = self.answer if count == 1 else [self.answer] * count
        done(json.dumps(answer).encode(), "")


def test_wind_map(qgis_app, personal_root, project, canvas):
    from Telepilot_FR.gui import wind_map

    service = GridService(_answer())
    page = WindPage(project=project, canvas=canvas, fetch=service)
    try:
        assert not page.map_button.isEnabled()  # no forecast yet
        page.refresh()
        assert page.map_button.isEnabled()
        assert page.selected_time() == page.forecast.hours[0].time
        assert page.map_height() == 120
        assert page.make_map()
        # One request for the 25 points of the grid.
        assert len(service.urls) == 2
        latitudes = service.urls[1].split("latitude=")[1].split("&")[0]
        assert latitudes.count(",") == wind.GRID_SIZE**2 - 1
        layer = wind_map.find_layer(project)
        assert layer is not None and layer.featureCount() == wind.GRID_SIZE**2
        assert layer.name().endswith("– 120 m")
        first = next(layer.getFeatures())
        assert first["speed_kmh"] == 21.0 and first["direction_deg"] == 230
        assert first["level"] == wind.CALM and first["label"] == "21 km/h"
        # Labels read at once: the rules belong to the renderer of the layer.
        labels = [rule.label() for rule in layer.renderer().rootRule().children()]
        assert labels[1:] == ["27 to 36 km/h", "Above 36 km/h"]

        # Another hour: the same layer, updated without a request.
        page.table.selectRow(1)
        assert len(service.urls) == 2
        assert {f["level"] for f in layer.getFeatures()} == {wind.OVER}
        # At 10 m, the gusts in the label.
        page.map_height_combo.setCurrentIndex(0)
        assert next(layer.getFeatures())["label"] == "20 (gusts 45)"
        assert layer.name().endswith("– 10 m")
        # A new map replaces the arrows of the same layer.
        page.make_map()
        assert [wind_map.find_layer(project)] == [
            lyr for lyr in project.mapLayers().values()
        ]
        # The hour selected is kept when the table is filled again.
        page.table.selectRow(2)
        page.refresh()
        assert page.selected_time() == page.forecast.hours[2].time
    finally:
        destroy(page)


def test_grid_step_covers_the_flypath_mission(qgis_app, personal_root, project, canvas):
    page = WindPage(project=project, canvas=canvas, fetch=GridService(_answer()))
    try:
        # No FlyPath mission: 1 km.
        assert page.grid_step(LON, LAT) == wind.GRID_STEP_M
    finally:
        destroy(page)
