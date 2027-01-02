# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The panel, its placement next to FlyPath, menus and toolbar."""

from qgis.core import QgsProject, QgsSettings
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QApplication, QDockWidget

from Telepilot_FR import api
from Telepilot_FR.__about__ import __title__
from Telepilot_FR.core import exclusion
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.mission import Mission, Place
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.gui import style
from Telepilot_FR.Telepilot_FR_main import (
    FLYPATH_DOCK,
    KEY_DOCK_PLACED,
    TelepiloteFrPlugin,
)
from Telepilot_FR.toolbelt import preferences, shared_toolbar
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


def test_the_button_brings_the_panel_to_the_front(iface):
    """Behind the tab of FlyPath, hidden, or already in front."""
    iface.window.show()
    flypath = _flypath_dock(iface)
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    dock, action = plugin.dock, plugin.action_show
    try:
        flypath.raise_()
        QApplication.processEvents()
        assert not dock.isHidden() and not dock.isUserVisible()
        assert not action.isChecked()
        action.trigger()
        QApplication.processEvents()
        assert dock.isUserVisible() and action.isChecked()
        # In front: hidden; then in front again, not behind FlyPath.
        action.trigger()
        QApplication.processEvents()
        assert dock.isHidden() and not action.isChecked()
        action.trigger()
        QApplication.processEvents()
        assert dock.isUserVisible() and action.isChecked()
        # Another tab raised by the user: the button follows, nothing closes.
        flypath.raise_()
        QApplication.processEvents()
        assert not action.isChecked() and not dock.isHidden()
    finally:
        plugin.unload()
        iface.window.hide()


def test_each_section_has_its_icon(iface):
    """Mission and Team; they all fit in the panel at its narrowest."""
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    try:
        drawn = []
        narrowest = plugin.dock.minimumSizeHint().width()
        for sections in (plugin.zone_page.sections, plugin.drones_tab.sections):
            for index in range(sections.count()):
                picture = sections.tabIcon(index).pixmap(16, 16).toImage()
                assert not picture.isNull(), sections.tabText(index)
                drawn.append(picture)
            assert sections.tabBar().sizeHint().width() < narrowest
        assert len(drawn) == 7
        assert all(a != b for i, a in enumerate(drawn) for b in drawn[:i])
    finally:
        plugin.unload()


def test_tabs_of_a_narrow_panel(iface, personal_root):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    tabs = plugin.dock.tabs
    names = ["Layers", "Flight zones", "Mission", "Team"]

    def shown():
        return (
            [tabs.tabText(i) for i in range(4)],
            [not tabs.tabIcon(i).isNull() for i in range(4)],
        )

    try:
        tabs.resize(900, 600)
        tabs.arrange()
        assert shown() == (names, [True] * 4)
        # Just enough, then one pixel less.
        corner = tabs.cornerWidget().sizeHint().width()
        enough = tabs.tabBar().sizeHint().width() + corner
        tabs.resize(enough, 600)
        tabs.arrange()
        assert shown() == (names, [True] * 4)
        tabs.resize(enough - 1, 600)
        tabs.arrange()
        # By default, all the same: Qt adds arrows to scroll.
        assert shown() == (names, [True] * 4)
        assert tabs.usesScrollButtons()
        # The other choices of the settings.
        preferences.set_narrow_tabs(preferences.NARROW_NAMES)
        plugin._settings_applied()
        assert shown() == (names, [False] * 4)
        preferences.set_narrow_tabs(preferences.NARROW_CURRENT)
        plugin._settings_applied()
        assert shown() == (["Layers", "", "", ""], [True] * 4)
        plugin.dock.show_page(plugin.zones_page)
        assert shown() == (["", "Flight zones", "", ""], [True] * 4)
        preferences.set_narrow_tabs(preferences.NARROW_ICONS)
        plugin._settings_applied()
        assert shown() == ([""] * 4, [True] * 4)
        assert tabs.tabToolTip(2).startswith("Mission\n")
        assert tabs.tabBar().accessibleTabName(2) == "Mission"
        # A tab renamed while its name is hidden.
        plugin.dock.set_page_title(plugin.zone_page, "Missions")
        assert shown() == ([""] * 4, [True] * 4)
        tabs.resize(900, 600)
        tabs.arrange()
        assert shown()[0][2] == "Missions"
        assert not tabs.tabToolTip(2).startswith("Mission")
    finally:
        plugin.unload()


def test_menu_toolbar_and_unload(iface):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    submenu = next(a for a in iface.plugins_menu.actions() if a.text() == __title__)
    assert not submenu.icon().isNull()
    assert [a.text() for a in submenu.menu().actions()] == [
        __title__,
        "Layers",
        "",
        "New mission",
        "Open a mission",
        "New flight zone",
        "Record a flight…",
        "To do…",
        "",
        "Go to a place…",
        "",
        "Settings…",
        "Help",
        "First steps…",
        "About Télépilote FR…",
    ]
    bar = shared_toolbar.find_toolbar(iface)
    assert bar.actions() == [plugin.action_show]
    plugin.unload()
    # The last button gone, the shared toolbar goes too.
    assert shared_toolbar.find_toolbar(iface) is None
    assert submenu.menu().actions() == []
    assert iface.shortcut_actions == []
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
        # Two lines at most, whole in the tooltip.
        vines.max_height_m = 40.0
        mission.show_exclusion()
        assert mission.exclusion_label.text().count("<br>") == 1
        assert 'href="take"' not in mission.exclusion_label.text()
        mission.header.category_combo.setCurrentIndex(
            mission.header.category_combo.findData("A3")
        )
        mission.header.drone_combo.setCurrentIndex(0)
        mission.show_exclusion()
        text = mission.exclusion_label.text()
        assert text.count("<br>") == 1 and "another category" in text
        assert "Computed for the category A2, not A3" in (
            mission.exclusion_label.toolTip()
        )
        # The mission flies as the exclusion was computed.
        mission.exclusion_label.linkActivated.emit("take")
        assert mission.header.category() == "A2"
        assert mission.header.drone().id == card.id
        assert 'href="take"' not in mission.exclusion_label.text()
        vines.max_height_m = 120.0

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


def test_a_mission_for_the_team_takes_its_zone_and_drone(
    iface, personal_root, tmp_path, monkeypatch
):
    """Saved in a team library: the zone and the drone are offered to it, and
    the tab goes on with the cards of the team."""
    (tmp_path / "team").mkdir()
    team = Library("Team", tmp_path / "team")
    personal = preferences.personal_library()
    monkeypatch.setattr(preferences, "libraries", lambda: [personal, team])
    card = Drone(name="Neo", class_mark="C2")
    personal.drone_store().save(card)
    square = [(3.87, 43.61), (3.88, 43.61), (3.88, 43.62), (3.87, 43.62)]
    vines = FlightZone(name="Vines", outline=square)
    personal.zone_store().save(vines)
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    zones_tab, mission = plugin.zones_page, plugin.zone_page
    questions = []
    answers = [False, True]
    missions = mission.missions
    missions._ask = lambda _title, text: questions.append(text) or answers.pop(0)
    missions._run_dialog = lambda m, libs, _default: (m.name, "", libs[-1])
    try:
        zones_tab.reload_libraries()
        mission.header.refresh(card.id)
        mission.header.category_combo.setCurrentIndex(
            mission.header.category_combo.findData("A3")
        )
        mission.header._category_picked()
        mission.picker.set_zone(vines)
        # Refused: the mission is saved all the same, as it is.
        path = missions.save()
        assert path.parent == team.missions_dir
        assert "flight zone Vines" in questions[0] and "drone Neo" in questions[0]
        assert missions.current.place.zone_id == vines.id
        assert not team.zones_dir.exists()
        # Not asked again for the same choices.
        mission.header.day_edit.setDate(mission.header.day_edit.date().addDays(1))
        assert missions.save() is not None and len(questions) == 1

        missions.new()
        assert missions.save() is not None and len(questions) == 2
        zone, drone = mission.picker.zone(), mission.header.drone()
        assert zone.path.parent == team.zones_dir and zone.copy_of == vines.id
        assert drone.path.parent == team.drones_dir and drone.copy_of == card.id
        saved = missions.current
        assert (saved.place.zone_id, saved.drone_id) == (zone.id, drone.id)
        assert mission.header.category() == "A3" and not missions.is_changed()
        # Both have the same name: the lists tell their library.
        combo = mission.picker.zone_combo
        assert [combo.itemText(i) for i in range(combo.count())] == [
            "Vines – Personal",
            "Vines – Team",
        ]
        assert mission.header.drone_combo.currentText() == "Neo – Team (C2)"
        assert mission.picker.place_name() == "Vines"
        # The copy is drawn in place of the zone, and both are listed.
        assert preferences.hidden_zones() == {vines.id}
        assert len(zones_tab.zones()) == 2
        assert len(plugin.drones_page.drones()) == 2

        # The library has them now: another mission takes them, unasked.
        missions.new()
        mission.picker.set_zone(vines)
        assert missions.save() is not None and len(questions) == 2
        assert missions.current.place.zone_id == zone.id
        # A copy from the personal library is pointed at the team's cards too.
        missions._run_dialog = lambda m, libs, _default: (m.name, "", libs[0])
        missions.new()
        mission.picker.set_zone(vines)
        mission.header.refresh(card.id)
        assert missions.save().parent == personal.missions_dir
        assert missions.current.place.zone_id == vines.id
        missions._choose_library = lambda libraries: libraries[0]
        copied = team.mission_store().load(missions.copy_to_library())
        assert (copied.place.zone_id, copied.drone_id) == (zone.id, drone.id)
        assert mission.picker.zone().id == vines.id  # the one open is the same
        assert len(questions) == 2
    finally:
        plugin.unload()
        preferences.set_hidden_zones(())
        QgsProject.instance().clear()


def test_what_other_plugins_ask_of_the_panel(iface, personal_root):
    """Pages shown, and data kept with a drone (api version 9)."""
    library = preferences.personal_library()
    card = Drone(name="Neo")
    library.drone_store().save(card)
    square = [(3.87, 43.61), (3.88, 43.61), (3.88, 43.62)]
    zone = FlightZone(name="Vines", outline=square, copy_of="first")
    library.zone_store().save(zone)
    assert not api.save_drone_data("x", card.id, 1)  # not loaded
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    try:
        plugin.zones_page.reload_libraries()
        heard = []
        api.events().dronesChanged.connect(lambda: heard.append(1))
        assert api.save_drone_data("x", card.id, {"model": "M4E"})
        assert api.find_drone(card.id)[0].plugins == {"x": {"model": "M4E"}}
        assert api.save_drone_data("x", card.id, {"model": "M4E"}) and len(heard) == 1
        assert api.save_drone_data("x", card.id, None)
        assert api.find_drone(card.id)[0].plugins == {}
        assert not api.save_drone_data("x", "unknown", 1)

        api.show_mission("profile")
        assert plugin.dock.tabs.currentWidget() is plugin.zone_page
        assert plugin.zone_page.sections.tabText(2) == "Profile"
        assert plugin.zone_page.sections.currentIndex() == 2
        asked = []
        plugin.zones_page._edit_exclusion = lambda z: asked.append(z.name)
        assert api.show_zone("first") and asked == []  # its copy
        assert plugin.dock.tabs.currentWidget() is plugin.zones_page
        assert api.show_zone(zone.id, exclusion=True) and asked == ["Vines"]
        assert not api.show_zone("unknown")
    finally:
        plugin.unload()
        QgsProject.instance().clear()


def test_the_tabs_agree_when_qgis_starts(iface, personal_root):
    """One zone only left ticked: the Mission tab starts on it, with the drone
    and the category of its exclusion; nothing is added to the map."""
    library = preferences.personal_library()
    card = Drone(name="Neo")
    library.drone_store().save(card)
    library.drone_store().save(Drone(name="Air"))
    square = [(3.87, 43.61), (3.88, 43.61), (3.88, 43.62), (3.87, 43.62)]
    vines = FlightZone(name="Vines", outline=square, category="A3")
    vines.exclusion = exclusion.plan("A2", card, 50.0)
    pond = FlightZone(name="Pond", outline=square, category="A3")
    for zone in (vines, pond):
        library.zone_store().save(zone)
    project = QgsProject.instance()
    # Both ticked: nothing to choose between them.
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    assert plugin.zone_page.picker.zone() is None
    plugin.unload()
    preferences.set_hidden_zones({pond.id})
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    try:
        mission = plugin.zone_page
        assert mission.picker.zone().id == vines.id
        assert mission.header.drone().id == card.id
        assert mission.header.category() == "A2"
        assert 'href="exclusion"' in mission.exclusion_label.text()
        assert not project.mapLayers()
        assert preferences.hidden_zones() == {pond.id}
    finally:
        plugin.unload()


def test_icon_before_the_title_of_the_panel(iface, personal_root):
    """The icon is painted in the title bar of Qt, which stays as it is."""
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    dock = plugin.dock
    try:
        iface.window.resize(900, 600)
        iface.window.show()
        QApplication.processEvents()
        area, title = dock.icon_area(), dock.title_area()
        assert not area.isEmpty() and title.contains(area)
        assert area.bottom() < dock.widget().y()  # above the tabs
        assert dock.titleBarWidget() is None

        def picture():
            shown = dock.grab().toImage()
            return shown.copy(title)

        with_icon = picture()
        icon = dock.windowIcon()
        # Without the icon, the bar of Qt alone.
        dock.setWindowIcon(QIcon())
        assert dock.icon_area().isEmpty()
        assert picture() != with_icon
        dock.setWindowIcon(icon)
        assert picture() == with_icon
    finally:
        iface.window.hide()
        plugin.unload()
