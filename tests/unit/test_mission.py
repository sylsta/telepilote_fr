# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Missions: file format, place, order, flown, procedures."""

from datetime import date

import pytest

from Telepilot_FR.core import mission as missions
from Telepilot_FR.core import procedures as rules
from Telepilot_FR.core import zone_plan
from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.library import Library, item_folders
from Telepilot_FR.core.mission import AREA, POINT, ZONE, Mission, Place
from Telepilot_FR.core.zone import FlightZone

TODAY = date(2026, 12, 22)
BOX = (3.86, 43.6, 3.88, 43.62)


def test_round_trip(tmp_path):
    library = Library("Team", tmp_path)
    store = library.mission_store()
    assert "missions" in item_folders() and store.directory == tmp_path / "missions"
    mission = Mission(
        name="Vines",
        day="2026-12-23",
        category="A2",
        drone_id="d",
        drone_name="Mavic",
        pilot="Alice",
        place=Place(ZONE, 3.87, 43.61, BOX, "z", "Vignes"),
        last_checks={"status": "limited", "date": "2026-12-20", "day": "2026-12-23"},
        notes="Bring the mast",
        extra={"later": 1},
    )
    path = store.save(mission)
    again = store.load(path)
    assert again.to_dict() == mission.to_dict()
    assert again.place == mission.place and again.date == date(2026, 12, 23)
    assert again.to_dict()["later"] == 1


def test_bad_files():
    good = Mission(name="x").to_dict()
    for change in ({"format": "other"}, {"format_version": 99}, {"name": " "}):
        with pytest.raises(missions.MissionFormatError):
            Mission.from_dict({**good, **change})
    # A place this version cannot read is kept as it is.
    odd = Mission.from_dict({**good, "place": {"kind": "volume", "top": 3}, "day": "?"})
    assert odd.place is None and odd.day == ""
    assert odd.to_dict()["place"] == {"kind": "volume", "top": 3}
    assert Place.from_dict({"kind": POINT, "lon": 3}) is None
    assert Place.from_dict({"kind": AREA, "box": [1, 2, 3]}) is None
    assert Place.from_dict({"kind": ZONE}) is None


def test_same_place():
    # A zone edited is the same place; a point moved is not.
    one = Place(ZONE, 3.8, 43.6, BOX, "z", "Vignes")
    assert one.key() == Place(ZONE, 3.9, 43.7, None, "z", "New name").key()
    assert Place(POINT, 3.8, 43.6).key() != Place(POINT, 3.9, 43.6).key()
    assert Place(POINT, 3.80000001, 43.6).key() == Place(POINT, 3.8, 43.6).key()


def test_names():
    mission = Mission(name="", day="2026-12-23", drone_name="Mavic")
    assert mission.proposed_name() == "2026-12-23 – Mavic"
    mission.place = Place(ZONE, 3.8, 43.6, BOX, "z", "Vignes")
    assert mission.proposed_name() == "2026-12-23 – Vignes – Mavic"


def test_order_and_flown():
    found = [
        Mission(name=n, day=d)
        for n, d in (
            ("old", "2026-11-01"),
            ("next", "2026-12-23"),
            ("today", "2026-12-22"),
            ("last week", "2026-12-15"),
        )
    ]
    ordered = [m.name for m in missions.sort_missions(found, TODAY)]
    assert ordered == ["today", "next", "last week", "old"]
    flights = [Flight(name="f", mission_id="a"), Flight(name="g", mission_id="a")]
    flights.append(Flight(name="h"))
    assert missions.flown(flights) == {"a": 2}
    # The mission of a flight is kept in its file.
    assert Flight.from_dict(flights[0].to_dict()).mission_id == "a"


def test_to_debrief():
    def of(day):
        return Mission(name="x", day=day).is_to_debrief(TODAY)

    assert of("2026-12-21") and of("2026-12-15")
    assert not of("2026-12-22") and not of("2026-12-23")  # not over
    assert not of("2026-12-14") and not of("")


def test_procedures_of_the_zone_for_the_day():
    zone = FlightZone(name="Vignes", planned_from="2027-06-01")
    zone.add_procedure(rules.ZICAD, "Prison")
    (step,) = missions.procedure_steps(zone, date(2026, 12, 30), TODAY)
    assert step.state == zone_plan.LATE
    (step,) = missions.procedure_steps(zone, date(2027, 4, 1), TODAY)
    assert step.state == zone_plan.OPEN
    assert zone.planned_from == "2027-06-01"  # the zone is left alone


def test_a_line_is_kept_with_its_width():
    from Telepilot_FR.core.mission import LINE, Place

    line = ((3.8, 43.6), (3.81, 43.6100001))
    place = Place(LINE, 3.805, 43.605, (3.8, 43.6, 3.81, 43.61), line=line)
    assert Place.from_dict(place.to_dict()) is None  # no width
    data = {**place.to_dict(), "half_width_m": 20}
    again = Place.from_dict(data)
    assert again.line[1] == (3.81, 43.61) and again.half_width_m == 20.0
    assert again.key() == Place.from_dict(again.to_dict()).key()
    assert Place.from_dict({**data, "line": [[3.8, 43.6]]}) is None
    assert Place.from_dict({**data, "line": "x"}) is None
