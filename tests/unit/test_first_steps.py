# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""When the First steps open by themselves (core/first_steps.py)."""

import pytest

from Telepilot_FR.core.first_steps import Setup, short_list


@pytest.mark.parametrize(
    "setup, seen, opens",
    [
        (Setup(), False, True),
        # Once only.
        (Setup(), True, False),
        # Drones and no pilot: someone who knows the plugin already.
        (Setup(drones=("Neo",)), False, False),
        (Setup(pilots=("Carol",)), False, False),
        # Empty, or not read? Nothing is to be typed twice.
        (Setup(unread=("Drones lab",)), False, False),
    ],
)
def test_the_window_opens_once_and_from_nothing(setup, seen, opens):
    assert setup.opens_window(seen) is opens


def test_what_is_complete_and_what_settles():
    assert Setup(("Neo",), ("Carol",)).is_complete
    assert not Setup(("Neo",)).is_complete and not Setup((), ("Carol",)).is_complete
    assert Setup(("Neo",)).settles() and Setup((), ("Carol",)).settles()
    # A library that cannot be read settles nothing: the window may be useful
    # later.
    assert not Setup(unread=("Drones lab",)).settles()


def test_short_list():
    assert short_list(()) == ""
    assert short_list(("a", "b", "c")) == "a, b, c"
    assert short_list(("a", "b", "c", "d")) == "a, b, c…"
