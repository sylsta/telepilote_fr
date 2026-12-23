# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The height to fly above the tallest object of an area."""

from Telepilot_FR.core import obstacle_height as heights


def test_minimum_height_is_rounded_up():
    assert heights.minimum_height(18.2) == 29
    assert heights.minimum_height(20.000001) == 30
    assert heights.minimum_height(-0.3) == heights.MARGIN_M


def test_above_takeoffs_leaves_out_an_unknown_ground():
    found = heights.above_takeoffs(212.0, [("A", 150.0), ("B", None)])
    assert found == [heights.AboveTakeoff("A", 62.0, 150.0)]
    # 72 m above the take-off: 142 m above a valley at 80 m.
    assert found[0].needed_m == 72 and found[0].above(80.0) == 142.0


def test_partial():
    assert not heights.Highest(10, 0, 0, 0.999).partial
    assert heights.Highest(10, 0, 0, 0.6).partial
