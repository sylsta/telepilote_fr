# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Actions added by other plugins to the flight zones.

A plugin that can do something with a flight zone (for instance FlyPath
Plus, which gives its outline to FlyPath as the survey area) adds an
entry to the **Use** menu of the Flight zones tab, without Télépilote FR
knowing anything about it. It registers a :class:`ZoneAction`: a label, a
callback receiving the :class:`~Telepilot_FR.core.zone.FlightZone`
selected, and optionally a test saying whether the action applies to a
zone (a zone without outline cannot be a survey area).

The menu is built each time it opens, so an action registered after the
tab was built appears at once, and one unregistered disappears. An action
raising an exception (in its test or its callback) is reported once and
skipped, so that a bug in another plugin never breaks the tab.

Use it through :mod:`Telepilot_FR.api`. Pure Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ZoneAction:
    """An entry of the Use menu of the Flight zones tab.

    :ivar key: identifies the action (``my_plugin.survey_area``); a second
        registration with the same key replaces the first.
    :ivar label: text of the menu entry (plain text, translated by the
        calling plugin).
    :ivar callback: ``callback(zone)``, called with the zone selected.
    :ivar enabled: ``enabled(zone) -> bool``; None: always enabled.
    :ivar tooltip: help shown over the entry, or "".
    """

    key: str
    label: str
    callback: Callable[[Any], Any]
    enabled: Callable[[Any], bool] | None = None
    tooltip: str = ""


#: Registered actions, by key, in registration order.
_ACTIONS: dict[str, ZoneAction] = {}

#: Called with (key, exception) when an action fails (see set_error_handler).
_error_handler: Callable[[str, Exception], None] | None = None


def register(
    key: str,
    label: str,
    callback: Callable[[Any], Any],
    enabled: Callable[[Any], bool] | None = None,
    tooltip: str = "",
) -> ZoneAction:
    """Register (or replace) an action of a plugin.

    :raises ValueError: no key or no label.
    :raises TypeError: a callback or a test that cannot be called.
    """
    if not key or not label:
        raise ValueError("A zone action needs a key and a label")
    if not callable(callback) or (enabled is not None and not callable(enabled)):
        raise TypeError("The callback and the test of a zone action must be callable")
    action = ZoneAction(key, label, callback, enabled, tooltip)
    _ACTIONS[key] = action
    return action


def unregister(key: str) -> None:
    """Remove the action registered under ``key`` (no error if none)."""
    _ACTIONS.pop(key, None)


def actions() -> list[ZoneAction]:
    """The registered actions, in registration order."""
    return list(_ACTIONS.values())


def set_error_handler(handler: Callable[[str, Exception], None] | None) -> None:
    """Choose how action errors are reported (the plugin logs them)."""
    global _error_handler
    _error_handler = handler


def failed(key: str, exc: Exception) -> None:
    """Report an action raising an exception."""
    if _error_handler is not None:
        _error_handler(key, exc)


def is_enabled(action: ZoneAction, zone: Any) -> bool:
    """Whether ``action`` applies to ``zone`` (False if its test fails)."""
    if action.enabled is None:
        return True
    try:
        return bool(action.enabled(zone))
    except Exception as exc:  # noqa: BLE001 - another plugin's bug
        failed(action.key, exc)
        return False


def run(action: ZoneAction, zone: Any) -> bool:
    """Call ``action`` on ``zone``; False if it raised an exception."""
    try:
        action.callback(zone)
    except Exception as exc:  # noqa: BLE001 - another plugin's bug
        failed(action.key, exc)
        return False
    return True
