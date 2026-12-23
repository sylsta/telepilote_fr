# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Actions added by other plugins to the mission prepared.

A plugin that can do something with the mission of the Mission tab (for
instance FlyPath Plus, which prepares it in FlyPath) registers a
:class:`MissionAction`; Télépilote FR knows nothing about it. The actions of
one plugin (the part of their key before the first dot) share one button
below the choices of the tab: the first registered is the button, the others
are in its menu.

An action receives a :class:`MissionContext`: the choices of the tab, saved
or not, as plain values, and what the plugin keeps in the mission
(``data``). It is a picture of the moment: changing it changes nothing. A
plugin writes its data with ``api.save_mission_data``.

An action raising an exception (in its test, its note or its callback) is
reported once and skipped, as for the flight zones (core/zone_actions.py,
which holds the error handler). Use it through :mod:`Telepilot_FR.api`. Pure
Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from Telepilot_FR.core import mission_files, zone_actions
from Telepilot_FR.core.zone_actions import is_enabled, run  # noqa: F401 - shared


@dataclass(frozen=True)
class MissionContext:
    """The mission prepared, as given to the actions.

    :ivar mission_id: identifier of the mission open, "" when not saved.
    :ivar name: its name ("" when not saved).
    :ivar proposed_name: the name it would be given (day, flight zone, drone).
    :ivar day: ISO date of the flight.
    :ivar category: ``A1``… (``Telepilot_FR.core.flight.CATEGORIES``), or "".
    :ivar drone: the :class:`~Telepilot_FR.core.drone.Drone`, or None.
    :ivar drone_ids: every identifier by which a link may point at this
        drone: its card, and its copies in the other libraries
        (``Telepilot_FR.core.links``). Since API version 9.
    :ivar pilot: name of the remote pilot, or "".
    :ivar zone: the :class:`~Telepilot_FR.core.zone.FlightZone` of the place,
        or None.
    :ivar zone_ids: the same as ``drone_ids``, for this zone.
    :ivar outline: ``(lon, lat)`` WGS 84 vertices of the area, not closed;
        empty for a point or when no place is chosen; the band around a line.
    :ivar line: ``(lon, lat)`` vertices when the place is a line, else empty.
    :ivar half_width_m: metres on each side of the line, else None.
    :ivar point: ``(lon, lat)`` when the place is a point, else None.
    :ivar height_limit_m: lowest height limit above the ground known: 120 m,
        the one of the flight zone, those found by the checks shown.
    :ivar aerodrome_ceiling: True when the checks also found a ceiling
        counted from the altitude of an aerodrome (the limit above the
        ground then changes along the path: see the Profile section).
    :ivar data: what the plugin of the action keeps in the mission, or None.
    :ivar mission_file: the file of the mission, "" when it is not saved;
        :meth:`file` gives those kept next to it. Since API version 10.
    """

    mission_id: str = ""
    name: str = ""
    day: str = ""
    category: str = ""
    drone: Any = None
    pilot: str = ""
    zone: Any = None
    outline: tuple[tuple[float, float], ...] = ()
    point: tuple[float, float] | None = None
    height_limit_m: float = 120.0
    aerodrome_ceiling: bool = False
    proposed_name: str = ""
    line: tuple[tuple[float, float], ...] = ()
    half_width_m: float | None = None
    data: Any = None
    drone_ids: frozenset[str] = frozenset()
    zone_ids: frozenset[str] = frozenset()
    #: The data of every plugin, by key (see :func:`for_action`).
    all_data: dict[str, Any] = field(default_factory=dict, repr=False)
    mission_file: str = ""

    def file(self, name: str) -> Path | None:
        """Where the file ``name`` kept with the mission is (``_nadir.kmz``,
        see ``api.save_mission_data``), None for a mission not saved."""
        if not self.mission_file:
            return None
        return mission_files.path_of(Path(self.mission_file), name)


@dataclass(frozen=True)
class MissionAction:
    """An action on the mission prepared.

    :ivar key: ``my_plugin.prepare``; a second registration with the same key
        replaces the first.
    :ivar label: text of the button or menu entry (already translated).
    :ivar callback: ``callback(context)``.
    :ivar enabled: ``enabled(context) -> bool``; None: always.
    :ivar tooltip: help shown over it, or "".
    :ivar note: ``note(context) -> str``, a short text beside the button (the
        state of what the plugin keeps), or None.
    """

    key: str
    label: str
    callback: Callable[[MissionContext], Any]
    enabled: Callable[[MissionContext], bool] | None = None
    tooltip: str = ""
    note: Callable[[MissionContext], str] | None = None

    @property
    def plugin(self) -> str:
        """The plugin of the action: its key up to the first dot."""
        return self.key.split(".")[0]


#: Registered actions, by key, in registration order.
_ACTIONS: dict[str, MissionAction] = {}


def register(
    key: str,
    label: str,
    callback: Callable[[MissionContext], Any],
    enabled: Callable[[MissionContext], bool] | None = None,
    tooltip: str = "",
    note: Callable[[MissionContext], str] | None = None,
) -> MissionAction:
    """Register (or replace) an action of a plugin.

    :raises ValueError: no key or no label.
    :raises TypeError: a callback, test or note that cannot be called.
    """
    if not key or not label:
        raise ValueError("A mission action needs a key and a label")
    if not callable(callback) or any(
        f is not None and not callable(f) for f in (enabled, note)
    ):
        raise TypeError("The functions of a mission action must be callable")
    action = MissionAction(key, label, callback, enabled, tooltip, note)
    _ACTIONS[key] = action
    return action


def unregister(key: str) -> None:
    """Remove the action registered under ``key`` (no error if none)."""
    _ACTIONS.pop(key, None)


def by_plugin() -> list[list[MissionAction]]:
    """The registered actions, one list per plugin, in registration order."""
    groups: dict[str, list[MissionAction]] = {}
    for action in _ACTIONS.values():
        groups.setdefault(action.plugin, []).append(action)
    return list(groups.values())


def for_action(action: MissionAction, context: MissionContext) -> MissionContext:
    """``context`` with the data of the plugin of ``action``."""
    return replace(context, data=context.all_data.get(action.plugin))


def note_of(action: MissionAction, context: MissionContext) -> str:
    """The note of ``action`` ("" if it has none or if it fails)."""
    if action.note is None:
        return ""
    try:
        return str(action.note(context) or "")
    except Exception as exc:  # noqa: BLE001 - another plugin's bug
        zone_actions.failed(action.key, exc)
        return ""
