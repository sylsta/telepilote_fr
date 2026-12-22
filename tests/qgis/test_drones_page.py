# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The drone inventory: Drones page, drone dialog and public interface.

Run inside QGIS (``make test-qgis`` or the GitLab CI QGIS jobs).
"""

import json

import pytest
from qt_helpers import destroy

from Telepilot_FR import api
from Telepilot_FR.core import annotators
from Telepilot_FR.core import drone as rules
from Telepilot_FR.core.drone_store import DroneStore
from Telepilot_FR.gui import drones_page as page_module
from Telepilot_FR.gui.drone_dialog import DroneDialog
from Telepilot_FR.gui.drones_page import COL_CLASS, DronesPage
from Telepilot_FR.gui.list_view import SUBTITLE_ROLE
from Telepilot_FR.Telepilot_FR_main import TelepiloteFrPlugin
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.events import events

FLYPATH_MODELS = (["DJI Mini 4 Pro", "DJI Matrice 4E"], "DJI Mini 4 Pro")


class AutoDroneDialog:
    """Replaces DroneDialog: answers as a user would."""

    values_to_return = {}

    def __init__(self, drone=None, models=(), default_model="", **kwargs):
        self.drone = drone
        self.models = list(models)
        self.default_model = default_model
        self.kwargs = kwargs
        AutoDroneDialog.last = self

    def exec(self):
        return 1

    def values(self):
        return dict(AutoDroneDialog.values_to_return)

    def library_key(self):
        return self.kwargs.get("default_library")


@pytest.fixture
def page(personal_root, monkeypatch):
    monkeypatch.setattr(page_module, "DroneDialog", AutoDroneDialog)
    monkeypatch.setattr(DronesPage, "_ask", lambda self, title, text: True)
    widget = DronesPage(models_provider=lambda: FLYPATH_MODELS)
    yield widget
    annotators._ANNOTATORS.clear()
    destroy(widget)


def _values(name, **fields):
    values = {
        "name": name,
        "manufacturer": "DJI",
        "model": "Matrice 4E",
        "class_mark": "C2",
        "mass_g": 1420,
        "serial": "SN-1",
        "operator_number": "FRA1234567890ABC",
        "registration": "UAS-FR-1",
        "signalling": rules.SIGNALLING_BUILTIN,
        "signalling_id": "SN-1",
        "notes": "",
    }
    values.update(fields)
    return values


def _new(page, name, **fields):
    AutoDroneDialog.values_to_return = _values(name, **fields)
    page.new_drone()


def _drones_dir():
    return preferences.personal_library().drones_dir


def test_empty_state(page):
    """No drone: an explanation and an "Add a drone…" button."""
    assert page.stack.currentWidget() is page.empty_state
    _new(page, "Lab M4E")
    assert page.stack.currentWidget() is page.splitter


def test_new_drone(page):
    emitted, shared = [], []
    page.dronesChanged.connect(lambda: emitted.append(True))

    def listener():
        shared.append(True)

    events().dronesChanged.connect(listener)
    try:
        _new(page, "Lab M4E")
    finally:
        events().dronesChanged.disconnect(listener)

    # FlyPath's models are offered, FlyPath's current drone proposed.
    assert AutoDroneDialog.last.default_model == "DJI Mini 4 Pro"
    assert "DJI Matrice 4E" in AutoDroneDialog.last.models
    assert AutoDroneDialog.last.kwargs["flypath_models"] is True
    drone = DroneStore(_drones_dir()).load(_drones_dir() / "lab-m4e.json")
    assert (drone.class_mark, drone.mass_g, drone.registration) == (
        "C2",
        1420,
        "UAS-FR-1",
    )
    assert drone.modified_by == preferences.user_name()
    assert emitted == [True] and shared == [True]
    item = page.tree.topLevelItem(0)
    assert item.text(COL_CLASS) == "C2"
    assert item.data(0, SUBTITLE_ROLE) == "DJI Matrice 4E · C2 · UAS-FR-1"


def test_operator_number_proposed(page):
    _new(page, "A")
    _new(page, "B")
    _new(page, "C", operator_number="FRA0000000000OTH")
    _new(page, "D")
    # The lists are computed before the dialog opens: D is not counted.
    assert AutoDroneDialog.last.kwargs["operator_numbers"] == [
        "FRA1234567890ABC",
        "FRA0000000000OTH",
    ]


def test_edit_renames_the_file(page):
    _new(page, "Lab M4E")
    page.tree.setCurrentItem(page.tree.topLevelItem(0))
    AutoDroneDialog.values_to_return = _values("Lab M4E #1", notes="new battery")
    page.edit_selected()
    folder = _drones_dir()
    assert not (folder / "lab-m4e.json").exists()
    drone = DroneStore(folder).load(folder / "lab-m4e-1.json")
    assert drone.notes == "new battery"


def test_duplicate_is_another_aircraft(page, monkeypatch):
    _new(page, "Lab M4E")
    page.tree.setCurrentItem(page.tree.topLevelItem(0))
    monkeypatch.setattr(
        page_module.QInputDialog, "getText", lambda *a, **k: ("Lab M4E #2", True)
    )
    page.duplicate_selected()
    copy = DroneStore(_drones_dir()).load(_drones_dir() / "lab-m4e-2.json")
    assert (copy.serial, copy.registration, copy.signalling_id) == ("", "", "")
    assert copy.operator_number == "FRA1234567890ABC"


def test_reminders_in_details(page):
    _new(page, "Heavy", registration="", signalling=rules.SIGNALLING_NONE)
    page.tree.setCurrentItem(page.tree.topLevelItem(0))
    text = page.details.toPlainText()
    assert "UAS-FR-" in text  # registration missing
    assert "800 g" in text


def test_export_without_identifiers(page, tmp_path, monkeypatch):
    _new(page, "Lab M4E")
    page.tree.setCurrentItem(page.tree.topLevelItem(0))
    monkeypatch.setattr(DronesPage, "_ask", lambda self, title, text: False)
    monkeypatch.setattr(
        page_module.QFileDialog,
        "getSaveFileName",
        lambda *a, **k: (str(tmp_path / "public.json"), ""),
    )
    page.export_selected()
    data = json.loads((tmp_path / "public.json").read_text(encoding="utf-8"))
    for key in rules.SENSITIVE_KEYS:
        assert key not in data
    assert data["model"] == "Matrice 4E"


def test_annotations_of_other_plugins(page):
    _new(page, "Lab M4E")
    annotators.register(
        "other",
        lambda drone: api.DroneAnnotation(
            badge="2 presets",
            lines=["Presets: Vineyard, Quarry"],
            delete_warning="2 presets refer to this drone.",
        ),
    )
    page.refresh_annotations()
    item = page.tree.topLevelItem(0)
    assert item.data(0, SUBTITLE_ROLE).endswith(" · 2 presets")
    page.tree.setCurrentItem(item)
    assert "Presets: Vineyard, Quarry" in page.details.toPlainText()

    questions = []

    def ask(self, title, text):
        questions.append(text)
        return False

    page._ask = ask.__get__(page)
    page.delete_selected()
    assert "2 presets refer to this drone." in questions[0]


def test_api(qgis_app, iface, personal_root, tmp_path):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    try:
        assert api.API_VERSION >= 1
        assert [lib.personal for lib in api.libraries()] == [True]
        assert api.default_library().personal
        store = api.personal_library().drone_store()
        store.save(rules.Drone(name="Lab", class_mark="C1"))
        [(drone, library)] = api.drones()
        assert library.personal and drone.class_mark == "C1"
        assert api.find_drone(drone.id)[0].name == "Lab"
        assert api.find_drone("nope") is None

        api.show_drones(drone.id)
        # The Drones tab, on its Inventory section.
        assert plugin.dock.tabs.currentWidget() is plugin.drones_tab
        assert plugin.drones_tab.sections.currentWidget() is plugin.drones_page
        assert plugin.drones_page._selected_entry().item.id == drone.id

        api.register_drone_annotator("test", lambda d: api.DroneAnnotation(badge="B"))
        subtitle = plugin.drones_page.tree.topLevelItem(0).data(0, SUBTITLE_ROLE)
        assert subtitle.endswith("B")
        api.unregister_drone_annotator("test")

        # The page follows the settings.
        team = tmp_path / "Team"
        team.mkdir()
        preferences.set_team_libraries([api.Library(name="Team", root=team)])
        events().librariesChanged.emit()
        assert len(plugin.drones_page.libraries) == 2
        assert len(plugin.drones_tab.log.libraries) == 2
    finally:
        plugin.unload()
    # Settings brought by another plugin.
    other = tmp_path / "Other"
    added = api.add_team_library(other, "Other team")
    assert added.name == "Other team"
    assert api.add_team_library(other, "Again").name == "Other team"  # no dup
    other.mkdir()
    api.set_default_library(added)
    assert api.default_library().key == added.key
    api.set_user_name("Marie Curie")
    assert api.user_name() == "Marie Curie"
    api.set_user_name("")
    # Without the plugin, the panel functions do nothing.
    api.show_drones()
    api.open_settings()


def test_real_dialog():
    dialog = DroneDialog(
        models=["DJI Mini 4 Pro", "DJI Matrice 4E", "DJI Mini 4 Pro"],
        default_model="DJI Matrice 4E",
        operator_numbers=["FRA1234567890ABC"],
        existing_names={"lib": ["Lab M4E"]},
        libraries=[("lib", "Personal")],
        default_library="lib",
    )
    try:
        assert dialog.model_combo.count() == 2  # duplicates removed
        assert dialog.operator_edit.text() == "FRA1234567890ABC"  # proposed
        dialog.name_edit.setText("lab m4e")  # same name, other case: refused
        assert not dialog.clash_label.isHidden()
        dialog.name_edit.setText("Lab M4E #2")
        assert dialog.clash_label.isHidden()

        assert dialog.values()["mass_g"] is None  # 0 means "not specified"
        assert dialog.values()["fts_distance_m"] is None
        dialog.fts_spin.setValue(35)
        assert dialog.values()["fts_distance_m"] == 35
        dialog.mass_spin.setValue(1200)
        dialog.class_combo.setCurrentIndex(dialog.class_combo.findData("C2"))
        assert rules.REMIND_REGISTRATION in dialog.reminder_codes()
        assert not dialog.reminders_label.isHidden()
        dialog.registration_edit.setText("uas-fr-42")
        dialog.signalling_combo.setCurrentIndex(
            dialog.signalling_combo.findData(rules.SIGNALLING_BUILTIN)
        )
        assert dialog.reminder_codes() == []
        values = dialog.values()
        assert (values["registration"], values["class_mark"]) == ("UAS-FR-42", "C2")
    finally:
        destroy(dialog)
