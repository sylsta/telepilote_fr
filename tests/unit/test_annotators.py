# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the annotations added by other plugins to the drones."""

import pytest

from telepilote_fr.core import annotators
from telepilote_fr.core.annotators import DroneAnnotation
from telepilote_fr.core.drone import Drone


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
