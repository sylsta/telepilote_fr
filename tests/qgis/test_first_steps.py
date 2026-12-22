# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The First steps window and the line of the Mission tab."""

import shutil

import pytest

from Telepilot_FR import Telepilot_FR_main
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.library_info import create_info
from Telepilot_FR.core.nextcloud import SyncFolder
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.gui.first_steps import DRONE, LIBRARY, PILOT
from Telepilot_FR.Telepilot_FR_main import TelepiloteFrPlugin
from Telepilot_FR.toolbelt import preferences


@pytest.fixture
def start(iface, personal_root, monkeypatch):
    """Start the plugin with its panel in front (or not), QGIS being up."""
    # Not the Nextcloud of the computer running the tests.
    monkeypatch.setattr(Telepilot_FR_main, "read_sync_folders", lambda: [])
    plugins = []

    def _start(visible=True):
        plugin = TelepiloteFrPlugin(iface)
        plugin.initGui()
        plugins.append(plugin)
        monkeypatch.setattr(plugin.dock, "isUserVisible", lambda: visible)
        plugin._on_started()
        return plugin

    yield _start
    for plugin in plugins:
        if plugin.dock is not None:
            plugin.unload()


def _shown(plugin) -> bool:
    return plugin.first_steps is not None and plugin.first_steps.isVisible()


def _forms(plugin, library):
    """The forms of the Team tab, answered."""
    team = plugin.drones_tab

    def drone():
        card = Drone(name="Neo")
        library.drone_store().save(card)
        team.inventory._changed(card.path)
        return card

    def pilot():
        path = library.pilot_store().save(Pilot(name="Carol"))
        team.pilots.refresh(path)
        return path

    team.inventory.new_drone, team.pilots.new_pilot = drone, pilot


def _shared(tmp_path, name="Drones lab"):
    folder = tmp_path / "Nextcloud" / name
    folder.mkdir(parents=True)
    return folder, create_info(folder, name, "", "Marie")


def test_from_nothing_to_a_first_mission(start):
    plugin = start()
    _forms(plugin, preferences.personal_library())
    window, reminder = plugin.first_steps, plugin.zone_page.reminder
    assert _shown(plugin) and not window.isModal()
    assert [m.text() for m in window.marks] == ["✓", "2.", "3."]
    assert window.buttons[PILOT].isDefault()
    assert not reminder.isHidden() and "No drone and no remote" in reminder.label.text()
    assert window.close_button.text() == "Later" and window.mission_button.isHidden()

    window.buttons[PILOT].click()
    assert window.marks[PILOT].text() == "✓"
    assert window.states[PILOT].text() == "Carol"
    assert window.buttons[DRONE].isDefault()
    # One thing missing: its own button.
    assert reminder.button.text() == "Add a drone…"
    reminder.button.click()
    assert [m.text() for m in window.marks] == ["✓", "✓", "✓"]
    assert reminder.isHidden() and window.close_button.text() == "Close"
    # Both are chosen for the mission, which comes in front.
    header = plugin.zone_page.header
    assert header.drone().name == "Neo" and header.pilot_name() == "Carol"
    window.mission_button.click()
    assert not _shown(plugin)
    assert plugin.dock.tabs.currentWidget() is plugin.zone_page


def test_only_once_then_from_the_menu_and_the_line(start):
    plugin = start()
    plugin.first_steps.close_button.click()
    assert not _shown(plugin)
    again = start()
    assert again.first_steps is None  # not even built
    again.zone_page.reminder.button.click()
    assert _shown(again)
    again.first_steps.close()
    again.action_first_steps.trigger()
    assert _shown(again)


def test_it_waits_for_the_panel(start, monkeypatch):
    plugin = start(visible=False)
    assert plugin.first_steps is None and not preferences.first_steps_seen()
    monkeypatch.setattr(plugin.dock, "isUserVisible", lambda: True)
    plugin.dock.visibilityChanged.emit(True)
    assert _shown(plugin)


def test_it_does_not_open_during_the_start_of_qgis(iface, personal_root, monkeypatch):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    monkeypatch.setattr(plugin.dock, "isUserVisible", lambda: True)
    plugin.dock.visibilityChanged.emit(True)
    assert plugin.first_steps is None
    plugin.unload()


def test_drones_without_pilots_get_the_line_only(start, personal_root):
    """The state of who used a version without remote pilots."""
    preferences.personal_library().drone_store().save(Drone(name="Neo"))
    plugin = start()
    assert plugin.first_steps is None and preferences.first_steps_seen()
    assert plugin.zone_page.reminder.button.text() == "Add a pilot…"


def test_a_library_out_of_reach_opens_nothing(start, tmp_path):
    folder, info = _shared(tmp_path)
    library = Library("Drones lab", folder, id=info.id)
    library.drone_store().save(Drone(name="Neo"))
    library.pilot_store().save(Pilot(name="Carol"))
    preferences.set_team_libraries([library])
    shutil.move(folder, tmp_path / "unplugged")
    plugin = start()
    reminder = plugin.zone_page.reminder
    assert plugin.first_steps is None and not preferences.first_steps_seen()
    assert "Drones lab" in reminder.label.text()
    assert reminder.button.text() == "Settings…"
    # Asked for, the window says it too, and the settings come first.
    plugin.show_first_steps()
    window = plugin.first_steps
    assert [m.text() for m in window.marks] == ["1.", "2.", "3."]
    assert "Drones lab" in window.states[LIBRARY].text()
    assert window.buttons[LIBRARY].isDefault()
    # Plugged again: nothing is missing.
    shutil.move(tmp_path / "unplugged", folder)
    plugin._settings_applied()
    assert reminder.isHidden()


def test_files_not_downloaded_open_nothing(start, tmp_path):
    folder, info = _shared(tmp_path)
    (folder / "drones").mkdir()
    (folder / "drones" / "neo.json.nextcloud").touch()
    preferences.set_team_libraries([Library("Drones lab", folder, id=info.id)])
    plugin = start()
    assert plugin.first_steps is None
    assert "Drones lab" in plugin.zone_page.reminder.label.text()


def test_the_library_of_the_team_comes_first(start, iface, tmp_path, monkeypatch):
    folder, info = _shared(tmp_path)
    shared = Library("Drones lab", folder)
    shared.drone_store().save(Drone(name="Neo"))
    shared.pilot_store().save(Pilot(name="Carol"))
    monkeypatch.setattr(
        Telepilot_FR_main,
        "read_sync_folders",
        lambda: [SyncFolder(tmp_path / "Nextcloud")],
    )
    plugin = start()
    window = plugin.first_steps
    assert window.marks[LIBRARY].text() == "1." and window.buttons[LIBRARY].isDefault()
    assert "Drones lab" in window.states[LIBRARY].text()
    # Said in the window: not in the message bar too, now or next time.
    assert not iface.message_bar.items()
    assert info.id in preferences.announced_libraries()

    window.buttons[LIBRARY].click()
    assert [lib.id for lib in preferences.team_libraries()] == [info.id]
    assert [m.text() for m in window.marks] == ["✓", "✓", "✓"]
    assert window.states[DRONE].text() == "Neo"
    assert "Drones lab" in window.states[LIBRARY].text()
    assert plugin.zone_page.reminder.isHidden()
    # Nothing typed again, nothing added twice.
    window.addLibraryRequested.emit(type("F", (), {"info": info, "root": folder})())
    assert len(preferences.team_libraries()) == 1


def test_unload_closes_it(start):
    plugin = start()
    window = plugin.first_steps
    plugin.unload()
    assert plugin.first_steps is None and window.isHidden()
    plugin._offer_first_steps()
    plugin._setup_changed()
