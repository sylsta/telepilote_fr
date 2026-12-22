# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The line of the pages saying what is to know about the file of their map
layers (core/map_files.py). Nothing is blocked: it only informs and offers
the action."""

from __future__ import annotations

from qgis.PyQt.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from Telepilot_FR.gui import style


class MapNotice(QWidget):
    """Hidden until one of the two messages is needed."""

    def __init__(self, parent=None, iface=None, replace=None):
        """:param iface: gives the "Save project" action of QGIS.
        :param replace: ``replace()``: rewrite a file left as it was.
        """
        super().__init__(parent)
        self._iface = iface
        self._replace = replace
        self.label = style.help_label("")
        self.save_button = QPushButton(self.tr("Save the project…"))
        self.replace_button = QPushButton(self.tr("Replace with mine"))
        buttons = QHBoxLayout()
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.replace_button)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label)
        layout.addLayout(buttons)
        self.save_button.clicked.connect(lambda: self.save_project())
        self.replace_button.clicked.connect(lambda: self.replace_file())
        self.clear()

    def clear(self) -> None:
        self.label.setText("")
        self.setVisible(False)

    def show_state(self, foreign: bool = False, pending_save: bool = False) -> None:
        """What :func:`~Telepilot_FR.gui.zone_map.show_zones` found."""
        if foreign:
            self.label.setText(
                self.tr(
                    "The file of these layers, next to the project, holds objects "
                    "of libraries you do not have here: it is left as it is."
                )
            )
        elif pending_save:
            self.label.setText(
                self.tr(
                    "The project is not saved: the file of the layers is in the "
                    "folder of the plugin, and will go next to the project once "
                    "saved."
                )
            )
        else:
            self.clear()
            return
        self.replace_button.setVisible(foreign and self._replace is not None)
        self.save_button.setVisible(
            pending_save and not foreign and self._save_action() is not None
        )
        self.setVisible(True)

    def _save_action(self):
        getter = getattr(self._iface, "actionSaveProject", None)
        return getter() if getter is not None else None

    def save_project(self) -> None:
        action = self._save_action()
        if action is not None:
            action.trigger()

    def replace_file(self) -> None:
        if self._replace is not None:
            self._replace()
