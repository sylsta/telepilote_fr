# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Weather section, without network: the answers of Open-Meteo and
Météo-France come from fakes."""

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote
from zoneinfo import ZoneInfo

import pytest
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
)
from qgis.gui import QgsMapCanvas
from qt_helpers import destroy

from Telepilot_FR.core import offline, wind
from Telepilot_FR.gui import layer_tree
from Telepilot_FR.gui.wind_page import OPEN_METEO, WindPage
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
            "temperature_2m": [11.4, 12.0, -0.6, None][:hours],
            "precipitation": [0.0, 1.5, 0.2, None][:hours],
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


@pytest.fixture(autouse=True)
def no_map_chosen():
    """The map chosen in a test is not the one of the next."""
    preferences.set_weather_map("")
    yield
    preferences.set_weather_map("")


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
        assert [page.table.item(row, 6).text() for row in range(4)] == [
            "11",
            "12",
            "-1",
            "",
        ]
        rain = [page.table.item(row, 7).text() for row in range(4)]
        assert rain[0] == "0" and rain[3] == ""
        assert rain[1] == page.locale().toString(1.5, "f", 1)
        # Rain is no wind: never highlighted.
        assert not page.table.item(1, 7).font().bold()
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


def test_the_day_of_the_mission(qgis_app, personal_root, project, canvas):
    """The table opens on it, with its windows; a day too far is said so."""
    today = date.today()
    chosen = [today + timedelta(days=2)]
    start = datetime.combine(today, datetime.min.time())
    times = [start + timedelta(hours=i) for i in range(96)]
    answer = _answer(1)
    answer["hourly"] = {
        "time": [t.isoformat(timespec="minutes") for t in times],
        **dict.fromkeys(
            (v for v in wind.HOURLY if "precipitation" not in v), [10.0] * 96
        ),
        # Rain until noon of the day chosen.
        "precipitation": [
            1.0 if t.date() == chosen[0] and t.hour <= 12 else 0.0 for t in times
        ],
    }
    service = FakeService(answer)
    page = WindPage(
        project=project, canvas=canvas, fetch=service, day=lambda: chosen[0]
    )
    try:
        assert page.window_label.isHidden()  # no forecast yet
        page.set_point(LON, LAT)
        page.refresh()
        assert "forecast_days=4" in service.urls[-1]
        noon = f"{chosen[0].isoformat()}T12:00"
        assert page.selected_time() == noon
        text = page.window_label.text()
        assert f"Favoured by the forecast on {chosen[0].isoformat()}: 12:00–" in text
        assert "gusts up to 36 km/h" in text and "possible" not in text
        # An hour chosen by hand stays when the page is shown again.
        page.table.selectRow(0)
        first = page.selected_time()
        page.refresh_state()
        assert page.selected_time() == first
        # Another day of the mission.
        chosen[0] = today + timedelta(days=3)
        page.day_changed()
        assert page.selected_time().startswith(chosen[0].isoformat())
        chosen[0] = today + timedelta(days=10)
        page.day_changed()
        again = (today + timedelta(days=7)).isoformat()
        assert f"look again from {again}" in page.window_label.text()
        assert page.selected_time() == first
        chosen[0] = today - timedelta(days=1)
        page.day_changed()
        assert page.window_label.isHidden()
        # The forecast of another place says nothing of this one.
        chosen[0] = today + timedelta(days=2)
        page.day_changed()
        assert not page.window_label.isHidden()
        page.set_point(LON + 1, LAT)
        assert page.window_label.isHidden()
    finally:
        page.shutdown()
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
        if self.answer is None:
            return super().__call__(url, done)
        self.urls.append(url)
        count = url.split("latitude=")[1].split("&")[0].count(",") + 1
        answer = self.answer if count == 1 else [self.answer] * count
        return done(json.dumps(answer).encode(), "")


def test_wind_map(qgis_app, personal_root, project, canvas):
    from Telepilot_FR.gui import wind_map

    service = GridService(_answer())
    page = WindPage(project=project, canvas=canvas, fetch=service)
    try:
        page.refresh()
        assert page.map_button.isEnabled()
        assert page.selected_time() == page.forecast.hours[0].time
        assert page.height_combo.currentData() == 120
        assert _make(page, OPEN_METEO)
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
        page.height_combo.setCurrentIndex(0)
        assert next(layer.getFeatures())["label"] == "20 (gusts 45)"
        assert layer.name().endswith("– 10 m")
        # A new map replaces the arrows of the same layer.
        _make(page, OPEN_METEO)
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


class AromeThere:
    """Météo-France: a raster of the area asked, 5 everywhere."""

    def __init__(self):
        self.urls = []

    def __call__(self, url, key, done):
        self.urls.append(url)
        bounds = []
        for axis in ("lat", "long"):
            found = re.search(rf"{axis}\(([-\d.]+),([-\d.]+)\)", unquote(url))
            low, high = (float(value) for value in found.groups())
            bounds.append((low, round((high - low) / 0.01) + 1))
        (south, rows), (west, columns) = bounds
        done(200, _geotiff(5.0, west, south, columns, rows), "")


def _drawn_near(layer, lon, lat) -> bool:
    centre = layer.extent().center()
    return abs(centre.x() - lon) < 0.2 and abs(centre.y() - lat) < 0.2


@pytest.mark.parametrize("kind", ["wind", "temperature"])
def test_arome_map_follows_the_place(
    qgis_app, personal_root, project, canvas, meteofrance_key, kind
):
    from Telepilot_FR.gui import weather_map, wind_map
    from Telepilot_FR.gui.area_picker import EXTENT_MAP, AreaPicker, PlacePoint

    def layer():
        if kind == "wind":
            return wind_map.find_layer(project)
        return weather_map.find_layer(kind, project)

    service = AromeThere()
    place = AreaPicker(project=project, canvas=canvas)
    page = _meteo_page(project, canvas, service, picker=PlacePoint(place))
    try:
        page.choose_map(kind)
        page.show()
        # A place chosen before any map: nothing is asked.
        place.set_point(LON, LAT)
        assert service.urls == []
        page.map_button.click()
        assert _drawn_near(layer(), LON, LAT)
        assert "out of sight" not in page.map_status_label.text()
        # Another place, by an address for instance: the map goes there.
        place.set_point(2.35, 48.85)
        assert _drawn_near(layer(), 2.35, 48.85)
        # Asked again there, while the map of QGIS still shows the other one.
        page.map_button.click()
        assert "out of sight" in page.map_status_label.text()
        # Nothing is asked behind another section, only once it is back.
        page.hide()
        asked = len(service.urls)
        place.set_point(LON, LAT)
        assert len(service.urls) == asked and _drawn_near(layer(), 2.35, 48.85)
        page.show()
        assert _drawn_near(layer(), LON, LAT)
        # Out of the model: the map stays.
        place.set_point(55.45, -21.11)
        assert _drawn_near(layer(), LON, LAT)
        # The place is the map itself: not at each of its moves.
        place.combo.setCurrentIndex(place.combo.findData(EXTENT_MAP))
        asked = len(service.urls)
        x, y = offline.lonlat_to_mercator(2.35, 48.85)
        canvas.setExtent(QgsRectangle(x - 1000, y - 1000, x + 1000, y + 1000))
        assert len(service.urls) == asked and _drawn_near(layer(), LON, LAT)
        page.map_button.click()
        assert _drawn_near(layer(), 2.35, 48.85)
        # A layer removed is not asked again.
        project.removeMapLayer(layer().id())
        asked = len(service.urls)
        place.set_point(LON, LAT)
        assert len(service.urls) == asked and layer() is None
    finally:
        page.hide()
        destroy(page)
        destroy(place)


def test_weather_without_a_place_follows_the_map(
    qgis_app, personal_root, project, canvas, meteofrance_key
):
    """No area drawn yet: the centre of the map, as it is at each request."""
    from Telepilot_FR.gui import wind_map
    from Telepilot_FR.gui.area_picker import EXTENT_DRAWN, AreaPicker, PlacePoint

    place = AreaPicker(project=project, canvas=canvas)
    place.combo.setCurrentIndex(place.combo.findData(EXTENT_DRAWN))
    page = _meteo_page(project, canvas, AromeThere(), picker=PlacePoint(place))
    page.choose_map("wind")
    try:
        page.map_button.click()
        assert _drawn_near(wind_map.find_layer(project), LON, LAT)
        x, y = offline.lonlat_to_mercator(2.35, 48.85)
        canvas.setExtent(QgsRectangle(x - 1000, y - 1000, x + 1000, y + 1000))
        page.map_button.click()
        assert _drawn_near(wind_map.find_layer(project), 2.35, 48.85)
        assert "48.8" in page.place_label.text()
    finally:
        destroy(page)
        destroy(place)


def _geotiff(value: float, west=3.83, south=43.57, columns=11, rows=9) -> bytes:
    """A GeoTIFF of one value, as Météo-France gives them."""
    from osgeo import gdal

    path = "/vsimem/telepilote_fr_test.tif"
    dataset = gdal.GetDriverByName("GTiff").Create(
        path, columns, rows, 1, gdal.GDT_Float64
    )
    dataset.SetGeoTransform(
        (west - 0.005, 0.01, 0, south + (rows - 0.5) * 0.01, 0, -0.01)
    )
    dataset.GetRasterBand(1).Fill(value)
    dataset = None
    handle = gdal.VSIFOpenL(path, "rb")
    content = gdal.VSIFReadL(1, gdal.VSIStatL(path).size, handle)
    gdal.VSIFCloseL(handle)
    gdal.Unlink(path)
    return bytes(content)


class Arome:
    """Météo-France: U is -5 m/s, V is 0, gusts 12 m/s. The runs named in
    ``missing`` are not there; ``hold`` keeps the answers until
    :meth:`release`."""

    #: Value of the rasters, by variable.
    VALUES = {
        "U_COMPONENT": -5.0,
        "V_COMPONENT": 0.0,
        "WIND_SPEED_GUST": 12.0,
        "TEMPERATURE": 8.0,
        "PRECIPITATION": 1.5,
        "VISIBILITY": 800.0,
    }

    def __init__(self, missing=0, status=200, hold=False):
        self.missing = missing
        self.status = status
        self.hold = hold
        self.urls, self.keys, self.waiting = [], [], []

    def __call__(self, url, key, done):
        self.urls.append(url)
        self.keys.append(key)
        run = url.split("___")[1].split("&")[0]
        runs = list(dict.fromkeys(u.split("___")[1].split("&")[0] for u in self.urls))
        if self.status != 200:
            answer = (self.status, b"", "refused")
        elif runs.index(run) < self.missing:
            answer = (404, b"<ExceptionText>no such run</ExceptionText>", "")
        else:
            name = url.split("coverageid=")[1].split("___")[0]
            value = next(v for key, v in self.VALUES.items() if key in name)
            answer = (200, _geotiff(value), "")
        if self.hold:
            self.waiting.append((done, answer))
        else:
            done(*answer)

    def release(self):
        while self.waiting:
            done, answer = self.waiting.pop(0)
            done(*answer)


@pytest.fixture
def meteofrance_key(monkeypatch):
    """A key saved, without QGIS's authentication database."""
    monkeypatch.setattr(preferences, "has_meteofrance_key", lambda: True)
    monkeypatch.setattr(preferences, "meteofrance_key", lambda: "secret")


def _make(page, kind) -> bool:
    """Choose a map, then Show."""
    page.choose_map(kind)
    return page.make_map()


def _meteo_page(project, canvas, service, **kwargs):
    kwargs.setdefault("fetch", FakeService(_answer()))
    return WindPage(project=project, canvas=canvas, arome_request=service, **kwargs)


def test_wind_map_without_an_hour_in_the_table(
    qgis_app, personal_root, project, canvas
):
    """The arrows asked while the table is empty, or for another place: the
    forecast is asked first, and they follow."""
    from Telepilot_FR.gui import wind_map

    # The last forecast kept is over: no hour left to show.
    past = _answer()
    past["hourly"]["time"] = [f"2026-12-20T1{i}:00" for i in range(4)]
    wind.save_last(personal_root, past, "2026-12-20T09:00:00+00:00")
    service = GridService(_answer())
    page = WindPage(project=project, canvas=canvas, fetch=service)
    try:
        assert page.forecast is not None and page.table.rowCount() == 0
        assert "is over" in page.status_label.text()
        page.map_button.click()
        assert len(service.urls) == 2 and page.table.rowCount() == 4
        layer = wind_map.find_layer(project)
        assert layer.featureCount() == wind.GRID_SIZE**2
        assert "Received" in page.status_label.text()
        # The table is filled: the arrows alone.
        page.map_button.click()
        assert len(service.urls) == 3
        # Another place: its forecast, then its arrows.
        page.set_point(LON + 1, LAT)
        page.map_button.click()
        assert len(service.urls) == 5
        # Hours to come without any value: not "over", and no arrows.
        empty = _answer()
        for name in wind.HOURLY:
            empty["hourly"][name] = [None] * 4
        service.answer = empty
        page.refresh()
        assert page.table.rowCount() == 0
        assert "gives no wind" in page.status_label.text()
        asked = len(service.urls)
        page.map_button.click()
        assert len(service.urls) == asked + 1  # the table, no grid
        assert page.map_button.isEnabled()
        # No network: said, and the button is there for another try.
        page.show_forecast(None)
        service.answer = None
        page.map_button.click()
        assert "Host not found" in page.status_label.text()
        assert page.map_button.isEnabled()
    finally:
        destroy(page)


def test_wind_map_while_the_forecast_comes(qgis_app, personal_root, project, canvas):
    waiting = []
    page = WindPage(
        project=project, canvas=canvas, fetch=lambda url, done: waiting.append(done)
    )
    try:
        page.refresh()
        assert _make(page, OPEN_METEO) and len(waiting) == 1
        assert not page.map_button.isEnabled()
        assert not _make(page, OPEN_METEO)  # once is enough
        waiting.pop()(json.dumps(_answer()).encode(), "")
        assert len(waiting) == 1  # the grid, without another click
        # Turned to AROME in the meantime: no arrows of Open-Meteo after all.
        waiting.clear()
        page._grid_busy = False
        page.show_forecast(None)
        _make(page, OPEN_METEO)
        page._map_waiting = "wind"  # no key here: nothing is asked
        waiting.pop()(json.dumps(_answer()).encode(), "")
        assert waiting == [] and page.map_button.isEnabled()
    finally:
        destroy(page)


def test_arome_map(qgis_app, personal_root, project, canvas, meteofrance_key):
    from Telepilot_FR.gui import wind_map

    meteo, arome_service = FakeService(_answer()), Arome(missing=1)
    page = _meteo_page(project, canvas, arome_service, fetch=meteo)
    try:
        page.choose_map("wind")
        heights = page.height_combo
        assert [heights.itemData(i) for i in range(heights.count())] == [
            10,
            20,
            50,
            100,
        ]
        assert heights.currentData() == 100
        assert not page.key_label.isVisibleTo(page)
        # The hour is the one of the table: it is filled first.
        assert page.forecast is None and page.map_button.isEnabled()
        assert page.make_map()
        assert len(meteo.urls) == 1 and page.table.rowCount() == 4
        # The latest run is not there: the one before, both components.
        assert len(arome_service.urls) == 3
        assert arome_service.keys == ["secret"] * 3
        assert "subset=height(100)" in arome_service.urls[-1]
        layer = wind_map.find_layer(project)
        assert layer.name().endswith("– 100 m – AROME")
        # The hour of its name is the one selected.
        hour = datetime.fromisoformat(page.selected_time())
        assert f"{hour:%H:%M}" in layer.name()
        assert layer.featureCount() == 99
        first = next(layer.getFeatures())
        assert first["speed_kmh"] == 18.0 and first["direction_deg"] == 90
        assert "AROME" in page.map_status_label.text()

        # At 10 m, the gusts too: three rasters.
        arome_service.missing = 0
        arome_service.urls.clear()
        heights.setCurrentIndex(0)
        assert len(arome_service.urls) == 3
        assert next(layer.getFeatures())["label"] == "18 (gusts 43)"
        # Back to a height already received: nothing is asked.
        heights.setCurrentIndex(3)
        assert len(arome_service.urls) == 3
        assert layer.name().endswith("– 100 m – AROME")
        # Another hour of the table: the same arrows, for it.
        page.table.selectRow(1)
        assert len(arome_service.urls) == 5
        hour = datetime.fromisoformat(page.selected_time())
        assert f"{hour:%H:%M}" in layer.name()
        # A layer removed by the user is not asked again.
        project.removeMapLayer(layer.id())
        page.table.selectRow(2)
        assert len(arome_service.urls) == 5
        # Open-Meteo does not answer: AROME, for the current hour.
        page.show_forecast(None)
        meteo.answer = None
        assert page.make_map()
        assert "Host not found" in page.status_label.text()
        assert wind_map.find_layer(project) is not None
    finally:
        destroy(page)


def test_arrows_of_one_source_at_a_time(
    qgis_app, personal_root, project, canvas, meteofrance_key
):
    from Telepilot_FR.gui import wind_map

    meteo, service = GridService(_answer()), Arome()
    page = _meteo_page(project, canvas, service, fetch=meteo)
    try:
        page.refresh()
        assert _make(page, OPEN_METEO)
        layer = wind_map.find_layer(project)
        assert layer.name().endswith("– 120 m")
        # AROME takes the same layer over.
        assert _make(page, "wind")
        assert layer.name().endswith("– 100 m – AROME")
        asked = len(meteo.urls)
        page.choose_map(OPEN_METEO)
        page.height_combo.setCurrentIndex(0)
        assert layer.name().endswith("– 100 m – AROME") and len(meteo.urls) == asked
        # And Open-Meteo takes it back, with the height chosen for it.
        assert page.make_map()
        assert layer.name().endswith("– 10 m")
        asked = len(service.urls)
        page.choose_map("wind")
        assert page.height_combo.currentData() == 100
        page.height_combo.setCurrentIndex(1)
        page.table.selectRow(2)
        assert len(service.urls) == asked and layer.name().endswith("– 10 m")
    finally:
        destroy(page)


def test_arrows_asked_last_win(
    qgis_app, personal_root, project, canvas, meteofrance_key
):
    from Telepilot_FR.gui import wind_map

    service = Arome(hold=True)
    page = _meteo_page(project, canvas, service, fetch=GridService(_answer()))
    try:
        page.refresh()
        assert _make(page, "wind")
        # Arrows of Open-Meteo asked before the answer of AROME comes.
        assert _make(page, OPEN_METEO)
        while service.waiting:
            service.release()
        assert wind_map.find_layer(project).name().endswith("– 120 m")
    finally:
        destroy(page)


def test_arome_one_map_at_a_time(
    qgis_app, personal_root, project, canvas, meteofrance_key
):
    from Telepilot_FR.gui import wind_map

    arome_service = Arome(hold=True)
    page = _meteo_page(project, canvas, arome_service)
    try:
        assert _make(page, "wind")
        assert not page.map_button.isEnabled() and not page.make_map()
        # The height changes while the answer comes: it is the one drawn.
        page.height_combo.setCurrentIndex(1)
        assert len(arome_service.urls) == 1
        while arome_service.waiting:
            arome_service.release()
        layer = wind_map.find_layer(project)
        assert layer.name().endswith("– 20 m – AROME")
        assert page.map_button.isEnabled()
    finally:
        destroy(page)


def test_arome_refused_key(qgis_app, personal_root, project, canvas, meteofrance_key):
    from Telepilot_FR.gui import wind_map

    arome_service = Arome(status=401)
    page = _meteo_page(project, canvas, arome_service)
    try:
        _make(page, "wind")
        assert len(arome_service.urls) == 1
        assert "refuses the key" in page.map_status_label.text()
        assert wind_map.find_layer(project) is None
        assert page.map_button.isEnabled()
        # Overseas, out of the model: nothing to ask Météo-France.
        page.set_point(55.45, -20.88)
        assert not page.map_button.isEnabled()
        assert not page.make_map()
        assert len(arome_service.urls) == 1
        assert "out of the area" in page.map_status_label.text()
    finally:
        destroy(page)


def test_arome_coloured_maps(qgis_app, personal_root, project, canvas, meteofrance_key):
    from Telepilot_FR.core import arome
    from Telepilot_FR.gui import weather_map, wind_map

    service = Arome()
    page = _meteo_page(project, canvas, service)
    try:
        assert page.map_kind() == OPEN_METEO
        assert _make(page, arome.KIND_WIND)
        wind_layer = wind_map.find_layer(project)
        asked = len(service.urls)

        page.choose_map(arome.KIND_TEMPERATURE)
        # Choosing a map that is not in the project asks nothing.
        assert len(service.urls) == asked
        assert not page.height_combo.isVisibleTo(page)
        assert page.make_map()
        assert len(service.urls) == asked + 1
        assert "subset=height(2)" in service.urls[-1]
        layer = weather_map.find_layer(arome.KIND_TEMPERATURE, project)
        assert layer.isValid() and layer.name().startswith("Temperature at 2 m – ")
        assert "At the point: 8 °C." in page.map_status_label.text()
        assert layer.renderer().opacity() == pytest.approx(weather_map.OPACITY)
        # Shown again for the same hour: the file is reused.
        source = layer.source()
        assert page.make_map()
        assert len(service.urls) == asked + 1
        assert layer.isValid() and layer.source() == source
        # Under the wind arrows.
        group = layer_tree.find(project, layer_tree.WEATHER)
        arrows, maps = group.children()
        assert arrows.layerId() == wind_layer.id() and maps.name() == "AROME maps"
        assert [node.layerId() for node in maps.children()] == [layer.id()]
        # One map at a time: the one asked for last.
        rain = weather_map.show(
            arome.KIND_PRECIPITATION, Path(layer.source()), "2026-12-22T14:00", project
        )
        assert [n.itemVisibilityChecked() for n in maps.children()] == [False, True]
        weather_map.show(
            arome.KIND_TEMPERATURE,
            Path(layer.source()),
            "2026-12-22T14:00",
            project,
            add=False,  # a refresh does not change what is shown
        )
        assert [n.itemVisibilityChecked() for n in maps.children()] == [False, True]
        project.removeMapLayer(rain.id())
        assert page.make_map()
        assert maps.children()[0].itemVisibilityChecked()

        # Another hour: the same layer, the opacity of the user kept.
        layer.renderer().setOpacity(0.3)
        name = layer.name()
        page.table.selectRow(1)
        # And the wind, ticked too: its two rasters.
        assert len(service.urls) == asked + 4
        assert name.split(" – ")[1] not in wind_layer.name()
        assert weather_map.find_layer(arome.KIND_TEMPERATURE, project) == layer
        assert layer.isValid() and layer.name() != name
        assert layer.renderer().opacity() == pytest.approx(0.3)

        page.choose_map(arome.KIND_PRECIPITATION)
        assert page.make_map()
        assert "_PT1H" in service.urls[-1] and "height" not in service.urls[-1]
        assert "1.5 mm" in page.map_status_label.text()

        page.choose_map(arome.KIND_VISIBILITY)
        assert page.make_map()
        assert "800 m" in page.map_status_label.text()
        assert len(project.mapLayers()) == 4

        # The temperature is hidden by the visibility: it does not follow the
        # hour, until it is chosen again.
        name = layer.name()
        page.table.selectRow(2)
        assert layer.name() == name
        page.choose_map(arome.KIND_TEMPERATURE)
        assert layer.name().endswith("– AROME") and len(project.mapLayers()) == 4
        assert layer.name() != name
    finally:
        destroy(page)


def _legend(tmp_path, kind, rows):
    """(upper values, labels) of the legend of a map of these values."""
    from Telepilot_FR.gui import weather_map

    path = tmp_path / f"{kind}{len(list(tmp_path.iterdir()))}.tif"
    weather_map.write_raster(path, rows, (3.0, 0.01, 0, 44.0, 0, -0.01))
    layer = QgsRasterLayer(str(path), "map", "gdal")
    renderer = weather_map.renderer(layer.dataProvider(), kind)
    items = renderer.shader().rasterShaderFunction().colorRampItemList()
    return [item.value for item in items], [item.label for item in items]


def test_arome_legend_from_the_values_of_the_map(qgis_app, tmp_path):
    from Telepilot_FR.core import arome
    from Telepilot_FR.gui import weather_map

    values, labels = _legend(tmp_path, arome.KIND_TEMPERATURE, [[8, 11], [9, 14]])
    assert values == pytest.approx([8, 9, 10, 11, 12, 13, 14])
    assert labels[0] == "8 °C" and labels[-1] == "14 °C"

    values, labels = _legend(tmp_path, arome.KIND_PRECIPITATION, [[0, 1], [2, 2.6]])
    assert values[:2] == pytest.approx([0.1, 0.6])
    assert labels[0] == "Up to 0.1 mm" and labels[-1] == "2.1 to 2.6 mm"

    # A dry map and the visibility keep the fixed classes, with their colours.
    assert len(_legend(tmp_path, arome.KIND_PRECIPITATION, [[0, 0]])[1]) == 6
    for rows in ([[800, 1600]], [[20000]]):
        _values, labels = _legend(tmp_path, arome.KIND_VISIBILITY, rows)
        assert labels[0] == "Up to 1 km" and labels[-1] == "Above 10 km"
        assert len(labels) == 5
    # Nothing to report is coloured too, never invisible.
    path = tmp_path / "fine.tif"
    weather_map.write_raster(path, [[20000]], (3.0, 0.01, 0, 44.0, 0, -0.01))
    layer = QgsRasterLayer(str(path), "map", "gdal")
    for kind in (arome.KIND_VISIBILITY, arome.KIND_PRECIPITATION):
        renderer = weather_map.renderer(layer.dataProvider(), kind)
        function = renderer.shader().rasterShaderFunction()
        value = 20000.0 if kind == arome.KIND_VISIBILITY else 0.0
        assert function.shade(value)[-1] == 255


def test_arome_map_chosen_while_waiting(
    qgis_app, personal_root, project, canvas, meteofrance_key
):
    from Telepilot_FR.core import arome
    from Telepilot_FR.gui import weather_map

    service = Arome(hold=True)
    page = _meteo_page(project, canvas, service)
    try:
        page.choose_map(arome.KIND_PRECIPITATION)
        assert page.make_map()
        page.choose_map(arome.KIND_WIND)
        service.release()
        # The answer still makes its layer; nothing else is asked.
        assert weather_map.find_layer(arome.KIND_PRECIPITATION, project)
        assert len(service.urls) == 1 and page.map_button.isEnabled()
    finally:
        destroy(page)


def test_without_meteofrance_key(qgis_app, personal_root, project, canvas):
    opened = []
    page = _meteo_page(
        project, canvas, Arome(), settings_opener=lambda: opened.append(True)
    )
    try:
        # The wind of Open-Meteo needs none.
        assert not page.key_label.isVisibleTo(page)
        assert page.map_button.isEnabled()
        page.choose_map("temperature")
        assert page.key_label.isVisibleTo(page)
        assert not page.map_button.isVisibleTo(page)
        assert not page.make_map()
        page.key_button.click()
        assert opened == [True]
        # The map chosen is kept for the next time.
        assert preferences.weather_map() == "temperature"
        # The forecast of Open-Meteo does not depend on it.
        assert page.refresh_button.isEnabled()
    finally:
        destroy(page)


def test_the_weather_group_follows_the_user(qgis_app, project):
    from Telepilot_FR.gui import wind_map

    root = project.layerTreeRoot()
    other = root.addGroup("Other")
    cell = wind.GridCell(LON, LAT, 20.0, 30.0, 225.0, wind.CALM)
    layer = wind_map.show([cell], "2026-12-22T14:00", 10, 36, project)
    group = root.findLayer(layer.id()).parent()
    assert [g.name() for g in root.findGroups()] == ["Télépilote FR – Flight", "Other"]
    # Renamed and moved in another group, the arrows removed: still used.
    group.setName("My weather")
    moved = group.clone()
    other.insertChildNode(0, moved)
    group.parent().removeChildNode(group)
    project.removeMapLayer(layer.id())
    layer = wind_map.show([cell], "2026-12-22T15:00", 10, 36, project)
    assert root.findLayer(layer.id()).parent().name() == "My weather"
    assert [g.name() for g in root.findGroups()] == ["Télépilote FR – Flight", "Other"]
