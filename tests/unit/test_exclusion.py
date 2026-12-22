# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the perimeter kept free of uninvolved persons
(core/exclusion.py)."""

import pytest

from Telepilot_FR.core import exclusion
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.zone import FlightZone


def _widths(found):
    return [(ring.kind, ring.width_m, ring.rule) for ring in found.rings[1:]]


def test_open_category():
    mini = Drone(name="Mini", class_mark="C0", mass_g=249)
    found = exclusion.plan("A1", mini, 50)
    assert _widths(found) == []
    assert found.issues == [exclusion.A1_NO_DISTANCE]
    assert found.rings[0].kind == exclusion.FLIGHT
    # A2: 30 m, 5 m with the low speed mode, the height with the 1:1 rule.
    mavic = Drone(name="Mavic", class_mark="C2", mass_g=915)
    assert _widths(exclusion.plan("A2", mavic, 50)) == [
        (exclusion.BUFFER, 30, exclusion.RULE_A2)
    ]
    assert _widths(exclusion.plan("A2", mavic, 50, low_speed=True)) == [
        (exclusion.BUFFER, 5, exclusion.RULE_A2_LOW_SPEED)
    ]
    assert _widths(exclusion.plan("A2", mavic, 50, one_to_one=True)) == [
        (exclusion.BUFFER, 50, exclusion.RULE_ONE_TO_ONE)
    ]
    assert _widths(exclusion.plan("A2", mavic, 20, one_to_one=True)) == [
        (exclusion.BUFFER, 30, exclusion.RULE_A2)
    ]
    # A3: a distance to keep from the residential areas.
    found = exclusion.plan("A3", mavic, 120, low_speed=True, margin_m=15)
    assert _widths(found) == [
        (exclusion.KEEP_AWAY, 150, exclusion.RULE_A3),
        (exclusion.MARGIN, 15, exclusion.RULE_MARGIN),
    ]
    assert not found.low_speed  # only in A2
    assert found.total_m() == 165


def test_sts01_table_a():
    """Annex 5 of the DSAC guide: intervention zone of 10 m, then the
    buffer by the height and the mass."""
    assert exclusion.sts01_buffer(30, 2000) == 10
    assert exclusion.sts01_buffer(31, 2000) == 15  # the row above
    assert exclusion.sts01_buffer(75, 12000) == 45
    assert exclusion.sts01_buffer(120, 10000) == 25  # 10 kg: the light column
    assert exclusion.sts01_buffer(120, 10001) == 60
    assert exclusion.sts01_buffer(60, None) == 30  # unknown: the heavy column
    c5 = Drone(name="M3E C5", class_mark="C5", mass_g=1050)
    found = exclusion.plan("STS", c5, 60)
    assert found.scenario == exclusion.STS01
    assert _widths(found) == [
        (exclusion.INTERVENTION, 10, exclusion.RULE_STS_INTERVENTION),
        (exclusion.BUFFER, 15, exclusion.RULE_STS01),
    ]
    assert found.issues == []
    assert [d for _ring, d in found.outer_edges()] == [10, 25]
    # No class marking, no mass, too high.
    odd = exclusion.plan("STS", Drone(name="Kit"), 150)
    assert set(odd.issues) == {
        exclusion.CLASS_UNKNOWN,
        exclusion.MASS_UNKNOWN,
        exclusion.HEIGHT_ABOVE,
    }
    assert odd.rings[-1].width_m == 60


def test_sts02_needs_the_distance_of_the_manufacturer():
    c6 = Drone(name="Wing C6", class_mark="C6", mass_g=8000)
    found = exclusion.plan("STS", c6, 120)
    assert found.scenario == exclusion.STS02
    assert _widths(found) == [
        (exclusion.INTERVENTION, 10, exclusion.RULE_STS_INTERVENTION)
    ]
    assert found.issues == [exclusion.NO_TERMINATION_DISTANCE]
    c6.fts_distance_m = 85
    assert _widths(exclusion.plan("STS", c6, 120))[-1] == (
        exclusion.BUFFER,
        85,
        exclusion.RULE_STS02,
    )


def test_authorisation_one_to_one():
    found = exclusion.plan("PDRA", None, 90)
    assert found.scenario == exclusion.SORA
    assert _widths(found) == [(exclusion.BUFFER, 90, exclusion.RULE_SORA)]
    assert found.issues == [exclusion.SORA_OWN]
    assert exclusion.plan("specific", None, 0).rings[1:] == []


def test_plan_kept_in_the_zone():
    c5 = Drone(name="M3E C5", class_mark="C5", mass_g=1050)
    found = exclusion.plan("STS", c5, 60, margin_m=5)
    found.date = "2026-12-22T15:00:00+01:00"
    assert exclusion.Plan.from_dict(found.to_dict()) == found
    assert exclusion.Plan.from_dict({"height_m": 60, "rings": []}) is None
    assert exclusion.Plan.from_dict("x") is None
    assert exclusion.Ring.from_dict({"kind": "wall", "width_m": 1}) is None
    assert exclusion.Ring.from_dict({"kind": "buffer", "width_m": -1}) is None
    zone = FlightZone(name="Vignes", exclusion=found)
    data = zone.to_dict()
    assert data["exclusion"]["scenario"] == "STS-01"
    again = FlightZone.from_dict(data)
    assert again.exclusion == found
    assert "exclusion" not in FlightZone(name="Bare").to_dict()
    # A record this version cannot read is kept as it is, until cleared.
    data["exclusion"] = {"format": "future"}
    odd = FlightZone.from_dict(data)
    assert odd.exclusion is None
    assert odd.to_dict()["exclusion"] == {"format": "future"}
    odd.clear_exclusion()
    assert "exclusion" not in odd.to_dict()


def test_termination_distance_of_the_drone():
    drone = Drone(name="Wing", class_mark="C6", fts_distance_m=85)
    data = drone.to_dict()
    assert data["fts_distance_m"] == 85
    assert Drone.from_dict(data).fts_distance_m == 85
    assert "fts_distance_m" not in Drone(name="Mini").to_dict()
    data["fts_distance_m"] = "far"
    assert Drone.from_dict(data).fts_distance_m is None
    data["fts_distance_m"] = -3
    assert Drone.from_dict(data).fts_distance_m is None


@pytest.mark.parametrize("category", ["A1", "A2", "A3", "STS", "PDRA", "specific"])
def test_every_category_has_a_plan(category):
    found = exclusion.plan(category, None, 60)
    assert found.rings[0].kind == exclusion.FLIGHT
    assert all(ring.source in ("", *exclusion.SOURCES) for ring in found.rings)


def test_metric_projection():
    assert exclusion.metric_crs(3.88, 43.61) == "EPSG:2154"  # Montpellier
    assert exclusion.metric_crs(9.45, 42.15) == "EPSG:2154"  # Corsica
    assert exclusion.metric_crs(55.45, -21.12) == "EPSG:32740"  # La Réunion
    assert exclusion.metric_crs(-61.55, 16.25) == "EPSG:32620"  # Guadeloupe
    assert exclusion.metric_crs(-52.33, 4.93) == "EPSG:32622"  # Guyane
