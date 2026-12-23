# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The plan flown, said by another plugin (core/flight_details.py)."""

import csv

import pytest

from Telepilot_FR.core import flight, flight_details, zone_actions
from Telepilot_FR.core.flight_details import FlightDetail
from Telepilot_FR.core.mission_actions import MissionContext


@pytest.fixture(autouse=True)
def clean():
    yield
    flight_details._SOURCES.clear()
    zone_actions.set_error_handler(None)


def test_what_is_offered_for_a_mission():
    errors = []
    zone_actions.set_error_handler(lambda key, exc: errors.append(key))
    seen = []

    def details(mission):
        seen.append(mission.data)
        return [FlightDetail("Oblique", {"n": 1}), "not one"]

    def broken(_mission):
        raise ValueError("boom")

    flight_details.register("a", details)
    flight_details.register("b", lambda mission: [])
    flight_details.register("c", broken)
    mission = MissionContext(all_data={"a": {"plans": 1}, "b": 2})
    assert flight_details.of_mission(mission) == {
        "a": [FlightDetail("Oblique", {"n": 1})]
    }
    assert seen == [{"plans": 1}] and errors == ["c"]
    flight_details.unregister("a")
    assert flight_details.of_mission(mission) == {}
    with pytest.raises(ValueError):
        flight_details.register("", details)
    with pytest.raises(TypeError):
        flight_details.register("x", None)


def test_only_a_single_plan_is_proposed():
    one, two = FlightDetail("One"), FlightDetail("Two")
    now = FlightDetail("Shown now", proposed=False)
    assert flight_details.proposed([one]) is one
    assert flight_details.proposed([one, now]) is one
    assert flight_details.proposed([one, two]) is None
    assert flight_details.proposed([now]) is None
    assert flight_details.proposed([]) is None


def test_kept_with_the_flight(tmp_path):
    kept = {"x": FlightDetail("Oblique, 60 m", {"id": "p"}).to_dict(), "y": "?"}
    noted = flight.Flight(name="F", start="2026-12-20", plugins=kept)
    again = flight.Flight.from_dict(noted.to_dict())
    assert again.plugins == kept and again.plan_text() == "Oblique, 60 m"
    assert again.plugins is not kept
    assert "plugins" not in flight.Flight(name="F").to_dict()
    path = flight.write_csv([noted], tmp_path / "log.csv")
    rows = list(csv.reader(path.open(encoding="utf-8-sig"), delimiter=";"))
    assert rows[1][rows[0].index("plan")] == "Oblique, 60 m"
