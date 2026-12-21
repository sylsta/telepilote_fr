# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the reading of FlyPath's drone models (with a fake qgis.utils)."""

import types

from Telepilot_FR.core.flypath import altitude, drone_models


class FakeCombo:
    def __init__(self, items, current):
        self.items, self.current = items, current

    def count(self):
        return len(self.items)

    def itemText(self, index):  # noqa: N802 - Qt name
        return self.items[index]

    def currentText(self):  # noqa: N802 - Qt name
        return self.current


def _utils(**plugins):
    return types.SimpleNamespace(plugins=plugins)


def test_no_flypath():
    assert drone_models(_utils()) == ([], "")
    assert drone_models(_utils(other=object())) == ([], "")


def test_flypath_models():
    panel = types.SimpleNamespace(
        droneModelCombo=FakeCombo(
            ["DJI Mini 4 Pro", " ", "DJI Mavic 3E"], "DJI Mavic 3E"
        )
    )
    utils = _utils(other=object(), FlyPath=types.SimpleNamespace(panel=panel))
    assert drone_models(utils) == (["DJI Mini 4 Pro", "DJI Mavic 3E"], "DJI Mavic 3E")


def test_destroyed_widgets():
    class Dead(FakeCombo):
        def count(self):
            raise RuntimeError("wrapped C/C++ object has been deleted")

    panel = types.SimpleNamespace(droneModelCombo=Dead([], ""))
    utils = _utils(flypath=types.SimpleNamespace(panel=panel))
    assert drone_models(utils) == ([], "")


class FakeSpin:
    def __init__(self, value):
        self._value = value

    def value(self):
        return self._value


def test_flight_altitude():
    assert altitude(_utils()) is None
    panel = types.SimpleNamespace(
        droneModelCombo=FakeCombo(["DJI Mini 4 Pro"], ""), altitudeSpin=FakeSpin(60)
    )
    assert altitude(_utils(FlyPath=types.SimpleNamespace(panel=panel))) == 60.0
    # An older FlyPath without the spin box.
    panel = types.SimpleNamespace(droneModelCombo=FakeCombo([], ""))
    assert altitude(_utils(FlyPath=types.SimpleNamespace(panel=panel))) is None
