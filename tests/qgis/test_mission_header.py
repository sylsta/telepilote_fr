# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Day, category, drone and pilot of the Mission tab."""

from datetime import date, timedelta

import pytest
from qgis.PyQt.QtCore import QDate
from qt_helpers import destroy

from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.gui import messages
from Telepilot_FR.gui.mission_header import MissionHeader, next_day, team_issues

TODAY = date.today()


def _iso(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


@pytest.fixture
def team():
    mavic = Drone(
        name="Mavic",
        class_mark="C2",
        deadlines=[Deadline(kind="insurance", until=_iso(10))],
    )
    mini = Drone(name="Mini", class_mark="C0")
    alice = Pilot(
        name="Alice", certificates=[Deadline(kind="open_a2", until=_iso(400))]
    )
    return [(mini, None), (mavic, None)], [(alice, None)]


@pytest.fixture
def make(qgis_app, personal_root, team):
    made = []

    def build():
        header = MissionHeader(drones=lambda: team[0], pilots=lambda: team[1])
        made.append(header)
        return header

    yield build
    for header in made:
        destroy(header)


def _choose(combo, text):
    index = next(i for i in range(combo.count()) if combo.itemText(i).startswith(text))
    combo.setCurrentIndex(index)


def test_the_category_follows_the_drone_until_chosen(make):
    header = make()
    assert header.drone() is None and header.category() == ""
    assert header.pilot_name() == ""  # the user is not one of the pilots
    _choose(header.drone_combo, "Mavic")
    assert header.category() == "A2"
    _choose(header.drone_combo, "Mini")
    assert header.category() == "A1"
    header.category_combo.setCurrentIndex(header.category_combo.findData("A3"))
    _choose(header.drone_combo, "Mavic")
    assert header.category() == "A3"


def test_papers_and_certificate_on_the_day(make):
    header = make()
    _choose(header.drone_combo, "Mavic")
    header.pilot_combo.setEditText("Alice")
    assert header.issues() == [] and header.team_label.isHidden()
    # Later: the insurance is out of date.
    header.day_edit.setDate(QDate(TODAY.year, TODAY.month, TODAY.day).addDays(30))
    (issue,) = header.issues()
    assert "Mavic is out of date on the day of the flight" in issue
    assert not header.team_label.isHidden()
    # Someone who is not in the team.
    header.day_edit.setDate(QDate.currentDate())
    header.pilot_combo.setEditText("Bob")
    assert "Bob is not one of the pilots of the Team tab" in header.team_label.text()


def test_choices_are_remembered_but_not_the_day(make):
    header = make()
    _choose(header.drone_combo, "Mavic")
    header.pilot_combo.setEditText("Alice")
    header.day_edit.setDate(QDate.currentDate().addDays(5))
    again = make()
    assert again.drone().name == "Mavic" and again.pilot_name() == "Alice"
    assert again.category() == "A2"
    assert again.day() == TODAY


def _pick(combo):
    """The user picks the last choice of the list, "<New …>"."""
    combo.setCurrentIndex(combo.count() - 1)
    combo.activated.emit(combo.currentIndex())


def test_new_drone_and_new_pilot_are_not_choices(make, team):
    header = make()
    _choose(header.drone_combo, "Mavic")
    header.pilot_combo.setEditText("Bob")
    asked, changes = [], []
    header.newDroneRequested.connect(lambda: asked.append("drone"))
    header.newPilotRequested.connect(lambda: asked.append("pilot"))
    header.changed.connect(lambda: changes.append(1))
    header.droneChanged.connect(lambda: changes.append(1))
    _pick(header.drone_combo)
    _pick(header.pilot_combo)
    assert asked == ["drone", "pilot"]
    # Form cancelled: the choices are those before, nothing changed.
    assert header.drone().name == "Mavic" and header.pilot_name() == "Bob"
    assert header.drone_combo.currentText() == "Mavic (C2)"
    assert header.pilot_combo.currentText() == "Bob"
    assert changes == []
    assert make().pilot_name() == "Bob"  # what is remembered
    # Form saved: the new ones are chosen.
    team[0].append((Drone(name="Neo", class_mark="C0"), None))
    team[1].append((Pilot(name="Carol"), None))
    header.choose_drone(team[0][-1][0].id)
    header.choose_pilot("Carol")
    assert header.drone().name == "Neo" and header.pilot_name() == "Carol"
    assert changes


def test_no_pilot_and_nothing_chosen(qgis_app, personal_root):
    header = MissionHeader(drones=lambda: [], pilots=lambda: [])
    try:
        assert header.pilot_combo.count() == 1  # <New pilot> alone
        assert header.pilot_name() == "" and header.pilot_combo.currentText() == ""
        _pick(header.pilot_combo)
        _pick(header.drone_combo)
        assert header.pilot_name() == "" and header.drone() is None
        assert header.drone_combo.currentText() == "No drone chosen"
    finally:
        destroy(header)


def test_day_and_category_of_the_flight_zone(make):
    header = make()
    zone = FlightZone(
        name="Vignes", category="STS", planned_from=_iso(3), planned_to=_iso(6)
    )
    header.use_zone(zone)
    assert header.day() == TODAY + timedelta(days=3)
    assert header.category() == "STS"
    # The same zone again (its list read again): the choices stay.
    header.day_edit.setDate(QDate.currentDate())
    header.use_zone(zone)
    assert header.day() == TODAY


def test_next_day():
    assert next_day("2026-12-20", "2026-12-24", date(2026, 12, 22)) == date(
        2026, 12, 22
    )
    assert next_day("2026-12-30", "", date(2026, 12, 22)) == date(2026, 12, 30)
    assert next_day("2026-12-20", "", date(2026, 12, 22)) is None
    assert next_day("", "", date(2026, 12, 22)) is None


def test_info_mark(qgis_app, monkeypatch):
    messages.info_mark.cache_clear()
    monkeypatch.setattr(messages, "_has_glyph", lambda _text: False)
    assert messages.status_mark("note") == "ℹ"
    messages.info_mark.cache_clear()
    monkeypatch.setattr(messages, "_has_glyph", lambda _text: True)
    assert messages.status_mark("note") == "🛈"
    messages.info_mark.cache_clear()


def test_a_missing_glyph_is_seen(qgis_app):
    assert messages._has_glyph("A")
    assert not messages._has_glyph("\U0010fffd")  # private use: in no font


def test_drone_without_class_under_250_g(qgis_app):
    """It flies in A1 like a C0: no certificate asked, not the A3 rules."""
    light = Drone(name="Mini", class_mark="none", mass_g=249)
    heavy = Drone(name="Phantom", class_mark="none", mass_g=1380)
    assert Flight.new(aircraft=light).category == "A1"
    assert Flight.new(aircraft=heavy).category == "A3"
    pilots = [Pilot(name="Zoé")]
    day = date(2026, 12, 26)
    assert team_issues(light, "Zoé", "A1", day, pilots) == []
    assert team_issues(heavy, "Zoé", "A3", day, pilots)


def test_mission_opened_before_the_tab_was_shown(make, team):
    """From the Flight zones tab, just after QGIS started: the mission came
    without its drone, said missing from the libraries."""
    header = make()
    drone = Drone(name="Added meanwhile", class_mark="C2", mass_g=900)
    team[0].append((drone, None))
    assert header.set_choices(date(2026, 12, 29), "A2", drone.id, "Zoé")
    assert header.drone().name == "Added meanwhile"
    assert not header.set_choices(date(2026, 12, 29), "A2", "unknown", "Zoé")
