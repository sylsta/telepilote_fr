# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Where the files of the map layers go, and when one is left alone."""

import sqlite3

import pytest

from Telepilot_FR.core import map_files

NAME = map_files.ZONES_FILE


def test_project_folder(tmp_path):
    assert map_files.project_folder(str(tmp_path / "a.qgz")) == tmp_path
    assert map_files.project_folder("") is None
    assert map_files.project_folder("postgresql://host?project=a") is None
    assert map_files.project_folder("geopackage:/x.gpkg?projectName=a") is None


def test_target(tmp_path):
    personal = tmp_path / "profile"
    here = tmp_path / "mission"
    here.mkdir()
    project = str(here / "flight.qgz")
    own = personal / "map" / NAME
    beside = here / NAME
    args = (NAME, project, personal)
    assert map_files.target(map_files.PERSONAL, *args) == own
    assert map_files.target(map_files.PROJECT, *args) == beside
    # Not saved yet: in the folder of the plugin meanwhile.
    assert map_files.target(map_files.PROJECT, NAME, "", personal) == own
    assert map_files.save_needed(map_files.PROJECT, "")
    assert not map_files.save_needed(map_files.PERSONAL, "")
    assert not map_files.save_needed(map_files.PROJECT, project)
    # A project made to carry its zones keeps them next to it...
    beside.write_bytes(b"")
    assert map_files.target(map_files.PERSONAL, *args, current=beside) == beside
    # ...unless the location has just been changed in the settings.
    assert (
        map_files.target(map_files.PERSONAL, *args, current=beside, relocate=True)
        == own
    )
    # Saved in another folder: the file does not stay behind.
    other = str(tmp_path / "copy" / "flight.qgz")
    assert (
        map_files.target(map_files.PERSONAL, NAME, other, personal, current=beside)
        == own
    )


def test_tokens():
    mine = map_files.library_token("", "", True, "abc")
    team = map_files.library_token("1234", "Lab", False, "abc")
    assert (mine, team) == ("personal:abc", "1234")
    assert map_files.library_token("", "Lab", False, "abc") == "name:Lab"
    assert map_files.foreign({mine, team, ""}, {mine, team}) == set()
    assert map_files.foreign({"personal:zz", team}, {mine, team}) == {"personal:zz"}


def test_copy_database(tmp_path):
    source, destination = tmp_path / "a.gpkg", tmp_path / "b.gpkg"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE t (v)")
        connection.execute("INSERT INTO t VALUES (7)")
    connection.close()
    map_files.copy_database(source, destination)
    copy = sqlite3.connect(destination)
    assert copy.execute("SELECT v FROM t").fetchall() == [(7,)]
    copy.close()
    with pytest.raises(OSError):
        map_files.copy_database(source, tmp_path / "no" / "c.gpkg")
