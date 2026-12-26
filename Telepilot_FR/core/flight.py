# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The flight log: one flight per JSON file, in the libraries.

A flight is kept like a drone card (core/drone.py): one small JSON file in
the ``flights`` sub-folder of a library (core/library.py), personal or of
a team (a folder shared by Nextcloud), with the protections of the item
stores (core/item_store.py): atomic writes, detection of a colleague's
change, conflict copies, files not downloaded yet skipped. A team library
thus holds the flight log of the team.

File format (``format`` = ``telepilote-flight``, ``format_version`` = 1)::

    {
      "format": "telepilote-flight",
      "format_version": 1,
      "id": "0b6e…",                       stable identifier
      "name": "2026-12-21 14:30 – Montpellier – Mavic",
      "start": "2026-12-21T14:30:00+01:00", local time of the flight
      "duration_min": 25,
      "drone_id": "9f1c…",                 the card of the inventory
      "drone_name": "Mavic",               copied: kept if the card goes
      "pilot": "Sylvain Théry",
      "place": "Montpellier",
      "zone_id": "5d1e…", "zone_name": "…",  the flight zone, if any
      "mission_id": "…",                     the mission, if any
      "lon": 3.8767, "lat": 43.6108,       take-off point (WGS 84)
      "area": [3.87, 43.60, 3.89, 43.62],  mission area (west, south,
                                            east, north), or null
      "category": "A2",                    A1, A2, A3, STS, PDRA, specific
      "purpose": "photo",                  leisure, photo, inspection,
                                            mapping, training, other
      "batteries": 2,
      "checks_status": "limited",          worst status of the checks
      "checks_date": "2026-12-21T13:05:00+00:00",
      "sheet": "/…/Telepilote_FR_point_2026-12-21.pdf",
      "notes": "",
      "plugins": {"flypath_plus": {"text": "Oblique, 60 m", "data": {…}}},
                                           the plan flown, said by another
                                            plugin (core/flight_details.py),
                                            only written when there is one
      "created": "…", "modified": "…", "modified_by": "…"
    }

Keys this version does not know are kept (``extra``) and written back.
The name is made from the start, the place and the drone
(:func:`flight_name`); two flights with the same name are told apart by
the store (" (2)").

The log is kept for the remote pilot and the team (activity of each
drone, hours, places): Télépilote FR does not present it as a regulatory
record.

Pure Python, unit tested.
"""

from __future__ import annotations

import copy
import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from Telepilot_FR.core import drone as drone_rules
from Telepilot_FR.core.flight_details import text_of
from Telepilot_FR.core.item import (
    ItemFormatError,
    new_id,
    now_iso,
    stable_id,
    valid_id,
)
from Telepilot_FR.core.item_store import ItemStore

FORMAT_ID = "telepilote-flight"
FORMAT_VERSION = 1

#: Namespace of the identifiers derived from file names.
ID_NAMESPACE = "telepilote-flight"

#: Categories of operation: the subcategories of the open category, then
#: the specific category (standard scenario, PDRA, authorisation).
CATEGORIES = ("A1", "A2", "A3", "STS", "PDRA", "specific")

#: Purposes of a flight.
PURPOSES = ("leisure", "photo", "inspection", "mapping", "training", "other")

#: Category proposed for a drone, by its class marking: C0 and C1 fly in
#: A1, C2 in A2, C3, C4 and drones without class in A3, C5 and C6 in the
#: standard scenarios of the specific category.
_CATEGORY_BY_CLASS = {
    "C0": "A1",
    "C1": "A1",
    "C2": "A2",
    "C3": "A3",
    "C4": "A3",
    "C5": "STS",
    "C6": "STS",
    drone_rules.NO_CLASS: "A3",
}

_KNOWN_KEYS = {
    "format",
    "format_version",
    "id",
    "name",
    "start",
    "duration_min",
    "drone_id",
    "drone_name",
    "pilot",
    "place",
    "zone_id",
    "zone_name",
    "mission_id",
    "lon",
    "lat",
    "area",
    "category",
    "purpose",
    "batteries",
    "checks_status",
    "checks_date",
    "sheet",
    "notes",
    "plugins",
    "created",
    "modified",
    "modified_by",
}


class FlightFormatError(ItemFormatError):
    """Raised when a dictionary (or a file) is not a valid flight."""


def default_category(class_mark: str) -> str:
    """Category proposed for a drone of this class ("" if unknown)."""
    return _CATEGORY_BY_CLASS.get(class_mark or "", "")


def local_now() -> str:
    """The current local time, to the minute, with its offset."""
    return datetime.now().astimezone().replace(second=0, microsecond=0).isoformat()


def flight_name(start: str, place: str = "", drone_name: str = "") -> str:
    """``2026-12-21 14:30 – Montpellier – Mavic`` (the parts known)."""
    try:
        moment = datetime.fromisoformat(start)
        when = f"{moment:%Y-%m-%d %H:%M}"
    except (TypeError, ValueError):
        when = str(start or "")
    return " – ".join(part for part in (when, place, drone_name) if part) or "flight"


def _number(value: Any, kind=float):
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return kind(value)
    except (TypeError, ValueError):
        return None


@dataclass
class Flight:
    """One flight of the log (see the module docstring)."""

    #: Kind of item, used in user messages.
    KIND = "flight"

    name: str
    start: str = ""
    duration_min: int | None = None
    drone_id: str = ""
    drone_name: str = ""
    pilot: str = ""
    place: str = ""
    zone_id: str = ""
    zone_name: str = ""
    #: The mission it was logged from (core/mission.py), "" if none.
    mission_id: str = ""
    lon: float | None = None
    lat: float | None = None
    area: tuple[float, float, float, float] | None = None
    category: str = ""
    purpose: str = ""
    batteries: int | None = 1
    checks_status: str = ""
    checks_date: str = ""
    sheet: str = ""
    notes: str = ""
    #: What other plugins say of the flight (core/flight_details.py), by key.
    plugins: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=new_id)
    created: str = field(default_factory=now_iso)
    modified: str = field(default_factory=now_iso)
    modified_by: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None
    source_hash: str = ""

    @classmethod
    def new(
        cls,
        start: str | None = None,
        place: str = "",
        aircraft: drone_rules.Drone | None = None,
        **values,
    ) -> Flight:
        """A new flight, named from its start, place and drone; the
        category follows the class of the drone."""
        start = start or local_now()
        flight = cls(
            name=flight_name(start, place, aircraft.name if aircraft else ""),
            start=start,
            place=place,
            drone_id=aircraft.id if aircraft else "",
            drone_name=aircraft.name if aircraft else "",
            category=default_category(drone_rules.rule_class(aircraft))
            if aircraft
            else "",
        )
        for key, value in values.items():
            setattr(flight, key, value)
        return flight

    @property
    def moment(self) -> datetime | None:
        """The start as a date and time, None if unreadable."""
        try:
            return datetime.fromisoformat(self.start)
        except (TypeError, ValueError):
            return None

    def rename_from_fields(self) -> None:
        """Name made again from the start, place and drone (after an edit)."""
        self.name = flight_name(self.start, self.place, self.drone_name)

    def touch(self, modified_by: str | None = None) -> None:
        """Update the modification time (and author) before re-saving."""
        self.modified = now_iso()
        if modified_by is not None:
            self.modified_by = modified_by

    def copy(self) -> Flight:
        return copy.deepcopy(self)

    def as_new(self) -> Flight:
        """Copy that is a different flight: new id, dates, no file yet."""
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
                "start": self.start,
                "duration_min": self.duration_min,
                "drone_id": self.drone_id,
                "drone_name": self.drone_name,
                "pilot": self.pilot,
                "place": self.place,
                "zone_id": self.zone_id,
                "zone_name": self.zone_name,
                "mission_id": self.mission_id,
                "lon": self.lon,
                "lat": self.lat,
                "area": list(self.area) if self.area else None,
                "category": self.category,
                "purpose": self.purpose,
                "batteries": self.batteries,
                "checks_status": self.checks_status,
                "checks_date": self.checks_date,
                "sheet": self.sheet,
                "notes": self.notes,
                "created": self.created,
                "modified": self.modified,
                "modified_by": self.modified_by,
            }
        )
        if self.plugins:
            data["plugins"] = copy.deepcopy(self.plugins)
        return data

    def plan_text(self) -> str:
        """The plan flown, in words, "" if it was not said."""
        texts = (text_of(kept) for kept in self.plugins.values())
        return ", ".join(text for text in texts if text)

    @classmethod
    def from_dict(cls, data: Any, path: Path | None = None) -> Flight:
        """Build a flight from a dictionary read from JSON, validating it.

        Values that do not fit (a text as duration...) are read as not set.

        :raises FlightFormatError: not a flight this version can read.
        """
        where = f" ({path.name})" if path else ""
        if not isinstance(data, dict):
            raise FlightFormatError(f"Not a JSON object{where}")
        if data.get("format") != FORMAT_ID:
            raise FlightFormatError(f"Not a Télépilote FR flight{where}")
        version = data.get("format_version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise FlightFormatError(f"Invalid format version{where}")
        if version > FORMAT_VERSION:
            raise FlightFormatError(
                f"Flight written by a newer Télépilote FR (format {version}, "
                f"this version reads up to {FORMAT_VERSION}){where}"
            )
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise FlightFormatError(f"Flight without a name{where}")
        item_id = data.get("id")
        if not valid_id(item_id):
            item_id = stable_id(path.name, ID_NAMESPACE) if path else new_id()

        def text(key: str) -> str:
            value = data.get(key)
            return "" if value is None else str(value).strip()

        area = data.get("area")
        try:
            area = tuple(float(v) for v in area) if area else None
        except (TypeError, ValueError):
            area = None
        return cls(
            name=name.strip(),
            start=text("start"),
            duration_min=_number(data.get("duration_min"), int),
            drone_id=text("drone_id"),
            drone_name=text("drone_name"),
            pilot=text("pilot"),
            place=text("place"),
            zone_id=text("zone_id"),
            zone_name=text("zone_name"),
            mission_id=text("mission_id"),
            lon=_number(data.get("lon")),
            lat=_number(data.get("lat")),
            area=area if area and len(area) == 4 else None,
            category=text("category"),
            purpose=text("purpose"),
            batteries=_number(data.get("batteries"), int),
            checks_status=text("checks_status"),
            checks_date=text("checks_date"),
            sheet=text("sheet"),
            notes=text("notes"),
            plugins=(
                dict(data["plugins"]) if isinstance(data.get("plugins"), dict) else {}
            ),
            id=item_id,
            created=text("created") or now_iso(),
            modified=text("modified") or text("created") or now_iso(),
            modified_by=text("modified_by"),
            extra={k: v for k, v in data.items() if k not in _KNOWN_KEYS},
            path=path,
        )


def from_report(
    report: Any,
    aircraft: drone_rules.Drone | None = None,
    sheet: str = "",
    pilot: str = "",
    now: datetime | None = None,
) -> Flight:
    """A new flight filled in from checks (core/verification.py
    ``Report``): the day of the flight (at the current time), the point or
    the area, the flight zone checked (its name as place) or else the
    first commune of the contacts, the worst status, the PDF sheet; the
    drone chosen and the pilot.

    :param now: the current local time (tests).
    """
    now = (now or datetime.now().astimezone()).replace(second=0, microsecond=0)
    start = datetime.combine(report.day, now.timetz()).isoformat()
    communes = getattr(report.contacts, "communes", ()) or ()
    place = communes[0][1] if communes else ""
    zone_id = getattr(report, "zone_id", "") or ""
    zone_name = getattr(report, "zone_name", "") or ""
    area = report.area.lonlat() if getattr(report, "area", None) else None
    return Flight.new(
        start,
        zone_name or place,
        aircraft,
        pilot=pilot,
        zone_id=zone_id,
        zone_name=zone_name,
        lon=round(report.lon, 6),
        lat=round(report.lat, 6),
        area=tuple(round(v, 6) for v in area) if area else None,
        checks_status=report.worst(),
        checks_date=now_iso(),
        sheet=sheet,
    )


def from_mission(
    day: date,
    place: Any,
    aircraft: drone_rules.Drone | None = None,
    pilot: str = "",
    checks: dict[str, Any] | None = None,
    sheet: str = "",
    now: datetime | None = None,
) -> Flight:
    """A new flight filled in from a mission saved, whose checks are no longer
    shown (it was opened again after the flight).

    :param place: its place (core/mission.py ``Place``), or None.
    :param checks: the last checks it keeps (``status``, ``date``).
    """
    now = (now or datetime.now().astimezone()).replace(second=0, microsecond=0)
    checks = checks or {}
    known = place is not None and place.lon is not None and place.lat is not None
    return Flight.new(
        datetime.combine(day, now.timetz()).isoformat(),
        place.zone_name if place is not None else "",
        aircraft,
        pilot=pilot,
        zone_id=place.zone_id if place is not None else "",
        zone_name=place.zone_name if place is not None else "",
        lon=round(place.lon, 6) if known else None,
        lat=round(place.lat, 6) if known else None,
        area=(
            tuple(round(v, 6) for v in place.box)
            if place is not None and place.box
            else None
        ),
        checks_status=str(checks.get("status") or ""),
        checks_date=str(checks.get("date") or ""),
        sheet=sheet,
    )


class FlightStore(ItemStore):
    """Access to the flights of one folder."""

    def __init__(self, directory: Path):
        super().__init__(directory, Flight, slug_fallback="flight")

    def add(self, flight: Flight) -> Path:
        """Save a new flight under a free name (" (2)" for a second flight
        of the same minute, place and drone)."""
        flight.name = self.unique_name(flight.name)
        return self.save(flight)


# ----------------------------------------------------------------------
# Totals and export
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class Totals:
    """Number of flights and minutes flown.

    :ivar untimed: how many of these flights have no duration: their time is
        not in the minutes.
    """

    flights: int = 0
    minutes: int = 0
    last: str = ""  # start of the latest flight
    untimed: int = 0

    @property
    def hours(self) -> float:
        return self.minutes / 60


def totals_of(flights: Iterable[Flight]) -> Totals:
    """The totals of these flights together."""
    found = Totals()
    for flight in flights:
        found = _with(found, flight)
    return found


def _with(totals: Totals, flight: Flight) -> Totals:
    """``totals`` with one more flight."""
    return Totals(
        totals.flights + 1,
        totals.minutes + (flight.duration_min or 0),
        max(totals.last, flight.start),
        totals.untimed + (0 if flight.duration_min else 1),
    )


def _totals_by(flights: Iterable[Flight], key: str) -> dict[str, Totals]:
    found: dict[str, Totals] = {}
    for flight in flights:
        value = getattr(flight, key)
        if not value:
            continue
        found[value] = _with(found.get(value, Totals()), flight)
    return found


def totals_by_drone(flights: Iterable[Flight]) -> dict[str, Totals]:
    """Totals of each drone, by the identifier of its card."""
    return _totals_by(flights, "drone_id")


def totals_by_zone(flights: Iterable[Flight]) -> dict[str, Totals]:
    """Totals of each flight zone, by its identifier."""
    return _totals_by(flights, "zone_id")


def sum_totals(totals: dict[str, Totals], ids: Iterable[str]) -> Totals:
    """The totals of one drone, or zone, that has several cards: the flights
    noted on each of them (core/links.py ``ids_of``)."""
    found = Totals()
    for item_id in ids:
        part = totals.get(item_id, Totals())
        found = Totals(
            found.flights + part.flights,
            found.minutes + part.minutes,
            max(found.last, part.last),
            found.untimed + part.untimed,
        )
    return found


#: The plan flown, in words (:meth:`Flight.plan_text`).
PLAN_COLUMN = "plan"

#: Columns of the CSV export, in order.
CSV_COLUMNS = (
    "start",
    "duration_min",
    "drone_name",
    "pilot",
    "place",
    "zone_name",
    "lat",
    "lon",
    "category",
    "purpose",
    "batteries",
    "checks_status",
    "sheet",
    "notes",
    "id",
    "drone_id",
    PLAN_COLUMN,
)


def to_csv(flights: Iterable[Flight], delimiter: str = ";") -> str:
    """The flights as CSV text, newest first: one header line (the keys of
    :data:`CSV_COLUMNS`), then one line per flight. A semicolon by default,
    as spreadsheets expect in French; written with a BOM by
    :func:`write_csv` so that they read the accents."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=delimiter, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for flight in sorted(flights, key=lambda f: f.start, reverse=True):
        data = {**flight.to_dict(), PLAN_COLUMN: flight.plan_text()}
        writer.writerow(["" if data[c] is None else data[c] for c in CSV_COLUMNS])
    return out.getvalue()


def write_csv(flights: Iterable[Flight], path: Path, delimiter: str = ";") -> Path:
    """Write :func:`to_csv` to ``path`` (UTF-8 with BOM)."""
    # newline="": the CSV lines already end with CRLF (no translation).
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        stream.write(to_csv(flights, delimiter))
    return Path(path)
