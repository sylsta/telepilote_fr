# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Missions: outings prepared in the Mission tab and saved.

A flight zone (core/zone.py) is a place used again and again, a flight
(core/flight.py) is what was flown; a **mission** is one outing prepared: a
place, a day, a category, a drone, a pilot, and the result of the last
checks. It is one small JSON file in the ``missions`` sub-folder of a
library, personal or team, like a drone card.

JSON layout (format version 1)::

    {
      "format": "telepilote-mission",
      "format_version": 1,
      "id": "…",
      "name": "2026-12-23 – Vignes – Mavic 3E",
      "day": "2026-12-23",
      "category": "A2",
      "drone_id": "…", "drone_name": "Mavic 3E",
      "pilot": "Sylvain Théry",
      "place": {
        "kind": "zone",                    zone, point, line or area
        "zone_id": "…", "zone_name": "…",  the flight zone, if any
        "lon": 3.87, "lat": 43.61,         the point, or the centre
        "takeoff": "North",                name of the take-off point
        "box": [3.86, 43.60, 3.88, 43.62], west, south, east, north
        "line": [[3.86, 43.60], …],        a line only: its vertices,
        "half_width_m": 20,                and the band on each side
        "source": "flypath",               a rectangle only, when it was not
        "name": "Vineyard north"           drawn: map view or FlyPath mission
      },                                   (and the name of that mission)
      "last_checks": {"status": "limited", "date": "…", "day": "2026-12-23"},
      "sheet": "/home/…/sheet.pdf",          on the computer that saved it
      "sheet_kept": {"sha256": "…", "saved": "…"},   its copy, see below
      "notes": "",
      "plugins": {"flypath_plus": {…}},    kept by other plugins, by key
      "created": "…", "modified": "…", "modified_by": "…"
    }

* The results of the checks are not kept, only the worst status and when
  they were made: the data change, checks are made again before a flight.
* The box and the point of a flight zone are those of the day it was saved:
  used only when the zone is no longer in the libraries.
* The PDF sheet saved is also copied next to the mission file, and other
  plugins may keep files there (:mod:`Telepilot_FR.core.mission_files`): they
  follow the mission, renamed, copied and deleted with it.
* The procedures stay in the flight zone (one authorisation often covers
  several outings): :func:`procedure_steps` counts their deadlines from the
  day of the mission.
* A flight logged from a mission keeps its identifier
  (``Flight.mission_id``): that is how a mission is known to be flown.

Unknown keys are kept when the file is rewritten; a file of a newer format
version is refused. Pure Python, unit tested.
"""

from __future__ import annotations

import copy
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any

from Telepilot_FR.core import mission_files, zone_plan
from Telepilot_FR.core.item import (
    ItemFormatError,
    new_id,
    now_iso,
    stable_id,
    valid_id,
)
from Telepilot_FR.core.item_store import ItemStore

FORMAT_ID = "telepilote-mission"
FORMAT_VERSION = 1
ID_NAMESPACE = "telepilote-mission"

#: Kinds of place: a flight zone (its polygon), a point, a rectangle, a line
#: with a band on each side (a version that does not know it keeps it as is).
ZONE, POINT, AREA, LINE = "zone", "point", "area", "line"
KINDS = (ZONE, POINT, AREA, LINE)

#: Where a rectangle comes from, when the user did not draw it.
FROM_MAP, FROM_FLYPATH = "map", "flypath"

_KNOWN_KEYS = {
    "format",
    "format_version",
    "id",
    "name",
    "day",
    "category",
    "drone_id",
    "drone_name",
    "pilot",
    "place",
    "last_checks",
    "sheet",
    "sheet_kept",
    "notes",
    "plugins",
    "created",
    "modified",
    "modified_by",
}


#: Days during which a mission past and not flown stays in the list, to note
#: its flight.
DEBRIEF_DAYS = 7


class MissionFormatError(ItemFormatError):
    """Raised when a dictionary (or a file) is not a valid mission."""


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class Place:
    """Where the mission takes place (WGS 84 degrees, rounded to 6 decimals,
    about 10 cm: two readings of the same place compare equal)."""

    kind: str
    lon: float | None = None
    lat: float | None = None
    box: tuple[float, float, float, float] | None = None
    zone_id: str = ""
    zone_name: str = ""
    takeoff: str = ""
    line: tuple[tuple[float, float], ...] = ()
    half_width_m: float | None = None
    #: A rectangle only: FROM_MAP, FROM_FLYPATH, or "" (drawn). Not part of
    #: :meth:`key`: the same rectangle is the same place for the checks.
    source: str = ""
    #: The name of the FlyPath mission the rectangle comes from.
    name: str = ""

    def __post_init__(self):
        for name in ("lon", "lat"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, round(value, 6))
        if self.box is not None:
            object.__setattr__(self, "box", tuple(round(v, 6) for v in self.box))
        if self.line:
            line = tuple((round(x, 6), round(y, 6)) for x, y in self.line)
            object.__setattr__(self, "line", line)

    def key(self) -> tuple:
        """What tells this place from another one: a flight zone stays the
        same when its outline or its name is edited."""
        if self.kind == ZONE:
            return (ZONE, self.zone_id)
        if self.kind == POINT:
            return (POINT, self.lon, self.lat, self.zone_id)
        if self.kind == LINE:
            return (LINE, self.line, self.half_width_m)
        return (self.kind, self.box)

    def redrawn(self, other: Place | None) -> bool:
        """The same flight zone, but its outline changed between the two (its
        rectangle is another one, by more than about 20 cm)."""
        return (
            other is not None
            and self.kind == other.kind == ZONE
            and self.zone_id == other.zone_id
            and None not in (self.box, other.box)
            and any(abs(a - b) > 2e-6 for a, b in zip(self.box, other.box))
        )

    def to_dict(self) -> dict[str, Any]:
        data = {
            "kind": self.kind,
            "zone_id": self.zone_id,
            "zone_name": self.zone_name,
            "lon": self.lon,
            "lat": self.lat,
            "takeoff": self.takeoff,
            "box": list(self.box) if self.box else None,
        }
        if self.line:
            data["line"] = [list(vertex) for vertex in self.line]
            data["half_width_m"] = self.half_width_m
        if self.source:
            data["source"] = self.source
            data["name"] = self.name
        return data

    @classmethod
    def from_dict(cls, data: Any) -> Place | None:
        """The place, or None if it cannot be used."""
        if not isinstance(data, dict) or data.get("kind") not in KINDS:
            return None
        lon, lat = _float(data.get("lon")), _float(data.get("lat"))
        box = data.get("box")
        values = [_float(v) for v in box] if isinstance(box, (list, tuple)) else []
        if len(values) != 4 or None in values:
            values = None
        try:
            line = tuple((float(x), float(y)) for x, y in data.get("line") or ())
        except (TypeError, ValueError):
            line = ()
        found = cls(
            data["kind"],
            lon,
            lat,
            tuple(values) if values else None,
            _text(data.get("zone_id")),
            _text(data.get("zone_name")),
            _text(data.get("takeoff")),
            line,
            _float(data.get("half_width_m")),
            _text(data.get("source")),
            _text(data.get("name")),
        )
        if found.kind == LINE and (len(line) < 2 or not found.half_width_m):
            return None
        if found.kind == POINT and (lon is None or lat is None):
            return None
        if found.kind == AREA and found.box is None:
            return None
        if found.kind == ZONE and not found.zone_id:
            return None
        return found


def default_name(day: str, place: str = "", drone_name: str = "") -> str:
    """``2026-12-23 – Vignes – Mavic 3E`` (the parts known)."""
    return " – ".join(part for part in (day, place, drone_name) if part) or "mission"


@dataclass
class Mission:
    """An outing prepared (see the module docstring)."""

    #: Kind of item, used in user messages.
    KIND = "mission"

    name: str
    day: str = ""  # ISO date
    category: str = ""
    drone_id: str = ""
    drone_name: str = ""
    pilot: str = ""
    place: Place | None = None
    last_checks: dict[str, Any] = field(default_factory=dict)
    sheet: str = ""
    #: The PDF sheet copied next to the mission file: ``{"sha256", "saved"}``,
    #: or empty. It may be that of earlier checks of the same place.
    sheet_kept: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    #: What other plugins keep in the mission, by key (JSON values;
    #: core/mission_actions.py): written back as it is.
    plugins: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=new_id)
    created: str = field(default_factory=now_iso)
    modified: str = field(default_factory=now_iso)
    modified_by: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None
    source_hash: str = ""

    @property
    def date(self) -> date | None:
        return zone_plan.parse_day(self.day)

    def proposed_name(self) -> str:
        """The name made of its day, place (flight zone or FlyPath mission)
        and drone."""
        place = ""
        if self.place is not None:
            place = self.place.zone_name or self.place.name
        return default_name(self.day, place, self.drone_name)

    def is_upcoming(self, today: date) -> bool:
        """Today or later (a mission without a day too)."""
        day = self.date
        return day is None or day >= today

    def is_to_debrief(self, today: date, days: int = DEBRIEF_DAYS) -> bool:
        """Its day is over, since ``days`` at most: if no flight is logged for
        it, there is one to note, or another day to give."""
        day = self.date
        return day is not None and 0 < (today - day).days <= days

    def forget_checks(self) -> None:
        self.last_checks = {}
        self.sheet = ""
        self.sheet_kept = {}

    # ------------------------------------------------------------------
    # Item
    # ------------------------------------------------------------------
    def touch(self, modified_by: str | None = None) -> None:
        self.modified = now_iso()
        if modified_by is not None:
            self.modified_by = modified_by

    def copy(self) -> Mission:
        return copy.deepcopy(self)

    def point_at(self, cards: dict[str, Any]) -> None:
        """Change the flight zone and the drone for other cards of them.

        :param cards: ``{identifier: card}`` (gui/share.py ``share_links``).
        """
        if self.place is not None and self.place.zone_id in cards:
            zone = cards[self.place.zone_id]
            self.place = replace(self.place, zone_id=zone.id, zone_name=zone.name)
        if self.drone_id in cards:
            drone = cards[self.drone_id]
            self.drone_id, self.drone_name = drone.id, drone.name

    def as_new(self) -> Mission:
        clone = self.copy()
        clone.id = new_id()
        clone.created = clone.modified = now_iso()
        clone.path = None
        clone.source_hash = ""
        return clone

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = dict(self.extra)
        data.update(
            {
                "format": FORMAT_ID,
                "format_version": FORMAT_VERSION,
                "id": self.id,
                "name": self.name,
                "day": self.day,
                "category": self.category,
                "drone_id": self.drone_id,
                "drone_name": self.drone_name,
                "pilot": self.pilot,
                "last_checks": dict(self.last_checks),
                "sheet": self.sheet,
                "notes": self.notes,
                "created": self.created,
                "modified": self.modified,
                "modified_by": self.modified_by,
            }
        )
        if self.sheet_kept:
            data["sheet_kept"] = dict(self.sheet_kept)
        if self.plugins:
            data["plugins"] = copy.deepcopy(self.plugins)
        if self.place is not None:
            data["place"] = self.place.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: Any, path: Path | None = None) -> Mission:
        """Build a mission from a dictionary read from JSON, validating it.

        :raises MissionFormatError: not a mission this version can read.
        """
        where = f" ({path.name})" if path else ""
        if not isinstance(data, dict):
            raise MissionFormatError(f"Not a JSON object{where}")
        if data.get("format") != FORMAT_ID:
            raise MissionFormatError(f"Not a Télépilote FR mission{where}")
        version = data.get("format_version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise MissionFormatError(f"Invalid format version{where}")
        if version > FORMAT_VERSION:
            raise MissionFormatError(
                f"Mission written by a newer Télépilote FR (format {version}, "
                f"this version reads up to {FORMAT_VERSION}){where}"
            )
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise MissionFormatError(f"Mission without a name{where}")
        item_id = data.get("id")
        if not valid_id(item_id):
            item_id = stable_id(path.name, ID_NAMESPACE) if path else new_id()
        day = zone_plan.parse_day(_text(data.get("day")))
        last = data.get("last_checks")
        extra = {k: v for k, v in data.items() if k not in _KNOWN_KEYS}
        place = Place.from_dict(data.get("place"))
        if place is None and data.get("place") is not None:
            extra["place"] = data["place"]  # not readable here: kept as it is
        return cls(
            name=name.strip(),
            day=day.isoformat() if day else "",
            category=_text(data.get("category")),
            drone_id=_text(data.get("drone_id")),
            drone_name=_text(data.get("drone_name")),
            pilot=_text(data.get("pilot")),
            place=place,
            last_checks=dict(last) if isinstance(last, dict) else {},
            sheet=_text(data.get("sheet")),
            sheet_kept=(
                dict(data["sheet_kept"])
                if isinstance(data.get("sheet_kept"), dict)
                else {}
            ),
            notes=_text(data.get("notes")),
            plugins=(
                dict(data["plugins"]) if isinstance(data.get("plugins"), dict) else {}
            ),
            id=item_id,
            created=_text(data.get("created")) or now_iso(),
            modified=_text(data.get("modified"))
            or _text(data.get("created"))
            or now_iso(),
            modified_by=_text(data.get("modified_by")),
            extra=extra,
            path=path,
        )


class MissionStore(ItemStore):
    """Access to the missions of one folder."""

    def __init__(self, directory: Path):
        super().__init__(directory, Mission, slug_fallback="mission")

    # The files kept with a mission follow its file (core/mission_files.py).
    def add_copy(
        self,
        item,
        name: str | None = None,
        modified_by: str | None = None,
        linked: bool = False,
    ) -> Path:
        """Copy a mission (from any folder) with its files."""
        path = super().add_copy(item, name, modified_by, linked)
        if item.path is not None:
            mission_files.copy_all(item.path, path)
        return path

    def delete(self, path: Path) -> None:
        """Delete a mission file and the files kept with it."""
        super().delete(path)
        mission_files.delete_all(path)

    def _after_move(self, item, old_path: Path, new_path: Path) -> None:
        """Renaming: the files follow."""
        mission_files.move_all(old_path, new_path)


def flown(flights: Iterable[Any]) -> Counter:
    """Number of flights logged from each mission, by its identifier."""
    return Counter(f.mission_id for f in flights if getattr(f, "mission_id", ""))


def sort_missions(missions: Iterable[Mission], today: date) -> list[Mission]:
    """The missions to come, the nearest first, then the past ones, the
    latest first."""
    missions = list(missions)
    coming = [m for m in missions if m.is_upcoming(today)]
    past = [m for m in missions if not m.is_upcoming(today)]
    coming.sort(key=lambda m: (m.day or "9999", m.name.casefold()))
    past.sort(key=lambda m: (m.day, m.name.casefold()), reverse=True)
    return coming + past


def procedure_steps(zone, day: date, today: date) -> list[zone_plan.Step]:
    """The procedures of the flight zone of a mission, with their deadlines
    counted from the day of the mission (core/zone_plan.py)."""
    planned = copy.copy(zone)
    planned.planned_from, planned.planned_to = day.isoformat(), ""
    return zone_plan.steps(planned, today)
