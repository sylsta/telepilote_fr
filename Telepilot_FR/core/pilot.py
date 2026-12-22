# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The remote pilots of the team, and their certificates.

A pilot is a small JSON file of the ``pilots`` sub-folder of a library,
like a drone card: in a team library, everyone sees the certificates of
the team and their ends of validity (core/deadline.py). The flight log
(core/flight.py) names the pilot of a flight in words; the pilot whose
name is the same is found by :func:`find_by_name` to check, when a
flight is logged, that a certificate covers its category on its day.

JSON layout (format version 1)::

    {
      "format": "telepilote-pilot",
      "format_version": 1,
      "id": "…",
      "name": "Sylvain Théry",
      "certificates": [
        {"kind": "open_a1_a3", "number": "FRA-RP-…", "obtained": "2023-04-02",
         "until": "2028-04-01", "note": ""}
      ],
      "notes": "",
      "created": "…", "modified": "…", "modified_by": "…"
    }

Unknown keys are kept when the file is rewritten; a file of a newer
format version is refused. Pure Python, unit tested.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.core.item import (
    ItemFormatError,
    new_id,
    now_iso,
    stable_id,
    valid_id,
)
from Telepilot_FR.core.item_store import ItemStore

FORMAT_ID = "telepilote-pilot"
FORMAT_VERSION = 1
ID_NAMESPACE = "telepilote-pilot"

_KNOWN_KEYS = {
    "format",
    "format_version",
    "id",
    "name",
    "certificates",
    "notes",
    "created",
    "modified",
    "modified_by",
}


class PilotFormatError(ItemFormatError):
    """Raised when a dictionary (or a file) is not a valid pilot."""


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


@dataclass
class Pilot:
    """A remote pilot and their certificates."""

    #: Kind of item, used in user messages.
    KIND = "pilot"

    name: str
    certificates: list[Deadline] = field(default_factory=list)
    notes: str = ""
    id: str = field(default_factory=new_id)
    created: str = field(default_factory=now_iso)
    modified: str = field(default_factory=now_iso)
    modified_by: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None
    source_hash: str = ""

    def touch(self, modified_by: str | None = None) -> None:
        self.modified = now_iso()
        if modified_by is not None:
            self.modified_by = modified_by

    def copy(self) -> Pilot:
        return copy.deepcopy(self)

    def as_new(self) -> Pilot:
        clone = self.copy()
        clone.id = new_id()
        clone.created = clone.modified = now_iso()
        clone.path = None
        clone.source_hash = ""
        return clone

    def issue(self, category: str, on: date, drone_class: str = "") -> str | None:
        """See :func:`Telepilot_FR.core.deadline.pilot_issue`."""
        return deadlines.pilot_issue(self.certificates, category, on, drone_class)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = dict(self.extra)
        data.update(
            {
                "format": FORMAT_ID,
                "format_version": FORMAT_VERSION,
                "id": self.id,
                "name": self.name,
                "certificates": [c.to_dict() for c in self.certificates],
                "notes": self.notes,
                "created": self.created,
                "modified": self.modified,
                "modified_by": self.modified_by,
            }
        )
        return data

    @classmethod
    def from_dict(cls, data: Any, path: Path | None = None) -> Pilot:
        """Build a pilot from a dictionary read from JSON, validating it.

        :raises PilotFormatError: not a pilot this version can read.
        """
        where = f" ({path.name})" if path else ""
        if not isinstance(data, dict):
            raise PilotFormatError(f"Not a JSON object{where}")
        if data.get("format") != FORMAT_ID:
            raise PilotFormatError(f"Not a Télépilote FR pilot{where}")
        version = data.get("format_version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise PilotFormatError(f"Invalid format version{where}")
        if version > FORMAT_VERSION:
            raise PilotFormatError(
                f"Pilot written by a newer Télépilote FR (format {version}, "
                f"this version reads up to {FORMAT_VERSION}){where}"
            )
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise PilotFormatError(f"Pilot without a name{where}")
        item_id = data.get("id")
        if not valid_id(item_id):
            item_id = stable_id(path.name, ID_NAMESPACE) if path else new_id()
        return cls(
            name=name.strip(),
            certificates=deadlines.read_list(data.get("certificates")),
            notes=_text(data.get("notes")),
            id=item_id,
            created=_text(data.get("created")) or now_iso(),
            modified=_text(data.get("modified"))
            or _text(data.get("created"))
            or now_iso(),
            modified_by=_text(data.get("modified_by")),
            extra={k: v for k, v in data.items() if k not in _KNOWN_KEYS},
            path=path,
        )


class PilotStore(ItemStore):
    """Access to the pilots of one folder."""

    def __init__(self, directory: Path):
        super().__init__(directory, Pilot, slug_fallback="pilot")


def find_by_name(pilots, name: str):
    """The pilot of ``pilots`` named ``name`` (case and spaces ignored), or
    None."""
    wanted = " ".join(name.split()).casefold()
    if not wanted:
        return None
    return next(
        (p for p in pilots if " ".join(p.name.split()).casefold() == wanted), None
    )
