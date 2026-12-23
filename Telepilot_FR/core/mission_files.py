# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The files kept next to a mission file.

Two kinds:

* the PDF sheet of its checks, ``<stem>.pdf``, copied there when it is saved,
  so that the other computers and the team have it too;
* what another plugin keeps with the mission (FlyPath Plus: the DJI mission
  file of a plan), ``<stem><name>`` with a name starting with ``_``, such as
  ``_nadir.kmz`` or ``_nadir_1_of_3.kmz``.

What a mission records of them holds the name after the stem only: renaming a
mission renames its files, and nothing else changes. They follow the mission:
renamed, copied to another library and deleted with it (core/mission.py).

A file stem made by the libraries holds no ``_``, so ``<stem>_…`` cannot be
the file of another mission; a file named after a mission file typed by hand
(``a_b.json``) is left to it.

Pure Python, unit tested.
"""

from __future__ import annotations

import contextlib
import glob
import os
import re
import shutil
from pathlib import Path

from Telepilot_FR.core.atomic_file import replacing
from Telepilot_FR.core.item_store import SUFFIX, conflict_base
from Telepilot_FR.core.nextcloud import is_online_only

#: Name of the PDF sheet of the checks, after the stem of the mission file.
SHEET = ".pdf"

#: Names of the files of other plugins, after the stem of the mission file.
_PLUGIN_NAME = re.compile(r"^_[a-z0-9][a-z0-9_-]{0,100}\.[a-z0-9]{1,8}$")

#: What a synchronisation client adds to the name of a file it has not
#: downloaded.
_PLACEHOLDERS = (".nextcloud", ".owncloud")


def is_plugin_name(name: object) -> bool:
    """True if a plugin may keep a file under this name: ``_something.ext``,
    in lower case, never a ``.json`` (it would be read as a mission)."""
    return (
        isinstance(name, str)
        and bool(_PLUGIN_NAME.match(name))
        and not name.endswith(SUFFIX)
    )


def path_of(mission_path: Path, name: str) -> Path:
    """Where the file ``name`` of a mission is, next to its file."""
    mission_path = Path(mission_path)
    return mission_path.parent / f"{mission_path.stem}{name}"


def names_of(mission_path: Path, stem: str = "") -> list[str]:
    """The names (after the stem) of the files there are with a mission,
    including those a synchronisation client has not downloaded.

    :param stem: the stem of the files, that of the mission file by default.
    """
    mission_path = Path(mission_path)
    stem = stem or mission_path.stem
    folder = mission_path.parent
    if not folder.is_dir():
        return []
    found = []
    for path in folder.glob(f"{glob.escape(stem)}*"):
        name = path.name[len(stem) :]
        real = name
        for suffix in _PLACEHOLDERS:
            real = real.removesuffix(suffix)
        if real != SHEET and not is_plugin_name(real):
            continue
        own = Path(f"{stem}{real}").stem
        if own != stem and (folder / f"{own}{SUFFIX}").exists():
            continue  # the sheet of another mission, typed by hand
        found.append(name)
    return sorted(found)


def copy_file(source: Path, target: Path) -> None:
    """Copy a file whole or not at all, readable by the team."""
    with replacing(target) as temporary:
        shutil.copyfile(source, temporary)


def copy_all(source: Path, target: Path, sheet: bool = True) -> list[str]:
    """Copy the files of a mission next to another mission file. A conflict
    copy made by a synchronisation client has those of its original.

    Files not downloaded on this computer are left out.

    :param sheet: the PDF sheet too.
    :return: the names of those that could not be copied.
    """
    source = Path(source)
    stem = conflict_base(source.stem) or source.stem
    failed = []
    for name in names_of(source, stem):
        found = source.parent / f"{stem}{name}"
        if (name == SHEET and not sheet) or name.endswith(_PLACEHOLDERS):
            continue
        if is_online_only(found):
            failed.append(found.name)
            continue
        try:
            copy_file(found, path_of(target, name))
        except OSError as exc:
            failed.append(f"{found.name} ({exc})")
    return failed


def move_all(old: Path, new: Path) -> None:
    """The files of a mission renamed follow it. One that cannot be moved
    (open in another program on Windows) is copied, and stays."""
    old, new = Path(old), Path(new)
    for name in names_of(old):
        source, target = path_of(old, name), path_of(new, name)
        try:
            os.replace(source, target)
        except OSError:
            with contextlib.suppress(OSError):
                copy_file(source, target)


def delete_all(mission_path: Path) -> None:
    """Delete the files of a mission; one in use is left behind."""
    for name in names_of(mission_path):
        with contextlib.suppress(OSError):
            path_of(mission_path, name).unlink(missing_ok=True)
