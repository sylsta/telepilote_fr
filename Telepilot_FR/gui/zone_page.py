# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Mission* page of the panel: the place of the mission, checked,
with its weather, taken offline or downloaded.

Layout (narrow panel)::

    Place [Drawn rectangle ▾] [Draw]                       outlined on
    Day   [21/12/2026]  Category [A3 ▾]                    the map
    Drone [Mavic 3E ▾]  Pilot    [Sylvain Théry ▾]
    ┌ Checks ┬ Weather ┬ Profile ┬ Field ┐
    │ (gui/verification_page.py, gui/wind_page.py,         │
    │  gui/profile_page.py or gui/field_page.py)           │
    └──────────────────────────────────────────────────────┘

The place is chosen once, at the top (gui/area_picker.py: drawn rectangle,
map view, FlyPath mission, flight zone or take-off point), and outlined on
the map while the page is shown; so are the day, the category, the drone and
the pilot of the flight (gui/mission_header.py). The sections below use them:

* **Checks**: what the data say over the area or at the point
  (gui/verification_page.py), and the procedures to plan, without margin;
* **Weather**: the forecast and the maps at the point, at the take-off point
  of the flight zone, or else at the centre of the area (gui/wind_page.py);
* **Profile**: the ground, the buildings and trees and the drone along the
  flight path of the FlyPath mission (gui/profile_page.py); it reads the
  mission itself, not the area;
* **Field** (gui/field_page.py), one of two pages: the visible layers of the
  project taken offline (gui/offline_page.py), with a margin around the
  area, which the outline includes while this page is shown; and the
  elevation models, point clouds and BD TOPO of the area to keep and process
  (gui/download_page.py), without margin.

This last section takes a square around a point. Each section keeps its own
button, because each asks other services: nothing is asked when the place
changes.
"""

from __future__ import annotations

from qgis.PyQt.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from Telepilot_FR.core import offline, profile, verification
from Telepilot_FR.gui.area_picker import AreaPicker, PlacePoint
from Telepilot_FR.gui.download_page import DownloadPage
from Telepilot_FR.gui.exclusion_dialog import sheet_part as exclusion_sheet_part
from Telepilot_FR.gui.field_page import FieldPage
from Telepilot_FR.gui.mission_header import MissionHeader
from Telepilot_FR.gui.offline_page import OfflinePage
from Telepilot_FR.gui.profile_page import ProfilePage
from Telepilot_FR.gui.verification_page import VerificationPage
from Telepilot_FR.gui.wind_page import WindPage


class ZonePage(QWidget):
    """The place and the team of the mission, with the Checks, Weather,
    Profile and Field sections."""

    def __init__(
        self,
        parent=None,
        project=None,
        canvas=None,
        task_manager=None,
        runner=None,
        profile_runner=None,
        fetch=None,
        settings_opener=None,
        drones=None,
        pilots=None,
    ):
        """
        :param task_manager: where the downloads run (QGIS's task manager
            by default; False: not started, the tests run them).
        :param runner: runner of the checks (VerificationPage; tests).
        :param profile_runner: runner of the profile (ProfilePage; tests).
        :param fetch: fetch of the forecast (WindPage; tests).
        :param settings_opener: opens the settings page (WindPage).
        :param drones: the drones offered (MissionHeader; tests).
        :param pilots: the pilots offered (MissionHeader; tests).
        """
        super().__init__(parent)
        self.picker = AreaPicker(
            canvas=canvas,
            project=project,
            margin_m=offline.DEFAULT_MARGIN_M,
            tooltip=self.tr(
                "Place of the mission. Drawn rectangle: drag it on the map "
                "(Draw). Map view: the whole map window, often much larger "
                "than the flight area. FlyPath mission: the mission shown by "
                "FlyPath. Flight zone: a zone of the Flight zones tab, its "
                "polygon for the checks. Point: a take-off point. Taken offline "
                "with a margin of {} m around it."
            ).format(offline.DEFAULT_MARGIN_M),
            parent=self,
            label=self.tr("Place"),
        )
        self.header = MissionHeader(self, drones=drones, pilots=pilots)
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
            project=project,
            canvas=canvas,
            runner=runner,
            area_picker=self.picker,
            header=self.header,
        )
        self.field = FieldPage(self.offline, self.data)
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
        self.wind = WindPage(
            project=project,
            canvas=canvas,
            fetch=fetch,
            picker=PlacePoint(self.picker),
            settings_opener=settings_opener,
        )
        self.sections = QTabWidget()
        for page, title, tooltip in (
            (
                self.checks,
                self.tr("Checks"),
                self.tr("What the data say at the place, and the procedures to plan"),
            ),
            (
                self.wind,
                self.tr("Weather"),
                self.tr("Forecast hour by hour, and weather maps"),
            ),
            (
                self.profile,
                self.tr("Profile"),
                self.tr(
                    "Ground, buildings and trees, and the drone along the flight "
                    "path of the FlyPath mission"
                ),
            ),
            (
                self.field,
                self.tr("Field"),
                self.tr("Layers for the field without network, data to keep"),
            ),
        ):
            index = self.sections.addTab(page, title)
            self.sections.setTabToolTip(index, tooltip)
        layout = QVBoxLayout(self)
        layout.addWidget(self.picker)
        layout.addWidget(self.header)
        layout.addWidget(self.sections, 1)
        self.sections.currentChanged.connect(lambda *_: self._section_changed())
        self.field.currentChanged.connect(lambda: self._section_changed())
        # Another flight zone: its day planned and its category.
        self.picker.changed.connect(lambda: self.header.use_zone(self.picker.zone()))

    def _section_changed(self) -> None:
        """The outline shows what the section shown takes: offline areas
        with their margin, as a layer; downloads and checks without."""
        field_shown = self.sections.currentWidget() is self.field
        offline_shown = field_shown and self.field.current() is self.offline
        self.picker.set_margin(
            offline.DEFAULT_MARGIN_M if offline_shown else 0,
            as_layer=offline_shown,
            point_alone=not field_shown,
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
        self.wind.shutdown()
        self.profile.shutdown()
        self.picker.shutdown()
