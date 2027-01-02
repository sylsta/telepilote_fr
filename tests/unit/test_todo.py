# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What is left to do, from every tab (core/todo.py)."""

from datetime import date, timedelta

from Telepilot_FR.core import procedures, todo, zone_plan
from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.links import library_copy
from Telepilot_FR.core.mission import ZONE, Mission, Place
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.core.zone import FlightZone, ProcedureState

TODAY = date(2027, 1, 4)


def _in(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


def _mission(name, days, zone=None, **kwargs) -> Mission:
    place = Place(ZONE, 3.8, 43.7, None, zone.id, zone.name) if zone else None
    return Mission(
        name=name, day=_in(days) if days is not None else "", place=place, **kwargs
    )


def _said(tasks):
    return [(t.kind, t.group, getattr(t.item, "name", "")) for t in tasks]


def test_missions_to_check_and_to_debrief():
    coming = [
        _mission("never", 3),
        _mission("far", 30),
        _mission("fresh", 3, last_checks={"date": _in(-1)}),
        _mission("old", 5, last_checks={"date": _in(-10)}),
        _mission("tomorrow", 1, last_checks={"date": _in(-3)}),
        _mission("today", 0, last_checks={"date": _in(-1)}),
        _mission("far and old", 20, last_checks={"date": _in(-10)}),
        _mission("no day", None),
    ]
    tasks = todo.collect(TODAY, coming=coming, past=[_mission("done", -2)])
    assert _said(tasks) == [
        ("debrief", "late", "done"),
        ("check", "week", "tomorrow"),
        ("check", "week", "never"),
        ("check", "week", "old"),
        ("check", "later", "far"),
    ]
    assert tasks[1].detail == _in(-3) and tasks[2].detail == ""
    assert todo.pressing(tasks) == (1, 3)


def test_procedures_count_from_the_next_flight():
    zone = FlightZone(
        name="Vines",
        procedures=[
            ProcedureState(procedures.ZICAD),
            ProcedureState("other", "Town hall"),
            ProcedureState("other", "Owner", status="requested"),
            ProcedureState("other", "Farmer", status="obtained"),
        ],
    )
    # No flight planned there: nothing to ask yet.
    assert todo.collect(TODAY, [zone]) == []
    # Two missions: the nearest one counts.
    missions = [_mission("far", 200, zone), _mission("near", 90, zone)]
    tasks = [
        t for t in todo.collect(TODAY, [zone], missions) if t.kind == todo.PROCEDURE
    ]
    notice = zone_plan.NOTICE_DAYS[procedures.ZICAD]
    assert [(t.detail.procedure.label, t.group) for t in tasks] == [
        ("", "later"),
        ("Town hall", "later"),
    ]
    assert tasks[0].when == TODAY + timedelta(days=90 - notice)
    assert tasks[0].flight == TODAY + timedelta(days=90)
    # The flight is close: the notice is past, and an answer is awaited.
    tasks = todo.collect(TODAY, [zone], [_mission("near", 5, zone)])
    assert [
        (t.detail.procedure.label, t.group) for t in tasks if t.kind == "procedure"
    ] == [("", "late"), ("Town hall", "week"), ("Owner", "week")]
    # The days written on the zone, without any mission; not once they are over.
    zone.planned_from, zone.planned_to = _in(-1), _in(2)
    tasks = todo.collect(TODAY, [zone])
    assert {t.flight for t in tasks} == {TODAY}
    zone.planned_to = _in(-1)
    assert todo.collect(TODAY, [zone]) == []


def test_an_authorisation_ending_before_the_last_flight():
    zone = FlightZone(
        name="Park",
        procedures=[ProcedureState("other", status="obtained", valid_until=_in(20))],
    )
    near, far = _mission("near", 10, zone), _mission("far", 40, zone)
    assert not [t for t in todo.collect(TODAY, [zone], [near]) if t.item is zone]
    (task,) = [t for t in todo.collect(TODAY, [zone], [near, far]) if t.item is zone]
    assert task.detail.state == zone_plan.ENDS and task.group == todo.LATE


def test_copies_are_told_once():
    zone = FlightZone(name="Vines", procedures=[ProcedureState("other", "Owner")])
    shared = library_copy(zone)
    drone = Drone(name="Mavic", deadlines=[Deadline("insurance", until=_in(-1))])
    tasks = todo.collect(
        TODAY,
        [zone, shared],
        [_mission("near", 3, shared)],
        drones=[drone, library_copy(drone)],
    )
    # The card the mission points at.
    assert [t.item for t in tasks if t.kind == "procedure"] == [shared]
    assert [t.item for t in tasks if t.kind == "deadline"] == [drone]


def test_papers_and_zones_of_the_sia():
    pilot = Pilot(
        name="Alice",
        certificates=[
            Deadline("open_a2", until=_in(40)),
            Deadline("open_a1_a3", until=_in(400)),
            Deadline("other"),
        ],
    )
    drone = Drone(name="Mavic", deadlines=[Deadline("insurance", until=_in(6))])
    tasks = todo.collect(
        TODAY, pilots=[pilot], drones=[drone], sia_date=TODAY - timedelta(days=28)
    )
    assert _said(tasks) == [
        ("sia", "late", ""),
        ("deadline", "week", "Mavic"),
        ("deadline", "later", "Alice"),
    ]
    # The cycle in force, or none imported: nothing to say.
    for day in (TODAY - timedelta(days=27), TODAY + timedelta(days=3), None):
        assert todo.collect(TODAY, sia_date=day) == []
