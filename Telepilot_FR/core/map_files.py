# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Where the GeoPackages of the map layers are written, and when one must be
left alone.

The layers of the flight zones and of the flight log are GeoPackage files
written by the plugin (gui/map_layers.py) from the libraries: the libraries
stay the only source, the files can be rebuilt at any time. Two places are
offered in the settings:

* :data:`PERSONAL`: in the personal folder of the plugin
  (``<profile>/telepilote_fr/map/``): nothing to do, whether the project is
  saved or not;
* :data:`PROJECT`: next to the project file, so that the project can be
  shared, or taken to the field, with its zones. While the project is not
  saved, the file is written in the personal folder and follows the project
  when it is saved.

A file next to a project may have been written by somebody else (a shared
project). Each object therefore carries the *token* of the library it comes
from (:func:`library_token`): a file holding tokens of libraries this
computer does not have is not rewritten, else opening a colleague's project
would replace his zones by the ones found here, possibly by nothing.

Pure Python, unit tested.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

PERSONAL, PROJECT = "personal", "project"
LOCATIONS = (PERSONAL, PROJECT)

#: Names of the files. Prefixed, not to overwrite a file of the user's next
#: to his project; not translated, the two languages share the files.
ZONES_FILE = "telepilote_flight_zones.gpkg"
FLIGHTS_FILE = "telepilote_flight_log.gpkg"

#: Sub-folder of the personal folder.
MAP_FOLDER = "map"

#: Attribute of every object giving the token of its library.
LIBRARY_FIELD = "library"


def project_folder(project_file: str) -> Path | None:
    """The folder of a project saved in a file; None when the project is not
    saved, or is kept in a database or a GeoPackage (``postgresql:``,
    ``geopackage:``), which have no folder of their own."""
    text = str(project_file or "")
    if not text or text.startswith(("postgresql:", "geopackage:")) or "://" in text:
        return None
    return Path(text).parent


def personal_path(personal_root: Path, name: str) -> Path:
    """The file ``name`` in the personal folder of the plugin."""
    return Path(personal_root) / MAP_FOLDER / name


def same_path(first, second) -> bool:
    """Whether two paths name the same file (separators and case of Windows
    paths apart)."""
    if first is None or second is None:
        return False
    return os.path.normcase(os.path.abspath(str(first))) == os.path.normcase(
        os.path.abspath(str(second))
    )


def is_beside(path, project_file: str) -> bool:
    """Whether ``path`` is in the folder of the project."""
    folder = project_folder(project_file)
    return (
        folder is not None and path is not None and same_path(Path(path).parent, folder)
    )


def target(
    location: str,
    name: str,
    project_file: str,
    personal_root: Path,
    current: Path | None = None,
    relocate: bool = False,
) -> Path:
    """The file where the layers of a project must be.

    :param location: :data:`PERSONAL` or :data:`PROJECT` (the settings).
    :param name: :data:`ZONES_FILE` or :data:`FLIGHTS_FILE`.
    :param project_file: ``QgsProject.fileName()``.
    :param current: the file the layers of the project use, if any.
    :param relocate: the user has just changed the location in the settings.
        Otherwise a project whose layers already have their file next to it
        keeps it there, whatever the location chosen here: it was made to
        be carried with its zones.
    """
    folder = project_folder(project_file)
    if folder is not None:
        beside = folder / name
        if location == PROJECT:
            return beside
        if not relocate and same_path(current, beside) and beside.is_file():
            return beside
    return personal_path(personal_root, name)


def save_needed(location: str, project_file: str) -> bool:
    """Whether the file waits for the project to be saved to go next to it."""
    return location == PROJECT and project_folder(project_file) is None


def library_token(library_id: str, name: str, personal: bool, personal_id: str) -> str:
    """What identifies the library an object of a file comes from.

    :param personal_id: identifier of this computer's QGIS profile, which
        tells its personal library from the ones of other people.
    """
    if personal:
        return f"personal:{personal_id}"
    return library_id or f"name:{name}"


def foreign(tokens, own) -> set:
    """The tokens of a file that are not among the libraries available
    here."""
    return {token for token in tokens if token} - set(own)


def copy_database(source: Path, destination: Path) -> None:
    """Copy a GeoPackage consistently (with what SQLite has not yet moved
    from its journal into the file).

    :raises OSError: when it cannot be read or written.
    """
    try:
        read = sqlite3.connect(str(source))
        try:
            write = sqlite3.connect(str(destination))
            try:
                read.backup(write)
            finally:
                write.close()
        finally:
            read.close()
    except sqlite3.Error as exc:
        raise OSError(f"{source} -> {destination}: {exc}") from exc
