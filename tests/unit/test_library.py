# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the library model and of the shared item helpers."""

from pathlib import Path

import pytest

from telepilote_fr.core import library
from telepilote_fr.core.item import new_id, slugify, stable_id, valid_id
from telepilote_fr.core.item_store import ItemStore
from telepilote_fr.core.library import Library


def test_library_folders(tmp_path):
    lib = Library(name="Lab", root=tmp_path)
    assert lib.folder("drones") == tmp_path / "drones" == lib.drones_dir
    assert lib.key == str(tmp_path.resolve())
    assert lib.available()
    assert not Library(name="Gone", root=tmp_path / "missing").available()
    assert Library(name="", root=tmp_path / "missing", personal=True).available()


def test_register_item_folder():
    assert library.item_folders()[0] == "drones"
    library.register_item_folder("notes")
    try:
        library.register_item_folder("notes")  # idempotent
        assert library.item_folders().count("notes") == 1
    finally:
        library._ITEM_FOLDERS.remove("notes")
    for bad in ("", "a/b", "a\\b", ".hidden"):
        with pytest.raises(ValueError):
            library.register_item_folder(bad)


def test_item_helpers():
    assert slugify("Vigne Saint-Émilion : 60 m / 80 %").startswith(
        "vigne-saint-emilion"
    )
    assert slugify("???") == "item"
    assert valid_id(new_id())
    assert stable_id("a.json") == stable_id("a.json") != stable_id("b.json")
    assert stable_id("a.json", "other") != stable_id("a.json")


def test_generic_store_roundtrip(tmp_path):
    from notes import Note

    store = ItemStore(tmp_path, Note, slug_fallback="note")
    path = store.save(Note(name="Field notes", text="North gate"))
    assert path == Path(tmp_path) / "field-notes.json"
    [entry] = store.list_items()
    assert entry.ok and entry.item.text == "North gate"
    store.rename(entry.item, "Gate")
    assert [e.item.name for e in store.list_items()] == ["Gate"]
