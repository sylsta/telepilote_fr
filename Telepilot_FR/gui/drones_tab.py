# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Team* tab of the panel: the pilots, the drones and the flight log.

Layout (narrow panel)::

    what the tab does
    ⚠ 2 deadlines: Mavic 3E – Liability insurance: ⚠ until … (shown when
      a certificate or a paper is out of date or soon, core/deadline.py)
    ┌ Pilots ┬ Drones ┬ Flight log ────┐
    │ (gui/pilots_page.py, gui/drones_page.py, gui/flights_page.py) │
    └───────────────────────────────────────────────────────────────┘

The titles of the first two are singular while the libraries hold one pilot
or one drone at most.

Both read the same libraries. The flight log gives the inventory the
totals of each drone (flights, hours), through the annotators of the
drones (core/annotators.py): registered here under :data:`ANNOTATOR_KEY`,
the inventory redrawn whenever the log changes.
"""

from __future__ import annotations

from datetime import date

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from Telepilot_FR import api
from Telepilot_FR.core import annotators
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.drones_page import DronesPage
from Telepilot_FR.gui.flights_page import FlightLogPage
from Telepilot_FR.gui.pilots_page import PilotsPage, urgent_lines
from Telepilot_FR.toolbelt.compat import qenum

#: Key of the annotator of the flight log.
ANNOTATOR_KEY = "telepilote_fr_flight_log"


class DronesTab(QWidget):
    """The pilots, the drones and the flight log, as three sections."""

    def __init__(
        self,
        parent=None,
        inventory: DronesPage | None = None,
        log: FlightLogPage | None = None,
        pilots: PilotsPage | None = None,
        drones=None,
    ):
        """
        :param drones: returns ``[(drone, library), ...]`` for the deadlines
            overview (``api.drones`` by default).
        """
        super().__init__(parent)
        self.inventory = inventory or DronesPage()
        self.pilots = pilots or PilotsPage()
        self.log = log or FlightLogPage(pilots=self.pilots.pilots)
        self._drones = drones or api.drones
        # What is out of date or soon, above the sections.
        self.deadlines_label = QLabel()
        self.deadlines_label.setWordWrap(True)
        self.deadlines_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        palette = self.deadlines_label.palette()
        palette.setColor(style.palette_role("WindowText"), style.warning_color(self))
        self.deadlines_label.setPalette(palette)
        self.deadlines_label.hide()
        self.sections = QTabWidget()
        for page, icon, title, tooltip in (
            (
                self.pilots,
                "pilots",
                self.tr("Pilot"),
                self.tr("The remote pilots of the team and their certificates"),
            ),
            (
                self.inventory,
                "drones",
                self.tr("Drone"),
                self.tr("The drones of the libraries"),
            ),
            (
                self.log,
                "log",
                self.tr("Flight log"),
                self.tr("The flights of the libraries, with their drone and pilot"),
            ),
        ):
            index = self.sections.addTab(page, style.section_icon(icon), title)
            self.sections.setTabToolTip(index, tooltip)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.intro_label = style.intro_label(
            self.tr(
                "The pilots, the drones and the flights of your libraries, personal or "
                "of the team."
            )
        )
        layout.addWidget(self.intro_label)
        # The sections go to the edges of the panel, not the text.
        self.intro_label.setContentsMargins(9, 6, 9, 0)
        self.deadlines_label.setContentsMargins(9, 0, 9, 0)
        layout.addWidget(self.deadlines_label)
        layout.addWidget(self.sections, 1)
        annotators.register(ANNOTATOR_KEY, self.log.annotation)
        # The totals of the inventory follow the log; a drone renamed or
        # deleted changes the names offered in the log.
        self.log.flightsChanged.connect(self.inventory.refresh_annotations)
        self.inventory.dronesChanged.connect(self.log.refresh)
        # The overview follows the pilots and the drones.
        self.pilots.pilotsChanged.connect(self.refresh_deadlines)
        self.inventory.dronesChanged.connect(self.refresh_deadlines)
        self.pilots.pilotsChanged.connect(self.update_titles)
        self.inventory.listed.connect(self.update_titles)
        self.inventory.refresh_annotations()
        self.refresh_deadlines()
        self.update_titles()

    def update_titles(self) -> None:
        """Singular or plural, after what the libraries hold."""
        for page, count, one, several in (
            (
                self.pilots,
                len(self.pilots.pilots()),
                self.tr("Pilot"),
                self.tr("Pilots"),
            ),
            (
                self.inventory,
                len(self.inventory.drones()),
                self.tr("Drone"),
                self.tr("Drones"),
            ),
        ):
            self.sections.setTabText(
                self.sections.indexOf(page), several if count > 1 else one
            )

    def refresh_deadlines(self) -> None:
        """The certificates and papers out of date or soon (core/deadline.py),
        above the sections; hidden when there is none."""
        try:
            drones = [drone for drone, _library in self._drones()]
        except Exception:  # noqa: BLE001 - an overview never breaks the tab
            drones = []
        lines = urgent_lines(self.pilots.pilots(), drones, date.today())
        self.deadlines_label.setText(
            "\n".join(
                [
                    messages.counted(self.tr("{} deadline[|s] to watch:"), len(lines)),
                    *lines,
                ]
            )
        )
        self.deadlines_label.setVisible(bool(lines))

    def show_inventory(self) -> None:
        self.sections.setCurrentWidget(self.inventory)

    def show_card(self, item) -> bool:
        """Select a pilot or a drone in its section."""
        for page, show in (
            (self.pilots, self.pilots.show_pilot),
            (self.inventory, self.inventory.show_drone),
        ):
            if show(item.id):
                self.sections.setCurrentWidget(page)
                return True
        return False

    def show_log(self) -> None:
        self.sections.setCurrentWidget(self.log)

    def reload_libraries(self) -> None:
        """The libraries changed (settings): the sections read them again."""
        self.inventory.reload_libraries()
        self.log.reload_libraries()
        self.pilots.reload_libraries()

    def shutdown(self) -> None:
        """The plugin is unloaded: the annotator is removed."""
        self.log.shutdown()
        annotators.unregister(ANNOTATOR_KEY)
