# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Deadlines of the team: the certificates of the remote pilots
(core/pilot.py) and the papers of the drones (core/drone.py).

A :class:`Deadline` is one dated paper: its kind, its number, when it was
obtained and until when it is valid. Its state on a day (:meth:`Deadline.
state`) is *expired*, *soon* (within :data:`WARN_DAYS`), *valid*, or
*no date* when its end of validity is not known.

Kinds of the remote pilots (France, read on 22 December 2026 in the map of
the theoretical exams of the DGAC, :data:`SOURCES`):

* **OPEN A1/A3**: certificate of the online training and exam on
  AlphaTango, for the subcategories A1 and A3, valid 5 years;
* **OPEN A2** (BAPD, *brevet d'aptitude de pilote à distance*: OPEN A1/A3,
  practical self-training and the additional exam), for A2 and, by
  equivalence, A1 and A3, valid 5 years;
* **CATS**, theoretical certificate of the standard scenarios (STS) of the
  specific category, valid 5 years;
* **CATT**, the former national theoretical certificate, and a
  *practical training* certificate, with no validity known here;
* *other*.

Kinds of the drones: liability **insurance**, AlphaTango
**registration**, **maintenance**, *other*: their dates are the team's.

:func:`pilot_issue` says whether a pilot holds a valid certificate for the
category of a flight on its day, and :func:`expired_on` which papers of a
drone are out of date then. These are **indicative** reminders, as the
other rules of the plugin: the regulations change, and the operational
authorisation of a flight in the specific category says which competence
it needs (no rule here for PDRA and authorisations).

Pure Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

# Kinds of the certificates of the remote pilots.
OPEN_A1_A3, OPEN_A2, CATS, CATT, PRACTICAL = (
    "open_a1_a3",
    "open_a2",
    "cats",
    "catt",
    "practical",
)
# Kinds of the papers of the drones.
INSURANCE, REGISTRATION, MAINTENANCE = "insurance", "registration", "maintenance"
OTHER = "other"

PILOT_KINDS = (OPEN_A1_A3, OPEN_A2, CATS, CATT, PRACTICAL, OTHER)
DRONE_KINDS = (INSURANCE, REGISTRATION, MAINTENANCE, OTHER)

#: Validity of a certificate, in years from the day it was obtained (an
#: end of validity is proposed from it, the user can change it).
VALIDITY_YEARS = {OPEN_A1_A3: 5, OPEN_A2: 5, CATS: 5}

#: Certificates covering each category of operation of the flight log
#: (core/flight.py CATEGORIES); the others have no rule here.
COVERS = {
    "A1": (OPEN_A1_A3, OPEN_A2),
    "A3": (OPEN_A1_A3, OPEN_A2),
    "A2": (OPEN_A2,),
    "STS": (CATS,),
}

#: Days before the end of validity from which a deadline is *soon*.
WARN_DAYS = 60

# States of a deadline on a day.
EXPIRED, SOON, VALID, NO_DATE = "expired", "soon", "valid", "no_date"
#: From the most to the least urgent.
STATES = (EXPIRED, SOON, NO_DATE, VALID)

# Issues of a pilot for a flight (pilot_issue).
NO_CERTIFICATE, CERTIFICATE_EXPIRED = "no_certificate", "certificate_expired"

#: Where the validity of the certificates was read, and when.
SOURCES = {
    "dgac_exams": (
        "DGAC – Cartographie des examens théoriques de télépilote",
        "https://www.ecologie.gouv.fr/sites/default/files/documents/"
        "Cartographie_examens_theoriques_telepilotes_0.pdf",
    ),
}
CHECKED = date(2026, 12, 22)


def parse_date(value: Any) -> date | None:
    """A ``YYYY-MM-DD`` date (the first ten characters of an ISO text), or
    None."""
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or len(value) < 10:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def add_years(day: date, years: int) -> date:
    """``day`` plus ``years`` years (28 February for a 29 February)."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


@dataclass
class Deadline:
    """One dated paper (dates as ``YYYY-MM-DD`` texts, "" when unknown)."""

    kind: str
    until: str = ""
    obtained: str = ""
    number: str = ""
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "number": self.number,
            "obtained": self.obtained,
            "until": self.until,
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, data: Any) -> Deadline | None:
        """Lenient reading: None for something that is not a deadline; a
        date that cannot be read is left empty."""
        if not isinstance(data, dict):
            return None
        kind = data.get("kind")
        if not isinstance(kind, str) or not kind.strip():
            return None

        def day(key: str) -> str:
            found = parse_date(data.get(key))
            return found.isoformat() if found else ""

        def text(key: str) -> str:
            value = data.get(key)
            return "" if value is None else str(value).strip()

        return cls(
            kind=kind.strip(),
            until=day("until"),
            obtained=day("obtained"),
            number=text("number"),
            note=text("note"),
        )

    def until_date(self) -> date | None:
        return parse_date(self.until)

    def state(self, on: date, warn_days: int = WARN_DAYS) -> str:
        """:data:`EXPIRED`, :data:`SOON`, :data:`VALID` or :data:`NO_DATE`
        on the day ``on``."""
        until = self.until_date()
        if until is None:
            return NO_DATE
        if until < on:
            return EXPIRED
        if until <= on + timedelta(days=warn_days):
            return SOON
        return VALID

    def days_left(self, on: date) -> int | None:
        until = self.until_date()
        return None if until is None else (until - on).days


def default_until(kind: str, obtained: date | None) -> date | None:
    """The end of validity of a certificate obtained on ``obtained``, when
    its validity is known (:data:`VALIDITY_YEARS`)."""
    years = VALIDITY_YEARS.get(kind)
    if years is None or obtained is None:
        return None
    return add_years(obtained, years) - timedelta(days=1)


def read_list(value: Any) -> list[Deadline]:
    """The deadlines of a JSON list (the others left out)."""
    if not isinstance(value, list):
        return []
    found = [Deadline.from_dict(item) for item in value]
    return [d for d in found if d is not None]


def worst_state(deadlines: Iterable[Deadline], on: date) -> str | None:
    """The most urgent state of ``deadlines`` (None if there is none)."""
    states = [d.state(on) for d in deadlines]
    return min(states, key=STATES.index) if states else None


def urgent(deadlines: Iterable[Deadline], on: date) -> list[Deadline]:
    """The deadlines expired or soon on ``on``, the earliest first."""
    found = [d for d in deadlines if d.state(on) in (EXPIRED, SOON)]
    return sorted(found, key=lambda d: d.until)


def expired_on(deadlines: Iterable[Deadline], on: date) -> list[Deadline]:
    """The deadlines out of date on ``on`` (the day of a flight)."""
    return [d for d in deadlines if d.state(on, 0) == EXPIRED]


def pilot_issue(
    deadlines: Iterable[Deadline], category: str, on: date, drone_class: str = ""
) -> str | None:
    """Whether a pilot holding ``deadlines`` lacks a valid certificate for
    a flight of ``category`` on ``on``: :data:`NO_CERTIFICATE`,
    :data:`CERTIFICATE_EXPIRED`, or None (covered, or no rule for the
    category: PDRA, authorisation; or a C0 drone in A1, for which the
    training is only recommended)."""
    kinds = COVERS.get(category)
    if not kinds or (category == "A1" and drone_class == "C0"):
        return None
    held = [d for d in deadlines if d.kind in kinds]
    if not held:
        return NO_CERTIFICATE
    if all(d.state(on, 0) == EXPIRED for d in held):
        return CERTIFICATE_EXPIRED
    return None
