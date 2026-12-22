# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Field* section of the Mission tab: what is taken from the area.

Layout (narrow panel)::

    [ Offline layers | Data to keep ]
    (gui/offline_page.py, or gui/download_page.py)

Two pages with one switch: the layers of the project taken offline for the
field, and the data downloaded to keep and process. They make different
things (an offline area, a download): each keeps its own name, estimate,
button and list.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.gui import style


class FieldPage(QWidget):
    """The offline areas and the downloads, one shown at a time."""

    #: The other page is shown.
    currentChanged = pyqtSignal()  # noqa: N815 - Qt naming

    def __init__(self, offline_page: QWidget, data_page: QWidget, parent=None):
        super().__init__(parent)
        self.offline = offline_page
        self.data = data_page
        self.offline_button = QPushButton(self.tr("Offline layers"))
        self.offline_button.setToolTip(
            self.tr("The visible layers of the project, for the field without network")
        )
        self.data_button = QPushButton(self.tr("Data to keep"))
        self.data_button.setToolTip(
            self.tr("Elevation models, point clouds and BD TOPO to keep and process")
        )
        self.stack = QStackedWidget()
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        row = QHBoxLayout()
        row.setSpacing(0)
        for button, page in (
            (self.offline_button, offline_page),
            (self.data_button, data_page),
        ):
            button.setCheckable(True)
            self._group.addButton(button)
            self.stack.addWidget(style.scrolled(page))
            row.addWidget(button, 1)
            button.clicked.connect(lambda *_, p=page: self.show_page(p))
        self.offline_button.setChecked(True)
        layout = QVBoxLayout(self)
        self.intro_label = style.intro_label(
            self.tr(
                "What you need without network: layers of the map, elevation models, "
                "data to keep."
            )
        )
        layout.addWidget(self.intro_label)
        layout.addLayout(row)
        layout.addWidget(self.stack, 1)

    def current(self) -> QWidget:
        """The page shown."""
        return self.offline if self.stack.currentIndex() == 0 else self.data

    def show_page(self, page: QWidget) -> None:
        button = self.offline_button if page is self.offline else self.data_button
        button.setChecked(True)
        if page is not self.current():
            self.stack.setCurrentIndex(0 if page is self.offline else 1)
            self.currentChanged.emit()
