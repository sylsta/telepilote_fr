# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The store of drone files: :class:`~telepilote_fr.core.item_store.ItemStore`
specialised for :class:`~telepilote_fr.core.drone.Drone`.

One JSON file per drone in the ``drones`` sub-folder of a library, with the
protections of every item store: atomic writes, detection of a colleague's
change before overwriting it, Nextcloud conflict copies, files not
downloaded yet skipped.
"""

from __future__ import annotations

from pathlib import Path

from telepilote_fr.core.drone import Drone
from telepilote_fr.core.item_store import ItemStore


class DroneStore(ItemStore):
    """Access to the drones of one folder."""

    def __init__(self, directory: Path):
        """:param directory: folder holding the drone ``*.json`` files."""
        super().__init__(directory, Drone, slug_fallback="drone")

    def duplicate(
        self, path: Path, new_name: str | None = None, modified_by: str | None = None
    ) -> Path:
        """Card for another drone of the same model, in this folder.

        Unlike a copy to another library (same aircraft, every field
        kept), the serial number, registration and signalling identifier
        are left empty (see :meth:`Drone.another_aircraft`).
        """
        drone = self.load(path).another_aircraft()
        return self.add_copy(drone, new_name, modified_by)
