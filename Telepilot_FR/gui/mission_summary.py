# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The flight prepared in the Mission tab, in a few words.

Shown in place of the choices (place, day, category, drone, pilot) when they
are folded, so that the sections below have the height of the panel::

    ▸ Mission [January orthophoto ▾]  [Save] [⋯]
    Hortus vineyards · 2027-01-03 · A2 · Mapping · Camille Martin
    Checked on 2027-01-01: ⚠ Constraint
    ⚠ Town hall informed: to ask by 2027-01-02 (1 day left)

Folding never hides what needs a look: the last lines, in orange, are the
warnings of what is folded (ZonePage.alerts), whole in the tooltip.
"""

from __future__ import annotations

import html

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import QVBoxLayout, QWidget

from Telepilot_FR.gui import style
from Telepilot_FR.toolbelt.compat import qenum


class MissionSummary(QWidget):
    """What is chosen, the last checks, then the warnings."""

    #: A click on it: unfold the choices.
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.choices_label = style.WrappedHelpLabel("")
        self.choices_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.alerts_label = style.WrappedHelpLabel("")
        self.alerts_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.setCursor(qenum(Qt, "CursorShape.PointingHandCursor"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.choices_label)
        layout.addWidget(self.alerts_label)

    def show_flight(self, place: str, others: list[str], checked: str, alerts) -> None:
        """
        :param place: the place, in bold.
        :param others: the day, the category, the drone and the pilot, those
            that are chosen.
        :param checked: the last checks of the mission, "" for none to tell.
        :param alerts: the warnings, each starting with its mark.
        """
        text = " · ".join(
            [f"<b>{html.escape(place)}</b>", *(html.escape(part) for part in others)]
        )
        if checked:
            text += f"<br>{html.escape(checked)}"
        self.choices_label.setText(text)
        self.choices_label.setToolTip(self.tr("Click to change the flight"))
        self.alerts_label.setStyleSheet(
            f"color: {style.css(style.warning_color(self))};"
        )
        self.alerts_label.setText("\n".join(alerts))
        self.alerts_label.setVisible(bool(alerts))

    def mouseReleaseEvent(self, event):  # noqa: N802 - Qt override
        super().mouseReleaseEvent(event)
        if event.button() == qenum(Qt, "MouseButton.LeftButton"):
            self.clicked.emit()
