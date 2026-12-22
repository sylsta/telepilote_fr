# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the actions added by other plugins to the flight zones."""

import pytest

from Telepilot_FR.core import zone_actions
from Telepilot_FR.core.zone import FlightZone


@pytest.fixture(autouse=True)
def clean():
    yield
    zone_actions._ACTIONS.clear()
    zone_actions.set_error_handler(None)


def test_register_replace_unregister():
    done = []
    zone_actions.register("a.one", "One", done.append)
    zone_actions.register("b.two", "Two", done.append, tooltip="help")
    zone_actions.register("a.one", "One again", done.append)  # replaced
    assert [(a.key, a.label) for a in zone_actions.actions()] == [
        ("a.one", "One again"),
        ("b.two", "Two"),
    ]
    zone = FlightZone(name="Vignes")
    assert zone_actions.run(zone_actions.actions()[1], zone)
    assert done == [zone]
    zone_actions.unregister("a.one")
    zone_actions.unregister("unknown")  # no error
    assert [a.key for a in zone_actions.actions()] == ["b.two"]
    with pytest.raises(ValueError):
        zone_actions.register("", "No key", done.append)
    with pytest.raises(TypeError):
        zone_actions.register("c", "Not callable", "nope")


def test_enabled_and_failures_reported():
    errors = []
    zone_actions.set_error_handler(lambda key, exc: errors.append((key, str(exc))))
    outlined = zone_actions.register(
        "p.survey", "Survey area", lambda zone: None, enabled=lambda z: z.has_outline
    )
    always = zone_actions.register("p.always", "Always", lambda zone: None)
    point = FlightZone(name="Point")
    square = FlightZone(name="Square", outline=[(0, 0), (1, 0), (1, 1)])
    assert not zone_actions.is_enabled(outlined, point)
    assert zone_actions.is_enabled(outlined, square)
    assert zone_actions.is_enabled(always, point)

    def broken(zone):
        raise RuntimeError("bug")

    failing = zone_actions.register("p.broken", "Broken", broken, enabled=broken)
    assert not zone_actions.is_enabled(failing, point)
    assert not zone_actions.run(failing, point)
    assert errors == [("p.broken", "bug"), ("p.broken", "bug")]
