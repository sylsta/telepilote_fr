# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the procedures of the flight zones and their deadlines
(core/zone_plan.py)."""

from datetime import date

from Telepilot_FR.core import procedures as rules
from Telepilot_FR.core import zone as zones
from Telepilot_FR.core import zone_plan
from Telepilot_FR.core.zone import FlightZone

TODAY = date(2027, 1, 20)


def _zone(first="2027-03-10", last="2027-03-12"):
    return FlightZone(name="Vignes", planned_from=first, planned_to=last)


def test_planned_days():
    assert zone_plan.planned_days(_zone()) == (date(2027, 3, 10), date(2027, 3, 12))
    assert zone_plan.planned_days(_zone(last="")) == (
        date(2027, 3, 10),
        date(2027, 3, 10),
    )
    assert zone_plan.planned_days(_zone(last="2027-03-01"))[1] == date(2027, 3, 10)
    assert zone_plan.planned_days(_zone("", "")) == (None, None)
    assert not zone_plan.long_declaration(_zone())
    assert zone_plan.long_declaration(_zone(last="2027-03-17"))  # 8 days
    assert not zone_plan.long_declaration(_zone(last="2027-03-16"))  # 7 days


def test_windows():
    first = date(2027, 3, 10)
    assert zone_plan.window(rules.ZICAD, None) is None
    assert zone_plan.window(rules.ZICAD, first) == zone_plan.Window(
        None, date(2027, 1, 9)
    )
    assert zone_plan.window(rules.NIGHT, first).latest == date(2027, 2, 8)
    assert zone_plan.window(rules.SIA_ZONE, first) is None
    assert zone_plan.window(zone_plan.OTHER, first) is None
    prefect = zone_plan.window(rules.AGGLOMERATION, first)
    assert prefect.earliest < prefect.latest < first
    military = zone_plan.window(rules.MILITARY_NOTICE, first)
    assert military == zone_plan.Window(date(2027, 3, 8), first, each_day=True)


def test_states():
    zone = _zone()
    zicad = zone.add_procedure(rules.ZICAD, "Prison")
    prefect = zone.add_procedure(rules.AGGLOMERATION)
    sia = zone.add_procedure(rules.SIA_ZONE, "R 12")
    forest = zone.add_procedure(rules.PUBLIC_FOREST, "Forêt")
    forest.status = zones.OBTAINED
    forest.valid_until = "2027-03-11"  # before the last day of flights
    park = zone.add_procedure(rules.PARK_CORE, "Cévennes")
    park.status = zones.REQUESTED
    night = zone.add_procedure(rules.NIGHT)
    night.status = zones.NOT_NEEDED
    found = zone_plan.steps(zone, TODAY)
    states = {step.procedure.code: step.state for step in found}
    assert states == {
        rules.ZICAD: zone_plan.LATE,  # by 9 January
        rules.PUBLIC_FOREST: zone_plan.ENDS,
        rules.AGGLOMERATION: zone_plan.WAIT,  # not before February
        rules.SIA_ZONE: zone_plan.TO_DO,
        rules.PARK_CORE: zone_plan.REQUESTED,
        rules.NIGHT: zone_plan.DONE,
    }
    # The most urgent first.
    assert [s.procedure for s in found][:2] == [zicad, forest]
    assert zone_plan.worst(found) == zone_plan.LATE
    assert zone_plan.worst([]) is None
    # Later: the declaration can be made, then it is due.
    window = zone_plan.window(rules.AGGLOMERATION, date(2027, 3, 10))
    assert zone_plan.state(prefect, window, window.earliest) == zone_plan.OPEN
    assert zone_plan.state(prefect, window, window.latest) == zone_plan.DUE
    # No day planned: nothing can be late.
    zone.planned_from = zone.planned_to = ""
    assert {s.state for s in zone_plan.steps(zone, TODAY) if s.procedure is sia} == {
        zone_plan.TO_DO
    }
    assert all(
        s.state != zone_plan.LATE for s in zone_plan.steps(zone, date(2030, 1, 1))
    )


def test_procedures_of_the_checks_kept_in_the_zone():
    found = [
        rules.Procedure(rules.ZICAD, "forbidden", {"sites": ["Prison", "Base"]}),
        rules.Procedure(rules.PARK_CORE, "limited", {"name": "Cévennes"}),
        rules.Procedure(rules.PROTECTED, "note", {"name": "Réserve"}),
        rules.Procedure(rules.NIGHT, "note", {"days": 30}),
        rules.Procedure(rules.AGGLOMERATION, "limited", {}),
        rules.Procedure(rules.AGGLOMERATION, "limited", {}),
    ]
    kept = zone_plan.found_procedures(found)
    assert kept == [
        (rules.ZICAD, "Prison, Base"),
        (rules.PARK_CORE, "Cévennes"),
        (rules.AGGLOMERATION, ""),
    ]
    zone = _zone()
    zone.add_procedure(rules.PARK_CORE, "Cévennes").status = zones.OBTAINED
    assert zone_plan.add_found(zone, kept) == 2
    assert zone.procedure(rules.PARK_CORE, "Cévennes").status == zones.OBTAINED
    assert zone_plan.add_found(zone, kept) == 0
