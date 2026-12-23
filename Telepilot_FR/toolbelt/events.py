# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Signals emitted when shared state changes, for every page and plugin.

The libraries are read by several widgets: the pages of the Télépilote FR
panel and, through the public interface (``Telepilot_FR.api``), other
plugins storing their own items in the same libraries. Rather than calling
each of them, Télépilote FR emits a signal on a single object, created on
first use, and each listener connects to it.

Signals:

* ``librariesChanged()``: the list of libraries, the default library or
  the user name changed (the settings page was applied);
* ``dronesChanged()``: a drone was added, changed, copied or deleted from
  the Drones list (changes arriving through Nextcloud are only seen when
  the page reads the folders again: they emit nothing);
* ``zonesChanged()`` and ``flightsChanged()``: the flight zones, or the flight
  log, were read again, after a change made here or by a colleague (since API
  version 9);
* ``cardsCopied(copies)``: flight zones and drones were copied to the library
  of an item that points at them (gui/share.py), as ``[(card, copy), ...]``.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QObject, pyqtSignal


class Events(QObject):
    """Holder of the signals (a QObject is required to define signals)."""

    librariesChanged = pyqtSignal()  # noqa: N815 - Qt signal naming
    dronesChanged = pyqtSignal()  # noqa: N815 - Qt signal naming
    zonesChanged = pyqtSignal()  # noqa: N815 - Qt signal naming
    flightsChanged = pyqtSignal()  # noqa: N815 - Qt signal naming
    cardsCopied = pyqtSignal(object)  # noqa: N815 - Qt signal naming


_events: Events | None = None


def events() -> Events:
    """The single :class:`Events` object of this QGIS session."""
    global _events
    if _events is None:
        _events = Events()
    return _events
