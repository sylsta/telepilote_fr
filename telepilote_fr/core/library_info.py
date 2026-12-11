# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The shared identity of a team library.

A team library is a folder shared by a team (typically through Nextcloud).
Its *content* (drones, and the items of other plugins using the same
libraries) is shared; this module shares
its *identity* too, in a small file at the root of the folder::

    <library>/
    ├── telepilote-library.json   identity, shared by the whole team
    └── drones/                   one folder per kind of item

.. code-block:: json

    {
      "format": "telepilote-library",
      "format_version": 1,
      "id": "9f8e7d6c5b4a39281706f5e4d3c2b1a0",
      "name": "Drones lab",
      "description": "Drones of the UMR ART-Dev drone team",
      "created": "2026-12-10T19:00:00+00:00",
      "created_by": "Sylvain",
      "modified": "2026-12-10T19:00:00+00:00",
      "modified_by": "Sylvain"
    }

What this brings:

* **one name for everyone**: the name shown in Télépilote FR comes from this
  file, so renaming the library renames it for the whole team (with the
  usual protection against overwriting a colleague's change);
* **discovery** (:func:`discover_libraries`): Télépilote FR finds these
  files in the folders synchronised by Nextcloud and proposes to add the
  libraries, so a new colleague only needs the Nextcloud share;
* **recognition of a moved folder** (:func:`find_moved`): the identifier
  is the same on every computer and does not depend on the folder path,
  so a library whose folder moved is found again at its new place.

What stays personal (in the QGIS settings): the path of the folder on this
computer, whether you use the library, the default library.

Pure Python, unit tested.
"""

from __future__ import annotations

import contextlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from telepilote_fr.core.item import (
    ItemFormatError,
    new_id,
    now_iso,
    valid_id,
)
from telepilote_fr.core.item_store import ItemChangedError, ItemStore, file_hash
from telepilote_fr.core.library import item_folders

FORMAT_ID = "telepilote-library"
FORMAT_VERSION = 1

#: Name of the identity file, at the root of the library folder.
FILE_NAME = "telepilote-library.json"

_KNOWN_KEYS = {
    "format",
    "format_version",
    "id",
    "name",
    "description",
    "created",
    "created_by",
    "modified",
    "modified_by",
}

#: Folders never explored by the discovery (big, hidden or irrelevant);
#: the item folders of a library (see core/library.py) are added to them.
_SKIPPED_DIRS = {"node_modules", "__pycache__"}


class LibraryInfoError(ItemFormatError):
    """Raised when the identity file is not valid."""


@dataclass
class LibraryInfo:
    """The shared identity of a team library."""

    KIND = "library"

    name: str
    description: str = ""
    id: str = field(default_factory=new_id)
    created: str = field(default_factory=now_iso)
    created_by: str = ""
    modified: str = field(default_factory=now_iso)
    modified_by: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None
    source_hash: str = ""

    def touch(self, modified_by: str | None = None) -> None:
        """Update the modification time (and author) before re-saving."""
        self.modified = now_iso()
        if modified_by is not None:
            self.modified_by = modified_by

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = dict(self.extra)
        data.update(
            {
                "format": FORMAT_ID,
                "format_version": FORMAT_VERSION,
                "id": self.id,
                "name": self.name,
                "description": self.description,
                "created": self.created,
                "created_by": self.created_by,
                "modified": self.modified,
                "modified_by": self.modified_by,
            }
        )
        return data

    @classmethod
    def from_dict(cls, data: Any, path: Path | None = None) -> LibraryInfo:
        """Build the identity from the decoded JSON, validating it.

        :raises LibraryInfoError: not an identity file this version reads.
        """
        where = f" ({path})" if path else ""
        if not isinstance(data, dict) or data.get("format") != FORMAT_ID:
            raise LibraryInfoError(f"Not a Télépilote FR library file{where}")
        version = data.get("format_version")
        if not isinstance(version, int) or not 1 <= version <= FORMAT_VERSION:
            raise LibraryInfoError(f"Unsupported library file version{where}")
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise LibraryInfoError(f"Library without a name{where}")
        if not valid_id(data.get("id")):
            raise LibraryInfoError(f"Library without a valid identifier{where}")

        def text(key: str) -> str:
            value = data.get(key)
            return "" if value is None else str(value)

        return cls(
            name=name.strip(),
            description=text("description"),
            id=data["id"],
            created=text("created") or now_iso(),
            created_by=text("created_by"),
            modified=text("modified") or text("created") or now_iso(),
            modified_by=text("modified_by"),
            extra={k: v for k, v in data.items() if k not in _KNOWN_KEYS},
            path=path,
        )


def info_path(root: Path) -> Path:
    """Path of the identity file of the library folder ``root``."""
    return Path(root) / FILE_NAME


def load_info(root: Path) -> LibraryInfo:
    """Read the identity file of ``root`` (keeping its hash).

    :raises OSError: no file, or it cannot be read.
    :raises LibraryInfoError: invalid file.
    """
    path = info_path(root)
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LibraryInfoError(f"Invalid JSON in {path}") from exc
    info = LibraryInfo.from_dict(data, path=path)
    info.source_hash = file_hash(path)
    return info


def find_info(root: Path) -> LibraryInfo | None:
    """Like :func:`load_info`, but ``None`` when absent or invalid."""
    try:
        return load_info(root)
    except (OSError, LibraryInfoError):
        return None


def save_info(root: Path, info: LibraryInfo, force: bool = False) -> Path:
    """Write the identity file, refusing to overwrite a colleague's change.

    :raises ItemChangedError: the file changed since ``info`` was read
        (unless ``force``).
    """
    path = info_path(root)
    if not force and info.source_hash and file_hash(path) != info.source_hash:
        current = None
        with contextlib.suppress(OSError, LibraryInfoError):
            current = load_info(root)
        raise ItemChangedError(path, current)
    info.path = path
    info.source_hash = ItemStore._write_json(path, info.to_dict())
    return path


def create_info(root: Path, name: str, description: str, user: str) -> LibraryInfo:
    """Create the identity file of a library that has none yet.

    The file is created *exclusively*: if a colleague created it in the
    meantime (both added the same new folder at the same time), theirs is
    kept and returned, so that the library keeps a single identity.
    """
    info = LibraryInfo(
        name=name.strip(),
        description=description.strip(),
        created_by=user,
        modified_by=user,
    )
    path = info_path(root)
    payload = (json.dumps(info.to_dict(), ensure_ascii=False, indent=2) + "\n").encode(
        "utf-8"
    )
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return load_info(root)
    with os.fdopen(fd, "wb") as handle:
        handle.write(payload)
    info.path = path
    info.source_hash = file_hash(path)
    return info


def identity_conflicts(root: Path) -> list[Path]:
    """Conflict copies of the identity file made by the synchronisation.

    They appear when two people created or renamed the library while one
    of them was offline. The main file stays the identity of the library;
    the copies are only reported so that they can be deleted.
    """
    from telepilote_fr.core.item_store import conflict_base

    stem = Path(FILE_NAME).stem
    try:
        return sorted(
            p
            for p in Path(root).glob(f"{stem}*.json")
            if p.name != FILE_NAME and conflict_base(p.stem) == stem
        )
    except OSError:
        return []


# ----------------------------------------------------------------------
# Discovery
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class FoundLibrary:
    """A library found on disk: its folder and identity."""

    root: Path
    info: LibraryInfo


def discover_libraries(
    roots, max_depth: int = 3, max_dirs: int = 2000
) -> list[FoundLibrary]:
    """Find team libraries (folders holding an identity file) under ``roots``.

    The search is bounded so that it stays instant even on a large
    Nextcloud folder: at most ``max_depth`` levels below each root, at most
    ``max_dirs`` folders in total, hidden folders and item folders
    (``drones``...) skipped, and a library's own sub-folders are not
    explored.

    :param roots: folders to search (typically the Nextcloud folders).
    :return: the libraries found, in search order, each folder once.
    """
    found: list[FoundLibrary] = []
    seen: set[str] = set()
    visited = 0
    queue = [(Path(root), 0) for root in roots]
    while queue and visited < max_dirs:
        folder, depth = queue.pop(0)
        visited += 1
        key = str(folder)
        if key in seen:
            continue
        seen.add(key)
        if info_path(folder).is_file():
            info = find_info(folder)
            if info is not None:
                found.append(FoundLibrary(folder, info))
            continue  # never search inside a library
        if depth >= max_depth:
            continue
        try:
            children = sorted(
                entry.path
                for entry in os.scandir(folder)
                if entry.is_dir(follow_symlinks=False)
                and not entry.name.startswith(".")
                and entry.name not in _SKIPPED_DIRS
                and entry.name not in item_folders()
            )
        except OSError:
            continue
        queue.extend((Path(child), depth + 1) for child in children)
    return found


def find_moved(library_id: str, found: list[FoundLibrary]) -> Path | None:
    """Folder where the library ``library_id`` was found, if any."""
    if not library_id:
        return None
    return next((f.root for f in found if f.info.id == library_id), None)
