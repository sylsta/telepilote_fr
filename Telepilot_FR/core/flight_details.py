# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What another plugin says of a flight: the plan flown.

The flight log says when, where, with which drone; the plan that was flown
(type of mission, altitude, overlap…) belongs to the plugin that made it, for
instance FlyPath Plus. It registers a function giving the plans that may have
been flown in the mission noted: the form of the flight (*Debrief*) offers
them, and the one chosen is written with the flight, under ``plugins``::

    "plugins": {
      "flypath_plus": {
        "text": "Oblique, 60 m (preset Vineyard 60 m)",
        "data": {"preset": {"id": "…", "name": "Vineyard 60 m"}, …}
      }
    }

``text`` is what everybody reads in the log, with or without the plugin;
``data`` is for the plugin, which finds it again in ``api.flights()``.

A single plan is proposed. When there are several, nothing is chosen in
advance: only the pilot knows which one was flown.

Use it through :mod:`Telepilot_FR.api`. Pure Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Any

from Telepilot_FR.core import zone_actions


@dataclass(frozen=True)
class FlightDetail:
    """A plan that may have been flown.

    :ivar text: a few words, read by everybody (plain text).
    :ivar data: what the plugin keeps with the flight (JSON values).
    :ivar proposed: False for one that is only offered, never chosen in
        advance (what a tool shows now may not be what was flown).
    """

    text: str
    data: Any = None
    proposed: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "data": self.data}


_SOURCES: dict[str, Callable[[Any], Iterable[FlightDetail]]] = {}


def register(key: str, details: Callable[[Any], Iterable[FlightDetail]]) -> None:
    """Register (or replace) the function of a plugin.

    :param details: ``details(mission) -> [FlightDetail]``, called with the
        ``MissionContext`` of the mission noted, its ``data`` being what this
        plugin keeps in it.
    """
    if not key:
        raise ValueError("Flight details need a key")
    if not callable(details):
        raise TypeError("Flight details need a function")
    _SOURCES[key] = details


def unregister(key: str) -> None:
    _SOURCES.pop(key, None)


def of_mission(mission: Any) -> dict[str, list[FlightDetail]]:
    """What each plugin offers for ``mission``, by key; those that offer
    nothing, or fail (reported), are left out."""
    found = {}
    for key, details in list(_SOURCES.items()):
        try:
            context = replace(mission, data=mission.all_data.get(key))
            offered = [d for d in details(context) if isinstance(d, FlightDetail)]
        except Exception as exc:  # noqa: BLE001 - another plugin's bug
            zone_actions.failed(key, exc)
            continue
        if offered:
            found[key] = offered
    return found


def proposed(offered: list[FlightDetail]) -> FlightDetail | None:
    """The one chosen in advance: the only one there is."""
    likely = [detail for detail in offered if detail.proposed]
    return likely[0] if len(likely) == 1 else None


def text_of(kept: Any) -> str:
    """The words kept with a flight by a plugin, "" if they are not there."""
    return str(kept.get("text") or "") if isinstance(kept, dict) else ""
