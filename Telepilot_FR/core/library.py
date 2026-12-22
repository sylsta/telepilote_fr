# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Libraries: the folders where items (drones...) are kept.

A *library* is a folder with one sub-folder per kind of item::

    <library>/
    ├── telepilote-library.json    identity of a team library
    └── drones/                    one JSON file per drone

Télépilote FR always has one **personal** library, in the QGIS profile
(``<profile>/telepilote_fr``), and any number of **team** libraries declared
in the plugin settings, typically folders synchronised by Nextcloud. Every
library is read and written the same way; the personal one simply cannot
be removed.

Other plugins can keep their own items in the same libraries, in their own
sub-folder: they declare it with :func:`register_item_folder`, so that the
library tools (Nextcloud status, discovery of team libraries) take it into
account. Télépilote FR itself never reads the items of other plugins.

Each team library folder also holds a shared identity file (identifier,
name, description), so that the whole team sees the same name and the
library can be found in a Nextcloud folder or after it moved; see
:mod:`~Telepilot_FR.core.library_info`.

Pure Python, unit tested. Which libraries exist is decided by
:mod:`Telepilot_FR.toolbelt.preferences`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

#: Sub-folder of the drone files.
DRONES = "drones"
#: Sub-folder of the flight log (core/flight.py).
FLIGHTS = "flights"
#: Sub-folder of the flight zones (core/zone.py).
ZONES = "zones"
#: Sub-folder of the remote pilots (core/pilot.py).
PILOTS = "pilots"
#: Sub-folder of the missions (core/mission.py).
MISSIONS = "missions"

#: Item sub-folders known in this QGIS session: Télépilote FR's own, plus
#: those registered by other plugins (see :func:`register_item_folder`).
_ITEM_FOLDERS: list[str] = [DRONES, FLIGHTS, ZONES, PILOTS, MISSIONS]


def register_item_folder(name: str) -> None:
    """Declare the item sub-folder of another plugin (e.g. ``"presets"``).

    The folder is then checked for files not downloaded by Nextcloud and
    skipped when looking for team libraries, like ``drones``.

    :param name: a plain folder name.
    :raises ValueError: for a name with a path separator or a dot prefix.
    """
    if not name or "/" in name or "\\" in name or name.startswith("."):
        raise ValueError(f"Not a plain folder name: {name!r}")
    if name not in _ITEM_FOLDERS:
        _ITEM_FOLDERS.append(name)


def item_folders() -> tuple[str, ...]:
    """The item sub-folders known in this session, Télépilote FR's first."""
    return tuple(_ITEM_FOLDERS)


@dataclass(frozen=True)
class Library:
    """A folder holding items.

    :ivar name: name shown to the user (the GUI translates the personal
        library's name, so it is left empty for it).
    :ivar root: the library folder.
    :ivar personal: True for the library of the QGIS profile.
    :ivar id: identifier of a team library, read from its shared identity
        file (see core/library_info.py); "" when unknown.
    :ivar description: shared description of a team library.
    """

    name: str
    root: Path
    personal: bool = False
    id: str = ""
    description: str = ""

    @property
    def key(self) -> str:
        """Stable identifier of the library (its folder, normalised).

        Used to remember the default library in the settings, and to tell
        libraries apart in the GUI.
        """
        return str(Path(self.root).expanduser().resolve())

    def folder(self, kind: str) -> Path:
        """Sub-folder of one kind of item (``"drones"``...)."""
        return Path(self.root) / kind

    @property
    def drones_dir(self) -> Path:
        """Folder of the drone files."""
        return self.folder(DRONES)

    def drone_store(self):
        """The :class:`~Telepilot_FR.core.drone_store.DroneStore` of the
        library (created on demand: a store holds no state but its folder).
        """
        # Imported here: the store modules import nothing from this one,
        # but keeping the import local leaves this module free of them for
        # the tools that only need the Library type.
        from Telepilot_FR.core.drone_store import DroneStore

        return DroneStore(self.drones_dir)

    @property
    def flights_dir(self) -> Path:
        """Folder of the flight log."""
        return self.folder(FLIGHTS)

    def flight_store(self):
        """The :class:`~Telepilot_FR.core.flight.FlightStore` of the
        library."""
        from Telepilot_FR.core.flight import FlightStore

        return FlightStore(self.flights_dir)

    @property
    def zones_dir(self) -> Path:
        """Folder of the flight zones."""
        return self.folder(ZONES)

    def zone_store(self):
        """The :class:`~Telepilot_FR.core.zone.ZoneStore` of the library."""
        from Telepilot_FR.core.zone import ZoneStore

        return ZoneStore(self.zones_dir)

    @property
    def pilots_dir(self) -> Path:
        """Folder of the remote pilots."""
        return self.folder(PILOTS)

    def pilot_store(self):
        """The :class:`~Telepilot_FR.core.pilot.PilotStore` of the library."""
        from Telepilot_FR.core.pilot import PilotStore

        return PilotStore(self.pilots_dir)

    @property
    def missions_dir(self) -> Path:
        """Folder of the missions."""
        return self.folder(MISSIONS)

    def mission_store(self):
        """The :class:`~Telepilot_FR.core.mission.MissionStore` of the
        library."""
        from Telepilot_FR.core.mission import MissionStore

        return MissionStore(self.missions_dir)

    def available(self) -> bool:
        """True if the library folder exists (or can be created).

        A team library on a disconnected network drive, or whose
        synchronisation folder was moved, is reported as unavailable
        instead of being silently created somewhere else.
        """
        if self.personal:
            return True
        return Path(self.root).is_dir()
