# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Right click on the map and on a layer."""

import types
from datetime import date, timedelta

import pytest
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QDate
from qgis.PyQt.QtWidgets import QMenu

from Telepilot_FR.__about__ import __title__
from Telepilot_FR.core.mission import Mission, Place
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.Telepilot_FR_main import TelepiloteFrPlugin
from Telepilot_FR.toolbelt import preferences

SQUARE = [(3.87, 43.61), (3.88, 43.61), (3.88, 43.62), (3.87, 43.62)]
INSIDE = (3.875, 43.615)
OUTSIDE = (3.95, 43.7)


@pytest.fixture
def plugin(iface, monkeypatch):
    library = preferences.personal_library()
    library.zone_store().save(FlightZone(name="Vines & co", outline=SQUARE))
    library.mission_store().save(
        Mission(
            name="Saved",
            day=(date.today() + timedelta(days=5)).isoformat(),
            place=Place(kind="point", lon=3.9, lat=43.65),
        )
    )
    running = TelepiloteFrPlugin(iface)
    running.initGui()
    # No service is asked: what would start is noted.
    running.started = []
    page = running.zone_page
    monkeypatch.setattr(
        page.checks, "check", lambda: running.started.append("checks") or True
    )
    monkeypatch.setattr(
        page.wind, "refresh", lambda: running.started.append("wind") or True
    )
    yield running
    running.unload()


def _sub(plugin, lonlat) -> QMenu:
    plugin.test_menu = QMenu()  # kept: its submenu goes with it
    plugin.map_menu.fill(plugin.test_menu, *lonlat)
    (entry,) = plugin.test_menu.actions()
    assert entry.text() == __title__ and not entry.icon().isNull()
    return entry.menu()


def _texts(menu) -> list[str]:
    return [a.text() for a in menu.actions()]


def test_zone_offered_only_under_the_click(plugin):
    both = ["Check this point", "Weather forecast here"]
    assert _texts(_sub(plugin, OUTSIDE)) == both
    prepare = 'Prepare a mission on "Vines && co"'
    assert _texts(_sub(plugin, INSIDE)) == [*both, "", prepare]


def test_check_and_forecast_at_the_point(plugin):
    page = plugin.zone_page
    plugin.dock.show_page(plugin.layers_page)
    # The day chosen for the flight being prepared is kept.
    day = QDate.currentDate().addDays(3)
    page.header.day_edit.setDate(day)
    check, forecast = _sub(plugin, OUTSIDE).actions()
    check.trigger()
    assert page.picker.is_point
    assert page.picker.points.point() == pytest.approx(OUTSIDE)
    assert plugin.dock.tabs.currentWidget() is page
    assert page.sections.currentWidget() is page.checks
    forecast.trigger()
    assert page.SECTIONS[page.sections.currentIndex()] == "weather"
    assert plugin.started == ["checks", "wind"]
    assert page.header.day_edit.date() == day


def test_saved_mission_never_moved(plugin, monkeypatch):
    page = plugin.zone_page
    (saved,) = page.missions.listed()
    assert page.missions.open_by_id(saved.id)
    # Giving up the question about the changes: nothing moves.
    with monkeypatch.context() as patch:
        patch.setattr(page.missions, "_leave", lambda: False)
        _sub(plugin, OUTSIDE).actions()[0].trigger()
    assert page.missions.current is not None and plugin.started == []
    assert page.picker.points.point() == pytest.approx((3.9, 43.65))
    _sub(plugin, INSIDE).actions()[-1].trigger()
    assert page.missions.current is None
    assert page.picker.zone().name == "Vines & co"
    (again,) = preferences.personal_library().mission_store().list_items()
    assert (again.item.place.lon, again.item.place.lat) == (3.9, 43.65)


def test_signal_of_the_map(plugin, iface):
    """The place is read in the CRS of the map; none outside its domain."""
    canvas = iface.canvas
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
    menu = QMenu()
    lambert = QgsPointXY(770_000, 6_279_000)  # Montpellier
    plugin.map_menu._map_menu(menu, types.SimpleNamespace(mapPoint=lambda: lambert))
    assert len(menu.actions()) == 1
    lon, lat = plugin.map_menu._lonlat(lambert)
    assert 3.8 < lon < 4.0 and 43.5 < lat < 43.7
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem())
    plugin.map_menu._map_menu(menu, types.SimpleNamespace(mapPoint=lambda: lambert))
    assert len(menu.actions()) == 1


def test_layer_of_polygons_only(plugin, iface, monkeypatch):
    asked = []
    monkeypatch.setattr(
        plugin.zones_page, "new_from_layer", lambda: asked.append("layer")
    )
    project = QgsProject.instance()
    plots = QgsVectorLayer("Polygon?crs=EPSG:2154&field=name:string", "P", "memory")
    roads = QgsVectorLayer("LineString?crs=EPSG:2154", "R", "memory")
    project.addMapLayers([plots, roads])
    try:
        for layer, count in ((roads, 0), (plots, 2)):
            iface.tree_view.setCurrentLayer(layer)
            menu = QMenu()
            iface.tree_view.contextMenuAboutToShow.emit(menu)
            assert len(menu.actions()) == count, layer.name()
        menu.actions()[-1].trigger()
        assert asked == ["layer"]
        assert plugin.dock.tabs.currentWidget() is plugin.zones_page
    finally:
        project.removeMapLayers([plots.id(), roads.id()])
