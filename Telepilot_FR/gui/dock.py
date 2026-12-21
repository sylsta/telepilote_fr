# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The "Télépilote FR" panel: a dock holding one tab per feature.

Télépilote FR works on its own: it has its own panel rather than tabs in
FlyPath's, which it does not need. Each
feature adds a page with :meth:`TelepiloteDock.add_page`: the layers,
the take-off point, the area of the mission, the drones.

When FlyPath is installed, the panel is placed, the first time, as a tab
next to FlyPath's panel (see :mod:`Telepilot_FR.Telepilot_FR_main`), so that both
are side by side without Télépilote FR touching FlyPath's widgets.
"""

from __future__ import annotations

from qgis.gui import QgsDockWidget
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QHBoxLayout, QTabWidget, QWidget

from Telepilot_FR.__about__ import __title__
from Telepilot_FR.toolbelt.compat import qenum

#: Object name of the panel: QGIS saves and restores the window layout by
#: object name, so it must never change.
DOCK_OBJECT_NAME = "TelepiloteFrDock"


class TelepiloteDock(QgsDockWidget):
    """The plugin's panel: a tab widget, one page per feature."""

    def __init__(self, parent=None):
        super().__init__(__title__, parent)
        self.setObjectName(DOCK_OBJECT_NAME)
        self.tabs = QTabWidget(self)
        self.tabs.setDocumentMode(True)
        self.setWidget(self.tabs)

    def set_corner_buttons(self, buttons) -> None:
        """Small buttons at the right end of the tab bar (help, settings):
        what is not a page of its own stays at hand without taking a tab."""
        corner = QWidget(self.tabs)
        layout = QHBoxLayout(corner)
        layout.setContentsMargins(0, 0, 2, 0)
        layout.setSpacing(0)
        for button in buttons:
            button.setAutoRaise(True)
            layout.addWidget(button)
        self.tabs.setCornerWidget(corner, qenum(Qt, "Corner.TopRightCorner"))
        self.corner = corner

    def add_page(self, widget, title: str, tooltip: str = "") -> int:
        """Add a feature page; returns its index."""
        index = self.tabs.addTab(widget, title)
        if tooltip:
            self.tabs.setTabToolTip(index, tooltip)
        return index

    def show_page(self, widget) -> None:
        """Show the panel on a given page (and raise it if tabified)."""
        index = self.tabs.indexOf(widget)
        if index >= 0:
            self.tabs.setCurrentIndex(index)
        self.setUserVisible(True)
        self.raise_()
