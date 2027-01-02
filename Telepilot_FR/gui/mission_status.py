# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Where the preparation of the flight stands, in the Mission tab.

::

    [              Check everything              ]
    ⚠ Checks: Constraint        ✓ Weather: 09:00–12:00
    ⚠ Profile: to read          – Procedures: 1 requested
    – Exclusion: 30 m, to search   – Offline: not prepared

One button asks everything that is asked to the services, and a few words say
what each part gives. A click on one of them opens it. The details are in the
tooltip, and in the part itself.

The words never say that the flight is allowed: they say what was asked, what
is to do again, and what is to read. Each page of the tab gives its own
:class:`State`; gui/zone_page.py puts them together.
"""

from __future__ import annotations

from dataclasses import dataclass

from qgis.PyQt.QtCore import QSize, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QGridLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.gui import messages, style
from Telepilot_FR.toolbelt.compat import qenum

#: Kinds of states: not asked yet or to ask again, being asked, asked with
#: nothing to add, something to look at.
TODO, BUSY, DONE, ALERT = "todo", "busy", "done", "alert"
MARKS = {TODO: "–", BUSY: "…", DONE: "✓", ALERT: "⚠"}


@dataclass(frozen=True)
class State:
    """Where one part stands.

    :ivar kind: :data:`TODO`, :data:`BUSY`, :data:`DONE` or :data:`ALERT`.
    :ivar text: a few words (one line of half a panel).
    :ivar tip: the same, whole.
    :ivar mark: in place of the one of the kind.
    """

    kind: str
    text: str
    tip: str = ""
    mark: str = ""


class StatusCell(QLabel):
    """One part: its mark, its name and its state, on one line, cut at the
    width there is. A click, or Return, opens the part."""

    clicked = pyqtSignal(str)

    def __init__(self, key: str, title: str, parent=None):
        super().__init__(parent)
        self.key, self.title = key, title
        self.state: State | None = None
        self._whole = ""
        self.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.setCursor(qenum(Qt, "CursorShape.PointingHandCursor"))
        self.setFocusPolicy(qenum(Qt, "FocusPolicy.TabFocus"))
        self.setSizePolicy(
            qenum(QSizePolicy, "Policy.Ignored"), qenum(QSizePolicy, "Policy.Fixed")
        )

    def show_state(self, state: State | None) -> None:
        """None: this part has nothing to do with the flight."""
        self.state = state
        self.setVisible(state is not None)
        if state is None:
            return
        mark = state.mark or MARKS[state.kind]
        self._whole = f"{mark} {messages.labelled(self.title, state.text)}"
        colour = (
            f"color: {style.css(style.warning_color(self))};"
            if state.kind == ALERT
            else ""
        )
        if self.styleSheet() != colour:
            self.setStyleSheet(colour)
        self.setToolTip(style.tooltip(state.tip or self._whole))
        self.setAccessibleName(self._whole)
        self._cut()

    def _cut(self) -> None:
        self.setText(
            self.fontMetrics().elidedText(
                self._whole, qenum(Qt, "TextElideMode.ElideRight"), self.width()
            )
        )

    def whole_text(self) -> str:
        return self._whole

    def sizeHint(self):  # noqa: N802 - Qt override
        """The width is the one given, the text is cut to it."""
        return QSize(0, self.fontMetrics().height() + 4)

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._cut()

    def mouseReleaseEvent(self, event):  # noqa: N802 - Qt override
        super().mouseReleaseEvent(event)
        if event.button() == qenum(Qt, "MouseButton.LeftButton"):
            self.clicked.emit(self.key)

    def keyPressEvent(self, event):  # noqa: N802 - Qt override
        if event.key() in (qenum(Qt, "Key.Key_Return"), qenum(Qt, "Key.Key_Enter")):
            self.clicked.emit(self.key)
        else:
            super().keyPressEvent(event)


class MissionStatus(QWidget):
    """The button, and the parts on two columns."""

    #: **Check everything** clicked.
    checkRequested = pyqtSignal()  # noqa: N815 - Qt signal naming
    #: A part clicked: its key.
    opened = pyqtSignal(str)

    COLUMNS = 2

    def __init__(self, parent=None):
        super().__init__(parent)
        self.button = QPushButton(self.tr("Check everything"))
        self.button.clicked.connect(lambda: self.checkRequested.emit())
        self.cells = {
            key: StatusCell(key, title)
            for key, title in (
                ("checks", self.tr("Checks")),
                ("weather", self.tr("Weather")),
                ("profile", self.tr("Profile")),
                ("procedures", self.tr("Procedures")),
                ("exclusion", self.tr("Exclusion")),
                ("offline", self.tr("Offline")),
            )
        }
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.button)
        self._grid = QGridLayout()
        self._grid.setVerticalSpacing(0)
        self._grid.setHorizontalSpacing(8)
        for column in range(self.COLUMNS):
            self._grid.setColumnStretch(column, 1)
        layout.addLayout(self._grid)
        for cell in self.cells.values():
            cell.clicked.connect(self.opened)
        self.show_states({})

    def show_states(self, states: dict[str, State | None]) -> None:
        """The state of each part, by key; those left out are hidden."""
        shown = []
        for key, cell in self.cells.items():
            self._grid.removeWidget(cell)
            cell.show_state(states.get(key))
            if cell.state is not None:
                shown.append(cell)
        for index, cell in enumerate(shown):
            self._grid.addWidget(cell, *divmod(index, self.COLUMNS))
        busy = any(cell.state.kind == BUSY for cell in shown)
        self.button.setEnabled(not busy)
        self.button.setText(
            self.tr("Checking everything…") if busy else self.tr("Check everything")
        )
