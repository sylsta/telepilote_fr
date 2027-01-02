# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The entries of the plugin menu and the arrow of the toolbar button."""

from datetime import date, timedelta

import pytest
from qgis.PyQt.QtWidgets import QToolButton

from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.mission import Mission
from Telepilot_FR.gui import main_menu, messages
from Telepilot_FR.Telepilot_FR_main import TelepiloteFrPlugin
from Telepilot_FR.toolbelt import preferences, shared_toolbar


def _day(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


@pytest.fixture
def plugin(iface):
    library = preferences.personal_library()
    store = library.mission_store()
    for name, offset in (
        ("Later", 9),
        ("Soon & sunny", 1),
        ("Yesterday", -1),
        ("Flown", -2),
        ("Old", -60),
    ):
        mission = Mission(name=name, day=_day(offset))
        store.save(mission)
        if name == "Flown":
            flight = Flight(name="F", start=_day(-2), mission_id=mission.id)
            library.flight_store().add(flight)
    running = TelepiloteFrPlugin(iface)
    running.initGui()
    yield running
    running.unload()


def _texts(menu) -> list[str]:
    return [a.text() for a in menu.actions()]


def _entry(menu, text: str):
    return next(a for a in menu.actions() if text in a.text())


def test_missions_to_come_then_to_debrief(plugin):
    menu = plugin.main_menu.missions_menu
    menu.aboutToShow.emit()
    assert _texts(menu) == [
        "To come",
        f"{messages.day_text(_day(1))} – Soon && sunny",
        f"{messages.day_text(_day(9))} – Later",
        "To debrief",
        f"{messages.day_text(_day(-1))} – Yesterday",
        "",
        "All missions…",
    ]


def test_open_a_mission_then_a_new_one(plugin):
    missions = plugin.zone_page.missions
    menu = plugin.main_menu.button_menu
    plugin.dock.show_page(plugin.layers_page)
    _entry(menu, "Later").trigger()
    assert missions.current.name == "Later"
    assert plugin.dock.tabs.currentWidget() is plugin.zone_page
    # The one open is ticked the next time.
    menu.aboutToShow.emit()
    assert [a.text()[-5:] for a in menu.actions() if a.isChecked()] == ["Later"]
    _entry(menu, "New mission").trigger()
    assert missions.current is None


def test_new_mission_kept_back_by_unsaved_changes(plugin, monkeypatch):
    """The question about the changes is asked; not saved, nothing moves."""
    missions = plugin.zone_page.missions
    plugin.main_menu.open_mission(missions.listed()[0].id)
    plugin.dock.show_page(plugin.layers_page)
    monkeypatch.setattr(missions, "_leave", lambda: False)
    plugin.main_menu.new_mission.trigger()
    assert missions.current is not None
    assert plugin.dock.tabs.currentWidget() is plugin.layers_page


def test_many_missions_are_cut(plugin):
    store = preferences.personal_library().mission_store()
    for number in range(main_menu.MAX_MISSIONS + 3):
        store.save(Mission(name=f"M{number:02}", day=_day(20)))
    plugin.zone_page.missions.refresh()
    menu = plugin.main_menu.missions_menu
    menu.aboutToShow.emit()
    texts = _texts(menu)
    assert texts.index("To debrief") - 1 == main_menu.MAX_MISSIONS
    assert texts[-1] == "All missions…"


def test_entries_show_their_page_first(plugin, monkeypatch):
    seen = []

    def note(name):
        return lambda *_: seen.append((name, plugin.dock.tabs.currentWidget()))

    log = plugin.drones_tab.log
    monkeypatch.setattr(log, "new_flight", note("flight"))
    monkeypatch.setattr(plugin.layers_page, "import_sia", note("sia"))
    monkeypatch.setattr(plugin.zones_page, "start_drawing", note("draw"))
    monkeypatch.setattr(plugin.zones_page, "new_from_layer", note("layer"))
    menu = plugin.main_menu
    menu.record_flight.trigger()
    menu.import_sia.trigger()
    menu.zone_entries[0].trigger()
    menu.zone_entries[1].trigger()
    assert seen == [
        ("flight", plugin.drones_tab),
        ("sia", plugin.layers_page),
        ("draw", plugin.zones_page),
        ("layer", plugin.zones_page),
    ]
    # Not while an outline is being edited: the page says so.
    plugin.zones_page.new_button.setEnabled(False)
    menu.zone_entries[0].trigger()
    assert len(seen) == 4


def test_arrow_of_the_button_and_icons(plugin, iface):
    bar = shared_toolbar.find_toolbar(iface)
    button = bar.widgetForAction(plugin.action_show)
    assert isinstance(button, QToolButton)
    assert button.menu() is plugin.main_menu.button_menu
    for entry in plugin.main_menu.entries:
        assert entry is None or not entry.icon().isNull(), entry.text()
    names = [action.objectName() for action in iface.shortcut_actions]
    assert len(names) == len(set(names)) == 10
