# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The height to fly above everything standing in an area.

The LiDAR HD height model (MNH) gives, at each cell, the height of what
stands there (trees, buildings, pylons) above the ground **under it**. Its
highest value over the area of a mission, plus a margin, is the lowest height
advised for a drone which follows the terrain.

A drone which does not follow the terrain keeps its altitude from the
take-off point: what counts then is how far the highest top (surface model,
MNS) stands above that point, which relief can make much larger. The same drone is
then far above the lowest ground of the area, maybe over the height limit.

Both come from data of one date and one resolution: thin wires, cables and
masts may be missing. Pure Python; the models are read by
gui/obstacle_reader.py.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

#: Metres kept above the tallest object.
MARGIN_M = 10

#: Metres looked at beyond the outline: the turns, the drift in the wind
#: (the least width of the intervention zone, core/profile.py).
EDGE_M = 10

#: Largest rectangle around an area read in one go (some seconds).
MAX_BOX_KM2 = 25.0

#: Under this share of the area covered by the model, the result is said to
#: be partial (the edges of an outline never match the cells exactly).
FULL_COVER = 0.995


@dataclass(frozen=True)
class Highest:
    """The highest value of a model over an area.

    :ivar value: metres (a height for the MNH, an altitude for the MNS).
    :ivar x: position of the cell holding it (Lambert-93, as the models).
    :ivar covered: share of the area where the model has a value, 0 to 1.
    """

    value: float
    x: float
    y: float
    covered: float = 1.0

    @property
    def partial(self) -> bool:
        return self.covered < FULL_COVER


@dataclass(frozen=True)
class AboveTakeoff:
    """How far the highest top of the area stands above a take-off point.

    :ivar ground_m: altitude of the ground at the take-off point.
    """

    name: str
    height_m: float
    ground_m: float = 0.0

    @property
    def needed_m(self) -> int:
        """The height to fly from this take-off point, without following the
        terrain."""
        return minimum_height(self.height_m)

    def above(self, ground_m: float) -> float:
        """The height of the drone flying so, above a ground of altitude
        ``ground_m``: large over a valley."""
        return self.ground_m + self.needed_m - ground_m


def minimum_height(object_m: float) -> int:
    """The lowest height advised above an object ``object_m`` high, whole
    metres, rounded up."""
    # A float a hair above a whole number must not cost a metre.
    return math.ceil(round(max(0.0, object_m), 2) + MARGIN_M)


def above_takeoffs(top_altitude: float, takeoffs) -> list[AboveTakeoff]:
    """``takeoffs``: ``(name, ground altitude or None)``; those whose ground
    is unknown are left out."""
    return [
        AboveTakeoff(name, top_altitude - ground, ground)
        for name, ground in takeoffs
        if ground is not None
    ]
