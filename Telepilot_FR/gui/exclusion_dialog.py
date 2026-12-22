# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The perimeter kept free of uninvolved persons around a flight zone
(core/exclusion.py), chosen in the Flight zones tab.

::

    Category  [STS ▾]     Drone  [M3E C5 ▾]     Height [60 m]
    [ ] Low speed mode (A2)  [ ] 1:1 rule (A2)  Extra margin [0 m]
    intervention zone of 10 m (standard scenarios) — up to 10 m
    buffer of 15 m (STS-01, table A: height and mass) — up to 25 m
    what to check (mass unknown, STS-02 without its distance…)
    minimums, indicative: the MANEX decides; sources
    [Remove] [Cancel] [Save]

*Save* keeps the plan in the zone (its file in the library): the rings
are drawn around the outline in the layer *Third-party exclusion* of the
group *Flight zones* (gui/zone_map.py), and follow the outline when it is
edited. *Remove* takes them away.
"""

from __future__ import annotations

import html

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from Telepilot_FR.core import exclusion
from Telepilot_FR.core import flight as flight_log
from Telepilot_FR.core.item import now_iso
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.flights_page import category_label
from Telepilot_FR.toolbelt.compat import qenum

#: What the dialog gives back when the perimeter is removed.
REMOVE = "remove"


class ExclusionDialog(QDialog):
    """Choose the category, the drone and the height of the perimeter of a
    zone, and see its rings before saving them."""

    def __init__(self, zone: FlightZone, drones=(), parent=None):
        """
        :param drones: the drones of the inventory (core/drone.py Drone).
        """
        super().__init__(parent)
        self.zone = zone
        self.removed = False
        self._drones = list(drones)
        previous = zone.exclusion
        self.setWindowTitle(self.tr("Third-party exclusion: {}").format(zone.name))

        self.category_combo = QComboBox()
        for code in flight_log.CATEGORIES:
            self.category_combo.addItem(category_label(code), code)
        category = previous.category if previous else zone.category or "A3"
        self.category_combo.setCurrentIndex(
            max(0, self.category_combo.findData(category))
        )
        self.drone_combo = QComboBox()
        self.drone_combo.addItem(self.tr("No drone"), "")
        for drone in sorted(self._drones, key=lambda d: d.name.casefold()):
            self.drone_combo.addItem(drone.name, drone.id)
        if previous and previous.drone_id:
            self.drone_combo.setCurrentIndex(
                max(0, self.drone_combo.findData(previous.drone_id))
            )
        self.height_spin = QDoubleSpinBox()
        self.height_spin.setRange(0, 500)
        self.height_spin.setDecimals(0)
        self.height_spin.setSuffix(" m")
        self.height_spin.setValue(
            previous.height_m
            if previous
            else (zone.max_height_m or exclusion.MAX_HEIGHT_M)
        )
        self.height_spin.setToolTip(
            self.tr(
                "Highest height of the flights above the ground (the height "
                "limit of the zone by default)"
            )
        )
        self.low_speed_check = QCheckBox(self.tr("Low speed mode (A2)"))
        self.low_speed_check.setChecked(bool(previous and previous.low_speed))
        self.one_to_one_check = QCheckBox(self.tr("1:1 rule (A2)"))
        self.one_to_one_check.setToolTip(
            self.tr(
                "At least as far from uninvolved persons as the drone is high "
                "(recommended by EASA)"
            )
        )
        self.one_to_one_check.setChecked(bool(previous and previous.one_to_one))
        self.margin_spin = QDoubleSpinBox()
        self.margin_spin.setRange(0, 1000)
        self.margin_spin.setDecimals(0)
        self.margin_spin.setSuffix(" m")
        self.margin_spin.setValue(previous.margin_m if previous else 0)
        self.margin_spin.setToolTip(
            self.tr(
                "Margin of your own beyond the minimums: wind, failures, return "
                "to home, latencies (DSAC guide of the specific category, § 22.3)"
            )
        )
        form = QFormLayout()
        form.addRow(self.tr("Category"), self.category_combo)
        form.addRow(self.tr("Drone"), self.drone_combo)
        form.addRow(self.tr("Height"), self.height_spin)
        options = QHBoxLayout()
        options.addWidget(self.low_speed_check)
        options.addWidget(self.one_to_one_check)
        options.addStretch(1)
        form.addRow("", options)
        form.addRow(self.tr("Extra margin"), self.margin_spin)

        self.rings_label = QLabel()
        self.rings_label.setWordWrap(True)
        self.rings_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.issues_label = style.help_label("")
        self.caveat_label = style.help_label(
            self.tr(
                "Regulatory minimums, indicative: the area must also cover a "
                "fall after a loss of power, the return to home and the wind, "
                "and the method of your operations manual (MANEX) decides. The "
                "rings are drawn around the outline of the zone."
            )
        )
        self.sources_label = style.help_label("")
        self.sources_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.sources_label.setOpenExternalLinks(True)

        self.buttons = QDialogButtonBox(
            qenum(QDialogButtonBox, "StandardButton.Save")
            | qenum(QDialogButtonBox, "StandardButton.Cancel")
        )
        self.remove_button = QPushButton(self.tr("Remove"))
        self.remove_button.setToolTip(self.tr("Take the rings away from the zone"))
        self.buttons.addButton(
            self.remove_button, qenum(QDialogButtonBox, "ButtonRole.DestructiveRole")
        )
        # After addButton, which lays the button out.
        self.remove_button.setVisible(previous is not None)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.rings_label)
        layout.addWidget(self.issues_label)
        layout.addWidget(self.caveat_label)
        layout.addWidget(self.sources_label)
        layout.addWidget(self.buttons)

        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.remove_button.clicked.connect(lambda: self._remove())
        for signal in (
            self.category_combo.currentIndexChanged,
            self.drone_combo.currentIndexChanged,
            self.height_spin.valueChanged,
            self.low_speed_check.toggled,
            self.one_to_one_check.toggled,
            self.margin_spin.valueChanged,
        ):
            signal.connect(lambda *_: self.update_preview())
        self.update_preview()

    def drone(self):
        drone_id = self.drone_combo.currentData()
        return next((d for d in self._drones if d.id == drone_id), None)

    def plan(self) -> exclusion.Plan:
        """The perimeter of the values chosen."""
        found = exclusion.plan(
            self.category_combo.currentData() or "",
            self.drone(),
            self.height_spin.value(),
            low_speed=self.low_speed_check.isChecked(),
            one_to_one=self.one_to_one_check.isChecked(),
            margin_m=self.margin_spin.value(),
        )
        found.date = now_iso()
        return found

    def update_preview(self) -> None:
        category = self.category_combo.currentData() or ""
        a2 = exclusion.scenario_of(category, self.drone()) == exclusion.OPEN_A2
        self.low_speed_check.setEnabled(a2)
        self.one_to_one_check.setEnabled(a2)
        found = self.plan()
        lines = [
            messages.exclusion_ring_text(ring, outer)
            for ring, outer in found.outer_edges()
        ]
        if not lines:
            lines.append(self.tr("No ring around the zone."))
        self.rings_label.setText(
            self.tr("{} ({}):").format(found.scenario, category_label(category))
            + "\n"
            + "\n".join(lines)
        )
        issues = [messages.exclusion_issue_text(code) for code in found.issues]
        self.issues_label.setText("\n".join("⚠ " + text for text in issues))
        self.issues_label.setVisible(bool(issues))
        sources = {ring.source for ring in found.rings if ring.source}
        links = [
            f'<a href="{exclusion.SOURCES[key][1]}">'
            f"{html.escape(exclusion.SOURCES[key][0])}</a>"
            for key in sorted(sources)
        ]
        self.sources_label.setText(
            self.tr("Sources: {}").format("; ".join(links)) if links else ""
        )
        self.sources_label.setVisible(bool(links))

    def _remove(self) -> None:
        self.removed = True
        self.accept()
