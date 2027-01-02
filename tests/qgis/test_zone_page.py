# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Mission page: one place for the checks, the weather and the data."""

import types

import pytest
import qgis.utils
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtWidgets import QComboBox, QLineEdit
from qt_helpers import destroy

from Telepilot_FR.core import offline
from Telepilot_FR.gui import area_layer
from Telepilot_FR.gui.zone_page import ZonePage


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


@pytest.fixture
def canvas():
    canvas = QgsMapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    canvas.setExtent(QgsRectangle(430_000, 5_400_000, 436_000, 5_406_000))
    yield canvas
    destroy(canvas)


def _show(page, field_page):
    """The Field section, on one of its two pages."""
    page.sections.setCurrentWidget(page.field)
    page.field.show_page(field_page)


def _width(box):
    return box.xmax - box.xmin


def test_one_area_for_both_sections(qgis_app, personal_root, project, canvas):
    page = ZonePage(project=project, canvas=canvas, task_manager=False)
    try:
        # The sections have no area of their own: the picker of the page
        # is theirs, shown once at the top.
        assert page.offline.picker is page.picker
        assert page.data.picker is page.picker
        assert not page.offline.isAncestorOf(page.picker)
        assert not page.data.isAncestorOf(page.picker)
        assert [page.sections.tabText(i) for i in range(4)] == [
            "Checks",
            "Field",
            "Profile",
            "Weather",
        ]
        _show(page, page.offline)

        page.picker.set_drawn_extent(
            QgsRectangle(432_000, 5_402_000, 434_000, 5_404_000),
            QgsCoordinateReferenceSystem("EPSG:3857"),
        )
        # Offline: the area with its margin; data: the area alone, whatever
        # the section shown.
        drawn = page.picker.box()
        assert _width(page.offline.area_box()) > _width(drawn)
        xmin, _ymin, xmax, _ymax = page.picker.box_l93(0)
        # 2 km of Web Mercator are about 1.45 km on the ground at 43.6° N.
        assert 1_350 < xmax - xmin < 1_550

        # The outline follows the section shown: margin offline, none for
        # the data.
        page.show()
        assert page.picker.rubber_band.isVisible()
        assert page.picker.margin_m == offline.DEFAULT_MARGIN_M
        _show(page, page.data)
        assert page.picker.margin_m == 0
        assert page.picker.rubber_band.isVisible()
        _show(page, page.offline)
        assert page.picker.margin_m == offline.DEFAULT_MARGIN_M
        page.hide()
        assert not page.picker.rubber_band.isVisible()
    finally:
        page.shutdown()
        assert page.picker.rubber_band is None
        destroy(page)


class _AreaRunner:
    def __init__(self):
        self.areas = []

    def __call__(self, area, day, folder, on_done):
        self.areas.append(area)
        on_done(None, "no network in the tests")


def test_checks_of_the_area(qgis_app, personal_root, project, canvas):
    runner = _AreaRunner()
    page = ZonePage(project=project, canvas=canvas, task_manager=False, runner=runner)
    try:
        assert page.checks.is_area
        assert "mission area" in page.checks.caveat_label.text()
        # Checks without margin, like the data.
        page.show()
        page.sections.setCurrentWidget(page.checks)
        assert page.picker.margin_m == 0
        # The drawn area is checked as it is.
        rect = QgsRectangle(432_000, 5_402_000, 434_000, 5_404_000)
        page.picker.set_drawn_extent(rect, QgsCoordinateReferenceSystem("EPSG:3857"))
        assert page.checks.check()
        area = runner.areas[0]
        assert not area.is_point
        assert (area.xmin, area.xmax) == pytest.approx((432_000, 434_000))
        # Too large: said, nothing asked.
        page.picker.set_drawn_extent(
            QgsRectangle(400_000, 5_400_000, 420_000, 5_404_000),
            QgsCoordinateReferenceSystem("EPSG:3857"),
        )
        assert not page.checks.check()
        assert "10 km at most" in page.checks.status_label.text()
        assert len(runner.areas) == 1
    finally:
        page.shutdown()
        destroy(page)


def test_the_offline_area_is_a_layer(qgis_app, personal_root, project, canvas):
    # A project with a layer (an empty one only gets the outline).
    other = QgsVectorLayer("Point?crs=EPSG:2154", "x", "memory")
    project.addMapLayer(other)
    page = ZonePage(project=project, canvas=canvas, task_manager=False)
    try:
        page.picker.set_drawn_extent(
            QgsRectangle(432_000, 5_402_000, 434_000, 5_404_000),
            QgsCoordinateReferenceSystem("EPSG:3857"),
        )
        _show(page, page.offline)
        assert area_layer.find(project) is None  # the tab is not shown
        project.setDirty(False)
        page.show()
        layer = area_layer.find(project)
        assert layer.name() == "Offline area (margin of 1 km)"
        assert project.layerTreeRoot().findLayer(layer.id()) is not None
        assert layer.customProperty("skipMemoryLayersCheck") == 1
        assert not project.isDirty()
        assert not page.picker.rubber_band.isVisible()
        # The margin included, and it follows the area.
        assert next(layer.getFeatures()).geometry().boundingBox().width() > 4_000
        page.picker.set_drawn_extent(
            QgsRectangle(432_000, 5_402_000, 438_000, 5_404_000),
            QgsCoordinateReferenceSystem("EPSG:3857"),
        )
        assert area_layer.find(project).id() == layer.id()
        assert layer.featureCount() == 1
        assert next(layer.getFeatures()).geometry().boundingBox().width() > 8_000
        # Data: no margin, outlined only.
        _show(page, page.data)
        assert area_layer.find(project) is None
        assert page.picker.rubber_band.isVisible()
        _show(page, page.offline)
        assert area_layer.find(project) is not None
        page.hide()
        assert area_layer.find(project) is None
        assert list(project.mapLayers()) == [other.id()]
    finally:
        page.shutdown()
        destroy(page)


LON, LAT = 3.8767, 43.6108


class _FakeService:
    """Records the forecasts asked, answers nothing."""

    def __init__(self):
        self.urls = []

    def __call__(self, url, done):
        self.urls.append(url)
        done(None, "Host not found")


@pytest.fixture
def mission(qgis_app, personal_root, project, canvas):
    x, y = offline.lonlat_to_mercator(LON, LAT)
    canvas.setExtent(QgsRectangle(x - 1000, y - 1000, x + 1000, y + 1000))
    runner, service = _AreaRunner(), _FakeService()
    page = ZonePage(
        project=project,
        canvas=canvas,
        task_manager=False,
        runner=runner,
        fetch=service,
    )
    yield page, runner, service
    page.shutdown()
    assert page.picker.points.marker is None
    destroy(page)


def test_a_point_as_place(mission):
    page, runner, service = mission
    picker = page.picker
    assert not picker.points.isVisibleTo(picker)
    picker.set_point(2.35, 48.85)
    assert picker.is_point and picker.points.isVisibleTo(picker)
    assert not picker.draw_button.isVisibleTo(picker)

    # Checked and forecast at the point itself.
    assert not page.checks.is_area
    assert "at the point" in page.checks.caveat_label.text()
    assert page.checks.check()
    assert runner.areas[0].is_point
    assert runner.areas[0].centre() == pytest.approx((2.35, 48.85))
    assert page.wind.refresh()
    assert "latitude=48.85" in service.urls[0]
    assert "point chosen" in page.wind.place_label.text()

    # One marker; the square around the point only for the sections taking it.
    page.show()
    page.sections.setCurrentWidget(page.checks)
    assert picker.points.marker.isVisible()
    assert not picker.rubber_band.isVisible()
    assert not picker.radius_row.isVisible()
    _show(page, page.data)
    assert picker.rubber_band.isVisible() and picker.radius_row.isVisible()
    width, height = picker.box().ground_size()
    assert (width, height) == pytest.approx((1000, 1000), rel=0.01)
    picker.radius_spin.setValue(200)
    assert picker.box().ground_size()[0] == pytest.approx(400, rel=0.01)
    page.hide()
    assert not picker.points.marker.isVisible()


def test_map_centre_until_a_point_is_chosen(mission):
    page, runner, _service = mission
    page.picker.combo.setCurrentIndex(page.picker.combo.findData("point"))
    assert page.picker.points.point() is None
    assert page.picker.box() is not None  # the centre of the map
    assert page.checks.check()
    assert page.picker.points.point() == pytest.approx((LON, LAT), abs=1e-4)
    assert runner.areas[0].centre() == pytest.approx((LON, LAT), abs=1e-4)


def test_weather_at_the_place(mission):
    from Telepilot_FR.core.zone import FlightZone, Takeoff

    page, runner, service = mission
    # Nothing drawn: the centre of the map, the place stays an area.
    assert page.wind.point() is None
    assert page.wind.refresh()
    assert page.wind.point() == pytest.approx((LON, LAT), abs=1e-4)
    assert page.picker.choice() == "drawn"
    # A rectangle: its centre.
    x, y = offline.lonlat_to_mercator(2.35, 48.85)
    page.picker.set_drawn_extent(
        QgsRectangle(x - 500, y - 500, x + 500, y + 500),
        QgsCoordinateReferenceSystem("EPSG:3857"),
    )
    assert page.wind.point() == pytest.approx((2.35, 48.85), abs=1e-4)
    assert "centre of the area" in page.wind.place_label.text()
    # A flight zone: its take-off point.
    zone = FlightZone(
        name="Vignes",
        outline=[(LON - 0.002, LAT), (LON + 0.002, LAT), (LON, LAT + 0.002)],
        takeoffs=[Takeoff(LON + 0.01, LAT, "Haut")],
    )
    page.picker.set_zones([zone])
    assert page.picker.set_zone(zone)
    assert page.wind.point() == (LON + 0.01, LAT)
    assert "Haut" in page.wind.place_label.text()
    assert page.checks.check() and runner.areas[-1].is_polygon
    # The take-off point of the zone: a point that keeps its zone.
    assert page.picker.set_takeoff(zone)
    assert page.picker.is_point and page.checks.checked_zone() is zone
    assert page.picker.zone_area() is None
    assert page.checks.check() and runner.areas[-1].is_point


def test_forecast_of_another_place_is_said(mission):
    from Telepilot_FR.core import wind

    page, _runner, _service = mission
    page.picker.set_point(LON, LAT)
    hours = [wind.Hour("2099-01-01T12:00", {10: 5.0})]  # one to come
    page.wind.show_forecast(wind.Forecast(LAT, LON, 27.0, "Europe/Paris", hours))
    assert "another place" not in page.wind.status_label.text()
    page.picker.set_point(2.35, 48.85)
    assert "Forecast of another place" in page.wind.status_label.text()


def _named_zone(name):
    from Telepilot_FR.core.zone import FlightZone, Takeoff

    outline = ((3.870, 43.610), (3.880, 43.610), (3.880, 43.616), (3.870, 43.616))
    return FlightZone(
        name=name, outline=outline, takeoffs=(Takeoff(3.875, 43.615, "North"),)
    )


def _names(page):
    return page.offline.name_edit.text(), page.data.name_edit.text()


def test_the_flight_zone_names_the_downloads(mission):
    page, _asked, _forecasts = mission
    vines, mill = _named_zone("Vines"), _named_zone("Mill")
    page.picker.set_zones([vines, mill])
    assert _names(page) == ("", "")  # a map view has no name

    assert page.picker.set_zone(vines)
    assert _names(page) == ("Vines", "Vines")
    assert page.offline.area_name() == "Vines"
    # What is typed is kept, the other field follows the place.
    page.offline.name_edit.setText("Vines, summer")
    page.picker.set_zone(mill)
    assert _names(page) == ("Vines, summer", "Mill")
    # A take-off point of a zone has its name.
    page.picker.set_takeoff(vines)
    assert _names(page) == ("Vines, summer", "Vines")
    # Emptied: it follows the place again.
    page.offline.name_edit.clear()
    page.picker.set_zone(mill)
    assert _names(page) == ("Mill", "Mill")
    # A place without a name takes it away: the date is proposed.
    page.picker.set_point(3.0, 43.0)
    assert _names(page) == ("", "")
    assert page.offline.area_name().startswith("Area ")
    # A name typed is for one download.
    page.picker.set_zone(vines)
    page.data.name_edit.setText("Once")
    page.data.place_name.used()
    assert _names(page) == ("Vines", "Vines")


def test_the_name_of_the_flypath_mission(mission, project, monkeypatch):
    page, _asked, _forecasts = mission
    picker = page.picker
    panel = types.SimpleNamespace(
        droneModelCombo=QComboBox(), missionNameEdit=QLineEdit("North <field>")
    )
    monkeypatch.setitem(
        qgis.utils.plugins, "FlyPath", types.SimpleNamespace(panel=panel)
    )
    page.show()
    picker.combo.setCurrentIndex(picker.combo.findData("flypath"))
    assert picker.flypath_label.isVisible() and not picker.draw_button.isVisible()
    assert picker.flypath_label.text() == "no mission shown"
    assert _names(page) == ("", "")

    # FlyPath shows its mission while the tab is open.
    changes = []
    picker.changed.connect(lambda: changes.append(picker.box()))
    layer = QgsVectorLayer("Point?crs=EPSG:4326", "waypoints", "memory")
    feature = QgsFeature()
    feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(3.87, 43.61)))
    layer.dataProvider().addFeatures([feature])
    layer.updateExtents()
    project.addMapLayer(layer, False)
    group = project.layerTreeRoot().insertGroup(0, "FlyPath")
    group.setCustomProperty("flypath_group", True)
    group.addLayer(layer)
    assert picker._flypath_timer.isActive()
    picker._flypath_timer.stop()
    picker._flypath_layers_changed()
    assert len(changes) == 1 and changes[0] is not None
    assert picker.flypath_label.text() == "North <field>"
    assert _names(page) == ("North <field>", "North <field>")

    # Typed in FlyPath: followed.
    panel.missionNameEdit.setText("South field")
    assert picker.flypath_label.text() == "South field"
    assert _names(page) == ("South field", "South field")
    panel.missionNameEdit.clear()
    assert picker.flypath_label.text() == "mission without a name"
    assert _names(page) == ("", "")
    # FlyPath reloaded: its new field is followed, the destroyed one left.
    old = panel.missionNameEdit
    panel.missionNameEdit = QLineEdit("Again")
    destroy(old)
    page.hide()
    page.show()
    assert picker.flypath_label.text() == "Again"

    # Another kind of place: the name typed in FlyPath changes nothing.
    picker.set_point(3.0, 43.0)
    assert not picker.flypath_label.isVisible()
    panel.missionNameEdit.setText("Elsewhere")
    assert _names(page) == ("", "")


class _Later:
    """A runner whose answers come when the test wants."""

    def __init__(self):
        self.asked = []

    def __call__(self, *args):
        self.asked.append(args)

    def answer(self, *answer):
        self.asked.pop(0)[-1](*answer)


def _cells(page):
    page.show_status()
    return {
        key: cell.whole_text()
        for key, cell in page.status.cells.items()
        if cell.state is not None
    }


def test_check_everything(qgis_app, personal_root, project, canvas, monkeypatch):
    """One button for the checks, the weather, the profile and what crosses the
    exclusion; a few words for each, which open it."""
    import json

    from qgis.PyQt.QtCore import QDate

    from Telepilot_FR.core import exclusion, profile, verification
    from Telepilot_FR.core.crossing import Crossing
    from Telepilot_FR.core.zone import FlightZone, ProcedureState
    from Telepilot_FR.gui import profile_page
    from tests.qgis.test_wind import _answer

    flights = []
    monkeypatch.setattr(profile_page, "flypath_flights", lambda _project: flights)
    checks, weather, profiles, crossings = _Later(), _Later(), _Later(), _Later()
    page = ZonePage(
        project=project,
        canvas=canvas,
        task_manager=False,
        runner=checks,
        fetch=weather,
        profile_runner=profiles,
        crossing_runner=crossings,
        drones=lambda: [],
        pilots=lambda: [],
    )
    found = []
    page.crossingFound.connect(lambda *args: found.append(args))
    try:
        # No flight zone: neither its procedures nor its exclusion.
        page.picker.set_point(LON, LAT)
        assert _cells(page) == {
            "checks": "– Checks: to do",
            "weather": "– Weather: to ask",
            "profile": "– Profile: no flight path",
            "offline": "– Offline: not prepared",
        }
        ring = exclusion.Ring(exclusion.KEEP_AWAY, 30.0, "zone")
        plan = exclusion.Plan("A2", exclusion.OPEN_A2, 60, [ring])
        zone = FlightZone(
            name="Vines",
            outline=[
                (LON, LAT),
                (LON + 0.002, LAT),
                (LON + 0.002, LAT + 0.002),
                (LON, LAT + 0.002),
            ],
            procedures=[ProcedureState("town_hall", status="requested")],
            exclusion=plan,
            max_height_m=60,
            category="A2",
        )
        page.picker.set_zones([zone])
        assert page.picker.set_zone(zone)
        flights.append(
            [profile.Waypoint(LON, LAT, 60.0), profile.Waypoint(LON + 0.002, LAT, 60.0)]
        )
        page.profile.read_mission()
        cells = _cells(page)
        assert cells["profile"] == "– Profile: to compute"
        assert cells["exclusion"] == "– Exclusion: 30 m, to search"
        assert cells["procedures"] == "– Procedures: 1 pending"

        assert page.check_all() == ["checks", "weather", "profile", "exclusion"]
        assert set(_cells(page).values()) >= {
            "… Checks: asking…",
            "… Weather: asking…",
            "… Profile: asking…",
            "… Exclusion: asking…",
        }
        assert not page.status.button.isEnabled()
        # The answers, in any order.
        answer = _answer()
        answer["latitude"], answer["longitude"] = LAT, LON
        weather.answer(json.dumps(answer).encode(), "")
        cells = _cells(page)
        assert "asking" not in cells["weather"] and "asking" in cells["checks"]
        area, day, folder, _done = checks.asked[0]
        report = verification.run_area(
            area, lambda _url: b'{"features": []}', folder, day
        )
        checks.answer(report, "")
        waypoints, height, _done = profiles.asked[0]
        samples = profile.sample_path(waypoints, height)
        profiles.answer(profile.Profile(samples, [50.0] * len(samples)), "")
        crossings.answer(None, "HTTP 503")
        cells = _cells(page)
        assert page.status.button.isEnabled()
        # No file of the UAS zones here.
        assert cells["checks"] == "? Checks: Could not be read"
        assert cells["profile"].split(": ")[1] in ("to read", "computed")
        assert cells["exclusion"] == "⚠ Exclusion: 30 m, search failed"
        assert "HTTP 503" in page.status.cells["exclusion"].toolTip()

        # Again: the forecast of this hour holds, the rest is asked.
        assert page.check_all() == ["checks", "profile", "exclusion"]
        crossings.answer(Crossing(), "")
        assert found[0][0] == zone.id and found[0][1] is plan and found[0][2].date
        # Kept by the Flight zones tab, which gives the zone again.
        plan.crossing = found[0][2]
        assert _cells(page)["exclusion"] == "✓ Exclusion: 30 m, nothing crosses it"
        assert page.check_all() == []  # those asked are still coming

        # A day out of reach of the forecast.
        page.header.day_edit.setDate(QDate.currentDate().addDays(30))
        assert _cells(page)["weather"].startswith("– Weather: from ")
        # Another place: what was found is to do again.
        checks.answer(report, "")
        page.picker.set_point(2.35, 48.85)
        cells = _cells(page)
        assert cells["checks"] == "– Checks: to do again"
        assert "procedures" not in cells and "exclusion" not in cells
    finally:
        page.shutdown()
        destroy(page)


def test_a_click_on_a_state_opens_its_part(mission):
    page, _runner, _service = mission
    page.show()
    page.show_status()
    for key, section in (("weather", page.wind), ("checks", page.checks)):
        page.status.cells[key].clicked.emit(key)
        assert page.sections.currentWidget() is section
    page.status.cells["offline"].clicked.emit("offline")
    assert page.sections.currentWidget() is page.field
    assert page.field.current() is page.offline
    # Narrow: the text is cut, whole in the tooltip.
    cell = page.status.cells["profile"]
    cell.resize(60, 20)
    assert cell.text().endswith("…") and "no flight path" in cell.whole_text()
    # Folded, the states stay in sight.
    page.set_folded(True)
    assert page.status.isVisibleTo(page) and not page.choices_box.isVisibleTo(page)
