# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the flight zones (core/zone.py)."""

import json

import pytest

from Telepilot_FR.core import zone as zones
from Telepilot_FR.core.library import ZONES, Library, item_folders
from Telepilot_FR.core.zone import (
    FlightZone,
    ProcedureState,
    Takeoff,
    ZoneFormatError,
    ZoneStore,
)

TRIANGLE = [(3.80, 43.77), (3.82, 43.77), (3.81, 43.79)]


def _zone(**values):
    return FlightZone(
        name="Pic Saint-Loup",
        outline=list(TRIANGLE),
        takeoffs=[Takeoff(3.81, 43.775, "Chemin")],
        **values,
    )


def test_round_trip_and_unknown_keys():
    zone = _zone(
        category="A3",
        origin=zones.ORIGIN_FLYPATH,
        planned_from="2027-03-10",
        planned_to="2027-03-12",
    )
    state = zone.add_procedure("public_forest", "Forêt domaniale X")
    state.status = zones.REQUESTED
    state.requested = "2026-11-02"
    assert zone.add_procedure("public_forest", "Forêt domaniale X") is state
    zone.last_checks = {"date": "2026-12-21T13:05:00+00:00", "status": "limited"}
    data = zone.to_dict()
    data["from_another_plugin"] = [1, 2]
    again = FlightZone.from_dict(json.loads(json.dumps(data)))
    assert again.to_dict() == data
    assert again.outline == TRIANGLE
    assert again.takeoffs[0].name == "Chemin"
    assert again.procedures[0].status == zones.REQUESTED
    assert (again.planned_from, again.planned_to) == ("2027-03-10", "2027-03-12")
    # What does not fit is left out, not refused.
    data.update(
        outline=[[3.8, 43.7], ["x", 1], [3.9]],
        takeoffs=[{"lon": 3.8}, "x", {"lon": 3.81, "lat": 43.7}],
        procedures=[{"code": ""}, {"code": "zicad", "status": "weird"}],
        max_height_m="high",
        last_checks="x",
        planned={"from": "10/03/2027", "to": None},
    )
    odd = FlightZone.from_dict(data)
    assert odd.outline == [(3.8, 43.7)]
    assert len(odd.takeoffs) == 1
    assert [(p.code, p.status) for p in odd.procedures] == [("zicad", zones.TODO)]
    assert odd.max_height_m is None and odd.last_checks == {}
    assert (odd.planned_from, odd.planned_to) == ("", "")
    # A zone of a version without days planned.
    del data["planned"]
    assert FlightZone.from_dict(data).planned_from == ""
    for bad in (
        [],
        {"format": "x"},
        {**data, "format_version": 2},
        {**data, "name": ""},
    ):
        with pytest.raises(ZoneFormatError):
            FlightZone.from_dict(bad)


def test_area_takeoff_and_bounds():
    zone = _zone()
    area = zone.area()
    assert area.is_polygon and len(area.outline) == 3
    assert zone.takeoff() == (3.81, 43.775)
    assert zone.bounds() == (3.80, 43.77, 3.82, 43.79)
    # Take-off points only: the first one is the zone.
    points = FlightZone(name="Terrain", takeoffs=[Takeoff(3.9, 43.6)])
    assert points.area().is_point and points.area().centre() == pytest.approx(
        (3.9, 43.6)
    )
    # An outline without take-off point: its centre.
    outline = FlightZone(name="Champ", outline=list(TRIANGLE))
    assert outline.takeoff() == pytest.approx((3.81, 43.78), abs=0.001)
    empty = FlightZone(name="Vide")
    assert empty.area() is None and empty.takeoff() is None and empty.bounds() is None
    # Two vertices are no polygon.
    assert FlightZone(name="Ligne", outline=TRIANGLE[:2]).area() is None


def test_store_in_a_library(tmp_path):
    assert ZONES in item_folders()
    store = Library("Team", tmp_path).zone_store()
    assert store.directory == tmp_path / "zones"
    store.save(_zone())
    [entry] = store.list_items()
    assert entry.ok and entry.item.name == "Pic Saint-Loup"


def test_procedure_state_defaults():
    state = ProcedureState("zicad")
    assert state.status == zones.TODO
    assert ProcedureState.from_dict({"code": "x", "status": "obtained"}).status == (
        zones.OBTAINED
    )


def test_surface_and_perimeter():
    from Telepilot_FR.core.offline import mercator_to_lonlat
    from Telepilot_FR.core.verification import ground_scale

    # A square of 200 m a side on the ground: 4 ha, 800 m around.
    lat0 = 43.6
    from Telepilot_FR.core.offline import lonlat_to_mercator

    x, y = lonlat_to_mercator(3.88, lat0)
    side = 200 / ground_scale(lat0)
    square = [
        mercator_to_lonlat(x, y),
        mercator_to_lonlat(x + side, y),
        mercator_to_lonlat(x + side, y + side),
        mercator_to_lonlat(x, y + side),
    ]
    zone = FlightZone(name="Carré", outline=square)
    assert zone.area_ha() == pytest.approx(4.0, rel=0.01)
    assert zone.perimeter_m() == pytest.approx(800, rel=0.01)
    points = FlightZone(name="Point", takeoffs=[Takeoff(3.88, 43.6)])
    assert points.area_ha() is None and points.perimeter_m() is None


def test_a_damaged_zone_does_not_stop_the_list(tmp_path):
    """A field of another type, edited by hand: that file only is unreadable."""
    store = ZoneStore(tmp_path)
    store.save(FlightZone(name="Good"))
    path = store.save(FlightZone(name="Bad"))
    data = json.loads(path.read_text("utf-8"))
    for key, value in (("outline", 5), ("takeoffs", True), ("exclusion", {"rings": 1})):
        path.write_text(json.dumps({**data, key: value}), "utf-8")
        entries = store.list_items()
        assert [e.ok for e in entries][0] and len(entries) == 2
