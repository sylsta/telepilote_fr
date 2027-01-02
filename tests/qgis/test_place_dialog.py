# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Go to a place: the window, and what the menu, the Mission tab and the Flight
zones tab do of its answer. No network: the answers come from a fake."""

import json

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsVectorLayer
from qgis.gui import QgsMapCanvas
from qt_helpers import destroy

from Telepilot_FR.core import geocoding
from Telepilot_FR.core.geocoding import FoundPlace
from Telepilot_FR.gui import place_dialog
from Telepilot_FR.gui.list_view import SUBTITLE_ROLE
from Telepilot_FR.gui.place_dialog import CENTRE, MISSION, USE, ZONE, PlaceDialog
from Telepilot_FR.Telepilot_FR_main import TelepiloteFrPlugin

PIC = FoundPlace(
    "Pic Saint-Loup", geocoding.PLACE, 3.813085, 43.780386, "Valflaunès", "34", "pic"
)

ANSWER = {
    "type": "FeatureCollection",
    "features": [
        {
            "geometry": {"type": "Point", "coordinates": [3.813085, 43.780386]},
            "properties": {
                "name": ["Pic Saint-Loup"],
                "toponym": "Pic Saint-Loup",
                "category": ["pic"],
                "city": ["Valflaunès"],
                "depcode": ["34"],
            },
        },
        {
            "geometry": {"type": "Point", "coordinates": [3.854622, 43.639853]},
            "properties": {
                "name": "Avenue du Pic Saint Loup",
                "type": "street",
                "city": "Montpellier",
                "citycode": "34172",
            },
        },
    ],
}


class Service:
    """Keeps the requests; :meth:`answer` answers the first one waiting."""

    def __init__(self):
        self.waiting = []

    def __call__(self, url, done):
        self.waiting.append((url, done))

    def answer(self, data=None, error=""):
        _url, done = self.waiting.pop(0)
        done(None if data is None else json.dumps(data).encode(), error)


@pytest.fixture
def service():
    return Service()


@pytest.fixture
def dialog(qgis_app, service):
    shown = PlaceDialog((CENTRE, MISSION), fetch=service)
    yield shown
    destroy(shown)


def _names(dialog):
    tree = dialog.list
    return [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]


def test_search_on_demand_only(dialog, service):
    dialog.search_edit.setText("pi")
    assert not dialog.search_button.isEnabled()
    dialog.search_edit.setText("pic saint loup")
    assert dialog.search_button.isEnabled() and not service.waiting
    assert not dialog.buttons[CENTRE].isEnabled()
    dialog._enter()  # Return: the search
    assert len(service.waiting) == 1 and "q=pic+saint+loup" in service.waiting[0][0]
    service.answer(ANSWER)
    assert _names(dialog) == ["Pic Saint-Loup", "Avenue du Pic Saint Loup"]
    details = [dialog.list.topLevelItem(i).data(0, SUBTITLE_ROLE) for i in range(2)]
    assert details == ["pic · Valflaunès (34)", "street · Montpellier (34)"]
    dialog.list.setCurrentItem(dialog.list.topLevelItem(1))
    dialog.buttons[MISSION].click()
    action, place = dialog.chosen
    assert action == MISSION and place.city == "Montpellier"


def test_coordinates_without_network(dialog, service):
    dialog.search_edit.setText("43.780386, 3.813085")
    assert not dialog.search_button.isEnabled()
    assert _names(dialog) == ["43.78039° N, 3.81309° E"]
    dialog._enter()  # Return: the first button
    action, place = dialog.chosen
    assert action == CENTRE and not service.waiting
    assert (place.lon, place.lat) == pytest.approx((3.813085, 43.780386))
    # Lambert-93: the values of the service for this street.
    dialog.search_edit.setText("768977.78 6282685.3")
    place = dialog.place()
    assert (place.lon, place.lat) == pytest.approx((3.854622, 43.639853), abs=1e-4)


def test_late_answers_and_errors(dialog, service):
    dialog.search_edit.setText("pic saint loup")
    dialog.search()
    dialog.search_edit.setText("montpellier")  # typed while waiting
    service.answer(ANSWER)
    assert _names(dialog) == []
    dialog.search()
    service.answer(error="Host not found")
    assert "Host not found" in dialog.status_label.text()
    assert dialog.search_button.isEnabled()
    dialog.search()
    service.answer({"code": 400, "detail": ["q: bad"]})
    assert "q: bad" in dialog.status_label.text()
    dialog.search()
    service.answer({"features": []})
    assert dialog.status_label.text() == "Nothing found."
    # A short link holds no coordinates, and is not sent as an address.
    dialog.search_edit.setText("https://maps.app.goo.gl/abcd")
    assert not dialog.search() and not service.waiting
    assert "short link" in dialog.status_label.text()
    # Closed while waiting.
    dialog.search_edit.setText("pic saint loup")
    dialog.search()
    dialog.reject()
    service.answer(ANSWER)
    assert _names(dialog) == [] and dialog.chosen is None


def test_centre_the_map(qgis_app):
    canvas = QgsMapCanvas()
    canvas.resize(400, 300)
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
    try:
        assert place_dialog.centre_map(canvas, PIC)
        centre = canvas.center()
        assert (centre.x(), centre.y()) == pytest.approx((765481, 6298263), abs=300)
        assert canvas.scale() == pytest.approx(PIC.scale, rel=0.05)
        assert not place_dialog.centre_map(None, PIC)
    finally:
        destroy(canvas)


@pytest.fixture
def plugin(iface, personal_root, monkeypatch):
    running = TelepiloteFrPlugin(iface)
    running.initGui()
    running.offered = []
    running.answer = None

    def ask(actions, parent=None, fetch=None):
        running.offered.append(tuple(actions))
        return running.answer and (running.answer, PIC)

    monkeypatch.setattr(place_dialog, "ask_place", ask)
    yield running
    running.unload()
    QgsProject.instance().clear()


def test_from_the_menu(plugin):
    entry, dock = plugin.main_menu.go_to, plugin.dock
    assert entry in plugin.main_menu.entries
    point = plugin.zone_page.picker.points.point
    dock.show_page(plugin.layers_page)
    entry.trigger()  # given up
    plugin.answer = CENTRE
    entry.trigger()
    assert plugin.offered == [(CENTRE, MISSION, ZONE)] * 2
    assert point() is None and dock.tabs.currentWidget() is plugin.layers_page
    plugin.answer = MISSION
    entry.trigger()
    assert point() == (PIC.lon, PIC.lat) and plugin.zone_page.picker.is_point
    assert dock.tabs.currentWidget() is plugin.zone_page
    plugin.answer = ZONE
    entry.trigger()
    zones = plugin.zones_page
    assert dock.tabs.currentWidget() is zones
    assert zones._canvas.mapTool() is zones._draw_tool
    # The zone drawn is offered under the name of the place.
    named = []
    zones.create = lambda *args, name="": named.append(name)
    zones._drawn([(3.8, 43.7), (3.9, 43.7), (3.9, 43.8)])
    zones.start_drawing()
    zones._drawn([(3.8, 43.7), (3.9, 43.7), (3.9, 43.8)])
    assert named == ["Pic Saint-Loup", ""]


@pytest.mark.parametrize("way", ["centre", "mission", "menu zone", "point", "zone"])
def test_empty_project_opens_on_the_base_map(plugin, way):
    from qgis.PyQt.QtCore import QCoreApplication

    plugin.layers_page._factory = lambda source, _folder: (
        QgsVectorLayer("Polygon?crs=EPSG:3857", source.id, "memory"),
        None,
    )
    plugin.layers_page.set_checked(["osm", "zicad"])
    project, canvas = QgsProject.instance(), plugin.iface.mapCanvas()
    plugin.answer, action = {
        "centre": (CENTRE, plugin.main_menu.go_to.trigger),
        "mission": (MISSION, plugin.main_menu.go_to.trigger),
        "menu zone": (ZONE, plugin.main_menu.go_to.trigger),
        "point": (USE, plugin.zone_page.picker.points.address_button.click),
        "zone": (ZONE, plugin.zones_page.place_action.trigger),
    }[way]
    for _ in range(2):  # the second time, the map is already there
        action()
        for _ in range(5):
            QCoreApplication.processEvents()
        names = [layer.name() for layer in project.mapLayers().values()]
        assert names == ["osm"]
        assert project.crs().authid() == "EPSG:2154"
        centre = canvas.center()
        assert (centre.x(), centre.y()) == pytest.approx((765481, 6298263), abs=300)
        assert canvas.scale() == pytest.approx(PIC.scale, rel=0.05)
    plugin.zones_page._tool_done()


def test_from_the_tabs(plugin):
    points = plugin.zone_page.picker.points
    plugin.answer = CENTRE
    points.address_button.click()
    assert plugin.offered == [(USE, CENTRE)] and points.point() is None
    plugin.answer = USE
    points.address_button.click()
    assert points.point() == (PIC.lon, PIC.lat)
    zones = plugin.zones_page
    plugin.answer = ZONE
    zones.place_action.trigger()
    assert plugin.offered[-1] == (ZONE,)
    assert zones._canvas.mapTool() is zones._draw_tool
    zones._tool_done()
