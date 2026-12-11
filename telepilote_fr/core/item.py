# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Helpers shared by every kind of item stored as JSON files.

Items (drones, and the items of other plugins using the same libraries)
are small JSON documents, one per file, kept in
folders that may be shared by a team through a synchronised folder such as
Nextcloud. They share the same needs, gathered here so that each item type
only describes its own content:

* a **stable identifier** (:func:`new_id`): file names follow item names and
  change on rename, and two libraries may hold items with the same name, so
  anything that must point at an item (the local usage history, links
  between items) uses this identifier;
* **timestamps** in UTC (:func:`now_iso`), so that dates written by
  colleagues in other time zones compare correctly;
* **file names** derived from item names (:func:`slugify`);
* a common error type (:class:`ItemFormatError`) for invalid documents.

Pure Python, unit tested.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from datetime import datetime, timezone


class ItemFormatError(ValueError):
    """Raised when a dictionary (or a file) is not a valid item."""


def now_iso() -> str:
    """Current time as an ISO 8601 string in UTC, to the second.

    UTC avoids ambiguous timestamps when items are shared between people
    (or computers) in different time zones; the GUI converts to local time
    for display.
    """
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id() -> str:
    """Return a new random identifier (32 hexadecimal characters).

    UUID4 identifiers are generated independently on each computer without
    any coordination, which is exactly what a team sharing a folder needs:
    two colleagues creating items at the same time never get the same id.
    """
    return uuid.uuid4().hex


def stable_id(seed: str, namespace: str = "telepilote") -> str:
    """Identifier derived from ``seed`` (same seed, same identifier).

    Used for files written by hand without an ``id``: deriving it from the
    file name keeps it stable from one reading to the next, until the file
    is saved with that identifier.

    :param seed: usually the file name.
    :param namespace: distinguishes the identifiers of different kinds of
        items (or of plugins) derived from the same file name.
    """
    return uuid.uuid5(uuid.NAMESPACE_URL, f"{namespace}:{seed}").hex


def valid_id(value: object) -> bool:
    """True for a non-empty identifier made of safe characters.

    Identifiers written by the plugin are UUID4 hex strings, but a
    hand-made file may use something else; anything reasonable is accepted.
    """
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value))


def slugify(name: str, max_length: int = 60, fallback: str = "item") -> str:
    """Turn an item name into a safe file name stem.

    The result only contains lowercase ASCII letters, digits and hyphens, so
    it is valid on every file system (Windows forbids ``<>:"/\\|?*``) and
    survives being copied to a USB stick, a zip file or a Nextcloud share.

    >>> slugify("Vigne Saint-Émilion : 60 m / 80 %")
    'vigne-saint-emilion-60-m-80'

    :param name: free text typed by the user.
    :param max_length: maximal length of the result (long names are cut).
    :param fallback: returned when nothing usable remains (e.g. a name
        written only with non-Latin characters).
    """
    # NFKD splits "É" into "E" + combining accent; encoding to ASCII with
    # "ignore" then drops the accent and keeps the letter.
    ascii_name = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    slug = slug[:max_length].rstrip("-")
    return slug or fallback


def str_dict(value: object) -> dict[str, str]:
    """Coerce a small informative block to ``str -> str``.

    Such blocks are only displayed, never interpreted, so being lenient here
    is better than refusing an otherwise valid item.
    """
    if not isinstance(value, dict):
        return {}
    return {str(k): "" if v is None else str(v) for k, v in value.items()}
