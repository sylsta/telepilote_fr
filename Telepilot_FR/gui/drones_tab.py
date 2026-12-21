# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Drones* tab of the panel: the inventory and the flight log.

Layout (narrow panel)::

    ┌ Inventory ┬ Flight log ┐
    │ (gui/drones_page.py, or gui/flights_page.py) │
    └──────────────────────────────────────────────┘

Both read the same libraries. The flight log gives the inventory the
totals of each drone (flights, hours), through the annotators of the
drones (core/annotators.py): registered here under :data:`ANNOTATOR_KEY`,
the inventory redrawn whenever the log changes.
"""

from __future__ import annotations

from qgis.PyQt.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from Telepilot_FR.core import annotators
from Telepilot_FR.gui.drones_page import DronesPage
from Telepilot_FR.gui.flights_page import FlightLogPage

#: Key of the annotator of the flight log.
ANNOTATOR_KEY = "telepilote_fr_flight_log"


class DronesTab(QWidget):
    """The inventory and the flight log, as two sections."""

    def __init__(
        self,
        parent=None,
        inventory: DronesPage | None = None,
        log: FlightLogPage | None = None,
    ):
        super().__init__(parent)
        self.inventory = inventory or DronesPage()
        self.log = log or FlightLogPage()
        self.sections = QTabWidget()
        self.sections.addTab(self.inventory, self.tr("Inventory"))
        self.sections.setTabToolTip(0, self.tr("The drones of the libraries"))
        self.sections.addTab(self.log, self.tr("Flight log"))
        self.sections.setTabToolTip(
            1, self.tr("The flights of the libraries, with their drone and pilot")
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.sections, 1)
        annotators.register(ANNOTATOR_KEY, self.log.annotation)
        # The totals of the inventory follow the log; a drone renamed or
        # deleted changes the names offered in the log.
        self.log.flightsChanged.connect(self.inventory.refresh_annotations)
        self.inventory.dronesChanged.connect(self.log.refresh)
        self.inventory.refresh_annotations()

    def show_inventory(self) -> None:
        self.sections.setCurrentWidget(self.inventory)

    def show_log(self) -> None:
        self.sections.setCurrentWidget(self.log)

    def reload_libraries(self) -> None:
        """The libraries changed (settings): both sections read them again."""
        self.inventory.reload_libraries()
        self.log.reload_libraries()

    def shutdown(self) -> None:
        """The plugin is unloaded: the annotator is removed."""
        annotators.unregister(ANNOTATOR_KEY)
