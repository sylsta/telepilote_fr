# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The files kept next to a mission file."""

import pytest

from Telepilot_FR.core import mission_files
from Telepilot_FR.core.mission import Mission, MissionStore
from Telepilot_FR.core.mission_actions import MissionContext


def _with_files(store, name="Vignes"):
    """A mission with its PDF sheet and the two parts of a KMZ."""
    mission = Mission(name=name)
    path = store.save(mission)
    for suffix in (".pdf", "_nadir_1_of_2.kmz", "_nadir_2_of_2.kmz"):
        mission_files.path_of(path, suffix).write_text(suffix, encoding="utf-8")
    return mission, path


def _files(store):
    return sorted(p.name for p in store.directory.iterdir() if p.suffix != ".json")


@pytest.mark.parametrize(
    "name, expected",
    [
        ("_nadir.kmz", True),
        ("_oblique-mapping-2_1_of_3.kmz", True),
        ("nadir.kmz", False),
        ("_nadir.json", False),
        ("_../x.kmz", False),
        ("_Nadir.kmz", False),
        (".pdf", False),
        (None, False),
    ],
)
def test_names_of_plugin_files(name, expected):
    assert mission_files.is_plugin_name(name) is expected


def test_files_follow_the_mission(tmp_path):
    store = MissionStore(tmp_path / "missions")
    mission, path = _with_files(store)
    store.rename(mission, "Prés du Lez")
    assert _files(store) == [
        "pres-du-lez.pdf",
        "pres-du-lez_nadir_1_of_2.kmz",
        "pres-du-lez_nadir_2_of_2.kmz",
    ]
    store.delete(mission.path)
    assert _files(store) == []


def test_files_are_copied_with_the_mission(tmp_path):
    store = MissionStore(tmp_path / "missions")
    team = MissionStore(tmp_path / "team")
    mission, path = _with_files(store)
    copy = team.add_copy(store.load(path))
    assert _files(team) == _files(store) and copy.stem == path.stem
    again = store.duplicate(path)
    assert again.stem == "vignes-2"
    assert (store.directory / "vignes-2_nadir_2_of_2.kmz").read_text(
        encoding="utf-8"
    ) == "_nadir_2_of_2.kmz"
    store.delete(again)
    assert len(_files(store)) == 3  # those of the original stay


def test_files_of_another_mission_are_left_alone(tmp_path):
    store = MissionStore(tmp_path / "missions")
    mission, path = _with_files(store)
    # A mission file named by hand, whose sheet starts like a plugin file.
    other = store.directory / "vignes_bis.json"
    other.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    (store.directory / "vignes_bis.pdf").write_text("other", encoding="utf-8")
    (store.directory / "vignes-bis.pdf").write_text("other", encoding="utf-8")
    store.delete(path)
    assert _files(store) == ["vignes-bis.pdf", "vignes_bis.pdf"]


def test_a_conflict_copy_has_the_files_of_its_original(tmp_path):
    store = MissionStore(tmp_path / "missions")
    mission, path = _with_files(store)
    conflict = path.with_name("vignes (conflicted copy 2026-12-23 101010).json")
    conflict.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    kept = store.resolve_conflict(conflict, "both")
    assert mission_files.names_of(kept) == mission_files.names_of(path)
    # Deleting a conflict copy never deletes the files of the original.
    conflict.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    store.delete(conflict)
    assert len(mission_files.names_of(path)) == 3


def test_a_file_not_downloaded_follows_but_is_not_copied(tmp_path):
    store = MissionStore(tmp_path / "missions")
    mission = Mission(name="Vignes")
    path = store.save(mission)
    mission_files.path_of(path, ".pdf.nextcloud").write_text("", encoding="utf-8")
    team = MissionStore(tmp_path / "team")
    assert mission_files.names_of(team.add_copy(store.load(path))) == []
    store.rename(mission, "Garrigue")
    assert _files(store) == ["garrigue.pdf.nextcloud"]


def test_sheet_kept_in_the_mission_file(tmp_path):
    store = MissionStore(tmp_path)
    mission = Mission(name="Vignes", sheet="/a/b.pdf", sheet_kept={"sha256": "x"})
    path = store.save(mission)
    read = store.load(path)
    assert read.sheet_kept == {"sha256": "x"} and not read.extra
    read.forget_checks()
    assert read.sheet_kept == {} and "sheet_kept" not in read.to_dict()


def test_the_file_of_a_mission_context(tmp_path):
    assert MissionContext().file("_nadir.kmz") is None
    context = MissionContext(mission_file=str(tmp_path / "vignes.json"))
    assert context.file("_nadir.kmz") == tmp_path / "vignes_nadir.kmz"
