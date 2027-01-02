# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What is left to do for the flights of the team, in one list.

Everything is already known, but in three tabs: the procedures of the flight
zones, the missions to check or to debrief, the certificates and papers of the
pilots and of the drones, the UAS zones imported. :func:`collect` puts it
together, without QGIS and without network, in three groups:

* :data:`LATE`: a date is past;
* :data:`WEEK`: within :data:`WEEK_DAYS` days;
* :data:`LATER`: known, but it can wait.

What depends on a flight is counted from the next one: a procedure of a zone
where no flight is planned is not in the list. The team decides, this list
only reminds: that it is empty does not mean that a flight is allowed.
"""

from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core import links, sia, zone_plan

LATE, WEEK, LATER = "late", "week", "later"
GROUPS = (LATE, WEEK, LATER)

#: Kinds of tasks.
PROCEDURE = "procedure"  # of a flight zone, for its next flight
CHECK = "check"  # a mission to come, to check (again)
DEBRIEF = "debrief"  # a mission past, without a flight logged
DEADLINE = "deadline"  # a certificate of a pilot, a paper of a drone
SIA = "sia"  # the UAS zones imported are those of a past cycle
KINDS = (PROCEDURE, CHECK, DEBRIEF, DEADLINE, SIA)

WEEK_DAYS = 7
#: The checks of a mission older than this are to make again when its day comes
#: within :data:`WEEK_DAYS`.
CHECKS_DAYS = 7


@dataclass(frozen=True)
class Task:
    """One line of the list.

    :ivar kind: :data:`KINDS`.
    :ivar group: :data:`GROUPS`.
    :ivar when: the date it is sorted by, if any.
    :ivar item: the flight zone, the mission, the pilot or the drone it is
        about (None for the UAS zones).
    :ivar detail: the step of the procedure (core/zone_plan.py), the deadline
        (core/deadline.py), the day of the last checks ("" for none) or the
        effective date of the UAS zones.
    :ivar flight: the day of the flight it is for, if any.
    """

    kind: str
    group: str
    when: date | None
    item: Any
    detail: Any = None
    flight: date | None = None


def _group(when: date | None, today: date) -> str:
    if when is None:
        return LATER
    if when < today:
        return LATE
    return WEEK if (when - today).days <= WEEK_DAYS else LATER


def _without_copies(items: Iterable[Any], wanted=()) -> list[Any]:
    """One card of each: a zone or a drone copied to a team library is there
    twice. The one a mission points at (``wanted``) is kept first."""
    kept: list[Any] = []
    for item in sorted(items, key=lambda i: i.id not in wanted):
        if not any(links.same(item, other) for other in kept):
            kept.append(item)
    return kept


def _procedures(zones, coming, today: date) -> list[Task]:
    """The procedures still open of the zones where a flight is planned: by a
    mission, or by the days written on the zone itself."""
    zones = list(zones)
    wanted = {m.place.zone_id for m in coming if m.place is not None}
    found = []
    for zone in _without_copies(zones, wanted):
        ids = links.ids_of(zone, zones)
        days = [
            m.date
            for m in coming
            if m.date is not None and m.place is not None and m.place.zone_id in ids
        ]
        first, last = zone_plan.planned_days(zone)
        if last is not None and last >= today:
            days += [max(first, today), last]
        if not days:
            continue
        flight = min(days)
        planned = copy.copy(zone)
        planned.planned_from = flight.isoformat()
        planned.planned_to = max(days).isoformat()
        for step in zone_plan.steps(planned, today):
            when = step.window.latest if step.window is not None else None
            if step.state == zone_plan.DONE:
                continue
            if step.state in (zone_plan.LATE, zone_plan.ENDS):
                group = LATE
            elif step.state == zone_plan.REQUESTED:
                # Nothing to do but to wait, until the flight is close.
                when = flight
                group = _group(flight, today)
                if group == LATER:
                    continue
            elif step.state == zone_plan.WAIT:
                when = step.window.earliest
                group = _group(when, today)
            else:
                when = when or flight
                group = _group(when, today)
            found.append(Task(PROCEDURE, group, when, zone, step, flight))
    return found


def _checks(coming, today: date) -> list[Task]:
    """The missions to come never checked, and those whose checks are old while
    the day comes."""
    found = []
    for mission in coming:
        day = mission.date
        if day is None:
            continue
        checked = zone_plan.parse_day(str(mission.last_checks.get("date") or ""))
        if checked is not None:
            left, age = (day - today).days, (today - checked).days
            # The day before and the day itself: checks of one of these two days.
            if not (
                (left <= WEEK_DAYS and age > CHECKS_DAYS) or (left <= 1 and age > 1)
            ):
                continue
        detail = checked.isoformat() if checked is not None else ""
        found.append(Task(CHECK, _group(day, today), day, mission, detail, day))
    return found


def _papers(owners, today: date) -> list[Task]:
    """The certificates and papers expired, or soon (core/deadline.py)."""
    return [
        Task(
            DEADLINE,
            _group(paper.until_date(), today),
            paper.until_date(),
            owner,
            paper,
        )
        for owner, papers in owners
        for paper in deadlines.urgent(papers, today)
    ]


def collect(
    today: date,
    zones: Iterable[Any] = (),
    coming: Iterable[Any] = (),
    past: Iterable[Any] = (),
    pilots: Iterable[Any] = (),
    drones: Iterable[Any] = (),
    sia_date: date | None = None,
) -> list[Task]:
    """What is left to do, the most urgent first.

    :param zones: the flight zones of the libraries.
    :param coming: the missions to come and not flown.
    :param past: the missions past without a flight logged, to debrief.
    :param sia_date: effective date of the UAS zones in use, None if none was
        imported (the checks say it; not everyone uses them).
    """
    coming = list(coming)
    tasks = _procedures(zones, coming, today) + _checks(coming, today)
    tasks += [Task(DEBRIEF, LATE, m.date, m, None, m.date) for m in past]
    tasks += _papers([(p, p.certificates) for p in pilots], today)
    tasks += _papers([(d, d.deadlines) for d in _without_copies(drones)], today)
    if sia_date is not None and sia.status(sia_date, today) == sia.OUTDATED:
        over = sia_date + timedelta(days=sia.AIRAC_DAYS)
        tasks.append(Task(SIA, LATE, over, None, sia_date))
    return sorted(
        tasks,
        key=lambda task: (
            GROUPS.index(task.group),
            task.when or date.max,
            KINDS.index(task.kind),
        ),
    )


def pressing(tasks: Iterable[Task]) -> tuple[int, int]:
    """How many are late, and how many are for this week."""
    groups = [task.group for task in tasks]
    return groups.count(LATE), groups.count(WEEK)
