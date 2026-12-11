# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Unit tests of the shared identity of team libraries (no QGIS needed)."""

import json

import pytest

from telepilote_fr.core.item_store import ItemChangedError
from telepilote_fr.core.library_info import (
    FILE_NAME,
    FORMAT_ID,
    LibraryInfo,
    LibraryInfoError,
    create_info,
    discover_libraries,
    find_info,
    find_moved,
    identity_conflicts,
    load_info,
    save_info,
)


def test_create_and_read(tmp_path):
    info = create_info(tmp_path, "  Drones lab ", "Team drones", "Sylvain")
    assert (tmp_path / FILE_NAME).is_file()
    again = load_info(tmp_path)
    assert (again.name, again.description, again.created_by, again.modified_by) == (
        "Drones lab",
        "Team drones",
        "Sylvain",
        "Sylvain",
    )
    assert again.id == info.id and again.source_hash


def test_roundtrip_keeps_unknown_keys():
    data = LibraryInfo(name="A", created_by="x").to_dict()
    data["future"] = [1]
    assert LibraryInfo.from_dict(data).to_dict() == data


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"format": "other"},
        {"format": FORMAT_ID, "format_version": 2, "name": "A", "id": "x1"},
        {"format": FORMAT_ID, "format_version": 1, "name": "", "id": "x1"},
        {"format": FORMAT_ID, "format_version": 1, "name": "A"},
    ],
)
def test_invalid_identity(data):
    with pytest.raises(LibraryInfoError):
        LibraryInfo.from_dict(data)


def test_find_info_is_lenient(tmp_path):
    assert find_info(tmp_path) is None
    (tmp_path / FILE_NAME).write_text("{", encoding="utf-8")
    assert find_info(tmp_path) is None


def test_rename_detects_colleague_change(tmp_path):
    create_info(tmp_path, "Lab", "", "Sylvain")
    mine = load_info(tmp_path)

    data = json.loads((tmp_path / FILE_NAME).read_text(encoding="utf-8"))
    data["name"], data["modified_by"] = "Drone lab", "Marie"
    (tmp_path / FILE_NAME).write_text(json.dumps(data), encoding="utf-8")

    mine.name = "Labo drones"
    with pytest.raises(ItemChangedError) as caught:
        save_info(tmp_path, mine)
    assert caught.value.current.modified_by == "Marie"
    save_info(tmp_path, mine, force=True)
    assert load_info(tmp_path).name == "Labo drones"


def test_discovery_is_bounded_and_skips_inside_libraries(tmp_path):
    nextcloud = tmp_path / "Nextcloud"
    lab = nextcloud / "Projects" / "Drones"
    deep = nextcloud / "a" / "b" / "c" / "d" / "Too deep"
    hidden = nextcloud / ".hidden" / "Lib"
    nested = lab / "drones" / "Not a library"
    for folder in (lab, deep, hidden, nested):
        folder.mkdir(parents=True)
    lab_info = create_info(lab, "Drones lab", "", "Sylvain")
    create_info(deep, "Deep", "", "x")
    create_info(hidden, "Hidden", "", "x")
    create_info(nested, "Nested", "", "x")

    found = discover_libraries([nextcloud])
    assert [(f.root, f.info.name) for f in found] == [(lab, "Drones lab")]
    assert discover_libraries([nextcloud], max_depth=5)[-1].info.name == "Deep"
    assert discover_libraries([nextcloud], max_dirs=1) == []
    assert discover_libraries([tmp_path / "missing"]) == []

    assert find_moved(lab_info.id, found) == lab
    assert find_moved("unknown", found) is None
    assert find_moved("", found) is None


def test_creation_is_exclusive(tmp_path):
    first = create_info(tmp_path, "Lab", "", "Sylvain")
    second = create_info(tmp_path, "Other name", "", "Marie")
    # Marie's Télépilote FR finds Sylvain's identity and keeps it.
    assert (second.id, second.name) == (first.id, "Lab")
    assert load_info(tmp_path).created_by == "Sylvain"


def test_identity_conflicts(tmp_path):
    create_info(tmp_path, "Lab", "", "Sylvain")
    copy = tmp_path / "telepilote-library (conflicted copy 2026-12-10 201500).json"
    copy.write_text("{}", encoding="utf-8")
    (tmp_path / "telepilote-library-notes.json").write_text("{}", encoding="utf-8")
    assert identity_conflicts(tmp_path) == [copy]
    assert identity_conflicts(tmp_path / "missing") == []


def test_item_folders_of_other_plugins_are_skipped(tmp_path):
    """A plugin storing its items in the libraries registers its folder."""
    from telepilote_fr.core import library

    for folder, name in (
        (tmp_path / "Lab", "Lab"),
        (tmp_path / "Other" / "notes" / "Copy", "Copy"),
    ):
        folder.mkdir(parents=True)
        create_info(folder, name, "", "Sylvain")
    names = {f.info.name for f in discover_libraries([tmp_path])}
    assert names == {"Lab", "Copy"}

    library.register_item_folder("notes")
    try:
        names = {f.info.name for f in discover_libraries([tmp_path])}
        assert names == {"Lab"}
    finally:
        library._ITEM_FOLDERS.remove("notes")
