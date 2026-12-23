# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The panel, its placement next to FlyPath, menus and toolbar."""

from qgis.core import QgsProject, QgsSettings
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QDockWidget

from Telepilot_FR.__about__ import __title__
from Telepilot_FR.core import exclusion
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.mission import Mission, Place
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.gui import style
from Telepilot_FR.Telepilot_FR_main import (
    FLYPATH_DOCK,
    KEY_DOCK_PLACED,
    TelepiloteFrPlugin,
)
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum


def _flypath_dock(iface):
    """A dock standing for FlyPath's (same object name)."""
    dock = QDockWidget("FlyPath", iface.window)
    dock.setObjectName(FLYPATH_DOCK)
    iface.window.addDockWidget(qenum(Qt, "DockWidgetArea.RightDockWidgetArea"), dock)
    return dock


def test_without_flypath_the_panel_goes_right(iface):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    right = qenum(Qt, "DockWidgetArea.RightDockWidgetArea")
    assert iface.window.dockWidgetArea(plugin.dock) == right
    assert not QgsSettings().value(KEY_DOCK_PLACED, False, type=bool)
    assert [plugin.dock.tabs.tabText(i) for i in range(plugin.dock.tabs.count())] == [
        "Layers",
        "Flight zones",
        "Mission",
        "Team",
    ]
    # Help, About and Settings: buttons at the end of the tab bar.
    assert plugin.dock.tabs.cornerWidget() is plugin.dock.corner
    assert plugin.help_button.menu().actions() == [
        plugin.action_help,
        plugin.action_first_steps,
        plugin.action_about,
    ]
    submenu = next(
        a.menu() for a in iface.plugins_menu.actions() if a.menu() is not None
    )
    assert plugin.action_about in submenu.actions()
    assert plugin.dock.tabs.currentWidget() is plugin.layers_page
    plugin.unload()


def test_new_drone_and_pilot_from_the_mission(iface, personal_root):
    """The forms of the Team tab, then the new ones chosen; titles follow."""
    library = preferences.personal_library()
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    header, team = plugin.zone_page.header, plugin.drones_tab
    try:

        def drone(name="Neo"):
            card = Drone(name=name)
            library.drone_store().save(card)
            team.inventory._changed(card.path)
            return card

        def pilot(name="Carol"):
            path = library.pilot_store().save(Pilot(name=name))
            team.pilots.refresh(path)
            return path

        team.inventory.new_drone, team.pilots.new_pilot = drone, pilot
        header.newDroneRequested.emit()
        header.newPilotRequested.emit()
        assert header.drone().name == "Neo" and header.pilot_name() == "Carol"
        assert plugin.dock.tabs.currentWidget() is plugin.layers_page
        assert [team.sections.tabText(i) for i in (0, 1)] == ["Pilot", "Drone"]
        drone("Mini")
        pilot("Dan")
        assert [team.sections.tabText(i) for i in (0, 1)] == ["Pilots", "Drones"]
        # Cancelled: the choice stays.
        team.pilots.new_pilot = lambda: None
        header.newPilotRequested.emit()
        assert header.pilot_name() == "Carol"
        # The tab of the missions.
        index = plugin.dock.tabs.indexOf(plugin.zone_page)
        for name, title in (("One", "Mission"), ("Two", "Missions")):
            library.mission_store().save(Mission(name=name))
            plugin.zone_page.missions.refresh()
            assert plugin.dock.tabs.tabText(index) == title
    finally:
        plugin.unload()


def test_each_tab_and_section_says_what_it_does(iface, personal_root):
    """First in its layout, short enough for two lines of a narrow panel."""
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    try:
        mission, team = plugin.zone_page, plugin.drones_tab
        for page in (
            plugin.zones_page,
            mission,
            mission.checks,
            mission.wind,
            mission.profile,
            mission.field,
            team,
            team.pilots,
            team.inventory,
            team.log,
        ):
            label = page.layout().itemAt(0).widget()
            assert label is not None and label.objectName() == style.INTRO, page
            assert 0 < len(label.text()) <= 100, label.text()
    finally:
        plugin.unload()


def test_with_flypath_the_panel_is_tabified_once(iface):
    flypath = _flypath_dock(iface)
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    assert plugin.dock in iface.window.tabifiedDockWidgets(flypath)
    assert QgsSettings().value(KEY_DOCK_PLACED, False, type=bool)
    # The user moves the panel away: it is never placed again.
    left = qenum(Qt, "DockWidgetArea.LeftDockWidgetArea")
    iface.window.addDockWidget(left, plugin.dock)
    iface.initializationCompleted.emit()
    assert iface.window.dockWidgetArea(plugin.dock) == left
    plugin.unload()


def test_flypath_loaded_after_us(iface):
    """QGIS may load FlyPath after Télépilote FR: placed when all are loaded."""
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    flypath = _flypath_dock(iface)
    iface.initializationCompleted.emit()
    assert plugin.dock in iface.window.tabifiedDockWidgets(flypath)
    plugin.unload()


def test_menu_toolbar_and_unload(iface):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    submenu = next(a for a in iface.plugins_menu.actions() if a.text() == __title__)
    assert not submenu.icon().isNull()
    assert [a.text() for a in submenu.menu().actions()] == [
        __title__,
        "Settings…",
        "Help",
        "First steps…",
        "About Télépilote FR…",
    ]
    assert plugin.action_show in iface.toolbar_actions
    plugin.unload()
    assert iface.toolbar_actions == []
    assert submenu.menu().actions() == []
    assert plugin.dock is None


def test_the_mission_follows_the_only_ticked_zone(iface, personal_root):
    """One box left ticked: place, drone and category of the mission; a saved
    mission is left as it is."""
    library = preferences.personal_library()
    card = Drone(name="Neo")
    library.drone_store().save(card)
    square = [(3.87, 43.61), (3.88, 43.61), (3.88, 43.62), (3.87, 43.62)]
    vines = FlightZone(name="Vines", outline=square, category="A3")
    vines.exclusion = exclusion.plan("A2", card, 50.0)
    pond = FlightZone(name="Pond", outline=square, category="A3")
    for zone in (vines, pond):
        library.zone_store().save(zone)
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    zones_tab, mission = plugin.zones_page, plugin.zone_page
    try:
        zones_tab.reload_libraries()
        boxes = {zone.name: item for item, zone in zones_tab._items()}
        boxes["Pond"].setCheckState(0, qenum(Qt, "CheckState.Unchecked"))
        assert mission.picker.zone().id == vines.id
        assert mission.header.drone().id == card.id
        assert mission.header.category() == "A2"
        # The line of the exclusion, and a flight that differs from it.
        lines = mission.exclusion_lines(mission.picker.zone())
        assert not any("not A3" in line for line in lines)
        vines.max_height_m = 120.0
        assert any("height limit" in x for x in mission.exclusion_lines(vines))
        assert 'href="exclusion"' in mission.exclusion_label.text()

        # The missions of a zone are listed under it, and open from there.
        saved = Mission(name="Over <the> vines", place=Place("zone", zone_id=vines.id))
        library.mission_store().save(saved)
        mission.missions.refresh()
        assert zones_tab.select_zone(vines.id)
        assert "Over &lt;the&gt; vines" in zones_tab.missions_label.text()
        zones_tab.missionRequested.emit(saved.id)
        assert mission.missions.current.id == saved.id
        mission.missions.current = None

        # A saved mission keeps its place (the list was read again).
        boxes = {zone.name: item for item, zone in zones_tab._items()}
        mission.missions.current = Mission(name="Saved")
        boxes["Pond"].setCheckState(0, qenum(Qt, "CheckState.Checked"))
        boxes["Vines"].setCheckState(0, qenum(Qt, "CheckState.Unchecked"))
        assert mission.picker.zone().id == vines.id
        assert "not changed" in zones_tab.status_label.text()
    finally:
        plugin.unload()
        QgsProject.instance().clear()  # the layers of the zones
