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
    What crosses it  [Search (BD TOPO)]
    Roads (2): D17, Rue des Vignes · Paths (1): … · Buildings (3): …
    [Remove] [Cancel] [Save]

*Save* keeps the plan in the zone (its file in the library): the rings
are drawn around the outline in the layer *Third-party exclusion* of the
group *Flight zones* (gui/zone_map.py), and follow the outline when it is
edited. *Remove* takes them away.

*Search* asks the BD TOPO, in the background (:class:`CrossingTask`), for
the roads, paths, railways and buildings that meet the outer edge of the
rings (core/crossing.py); the result is saved with the plan, as long as
the rings are not changed after it. :func:`sheet_part` gives the
perimeter and what crosses it to the PDF sheet of the checks of a zone.
"""

from __future__ import annotations

import html

from qgis.core import QgsApplication, QgsTask
from qgis.PyQt.QtCore import QCoreApplication, Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from Telepilot_FR.core import crossing as crossing_rules
from Telepilot_FR.core import exclusion, links
from Telepilot_FR.core import flight as flight_log
from Telepilot_FR.core.item import now_iso
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.gui import messages, style, zone_map
from Telepilot_FR.gui.messages import category_label
from Telepilot_FR.gui.share import names_apart
from Telepilot_FR.gui.verification_page import json_get
from Telepilot_FR.toolbelt.compat import qenum

#: What the dialog gives back when the perimeter is removed.
REMOVE = "remove"


class CrossingTask(QgsTask):
    """Search what crosses a perimeter (core/crossing.py :func:`find`) in
    the background; ``on_done(crossing, error)`` in the main thread."""

    def __init__(self, outline, on_done, fetch=None):
        super().__init__(
            QCoreApplication.translate(
                "ExclusionDialog", "Télépilote FR: what crosses the perimeter"
            )
        )
        self._outline = list(outline)
        self._on_done = on_done
        self._fetch = fetch or json_get
        self.crossing = None
        self.error = ""

    def run(self) -> bool:
        try:
            self.crossing = crossing_rules.find(self._outline, self._fetch)
        except Exception as exc:  # noqa: BLE001 - reported, never raised
            self.error = str(exc)
            return False
        return True

    def finished(self, result: bool) -> None:  # noqa: ARG002 - QgsTask API
        self._on_done(self.crossing, self.error)


#: Tasks running (see :func:`crossing_runner`).
_RUNNING: list[CrossingTask] = []


def crossing_runner(outline, on_done) -> None:
    """Start a :class:`CrossingTask` in QGIS's task manager."""
    task = CrossingTask(outline, on_done)
    # Keep the Python wrapper alive until the task ends.
    _RUNNING.append(task)
    task.taskCompleted.connect(lambda: _RUNNING.remove(task))
    task.taskTerminated.connect(lambda: _RUNNING.remove(task))
    QgsApplication.taskManager().addTask(task)


def sheet_part(zone):
    """The perimeter of ``zone`` and what crosses it, for the PDF sheet of
    its checks: ``(title, None, warnings, lines)``, or None without
    perimeter."""
    plan = zone.exclusion if zone is not None else None
    if plan is None:
        return None
    lines = [messages.exclusion_summary(plan)]
    lines += [
        messages.exclusion_ring_text(ring, outer) for ring, outer in plan.outer_edges()
    ]
    warnings = [messages.exclusion_issue_text(code) for code in plan.issues]
    if plan.crossing is not None:
        lines.append(QCoreApplication.translate("ExclusionDialog", "What crosses it:"))
        lines += messages.crossing_lines(plan.crossing)
    title = QCoreApplication.translate(
        "ExclusionDialog", "Third-party exclusion: {}"
    ).format(zone.name)
    return title, None, warnings, lines


class ExclusionDialog(QDialog):
    """Choose the category, the drone and the height of the perimeter of a
    zone, and see its rings before saving them."""

    def __init__(
        self,
        zone: FlightZone,
        drones=(),
        parent=None,
        runner=None,
        project=None,
    ):
        """
        :param drones: the drones of the inventory (core/drone.py Drone).
        :param runner: ``runner(outline, on_done)``: the search of what
            crosses the perimeter (:func:`crossing_runner`; the tests give a
            synchronous one).
        """
        super().__init__(parent)
        self.zone = zone
        self.removed = False
        self._drones = list(drones)
        self._runner = runner or crossing_runner
        self._project = project
        self._closed = False
        previous = zone.exclusion
        #: What crosses the rings, and the plan it was searched for.
        self.crossing = previous.crossing if previous else None
        self._searched = previous if self.crossing is not None else None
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
        names = names_apart(self._drones)
        for drone in sorted(self._drones, key=lambda d: d.name.casefold()):
            self.drone_combo.addItem(names[drone.id], drone.id)
        if previous and previous.drone_id:
            card = links.find(self._drones, previous.drone_id)
            if card is not None:
                self.drone_combo.setCurrentIndex(self.drone_combo.findData(card.id))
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

        self.search_button = QPushButton(self.tr("Search (BD TOPO)"))
        self.search_button.setToolTip(
            self.tr(
                "The roads, paths, railways and buildings that meet the outer "
                "edge of the rings: where to mark or close the area"
            )
        )
        self.crossing_label = QLabel()
        self.crossing_label.setWordWrap(True)
        self.crossing_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        crossing_box = QGroupBox(self.tr("What crosses it"))
        crossing_layout = QVBoxLayout(crossing_box)
        search_row = QHBoxLayout()
        search_row.addWidget(self.search_button)
        search_row.addStretch(1)
        crossing_layout.addLayout(search_row)
        crossing_layout.addWidget(self.crossing_label)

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
        layout.addWidget(crossing_box)
        layout.addWidget(self.buttons)

        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.remove_button.clicked.connect(lambda: self._remove())
        self.search_button.clicked.connect(lambda: self.search())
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
        if self.crossing is not None and found.same_rings(self._searched):
            found.crossing = self.crossing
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
        words = category_label(category)
        self.rings_label.setText(
            (
                self.tr("{}:").format(found.scenario)
                if words == found.scenario
                else self.tr("{} ({}):").format(found.scenario, words)
            )
            + "\n"
            + "\n".join(lines)
        )
        issues = [messages.exclusion_issue_text(code) for code in found.issues]
        self.issues_label.setText("\n".join("⚠ " + text for text in issues))
        self.issues_label.setVisible(bool(issues))
        # The DSAC guide of the specific category is always listed, even when
        # no ring of the perimeter comes from it.
        sources = {ring.source for ring in found.rings if ring.source}
        sources.add("specific")
        links = [
            f'<a href="{exclusion.SOURCES[key][1]}">'
            f"{html.escape(exclusion.SOURCES[key][0])}</a>"
            for key in exclusion.SOURCES  # the regulation first
            if key in sources
        ]
        # A heading, then one source a line (never empty: see "specific").
        self.sources_label.setText("<br>".join([self.tr("Sources:"), *links]))
        self._show_crossing(found)

    # What crosses it --------------------------------------------------------
    def _show_crossing(self, found: exclusion.Plan) -> None:
        if self.crossing is None:
            text = self.tr(
                "Not searched: the roads, paths and buildings within the rings."
            )
        elif found.crossing is None:
            text = self.tr("The rings changed: search again.")
        else:
            text = "\n".join(messages.crossing_lines(self.crossing))
        self.crossing_label.setText(text)

    def search(self) -> bool:
        """Search what crosses the outer edge of the rings chosen."""
        found = self.plan()
        probe = self.zone.copy()
        probe.exclusion = found
        outline = zone_map.exclusion_outer(probe, self._project)
        if not outline:
            return False
        self.search_button.setEnabled(False)
        self.crossing_label.setText(self.tr("Asking the BD TOPO…"))
        searched = found

        def done(result, error):
            if self._closed:
                return
            self.search_button.setEnabled(True)
            if result is None:
                self.crossing_label.setText(
                    self.tr("The search failed: {}").format(error or "?")
                )
                return
            result.date = now_iso()
            self.crossing = result
            self._searched = searched
            self.update_preview()

        self._runner(outline, done)
        return True

    def done(self, result):  # noqa: D401 - Qt override
        self._closed = True
        super().done(result)

    def _remove(self) -> None:
        self.removed = True
        self.accept()
