# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Dates in the tables of a form, typed or picked in a calendar.

The cell of the table keeps the ISO text (``2028-04-01``, as in the files), or
what was typed when it cannot be read; :class:`DateDelegate` shows it in the
format of the interface (:func:`Telepilot_FR.gui.messages.date_format`) and
gives a :class:`DateLineEdit` to change it. Unlike a ``QDateEdit``, it can be
empty: many papers have no known date.
"""

from __future__ import annotations

from datetime import date

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QDate, QPoint, Qt
from qgis.PyQt.QtWidgets import (
    QCalendarWidget,
    QLineEdit,
    QMenu,
    QStyledItemDelegate,
    QWidgetAction,
)

from Telepilot_FR.core import dates
from Telepilot_FR.gui import messages
from Telepilot_FR.toolbelt.compat import qenum


class DateLineEdit(QLineEdit):
    """A date that may be empty, with a calendar button."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPlaceholderText(messages.date_hint())
        self.calendar_action = self.addAction(
            QgsApplication.getThemeIcon("/mIconFieldDate.svg"),
            qenum(QLineEdit, "ActionPosition.TrailingPosition"),
        )
        self.calendar_action.setToolTip(self.tr("Choose in a calendar"))
        self.calendar_action.triggered.connect(lambda *_: self.show_calendar())

    def iso(self) -> str:
        """The date as ``YYYY-MM-DD``; what was typed if it is not one."""
        found = dates.typed_day(self.text())
        return found.isoformat() if found else self.text().strip()

    def set_iso(self, text: str) -> None:
        self.setText(messages.day_text(text))

    def show_calendar(self) -> None:
        """The calendar under the field, on its date or today."""
        # Children of the field: a table keeps its editor open meanwhile.
        menu = QMenu(self)
        calendar = QCalendarWidget(menu)
        shown = dates.typed_day(self.text()) or date.today()
        calendar.setSelectedDate(QDate(shown.year, shown.month, shown.day))
        action = QWidgetAction(menu)
        action.setDefaultWidget(calendar)
        menu.addAction(action)

        def picked(day: QDate) -> None:
            self.set_iso(date(day.year(), day.month(), day.day()).isoformat())
            menu.close()

        calendar.clicked.connect(picked)
        calendar.activated.connect(picked)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(self.mapToGlobal(QPoint(0, self.height())))


class DateDelegate(QStyledItemDelegate):
    """The dates of a column of a table."""

    def displayText(self, value, _locale) -> str:  # noqa: N802 - Qt override
        return messages.day_text(value)

    def createEditor(self, parent, _option, _index):  # noqa: N802 - Qt override
        editor = DateLineEdit(parent)
        editor.setFrame(False)
        editor.setAutoFillBackground(True)
        return editor

    def setEditorData(self, editor, index) -> None:  # noqa: N802 - Qt override
        editor.set_iso(index.data(qenum(Qt, "ItemDataRole.EditRole")) or "")

    def setModelData(self, editor, model, index) -> None:  # noqa: N802 - Qt override
        model.setData(index, editor.iso(), qenum(Qt, "ItemDataRole.EditRole"))

    def sizeHint(self, option, index):  # noqa: N802 - Qt override
        """Room for the calendar button, even when the cell is empty."""
        hint = super().sizeHint(option, index)
        width = option.fontMetrics.horizontalAdvance("00/00/0000") + 34
        hint.setWidth(max(hint.width(), width))
        return hint
