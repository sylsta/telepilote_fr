# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the flight log (core/flight.py)."""

import csv
import json

import pytest

from Telepilot_FR.core import flight as flights
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.flight import Flight, FlightFormatError, FlightStore
from Telepilot_FR.core.library import FLIGHTS, Library, item_folders

MAVIC = Drone(name="Mavic", class_mark="C2", mass_g=915)


def test_new_flight_from_a_drone():
    flight = Flight.new("2026-12-21T14:30:00+01:00", "Montpellier", MAVIC)
    assert flight.name == "2026-12-21 14:30 – Montpellier – Mavic"
    assert (flight.drone_id, flight.drone_name) == (MAVIC.id, "Mavic")
    # The category follows the class of the drone.
    assert flight.category == "A2"
    assert flights.default_category("C0") == "A1"
    assert flights.default_category("none") == "A3"
    assert flights.default_category("C6") == "STS"
    assert flights.default_category("") == ""
    # Without anything: the current local time, a name all the same.
    alone = Flight.new()
    assert alone.moment is not None and alone.moment.tzinfo is not None
    assert alone.name and alone.drone_id == ""
    assert Flight.new(place="X", duration_min=12).duration_min == 12


def test_round_trip_and_unknown_keys(tmp_path):
    flight = Flight.new(
        "2026-12-21T14:30:00+01:00",
        "Montpellier",
        MAVIC,
        duration_min=25,
        lon=3.8767,
        lat=43.6108,
        area=(3.87, 43.60, 3.89, 43.62),
        purpose="photo",
        batteries=2,
        checks_status="limited",
        sheet="/tmp/sheet.pdf",
    )
    data = flight.to_dict()
    data["from_another_plugin"] = {"x": 1}
    again = Flight.from_dict(json.loads(json.dumps(data)))
    assert again.to_dict() == data
    assert again.area == (3.87, 43.60, 3.89, 43.62)
    # Values that do not fit are read as not set.
    data.update(duration_min="long", lat="?", batteries=True, area=[1, 2])
    odd = Flight.from_dict(data)
    assert (odd.duration_min, odd.lat, odd.batteries, odd.area) == (
        None,
        None,
        None,
        None,
    )
    for bad in (
        [],
        {"format": "x"},
        {**data, "format_version": 99},
        {**data, "name": " "},
    ):
        with pytest.raises(FlightFormatError):
            Flight.from_dict(bad)


def test_store_in_a_library(tmp_path):
    library = Library("Team", tmp_path)
    assert FLIGHTS in item_folders()
    store = library.flight_store()
    assert isinstance(store, FlightStore)
    assert store.directory == tmp_path / "flights"
    first = Flight.new("2026-12-21T14:30:00+01:00", "Montpellier", MAVIC)
    second = Flight.new("2026-12-21T14:30:00+01:00", "Montpellier", MAVIC)
    store.add(first)
    store.add(second)  # same minute, place and drone: another name
    assert second.name.endswith(" (2)")
    names = [e.item.name for e in store.list_items()]
    assert len(names) == 2
    # Edited: renamed from its fields.
    second.place = "Lattes"
    second.rename_from_fields()
    assert second.name == "2026-12-21 14:30 – Lattes – Mavic"


def test_totals_by_drone():
    other = Drone(name="Mini", class_mark="C0")
    log = [
        Flight.new("2026-12-20T10:00:00+01:00", "A", MAVIC, duration_min=20),
        Flight.new("2026-12-21T10:00:00+01:00", "B", MAVIC, duration_min=40),
        Flight.new("2026-12-19T10:00:00+01:00", "C", MAVIC),  # no duration
        Flight.new("2026-12-21T11:00:00+01:00", "D", other, duration_min=15),
        Flight.new("2026-12-21T12:00:00+01:00", "E"),  # no drone
    ]
    totals = flights.totals_by_drone(log)
    assert set(totals) == {MAVIC.id, other.id}
    mavic = totals[MAVIC.id]
    assert (mavic.flights, mavic.minutes, mavic.hours) == (3, 60, 1.0)
    assert mavic.last == "2026-12-21T10:00:00+01:00"
    # By flight zone.
    log[0].zone_id = log[3].zone_id = "z1"
    by_zone = flights.totals_by_zone(log)
    assert list(by_zone) == ["z1"]
    assert (by_zone["z1"].flights, by_zone["z1"].minutes) == (2, 35)


def test_csv_export(tmp_path):
    log = [
        Flight.new(
            "2026-12-20T10:00:00+01:00", "Saint-Étienne", MAVIC, duration_min=20
        ),
        Flight.new("2026-12-21T10:00:00+01:00", "Lattes", MAVIC, notes='Vent; "fort"'),
    ]
    path = flights.write_csv(log, tmp_path / "log.csv")
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM: accents read by spreadsheets
    assert b"\r\r\n" not in raw
    rows = list(csv.reader(raw.decode("utf-8-sig").splitlines(), delimiter=";"))
    assert rows[0] == list(flights.CSV_COLUMNS)
    # Newest first; the notes quoted, the empty duration empty.
    assert rows[1][4] == "Lattes" and rows[1][1] == ""
    notes = flights.CSV_COLUMNS.index("notes")
    assert rows[1][notes] == 'Vent; "fort"'
    assert rows[2][4] == "Saint-Étienne" and rows[2][1] == "20"


def test_flight_from_checks():
    from datetime import date, datetime, timedelta, timezone

    from Telepilot_FR.core import checks, contacts, verification
    from Telepilot_FR.core.sun import sun_times

    day = date(2026, 12, 24)
    results = tuple(
        verification.Result(
            check,
            checks.Finding(checks.LIMITED if check == "residential" else checks.CLEAR),
        )
        for check in verification.ORDER
    )
    report = verification.Report(
        3.8767,
        43.6108,
        day,
        results,
        sun_times(day, 43.6108, 3.8767),
        contacts=contacts.Contacts(communes=(("34172", "Montpellier"),)),
    )
    now = datetime(2026, 12, 21, 13, 5, 42, tzinfo=timezone(timedelta(hours=1)))
    flight = flights.from_report(report, MAVIC, "/x.pdf", "Sylvain", now=now)
    # The day of the flight, at the current time.
    assert flight.start == "2026-12-24T13:05:00+01:00"
    assert (flight.place, flight.pilot, flight.sheet) == (
        "Montpellier",
        "Sylvain",
        "/x.pdf",
    )
    assert (flight.lon, flight.lat, flight.area) == (3.8767, 43.6108, None)
    assert flight.checks_status == checks.LIMITED
    assert flight.drone_name == "Mavic" and flight.category == "A2"
    # An area, no contacts, no drone.
    area = verification.Area.point(3.87, 43.60)
    area = verification.Area(area.xmin, area.ymin, area.xmin + 500, area.ymin + 500)
    from dataclasses import replace

    over = flights.from_report(replace(report, area=area, contacts=None), now=now)
    assert over.place == "" and over.drone_id == "" and len(over.area) == 4
    # A flight zone checked: its name as place, its identifier kept.
    zoned = flights.from_report(
        replace(report, zone_id="z1", zone_name="Vignes"), now=now
    )
    assert (zoned.place, zoned.zone_id, zoned.zone_name) == ("Vignes", "z1", "Vignes")


def test_new_flight_from_a_mission():
    """Without the checks: what the mission kept."""
    from datetime import date, datetime, timedelta, timezone

    from Telepilot_FR.core import checks
    from Telepilot_FR.core.mission import POINT, ZONE, Place

    now = datetime(2026, 12, 22, 9, 30, tzinfo=timezone(timedelta(hours=1)))
    box = (3.86, 43.6, 3.88, 43.62)
    place = Place(ZONE, 3.87, 43.61, box, "z", "Vignes")
    kept = {"status": checks.LIMITED, "date": "2026-12-20T10:00:00", "day": "x"}
    day = date(2026, 12, 21)
    flight = flights.from_mission(day, place, MAVIC, "Alice", kept, "/x.pdf", now)
    assert flight.start == "2026-12-21T09:30:00+01:00"
    assert flight.place == flight.zone_name == "Vignes" and flight.area == box
    assert (flight.lon, flight.lat, flight.pilot) == (3.87, 43.61, "Alice")
    assert flight.checks_status == checks.LIMITED and flight.sheet == "/x.pdf"
    point = flights.from_mission(day, Place(POINT, 3.8, 43.6), now=now)
    assert point.area is None and point.lon == 3.8 and point.checks_status == ""
    assert flights.from_mission(day, None, now=now).lon is None
