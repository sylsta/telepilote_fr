# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Annotations added by other plugins to the drones of the inventory.

A plugin that links its own data to drones (for instance flight presets
meant for a given drone) can show that link in the Drones page, without
Télépilote FR knowing anything about that data. It registers an
*annotator*: a callable receiving a :class:`~telepilote_fr.core.drone.Drone`
and returning a :class:`DroneAnnotation`, or ``None`` when it has nothing
to say about that drone.

The page then shows, for each drone:

* the annotation's ``badge`` at the end of the second line of the row
  ("3 presets");
* its ``lines`` as paragraphs of the details pane;
* its ``delete_warning`` in the confirmation asked before deleting the
  drone ("3 presets refer to this drone").

Annotators are called on every refresh of the page, once per drone: they
must be fast (read their data once, not once per drone) and must not
change anything. An annotator raising an exception is skipped for that
drone (the error is reported once), so that a bug in another plugin never
breaks the inventory.

Use it through :mod:`telepilote_fr.api`. Pure Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DroneAnnotation:
    """What another plugin says about one drone (all texts are plain text).

    :ivar badge: a few words appended to the second line of the row.
    :ivar lines: paragraphs added to the details of the drone.
    :ivar delete_warning: sentence added to the delete confirmation.
    """

    badge: str = ""
    lines: list[str] = field(default_factory=list)
    delete_warning: str = ""


#: Registered annotators, by key, in registration order.
_ANNOTATORS: dict[str, Callable[[Any], DroneAnnotation | None]] = {}

#: Called with (key, exception) when an annotator fails (see set_error_handler).
_error_handler: Callable[[str, Exception], None] | None = None


def register(key: str, annotator: Callable[[Any], DroneAnnotation | None]) -> None:
    """Register (or replace) the annotator of a plugin.

    :param key: identifies the caller, usually its plugin folder name; a
        second registration with the same key replaces the first, so that
        a plugin reloaded by the user does not appear twice.
    :param annotator: ``annotator(drone) -> DroneAnnotation | None``.
    """
    if not key:
        raise ValueError("An annotator needs a key")
    if not callable(annotator):
        raise TypeError("An annotator must be callable")
    _ANNOTATORS[key] = annotator


def unregister(key: str) -> None:
    """Remove the annotator registered under ``key`` (no error if none)."""
    _ANNOTATORS.pop(key, None)


def set_error_handler(handler: Callable[[str, Exception], None] | None) -> None:
    """Choose how annotator errors are reported (the plugin logs them)."""
    global _error_handler
    _error_handler = handler


def annotations(drone: Any) -> list[DroneAnnotation]:
    """Every annotation of ``drone``, in registration order.

    Failing annotators and those returning something else than a
    :class:`DroneAnnotation` are skipped.
    """
    result = []
    for key, annotator in list(_ANNOTATORS.items()):
        try:
            annotation = annotator(drone)
        except Exception as exc:  # noqa: BLE001 - another plugin's bug
            if _error_handler is not None:
                _error_handler(key, exc)
            continue
        if isinstance(annotation, DroneAnnotation):
            result.append(annotation)
    return result
