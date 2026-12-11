# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""A minimal item type, to test the generic item store without drones."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from telepilote_fr.core.item import ItemFormatError, new_id, now_iso


@dataclass
class Note:
    """One note: a name and a text, stored as ``{"format": "note", ...}``."""

    KIND = "note"

    name: str
    text: str = ""
    id: str = field(default_factory=new_id)
    created: str = field(default_factory=now_iso)
    modified: str = field(default_factory=now_iso)
    modified_by: str = ""
    path: Path | None = None
    source_hash: str = ""

    def touch(self, modified_by: str = "") -> None:
        self.modified = now_iso()
        self.modified_by = modified_by

    def as_new(self) -> Note:
        return replace(self, id=new_id(), created=now_iso(), path=None, source_hash="")

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": "note",
            "id": self.id,
            "name": self.name,
            "text": self.text,
            "created": self.created,
            "modified": self.modified,
            "modified_by": self.modified_by,
        }

    @classmethod
    def from_dict(cls, data: Any, path: Path | None = None) -> Note:
        if not isinstance(data, dict) or data.get("format") != "note":
            raise ItemFormatError("Not a note")
        return cls(
            name=str(data.get("name") or ""),
            text=str(data.get("text") or ""),
            id=str(data.get("id") or new_id()),
            created=str(data.get("created") or ""),
            modified=str(data.get("modified") or ""),
            modified_by=str(data.get("modified_by") or ""),
            path=path,
        )
