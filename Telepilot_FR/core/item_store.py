# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Reading and writing items (drones...) as JSON files in a folder.

One item = one ``<slug>.json`` file. This choice (rather than one big file
holding every item) has several practical advantages:

* a corrupted or hand-edited file only affects one item; the others still
  load (broken files are listed with their error instead of crashing);
* items can be shared by simply copying a file (mail, USB stick, shared
  folder), and versioned with git if the user wishes;
* in a folder synchronised by Nextcloud (or any similar tool) and edited by
  a whole team, two people changing *different* items never conflict.

Working in a shared, synchronised folder
----------------------------------------
Two people may still change the *same* item. Two safeguards handle that:

1. **Change detection.** When an item is read, the SHA-256 of its file is
   kept (``item.source_hash``). Before rewriting the file in place, the store
   checks that the file on disk still has that hash; if a colleague saved it
   in the meantime (and Nextcloud already brought the new version), the
   save is refused with :class:`ItemChangedError`, which tells who changed
   it and when. The GUI then asks whether to overwrite.
2. **Conflict copies.** If both changes happen while one computer is
   offline, Nextcloud keeps both versions and renames one, e.g.
   ``vineyard (conflicted copy 2026-12-10 201500).json``. Such files are
   recognised by :func:`conflict_base` and listed with a link to the
   original (:attr:`ItemEntry.conflict_of`), and :meth:`ItemStore.
   resolve_conflict` keeps one version, the other, or both.

Writes are *atomic*: the JSON is first written to a hidden temporary file in
the same folder, then moved over the target with :func:`os.replace`. A crash
or a full disk in the middle of a save leaves the previous version intact,
and the synchronisation client never uploads a half-written file.

The store is pure Python (no QGIS, no Qt) and is unit tested. It works for
any item class providing ``from_dict(data, path)``, ``to_dict()``, ``name``,
``id``, ``created``, ``path``, ``source_hash``, ``touch()`` and ``as_new()``.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from Telepilot_FR.core.atomic_file import replacing
from Telepilot_FR.core.item import ItemFormatError, slugify
from Telepilot_FR.core.links import library_copy
from Telepilot_FR.core.nextcloud import is_online_only

#: Extension of item files.
SUFFIX = ".json"

#: Conflict copies made by synchronisation clients. The exact suffix has
#: varied between client versions (date only, user name and date...), so
#: the patterns only rely on the stable part:
#: Nextcloud desktop: "name (conflicted copy 2026-12-10 201500)",
#:                    "name (conflicted copy Marie 2026-12-10 201500)"
#: ownCloud / older Nextcloud: "name_conflict-20261210-201500",
#:                             "name_conflict-marie-20261210-201500"
_CONFLICT_PATTERNS = (
    re.compile(r"^(?P<base>.+?) \(conflicted copy\b[^()]*\)$"),
    re.compile(r"^(?P<base>.+?)_conflict-[^/\\]+$"),
)


def conflict_base(stem: str) -> str | None:
    """Return the original file stem if ``stem`` is a conflict copy."""
    for pattern in _CONFLICT_PATTERNS:
        match = pattern.match(stem)
        if match:
            return match.group("base")
    return None


def file_hash(path: Path) -> str:
    """SHA-256 of a file's bytes ("" if the file does not exist)."""
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except FileNotFoundError:
        return ""


class ItemStoreError(OSError):
    """Raised for user-facing storage problems (name clash...)."""


class ItemChangedError(ItemStoreError):
    """The file changed on disk since the item was read.

    :ivar path: the file.
    :ivar current: the item as now on disk, or ``None`` if the file was
        deleted (or cannot be read); its ``modified_by`` and ``modified``
        tell the user who changed it and when.
    """

    def __init__(self, path: Path, current: Any | None):
        self.path = Path(path)
        self.current = current
        state = "deleted" if current is None else "changed"
        super().__init__(f"{self.path.name} was {state} since it was read")


@dataclass
class ItemEntry:
    """One file found in the folder.

    Exactly one of ``item`` and ``error`` is set: listing never raises
    because of a single bad file, it reports it so that the GUI can show it
    (and let the user delete it).

    :ivar conflict_of: for a conflict copy made by a synchronisation client,
        the file it is a copy of (``None`` otherwise, or if that file no
        longer exists).
    """

    path: Path
    item: Any | None = None
    error: str | None = None
    conflict_of: Path | None = None

    @property
    def ok(self) -> bool:
        """True if the file was read successfully."""
        return self.item is not None

    @property
    def is_conflict(self) -> bool:
        """True for a conflict copy whose original still exists."""
        return self.conflict_of is not None

    @property
    def display_name(self) -> str:
        """Item name, or the file name for unreadable files."""
        return self.item.name if self.item is not None else self.path.name


class ItemStore:
    """Access to the items of one folder."""

    def __init__(self, directory: Path, item_class: type, slug_fallback: str = "item"):
        """
        :param directory: folder holding the ``*.json`` files. It does not
            need to exist yet: it is created on the first write.
        :param item_class: class of the items (``Preset``, ``Drone``...).
        :param slug_fallback: file name used when a name has no usable
            character.
        """
        self.directory = Path(directory)
        self.item_class = item_class
        self.slug_fallback = slug_fallback

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------
    def list_items(self) -> list[ItemEntry]:
        """Read every item file of the folder.

        :return: entries sorted by name (case-insensitive), conflict copies
            after their original, unreadable files last. An absent folder
            simply gives an empty list.
        """
        if not self.directory.is_dir():
            return []
        entries = []
        for path in self.directory.glob(f"*{SUFFIX}"):
            # Skip hidden files: our own temporary files from an interrupted
            # save, and those of synchronisation clients. Skip files whose
            # content is still in the cloud (Windows virtual files): reading
            # them would trigger a download, or fail offline; they are
            # reported by nextcloud.pending_files() instead.
            if path.name.startswith(".") or is_online_only(path):
                continue
            try:
                entry = ItemEntry(path, item=self.load(path))
            except (OSError, ItemFormatError) as exc:
                entry = ItemEntry(path, error=str(exc))
            base = conflict_base(path.stem)
            if base is not None:
                original = path.with_name(base + SUFFIX)
                entry.conflict_of = original if original.exists() else None
            entries.append(entry)
        entries.sort(key=lambda e: (not e.ok, e.display_name.casefold(), e.is_conflict))
        return entries

    def load(self, path: Path):
        """Read and validate one item file.

        The SHA-256 of the bytes read is kept on the item, for the change
        detection of :meth:`save`.

        :raises ItemFormatError: invalid JSON or not a valid item.
        :raises OSError: the file cannot be read.
        """
        path = Path(path)
        raw = path.read_bytes()
        try:
            data = json.loads(raw.decode("utf-8"))
        except UnicodeDecodeError as exc:
            raise ItemFormatError(f"{path.name} is not UTF-8 text") from exc
        except json.JSONDecodeError as exc:
            # Report the position: useful when the user edited the file.
            raise ItemFormatError(
                f"Invalid JSON in {path.name}, line {exc.lineno}: {exc.msg}"
            ) from exc
        try:
            item = self.item_class.from_dict(data, path=path)
        except ItemFormatError:
            raise
        except (
            ArithmeticError,
            AttributeError,
            LookupError,
            TypeError,
            ValueError,
        ) as e:
            # A field of an unexpected type (file edited by hand): this file is
            # listed as unreadable, the others of the library still load.
            raise ItemFormatError(f"Unexpected value in {path.name}: {e}") from e
        item.source_hash = hashlib.sha256(raw).hexdigest()
        return item

    def find_by_name(self, name: str, exclude: Path | None = None) -> Path | None:
        """Return the file of the item called ``name`` (case-insensitive).

        Names are compared after stripping and case folding, so "Vineyard"
        and "vineyard " are considered the same item, as a user would.
        Conflict copies are ignored: they are versions of another item.
        """
        wanted = name.strip().casefold()
        for entry in self.list_items():
            if (
                entry.ok
                and not entry.is_conflict
                and entry.item.name.casefold() == wanted
                and (exclude is None or Path(entry.path) != Path(exclude))
            ):
                return entry.path
        return None

    def names(self) -> list[str]:
        """Names of all readable items, conflict copies excluded."""
        return [e.item.name for e in self.list_items() if e.ok and not e.is_conflict]

    def unique_name(self, base: str) -> str:
        """Return ``base`` or ``base (2)``, ``base (3)``... whichever is free."""
        taken = {n.casefold() for n in self.names()}
        base = base.strip()
        if base.casefold() not in taken:
            return base
        index = 2
        while f"{base} ({index})".casefold() in taken:
            index += 1
        return f"{base} ({index})"

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------
    def save(self, item, overwrite: bool = False, force: bool = False) -> Path:
        """Write ``item`` and return the path of its file.

        * If ``item.path`` is set (the item was read from this store), the
          file is rewritten in place, unless it changed on disk since it was
          read (see the module docstring): then :class:`ItemChangedError` is
          raised, unless ``force`` is true.
        * Otherwise a new file is created. If an item with the same name
          already exists, the call fails unless ``overwrite`` is true, in
          which case that item is replaced: it keeps its identifier and its
          creation date, since it is the same item in the user's eyes.

        :raises ItemStoreError: name already used and ``overwrite`` false.
        :raises ItemChangedError: the file changed since it was read.
        """
        if item.path is None:
            existing = self.find_by_name(item.name)
            if existing is not None:
                if not overwrite:
                    raise ItemStoreError(
                        f"A {item.KIND} named '{item.name}' already exists"
                    )
                # Unreadable old file: keep the new identity.
                with contextlib.suppress(OSError, ItemFormatError):
                    old = self.load(existing)
                    item.id, item.created = old.id, old.created
                item.path = existing
            else:
                item.path = self._free_path(
                    slugify(item.name, fallback=self.slug_fallback)
                )
        elif not force:
            self._check_unchanged(item)

        item.source_hash = self._write_json(item.path, item.to_dict())
        return item.path

    def _check_unchanged(self, item) -> None:
        """Raise :class:`ItemChangedError` if the file changed since read."""
        if not item.source_hash:
            return  # not read from disk: nothing to compare with
        if file_hash(item.path) == item.source_hash:
            return
        current = None
        with contextlib.suppress(OSError, ItemFormatError):
            current = self.load(item.path)
        raise ItemChangedError(item.path, current)

    def rename(self, item, new_name: str, force: bool = False) -> Path:
        """Rename an item read from this store: change its name *and* file.

        The file name follows the name so that the folder stays readable
        when browsed outside QGIS (or in the Nextcloud web interface).

        :raises ItemStoreError: ``new_name`` is used by another item.
        :raises ItemChangedError: the file changed since it was read.
        """
        new_name = new_name.strip()
        old_path = Path(item.path)
        if self.find_by_name(new_name, exclude=old_path) is not None:
            raise ItemStoreError(f"A {item.KIND} named '{new_name}' already exists")
        if not force:
            self._check_unchanged(item)

        item.name = new_name
        new_path = old_path
        stem = slugify(new_name, fallback=self.slug_fallback)
        if stem != old_path.stem:
            new_path = self._free_path(stem)
        if new_path != old_path:
            self._before_move(item, old_path, new_path)
        # Write the new file first, remove the old one only once the new one
        # is safely on disk: no window where the item exists nowhere.
        item.source_hash = self._write_json(new_path, item.to_dict())
        item.path = new_path
        if new_path != old_path:
            old_path.unlink(missing_ok=True)
            self._after_move(item, old_path, new_path)
        return new_path

    # Hooks for stores whose items have companion files next to their JSON
    # file (for instance files that go with an item). They do nothing here.
    def _before_move(self, item, old_path: Path, new_path: Path) -> None:
        """Called before an item file is renamed (update the item)."""

    def _after_move(self, item, old_path: Path, new_path: Path) -> None:
        """Called once an item file was renamed (move the companions)."""

    def add_copy(
        self,
        item,
        name: str | None = None,
        modified_by: str | None = None,
        linked: bool = False,
    ) -> Path:
        """Store a copy of ``item`` (from any store) as a new, distinct item.

        Used for duplicates, imports and copies between libraries: the copy
        gets a new identifier, and a unique name in this store (``name (2)``
        rather than overwriting an item of the same name).

        :param linked: the copy of a card for another library: what points at
            ``item`` is found again through the copy (core/links.py).
        """
        clone = library_copy(item) if linked else item.as_new()
        clone.name = self.unique_name(name or item.name)
        if modified_by is not None:
            clone.modified_by = modified_by
        return self.save(clone)

    def duplicate(
        self, path: Path, new_name: str | None = None, modified_by: str | None = None
    ) -> Path:
        """Copy an item of this store under a new (unique) name."""
        return self.add_copy(self.load(path), new_name, modified_by)

    def import_file(self, source: Path, modified_by: str | None = None) -> Path:
        """Copy an external item file into the store.

        The file is validated first (a broken file is refused, not copied).
        """
        return self.add_copy(self.load(source), modified_by=modified_by)

    def export_file(
        self,
        path: Path,
        destination: Path,
        transform: Callable[[dict], dict] | None = None,
    ) -> Path:
        """Write a copy of an item file to ``destination`` (e.g. to share it).

        :param transform: optional function applied to the item dictionary
            before writing (e.g. removing sensitive data).
        """
        destination = Path(destination)
        if destination.suffix.lower() != SUFFIX:
            destination = destination.with_suffix(SUFFIX)
        data = self.load(path).to_dict()
        if transform is not None:
            data = transform(data)
        self._write_json(destination, data)
        return destination

    def delete(self, path: Path) -> None:
        """Delete an item file (missing files are ignored)."""
        Path(path).unlink(missing_ok=True)

    def resolve_conflict(self, copy_path: Path, keep: str) -> Path:
        """Settle a conflict copy made by a synchronisation client.

        :param copy_path: the conflict copy.
        :param keep: ``"original"`` (delete the copy), ``"copy"`` (the copy's
            content replaces the original, then the copy is deleted) or
            ``"both"`` (the copy becomes a separate item with a new
            identifier and a unique name).
        :return: the file that remains selected for the user.
        """
        copy_path = Path(copy_path)
        base = conflict_base(copy_path.stem)
        original = copy_path.with_name(f"{base}{SUFFIX}") if base else None

        if keep == "original":
            copy_path.unlink(missing_ok=True)
            return original
        if keep == "copy":
            item = self.load(copy_path)
            self._write_json(original, item.to_dict())
            copy_path.unlink(missing_ok=True)
            return original
        if keep == "both":
            path = self.add_copy(self.load(copy_path))
            copy_path.unlink(missing_ok=True)
            return path
        raise ValueError(f"Unknown choice {keep!r}")

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _free_path(self, stem: str) -> Path:
        """Return ``<dir>/<stem>.json``, or ``<stem>-2.json``... if taken.

        Different names can give the same slug ("Vigne 1" / "vigne-1"), so
        the uniqueness of names does not guarantee that of file names.
        """
        candidate = self.directory / f"{stem}{SUFFIX}"
        index = 2
        while candidate.exists():
            candidate = self.directory / f"{stem}-{index}{SUFFIX}"
            index += 1
        return candidate

    @staticmethod
    def _write_json(path: Path, data: dict) -> str:
        """Atomically write ``data`` as pretty-printed UTF-8 JSON.

        ``ensure_ascii=False`` keeps accented names readable in the file;
        ``indent=2`` makes files diff-friendly for users who version them.

        :return: the SHA-256 of the bytes written.
        """
        payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode(
            "utf-8"
        )
        with replacing(path) as temporary:
            temporary.write_bytes(payload)
        return hashlib.sha256(payload).hexdigest()
