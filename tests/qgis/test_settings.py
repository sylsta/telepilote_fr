# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the settings page, the preferences and the library announcements.

Run inside QGIS (``make test-qgis`` or the GitLab CI QGIS jobs).
"""

from pathlib import Path

from qt_helpers import destroy

from Telepilot_FR.core.library import Library
from Telepilot_FR.core.library_info import create_info, find_info
from Telepilot_FR.gui.settings_page import PAGE_OBJECT_NAME, SettingsPage
from Telepilot_FR.Telepilot_FR_main import TelepiloteFrPlugin
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.events import events


def test_preferences_roundtrip(qgis_app, personal_root, tmp_path):
    assert [lib.personal for lib in preferences.libraries()] == [True]
    assert preferences.personal_library().drones_dir == personal_root / "drones"

    team = tmp_path / "Team"
    team.mkdir()
    preferences.set_team_libraries([Library(name="Team", root=team)])
    [personal, lib] = preferences.libraries()
    assert (lib.name, lib.root) == ("Team", team)

    preferences.set_default_library(lib)
    assert preferences.default_library().key == lib.key
    # A missing default folder falls back to the personal library.
    team.rmdir()
    assert preferences.default_library().personal

    preferences.set_user_name("Marie Curie")
    assert preferences.user_name() == "Marie Curie"
    preferences.set_user_name("")
    assert preferences.user_name() == preferences.system_user_name()


def test_settings_page_fits_a_small_screen(qgis_app, personal_root):
    # The options dialog of QGIS is at least as high as its tallest page.
    page = SettingsPage()
    assert page.minimumSizeHint().height() < 400
    destroy(page)


def test_settings_page_writes_identity(qgis_app, personal_root, tmp_path):
    team = tmp_path / "Team"
    team.mkdir()
    page = SettingsPage()
    assert page.objectName() == PAGE_OBJECT_NAME
    page.add_library(str(team), "Drone team")
    page.user_edit.setText("Sylvain")
    assert page.narrow_tabs_combo.currentData() == preferences.NARROW_ALL
    page.narrow_tabs_combo.setCurrentIndex(3)

    plugin_applied = []
    page._on_apply = lambda: plugin_applied.append(True)
    page.apply()

    info = find_info(team)
    assert info is not None and info.name == "Drone team"
    assert info.created_by == "Sylvain"
    assert preferences.narrow_tabs() == preferences.NARROW_ICONS
    [_, lib] = preferences.libraries()
    assert lib.id == info.id
    assert plugin_applied == [True]
    destroy(page)  # parentless: destroyed now, not at interpreter exit


def test_applied_settings_emit_signal(qgis_app, iface, personal_root):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    received = []

    def listener():
        received.append(True)

    events().librariesChanged.connect(listener)
    try:
        plugin._settings_applied()
    finally:
        # The events object lives for the whole session: leave it clean.
        events().librariesChanged.disconnect(listener)
    assert received == [True]

    plugin.action_settings.trigger()
    assert iface.options_opened == [PAGE_OBJECT_NAME]
    assert len(iface.options_factories) == 1
    plugin.unload()
    assert iface.options_factories == []


def test_announce_new_team_library(
    qgis_app, iface, personal_root, tmp_path, monkeypatch
):
    shared = tmp_path / "Nextcloud" / "Drones lab"
    shared.mkdir(parents=True)
    info = create_info(shared, "Drones lab", "", "Marie")

    from Telepilot_FR import Telepilot_FR_main
    from Telepilot_FR.core.nextcloud import SyncFolder

    monkeypatch.setattr(
        Telepilot_FR_main,
        "read_sync_folders",
        lambda: [SyncFolder(Path(tmp_path / "Nextcloud"))],
    )
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    plugin._announce_libraries()
    assert info.id in preferences.announced_libraries()
    # Announced once only.
    before = len(iface.message_bar.items())
    plugin._announce_libraries()
    assert len(iface.message_bar.items()) == before
    plugin.unload()
    # A timer firing after unload does nothing.
    plugin._announce_libraries()


def test_the_introductions_can_be_hidden(iface, personal_root):
    """Those of the tabs and sections, but not the texts that warn."""
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    pages = (
        plugin.zone_page,
        plugin.zones_page,
        plugin.drones_tab,
        plugin.zone_page.wind,
    )
    page = SettingsPage()
    try:
        assert page.intros_check.isChecked()
        assert not any(p.intro_label.isHidden() for p in pages)
        page.intros_check.setChecked(False)
        page.apply()
        plugin._settings_applied()
        assert all(p.intro_label.isHidden() for p in pages)
        assert not plugin.zone_page.checks.caveat_label.isHidden()
        assert not plugin.zone_page.profile.caveat_label.isHidden()
        # The choices folded then shown again: still hidden.
        plugin.zone_page.set_folded(True)
        plugin.zone_page.set_folded(False)
        assert plugin.zone_page.intro_label.isHidden()
        # And at the next start.
        plugin.unload()
        plugin.initGui()
        assert plugin.zones_page.intro_label.isHidden()
        preferences.set_show_intros(True)
        plugin._settings_applied()
        assert not plugin.zones_page.intro_label.isHidden()
    finally:
        preferences.set_show_intros(True)
        plugin.unload()
        destroy(page)
