# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Files written whole or not at all, readable by the team."""

import os
import stat

import pytest

from Telepilot_FR.core.atomic_file import replacing

posix = pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")


def _mode(path):
    return stat.S_IMODE(path.stat().st_mode)


@pytest.fixture
def umask():
    before = os.umask(0o022)
    yield
    os.umask(before)


def _write(path, text):
    with replacing(path) as temporary:
        temporary.write_text(text, encoding="utf-8")


def test_whole_or_not_at_all(tmp_path):
    path = tmp_path / "new" / "a.json"
    _write(path, "first")
    assert path.read_text(encoding="utf-8") == "first"
    with pytest.raises(ValueError), replacing(path) as temporary:
        temporary.write_text("half", encoding="utf-8")
        raise ValueError
    assert path.read_text(encoding="utf-8") == "first"
    assert [p.name for p in path.parent.iterdir()] == ["a.json"]


@posix
def test_the_team_can_read_it(tmp_path, umask):
    path = tmp_path / "a.json"
    _write(path, "new")
    assert _mode(path) == 0o644
    # A file of the first versions: repaired at the next save.
    path.chmod(0o600)
    _write(path, "again")
    assert _mode(path) == 0o644
    # Permissions chosen by the user: kept.
    path.chmod(0o664)
    _write(path, "again")
    assert _mode(path) == 0o664


@posix
def test_items_of_a_library(tmp_path, umask):
    from Telepilot_FR.core.library import Library
    from Telepilot_FR.core.mission import Mission

    path = Library("Team", tmp_path).mission_store().save(Mission(name="x"))
    assert _mode(path) == 0o644
