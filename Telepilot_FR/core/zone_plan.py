# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The procedures of a flight zone and their deadlines.

A flight zone (core/zone.py) keeps its procedures and where they stand
(:class:`~Telepilot_FR.core.zone.ProcedureState`: to do, requested,
obtained, not needed) and the days planned for its next flights. This
module says, for each procedure, **when** it must be asked
(:func:`window`), and what that means on a day (:func:`steps`):

=======================  ==============================================
Procedure                When (before the first day of the flights)
=======================  ==============================================
ZICAD derogation         60 days at least (two months)
Core of a national park  60 days (up to two months for the Écrins)
Public forest (ONF)      60 days at least (two months)
Night derogation         30 days at least
Declaration to the       from 30 to 10 working days before (Sundays and
prefect (agglomeration)  public holidays not counted, core/workdays.py)
Notification to the      for each day of flights: from two days before
armed forces             at 4:00 to that day at 4:00 (Paris time)
UAS zone, other          no lead time known: by the authority
=======================  ==============================================

The figures are those of core/procedures.py, read in their sources (each
procedure gives its source on the checks page): **indicative** reminders,
the authorities may answer later or ask for more.

The checks of a zone bring its procedures (:func:`found_procedures`): only
those that are a request to someone (:data:`TRACKED`); the reminders
(night, gatherings, private property...) stay on the checks page. Others
are added by hand (:data:`MANUAL`).

Pure Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from Telepilot_FR.core import procedures as rules
from Telepilot_FR.core import workdays
from Telepilot_FR.core import zone as zones

#: A procedure typed by hand, with no rule.
OTHER = "other"

#: Procedures of the checks kept in a zone: requests to someone.
TRACKED = (
    rules.ZICAD,
    rules.PARK_CORE,
    rules.PUBLIC_FOREST,
    rules.SIA_ZONE,
    rules.AGGLOMERATION,
    rules.MILITARY_NOTICE,
)
#: Procedures offered to add by hand.
MANUAL = (
    rules.AGGLOMERATION,
    rules.NIGHT,
    rules.MILITARY_NOTICE,
    rules.ZICAD,
    rules.PARK_CORE,
    rules.PUBLIC_FOREST,
    OTHER,
)

#: Calendar days of notice before the first day of the flights.
NOTICE_DAYS = {
    rules.ZICAD: rules.ZICAD_NOTICE_DAYS,
    rules.PARK_CORE: rules.ZICAD_NOTICE_DAYS,  # up to two months (Écrins)
    rules.PUBLIC_FOREST: rules.ONF_NOTICE_DAYS,
    rules.NIGHT: rules.NIGHT_NOTICE_DAYS,
}

#: Days before the latest day from which a procedure to do is *due*.
DUE_DAYS = 14

# States of a procedure on a day, from the most to the least urgent.
LATE = "late"  # to do, its latest day is past
ENDS = "ends"  # obtained, but its validity ends before the last day of flights
DUE = "due"  # to do, its latest day within DUE_DAYS
OPEN = "open"  # to do, it can be asked now
WAIT = "wait"  # to do, too early to ask it (declaration, notification)
TO_DO = "to_do"  # to do, no lead time known or no day planned
REQUESTED = "requested"  # asked, waiting for the answer
DONE = "done"  # obtained, or not needed
STATES = (LATE, ENDS, DUE, OPEN, WAIT, TO_DO, REQUESTED, DONE)


@dataclass(frozen=True)
class Window:
    """When a procedure is asked for flights starting on a day.

    :ivar earliest: not before this day (None: no limit).
    :ivar latest: at the latest this day (None: no lead time known).
    :ivar each_day: True when it is asked again for each day of flights
        (the notification to the armed forces, at 4:00 Paris time).
    """

    earliest: date | None
    latest: date | None
    each_day: bool = False


@dataclass(frozen=True)
class Step:
    """A procedure of a zone, its window and its state on a day."""

    procedure: zones.ProcedureState
    window: Window | None
    state: str


def parse_day(value: str) -> date | None:
    try:
        return date.fromisoformat((value or "")[:10])
    except ValueError:
        return None


def planned_days(zone: zones.FlightZone) -> tuple[date | None, date | None]:
    """``(first, last)`` day of the flights planned in ``zone`` (the last
    is the first for one day; None when no day is planned)."""
    first = parse_day(zone.planned_from)
    last = parse_day(zone.planned_to) or first
    if first is not None and last is not None and last < first:
        last = first
    return first, last


def window(code: str, first_day: date | None, department: str = "") -> Window | None:
    """When the procedure ``code`` is asked for flights starting on
    ``first_day``; None when no day is planned or no lead time is known."""
    if first_day is None:
        return None
    if code in NOTICE_DAYS:
        return Window(None, first_day - timedelta(days=NOTICE_DAYS[code]))
    if code == rules.AGGLOMERATION:
        return Window(
            workdays.earliest_declaration(
                first_day, rules.PREFECT_NOTICE_MAX_WORKING_DAYS, department
            ),
            workdays.latest_declaration(
                first_day, rules.PREFECT_NOTICE_WORKING_DAYS, department
            ),
        )
    if code == rules.MILITARY_NOTICE:
        return Window(
            first_day - timedelta(days=rules.MILITARY_NOTICE_DAYS),
            first_day,
            each_day=True,
        )
    return None


def state(
    procedure: zones.ProcedureState,
    found: Window | None,
    today: date,
    last_day: date | None = None,
) -> str:
    """The state of ``procedure`` on ``today`` (:data:`STATES`)."""
    if procedure.status == zones.NOT_NEEDED:
        return DONE
    if procedure.status == zones.OBTAINED:
        until = parse_day(procedure.valid_until)
        if until is not None and last_day is not None and until < last_day:
            return ENDS
        return DONE
    if procedure.status == zones.REQUESTED:
        return REQUESTED
    if found is None or found.latest is None:
        return TO_DO
    if today > found.latest:
        return LATE
    if found.earliest is not None and today < found.earliest:
        return WAIT
    if (found.latest - today).days <= DUE_DAYS:
        return DUE
    return OPEN


def steps(zone: zones.FlightZone, today: date, department: str = "") -> list[Step]:
    """The procedures of ``zone`` with their window and state on ``today``,
    the most urgent first."""
    first, last = planned_days(zone)
    found = []
    for procedure in zone.procedures:
        win = window(procedure.code, first, department)
        found.append(Step(procedure, win, state(procedure, win, today, last)))
    found.sort(
        key=lambda step: (
            STATES.index(step.state),
            step.window.latest if step.window and step.window.latest else date.max,
        )
    )
    return found


def worst(found: Iterable[Step]) -> str | None:
    """The most urgent state of ``found`` (None if there is none)."""
    states = [step.state for step in found]
    return min(states, key=STATES.index) if states else None


def long_declaration(zone: zones.FlightZone) -> bool:
    """True when the days planned span more than 7 days (first and last
    counted): a declaration to the prefect for them needs supporting
    documents (DSAC guide of the specific category, § 19.5)."""
    first, last = planned_days(zone)
    return first is not None and last is not None and (last - first).days + 1 > 7


def label_of(procedure: rules.Procedure) -> str:
    """What a procedure of the checks is about, to tell it from another
    one of the same kind in the zone (the site, the forest, the zone)."""
    facts = procedure.facts
    if procedure.code == rules.ZICAD:
        return ", ".join(str(site) for site in facts.get("sites") or [] if site)
    return str(facts.get("name") or "").strip()


def found_procedures(found: Iterable[rules.Procedure]) -> list[tuple[str, str]]:
    """``(code, label)`` of the procedures of the checks a zone keeps
    (:data:`TRACKED`), without repeats."""
    out: list[tuple[str, str]] = []
    for procedure in found:
        if procedure.code not in TRACKED:
            continue
        key = (procedure.code, label_of(procedure))
        if key not in out:
            out.append(key)
    return out


def add_found(zone: zones.FlightZone, found: Iterable[tuple[str, str]]) -> int:
    """Add to ``zone`` the procedures ``(code, label)`` it does not have
    yet (to do); those it has keep where they stand. Returns how many were
    added."""
    added = 0
    for code, label in found:
        if zone.procedure(code, label) is None:
            zone.add_procedure(code, label)
            added += 1
    return added
