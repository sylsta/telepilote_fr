# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The To do window, its button, and what its lines open."""

from datetime import date, timedelta

import pytest
from qgis.PyQt.QtWidgets import QApplication

from Telepilot_FR.core import todo
from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.mission import ZONE, Mission, Place
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.core.zone import FlightZone, ProcedureState
from Telepilot_FR.gui.list_view import SUBTITLE_ROLE
from Telepilot_FR.gui.todo_list import TASK_ROLE
from Telepilot_FR.Telepilot_FR_main import TelepiloteFrPlugin
from Telepilot_FR.toolbelt import preferences

TODAY = date.today()


def _in(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


@pytest.fixture
def team(personal_root):
    """A library with something to do in each tab."""
    library = preferences.personal_library()
    outline = [(3.87, 43.61), (3.88, 43.61), (3.88, 43.62), (3.87, 43.62)]
    zone = FlightZone(
        name="Vines", outline=outline, procedures=[ProcedureState("other", "Owner")]
    )
    library.zone_store().save(zone)
    place = Place(ZONE, 3.875, 43.615, (3.87, 43.61, 3.88, 43.62), zone.id, zone.name)
    library.mission_store().save(Mission(name="Orthophoto", day=_in(3), place=place))
    library.mission_store().save(Mission(name="Flown", day=_in(-2), place=place))
    library.pilot_store().save(
        Pilot(name="Alice", certificates=[Deadline("open_a2", until=_in(40))])
    )
    library.drone_store().save(
        Drone(name="Mavic", deadlines=[Deadline("insurance", until=_in(-5))])
    )
    return library


def _lines(dialog):
    tree = dialog.list
    return [
        (tree.topLevelItem(i).text(0), tree.topLevelItem(i).data(0, SUBTITLE_ROLE))
        for i in range(tree.topLevelItemCount())
    ]


def _click(dialog, text):
    tree = dialog.list
    for index in range(tree.topLevelItemCount()):
        item = tree.topLevelItem(index)
        if text in item.text(0):
            tree.setCurrentItem(item)
            tree.itemClicked.emit(item, 0)
            for _ in range(3):
                QApplication.processEvents()
            return
    raise AssertionError(text)


def test_the_list_and_what_it_opens(iface, team, monkeypatch):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    try:
        listing = plugin.todo
        assert listing.button.count == 4 and listing.button.late
        assert "2 late, 2 this week" in listing.button.toolTip()
        assert listing.dialog is None  # nothing opens by itself
        plugin.main_menu.todo.trigger()
        dialog = listing.dialog
        lines = _lines(dialog)
        assert [title for title, _text in lines] == [
            "Late",
            "Liability insurance – Mavic",
            "Debrief: Flown",
            "This week",
            "Other procedure (Owner) – Vines",
            "Check: Orthophoto",
            "Later",
            "OPEN A2 (BAPD) – Alice",
        ]
        assert "never checked" in lines[5][1] and "flight on" in lines[5][1]
        assert "no flight logged" in lines[2][1]
        # The title of a group opens nothing.
        dialog.list.setCurrentItem(dialog.list.topLevelItem(0))
        assert dialog.list.topLevelItem(0).data(0, TASK_ROLE) is None
        assert dialog.current_task() is None and not dialog.open_button.isEnabled()

        # Each line opens what it is about.
        dock = plugin.dock
        _click(dialog, "Mavic")
        assert dock.tabs.currentWidget() is plugin.drones_tab
        assert plugin.drones_tab.sections.currentWidget() is plugin.drones_page
        _click(dialog, "Alice")
        assert plugin.drones_tab.sections.currentWidget() is plugin.drones_tab.pilots
        assert plugin.drones_tab.pilots.selected_pilot().name == "Alice"
        _click(dialog, "Orthophoto")
        assert dock.tabs.currentWidget() is plugin.zone_page
        assert plugin.zone_page.missions.current.name == "Orthophoto"
        edited = []
        monkeypatch.setattr(
            plugin.zones_page, "edit_procedures", lambda: edited.append(True)
        )
        _click(dialog, "Owner")
        assert edited and plugin.zones_page.selected_zone().name == "Vines"

        # Done in the panel: the list follows, still open.
        zone = plugin.zones_page.selected_zone().copy()
        zone.procedures[0].status = "obtained"
        team.zone_store().save(zone)
        plugin.zones_page.refresh()
        plugin.zone_page.missions.record_checks("clear", _in(3))
        listing.refresh()
        assert listing.button.count == 2
        assert not any("Owner" in title for title, _text in _lines(dialog))
    finally:
        plugin.unload()


def test_nothing_to_do(iface, personal_root):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    try:
        assert plugin.todo.button.count == 0 and plugin.todo.tasks == []
        plugin.todo.show()
        dialog = plugin.todo.dialog
        assert dialog.empty_label.isVisibleTo(dialog)
        assert not dialog.list.isVisibleTo(dialog)
        # The UAS zones imported are over.
        plugin.todo.tasks = todo.collect(TODAY, sia_date=TODAY - timedelta(days=40))
        dialog.show_tasks(plugin.todo.tasks, TODAY)
        assert "UAS zones" in _lines(dialog)[1][0]
        _click(dialog, "UAS zones")
        assert plugin.dock.tabs.currentWidget() is plugin.layers_page
    finally:
        plugin.unload()
