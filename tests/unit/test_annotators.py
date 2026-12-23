# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the annotations added by other plugins to the drones."""

import pytest

from Telepilot_FR.core import annotators
from Telepilot_FR.core.annotators import DroneAnnotation, ZoneAnnotation
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.zone import FlightZone


@pytest.fixture(autouse=True)
def clean():
    yield
    annotators._ANNOTATORS.clear()
    annotators.set_error_handler(None)


def test_annotations_in_order_and_replaced():
    drone = Drone(name="Lab")
    annotators.register("a", lambda d: DroneAnnotation(badge=f"A {d.name}"))
    annotators.register("b", lambda d: None)
    annotators.register("c", lambda d: "not an annotation")
    assert [a.badge for a in annotators.annotations(drone)] == ["A Lab"]
    annotators.register("a", lambda d: DroneAnnotation(badge="A2"))
    assert [a.badge for a in annotators.annotations(drone)] == ["A2"]
    annotators.unregister("a")
    annotators.unregister("unknown")
    assert annotators.annotations(drone) == []


def test_failing_annotator_is_skipped_and_reported():
    errors = []
    annotators.set_error_handler(lambda key, exc: errors.append((key, str(exc))))

    def broken(drone):
        raise ValueError("boom")

    annotators.register("broken", broken)
    annotators.register("ok", lambda d: DroneAnnotation(lines=["fine"]))
    assert [a.lines for a in annotators.annotations(Drone(name="x"))] == [["fine"]]
    assert errors == [("broken", "boom")]


def test_invalid_registrations():
    with pytest.raises(ValueError):
        annotators.register("", lambda d: None)
    with pytest.raises(TypeError):
        annotators.register("x", "not callable")


def test_flight_zones_have_their_own_annotators():
    zone = FlightZone(name="Vines")
    opened = []
    annotators.register("a", lambda d: DroneAnnotation(badge="a drone"))
    annotators.register_zone(
        "a",
        lambda z, ids: ZoneAnnotation(
            "Presets", [(z.name, lambda: opened.append(sorted(ids)))]
        ),
    )
    annotators.register_zone("b", lambda z, ids: DroneAnnotation(badge="wrong"))
    try:
        (found,) = annotators.zone_annotations(zone, frozenset({zone.id}))
        assert (found.title, found.entries[0][0]) == ("Presets", "Vines")
        found.entries[0][1]()
        assert opened == [[zone.id]]
        annotators.unregister_zone("a")
        assert annotators.zone_annotations(zone, frozenset()) == []
        with pytest.raises(ValueError):
            annotators.register_zone("", lambda z, ids: None)
        with pytest.raises(TypeError):
            annotators.register_zone("x", None)
    finally:
        annotators.unregister_zone("b")
