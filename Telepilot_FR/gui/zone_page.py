# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Zone* page of the panel: the area of the mission, taken offline or
downloaded.

Layout (narrow panel)::

    Area  [Drawn rectangle ▾] [Draw]                       outlined on
    ┌ Offline ┬ Data ┬ Checks ┬ Profile ┐                  the map
    │ (gui/offline_page.py, gui/download_page.py,          │
    │  gui/verification_page.py or gui/profile_page.py)    │
    └──────────────────────────────────────────────────────┘

The area is chosen once, at the top (gui/area_picker.py: drawn rectangle,
map view or FlyPath mission), and outlined on the map while the page is
shown; the two sections below use it:

* **Offline**: the visible layers of the project for the field
  (gui/offline_page.py), with a margin around the area: the outline
  includes it while this section is shown;
* **Data**: the elevation models, point clouds and BD TOPO of the area to
  keep and process (gui/download_page.py), without margin;
* **Checks**: what the data say over the area (gui/verification_page.py,
  as for a take-off point), and the procedures to plan, without margin;
* **Profile**: the ground, the buildings and trees and the drone along the
  flight path of the FlyPath mission (gui/profile_page.py); it reads the
  mission itself, not the area.

Each section keeps its own name, estimate, button and list: they make
different things (an offline area, a download).
"""

from __future__ import annotations

from qgis.PyQt.QtWidgets import QFormLayout, QTabWidget, QVBoxLayout, QWidget

from Telepilot_FR.core import offline, profile, verification
from Telepilot_FR.gui.area_picker import AreaPicker
from Telepilot_FR.gui.download_page import DownloadPage
from Telepilot_FR.gui.exclusion_dialog import sheet_part as exclusion_sheet_part
from Telepilot_FR.gui.offline_page import OfflinePage
from Telepilot_FR.gui.profile_page import ProfilePage
from Telepilot_FR.gui.verification_page import VerificationPage


class ZonePage(QWidget):
    """The area of the mission, with the Offline, Data, Checks and Profile
    sections."""

    def __init__(
        self,
        parent=None,
        project=None,
        canvas=None,
        task_manager=None,
        runner=None,
        profile_runner=None,
    ):
        """
        :param task_manager: where the downloads run (QGIS's task manager
            by default; False: not started, the tests run them).
        :param runner: runner of the checks (VerificationPage; tests).
        :param profile_runner: runner of the profile (ProfilePage; tests).
        """
        super().__init__(parent)
        self.picker = AreaPicker(
            canvas=canvas,
            project=project,
            margin_m=offline.DEFAULT_MARGIN_M,
            tooltip=self.tr(
                "Area of the mission. Drawn rectangle: drag it on the map "
                "(Draw). Map view: the whole map window, often much larger "
                "than the flight area. FlyPath mission: the mission shown by "
                "FlyPath. Flight zone: a zone of the Flight zones tab, its "
                "polygon for the checks. Taken offline with a margin of {} m "
                "around it."
            ).format(offline.DEFAULT_MARGIN_M),
            parent=self,
        )
        self.offline = OfflinePage(
            project=project,
            canvas=canvas,
            task_manager=task_manager,
            picker=self.picker,
        )
        self.data = DownloadPage(
            project=project,
            canvas=canvas,
            task_manager=task_manager,
            picker=self.picker,
        )
        self.checks = VerificationPage(
            project=project, canvas=canvas, runner=runner, area_picker=self.picker
        )
        # The profile knows the flight zone of the area (its height limit,
        # its outline) and the drone restrictions found by the checks; the
        # PDF sheet of the checks shows the profile computed, and the
        # perimeter free of uninvolved persons of the zone.
        self.profile = ProfilePage(
            project=project,
            runner=profile_runner,
            zone=lambda: self.picker.zone(),
            restriction_height=lambda: self._restriction_height(),
            restriction_ceiling=lambda: self._restriction_ceiling(),
        )
        self.checks.extra_parts = lambda: [
            self.profile.sheet_part(),
            exclusion_sheet_part(self.picker.zone()),
        ]
        self.sections = QTabWidget()
        self.sections.addTab(self.offline, self.tr("Offline"))
        self.sections.setTabToolTip(
            0,
            self.tr("The visible layers of the project, for the field without network"),
        )
        self.sections.addTab(self.data, self.tr("Data"))
        self.sections.setTabToolTip(
            1,
            self.tr("Elevation models, point clouds and BD TOPO to keep and process"),
        )
        self.sections.addTab(self.checks, self.tr("Checks"))
        self.sections.setTabToolTip(
            2, self.tr("What the data say over the area, and the procedures to plan")
        )
        self.sections.addTab(self.profile, self.tr("Profile"))
        self.sections.setTabToolTip(
            3,
            self.tr(
                "Ground, buildings and trees, and the drone along the flight path "
                "of the FlyPath mission"
            ),
        )
        area = QFormLayout()
        area.addRow(self.tr("Area"), self.picker)
        layout = QVBoxLayout(self)
        layout.addLayout(area)
        layout.addWidget(self.sections, 1)
        self.sections.currentChanged.connect(lambda *_: self._section_changed())

    def _section_changed(self) -> None:
        """The outline shows what the section shown takes: offline areas
        with their margin, as a layer; downloads and checks without."""
        offline_shown = self.sections.currentWidget() is self.offline
        self.picker.set_margin(
            offline.DEFAULT_MARGIN_M if offline_shown else 0, as_layer=offline_shown
        )

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self._section_changed()
        self.picker.set_outline_visible(True)

    def hideEvent(self, event):  # noqa: N802 - Qt override
        super().hideEvent(event)
        self.picker.set_outline_visible(False)

    def _restriction_facts(self) -> dict:
        """The facts of the drone restrictions found by the checks shown
        (over the area), or an empty dict."""
        report = self.checks.report
        if report is None:
            return {}
        found = next(
            (r for r in report.results if r.check == verification.RESTRICTIONS), None
        )
        return dict(found.finding.facts) if found else {}

    def _restriction_height(self):
        """The lowest height limit counted from the ground of the drone
        restrictions found by the checks shown, or None."""
        return self._restriction_facts().get("ground_height_m")

    def _restriction_ceiling(self):
        """The lowest ceiling of an aerodrome found by the checks shown
        (a height counted from its reference altitude), or None."""
        return profile.ceiling_of(self._restriction_facts())

    def shutdown(self) -> None:
        """The plugin is unloaded: downloads cancelled, outline and drawing
        tool off the map."""
        self.offline.shutdown()
        self.data.shutdown()
        self.checks.shutdown()
        self.profile.shutdown()
        self.picker.shutdown()
