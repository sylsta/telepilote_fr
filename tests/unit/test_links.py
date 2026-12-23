# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Links between items copied from one library to another (core/links.py)."""

from Telepilot_FR.core import links
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.drone_store import DroneStore
from Telepilot_FR.core.flight import Flight, sum_totals, totals_by_drone
from Telepilot_FR.core.mission import Mission
from Telepilot_FR.core.zone import FlightZone, ZoneStore


def test_a_copy_for_another_library_remembers_the_first_card(tmp_path):
    mine = ZoneStore(tmp_path / "mine")
    team = ZoneStore(tmp_path / "team")
    other = ZoneStore(tmp_path / "other")
    zone = FlightZone(name="Vines")
    mine.save(zone)
    assert "copy_of" not in zone.to_dict()

    copied = team.load(team.add_copy(zone, linked=True))
    assert copied.id != zone.id and copied.copy_of == zone.id
    # A copy of the copy names the same first card.
    again = other.load(other.add_copy(copied, linked=True))
    assert again.copy_of == zone.id
    assert links.same(zone, again) and links.same(copied, again)


def test_a_duplicate_is_another_thing(tmp_path):
    store = DroneStore(tmp_path)
    drone = Drone(name="Neo", serial="ABC", copy_of="first")
    path = store.save(drone)
    twin = store.load(store.duplicate(path, "Neo 2"))
    assert twin.copy_of == "" and not links.same(drone, twin)
    assert drone.as_new().copy_of == ""


def test_what_an_identifier_points_at():
    first = FlightZone(name="Mine")
    copied = links.library_copy(first)
    assert links.find([copied, first], first.id) is first  # the card itself
    assert links.find([FlightZone(name="Else"), copied], first.id) is copied
    assert links.find([copied], "unknown") is None
    assert links.find([copied], "") is None
    assert links.ids_of(copied) == {copied.id, first.id}
    assert links.ids_of(first) == {first.id}
    assert links.ids_of(first, [copied]) == {first.id, copied.id}


def test_one_aircraft_by_its_serial_number():
    """The cards copied by an earlier version do not remember anything."""
    first = Drone(name="Neo", model="Neo 2", serial="1581 F6")
    assert links.same(first, Drone(name="Team Neo", model="neo 2", serial="1581f6"))
    assert not links.same(first, Drone(name="Other", model="Mini", serial="1581F6"))
    assert not links.same(Drone(name="A"), Drone(name="B"))  # not known


def test_an_item_without_copies():
    mission = Mission(name="M")
    assert links.library_copy(mission).id != mission.id


def test_totals_of_every_card_of_a_drone():
    first = Drone(name="Neo")
    copied = links.library_copy(first)
    totals = totals_by_drone(
        [
            Flight(name="1", drone_id=first.id, duration_min=20, start="2026-12-01"),
            Flight(name="2", drone_id=copied.id, duration_min=10, start="2026-12-05"),
            Flight(name="3", drone_id="other", duration_min=99, start="2026-12-09"),
        ]
    )
    found = sum_totals(totals, links.ids_of(copied, [first]))
    assert (found.flights, found.minutes, found.last) == (2, 30, "2026-12-05")
