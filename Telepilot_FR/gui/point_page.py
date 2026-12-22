# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Point* page of the panel: the take-off point, its checks and its
wind.

Layout (narrow panel)::

    Point: 43.6108° N, 3.8767° E                           marked on
    [Map centre] [Pick on map] [FlyPath mission]           the map
    ┌ Checks ┬ Weather ┐
    │ (gui/verification_page.py, or gui/wind_page.py)      │
    └──────────────────────────────────────────────────────┘

The point is chosen once, at the top (gui/point_picker.py), and marked
once on the map; the two sections below use it: the checks of the data
at the point (Verification) and the weather there (Weather). Each
section keeps its own button (Check, Refresh), because each asks other
services: nothing is asked when the point changes.
"""

from __future__ import annotations

from qgis.PyQt.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from Telepilot_FR.gui.exclusion_dialog import sheet_part as exclusion_sheet_part
from Telepilot_FR.gui.point_picker import PointPicker
from Telepilot_FR.gui.verification_page import VerificationPage
from Telepilot_FR.gui.wind_page import WindPage


class PointPage(QWidget):
    """The take-off point, with the Checks and Weather sections."""

    def __init__(
        self,
        parent=None,
        project=None,
        canvas=None,
        runner=None,
        fetch=None,
        settings_opener=None,
    ):
        """
        :param runner: runner of the checks (VerificationPage; tests).
        :param fetch: fetch of the forecast (WindPage; tests).
        :param settings_opener: opens the settings page (WindPage).
        """
        super().__init__(parent)
        self.picker = PointPicker(self, project, canvas)
        self.checks = VerificationPage(
            project=project, canvas=canvas, runner=runner, picker=self.picker
        )
        # The PDF sheet of the checks of a flight zone: its perimeter free of
        # uninvolved persons.
        self.checks.extra_parts = lambda: exclusion_sheet_part(self.picker.zone())
        self.wind = WindPage(
            project=project,
            canvas=canvas,
            fetch=fetch,
            picker=self.picker,
            settings_opener=settings_opener,
        )
        self.sections = QTabWidget()
        self.sections.addTab(self.checks, self.tr("Checks"))
        self.sections.setTabToolTip(
            0, self.tr("What the data say at the point, for a day")
        )
        self.sections.addTab(self.wind, self.tr("Weather"))
        self.sections.setTabToolTip(
            1, self.tr("Forecast at the point hour by hour, and weather maps")
        )
        layout = QVBoxLayout(self)
        layout.addWidget(self.picker)
        layout.addWidget(self.sections, 1)

    def point(self) -> tuple[float, float] | None:
        return self.picker.point()

    def shutdown(self) -> None:
        """The plugin is unloaded: checks cancelled, marker and map tool
        off the map."""
        self.checks.shutdown()
        self.wind.shutdown()
        self.picker.shutdown()
