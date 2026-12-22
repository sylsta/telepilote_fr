# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Actions of other plugins on the mission, and what they keep in it."""

import pytest

from Telepilot_FR.core import mission_actions, zone_actions
from Telepilot_FR.core.mission import Mission
from Telepilot_FR.core.mission_actions import MissionContext


@pytest.fixture(autouse=True)
def clean():
    yield
    mission_actions._ACTIONS.clear()
    zone_actions.set_error_handler(None)


def test_one_group_per_plugin_and_its_data():
    prepare = mission_actions.register("fpp.prepare", "Prepare", print)
    mission_actions.register("other.x", "X", print)
    mission_actions.register("fpp.open", "Open", print)
    groups = mission_actions.by_plugin()
    assert [[a.label for a in g] for g in groups] == [["Prepare", "Open"], ["X"]]
    context = MissionContext(all_data={"fpp": {"plan": 1}, "other": 2})
    assert mission_actions.for_action(prepare, context).data == {"plan": 1}
    mission_actions.unregister("fpp.open")
    mission_actions.unregister("unknown")
    assert len(mission_actions.by_plugin()[0]) == 1
    with pytest.raises(ValueError):
        mission_actions.register("a.b", "", print)
    with pytest.raises(TypeError):
        mission_actions.register("a.b", "B", print, note="text")


def test_failures_are_reported():
    errors = []
    zone_actions.set_error_handler(lambda key, exc: errors.append(key))

    def broken(_context):
        raise RuntimeError("bug")

    action = mission_actions.register("p.a", "A", broken, broken, note=broken)
    context = MissionContext()
    assert not mission_actions.is_enabled(action, context)
    assert not mission_actions.run(action, context)
    assert mission_actions.note_of(action, context) == ""
    assert errors == ["p.a"] * 3


def test_data_of_plugins_in_the_file():
    mission = Mission(name="x", plugins={"fpp": {"plan": [1, 2]}})
    assert Mission.from_dict(mission.to_dict()).plugins == {"fpp": {"plan": [1, 2]}}
    assert "plugins" not in Mission(name="x").to_dict()
