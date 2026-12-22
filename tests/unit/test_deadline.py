# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Deadlines of the team: certificates of the pilots, papers of the drones."""

from datetime import date

from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.pilot import Pilot, PilotStore, find_by_name

TODAY = date(2026, 12, 22)


def test_states_and_defaults():
    assert Deadline("insurance").state(TODAY) == deadlines.NO_DATE
    assert Deadline("insurance", until="2026-12-21").state(TODAY) == deadlines.EXPIRED
    assert Deadline("insurance", until="2027-01-30").state(TODAY) == deadlines.SOON
    assert Deadline("insurance", until="2027-06-30").state(TODAY) == deadlines.VALID
    assert Deadline("insurance", until="2027-01-01").days_left(TODAY) == 10
    # 5 years for OPEN A1/A3, A2 and CATS; nothing known for the others.
    assert deadlines.default_until("open_a1_a3", date(2023, 4, 2)) == date(2028, 4, 1)
    assert deadlines.default_until("open_a2", date(2024, 2, 29)) == date(2029, 2, 27)
    assert deadlines.default_until("catt", date(2020, 1, 1)) is None
    found = [
        Deadline("insurance", until="2027-06-30"),
        Deadline("maintenance", until="2027-01-15"),
        Deadline("registration", until="2026-11-30"),
    ]
    assert deadlines.worst_state(found, TODAY) == deadlines.EXPIRED
    assert [d.kind for d in deadlines.urgent(found, TODAY)] == [
        "registration",
        "maintenance",
    ]
    assert [d.kind for d in deadlines.expired_on(found, date(2027, 1, 20))] == [
        "maintenance",
        "registration",
    ]
    assert deadlines.worst_state([], TODAY) is None


def test_lenient_reading():
    read = deadlines.read_list(
        [
            {"kind": "open_a2", "until": "2029-03-01T00:00:00", "number": 42},
            {"kind": "", "until": "2029-03-01"},
            "not a deadline",
            {"kind": "insurance", "until": "31/12/2027"},
        ]
    )
    assert read == [
        Deadline("open_a2", until="2029-03-01", number="42"),
        Deadline("insurance"),
    ]
    assert deadlines.read_list(None) == []


def test_pilot_covered_for_a_flight():
    a1_a3 = [Deadline("open_a1_a3", until="2028-04-01")]
    assert deadlines.pilot_issue(a1_a3, "A3", TODAY) is None
    assert deadlines.pilot_issue(a1_a3, "A2", TODAY) == deadlines.NO_CERTIFICATE
    assert (
        deadlines.pilot_issue(a1_a3, "A1", date(2028, 5, 1))
        == deadlines.CERTIFICATE_EXPIRED
    )
    # The BAPD (OPEN A2) also covers A1 and A3; a C0 drone in A1 needs none.
    assert deadlines.pilot_issue([Deadline("open_a2")], "A1", TODAY) is None
    assert deadlines.pilot_issue([], "A1", TODAY, "C0") is None
    assert deadlines.pilot_issue([], "STS", TODAY) == deadlines.NO_CERTIFICATE
    assert deadlines.pilot_issue([], "PDRA", TODAY) is None  # no rule here
    assert deadlines.pilot_issue([], "", TODAY) is None


def test_pilot_round_trip(tmp_path):
    pilot = Pilot(
        name="Sylvain Théry",
        certificates=[
            Deadline("open_a1_a3", until="2028-04-01", obtained="2023-04-02")
        ],
    )
    data = pilot.to_dict()
    data["future_key"] = 1
    again = Pilot.from_dict(data)
    assert again.certificates == pilot.certificates
    assert again.to_dict()["future_key"] == 1
    assert again.issue("A2", TODAY) == deadlines.NO_CERTIFICATE
    store = PilotStore(tmp_path / "pilots")
    path = store.save(pilot)
    assert store.load(path).name == "Sylvain Théry"
    assert find_by_name([pilot], "  sylvain   théry ") is pilot
    assert find_by_name([pilot], "") is None


def test_drone_deadlines():
    drone = Drone(name="Mavic", deadlines=[Deadline("insurance", until="2027-06-30")])
    data = drone.to_dict()
    assert data["deadlines"][0]["kind"] == "insurance"
    assert Drone.from_dict(data).deadlines == drone.deadlines
    assert "deadlines" not in Drone(name="Mini").to_dict()  # only when set
