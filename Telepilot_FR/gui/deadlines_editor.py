# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""A table of dated papers: the certificates of a pilot (gui/pilots_page.py)
or the papers of a drone (gui/drone_dialog.py), see core/deadline.py.

::

    Kind                 Number    Obtained     Valid until   Note
    [OPEN A1/A3 ▾]       FRA-RP…   2023-04-02   2028-04-01
    [+ Add] [− Remove]

The dates are typed or chosen in a calendar (gui/date_cell.py), and empty when
unknown. When a
certificate whose validity is known (OPEN A1/A3, OPEN A2, CATS: 5 years)
gets a date of obtention and no end of validity, the end is proposed.
"""

from __future__ import annotations

from datetime import date

from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import dates
from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.date_cell import DateDelegate
from Telepilot_FR.toolbelt.compat import qenum

COL_KIND, COL_NUMBER, COL_OBTAINED, COL_UNTIL, COL_NOTE = range(5)


class DeadlinesEditor(QWidget):
    """Edit a list of :class:`~Telepilot_FR.core.deadline.Deadline`."""

    def __init__(self, kinds, items=(), parent=None):
        """
        :param kinds: the kinds offered (deadline.PILOT_KINDS or
            DRONE_KINDS).
        :param items: the deadlines shown at first.
        """
        super().__init__(parent)
        self._kinds = list(kinds)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            [
                self.tr("Kind"),
                self.tr("Number"),
                self.tr("Obtained"),
                self.tr("Valid until"),
                self.tr("Note"),
            ]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(
            qenum(QAbstractItemView, "SelectionBehavior.SelectRows")
        )
        header = self.table.horizontalHeader()
        # The kinds chosen and the dates are never cut (_fit_kinds).
        for column, mode in (
            (COL_KIND, "Interactive"),
            (COL_NUMBER, "Interactive"),
            (COL_OBTAINED, "ResizeToContents"),
            (COL_UNTIL, "ResizeToContents"),
        ):
            header.setSectionResizeMode(
                column, qenum(QHeaderView, f"ResizeMode.{mode}")
            )
        header.setSectionResizeMode(COL_NOTE, qenum(QHeaderView, "ResizeMode.Stretch"))
        dates_delegate = DateDelegate(self.table)
        for column in (COL_OBTAINED, COL_UNTIL):
            self.table.setItemDelegateForColumn(column, dates_delegate)
        self.table.setEditTriggers(
            qenum(QAbstractItemView, "EditTrigger.AllEditTriggers")
        )
        self.table.setMinimumHeight(110)
        self.table.setToolTip(
            self.tr(
                "Dates: typed ({}) or chosen in the calendar; leave empty what you "
                "do not know"
            ).format(messages.date_hint())
        )
        self.add_button = QPushButton(self.tr("Add"))
        self.remove_button = QPushButton(self.tr("Remove"))
        buttons = QHBoxLayout()
        buttons.addWidget(self.add_button)
        buttons.addWidget(self.remove_button)
        buttons.addStretch(1)
        self.help_label = style.help_label("")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        layout.addLayout(buttons)
        layout.addWidget(self.help_label)
        for item in items:
            self.add(item)
        self.add_button.clicked.connect(lambda: self.add())
        self.remove_button.clicked.connect(lambda: self.remove_selected())
        self.table.itemChanged.connect(self._changed)
        self._update()

    def add(self, item: Deadline | None = None) -> int:
        """Add a row (a new deadline of the first kind when ``item`` is
        None); return its index."""
        item = item or Deadline(self._kinds[0])
        row = self.table.rowCount()
        self.table.blockSignals(True)
        self.table.insertRow(row)
        combo = QComboBox()
        # As wide as the column, itself as wide as the kinds chosen; the list
        # opened shows the longest ones whole.
        combo.setSizeAdjustPolicy(
            qenum(QComboBox, "SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon")
        )
        for kind in self._kinds:
            combo.addItem(messages.deadline_kind_label(kind), kind)
        if combo.findData(item.kind) < 0:  # a kind of a newer version
            combo.addItem(item.kind, item.kind)
        combo.setCurrentIndex(combo.findData(item.kind))
        view = combo.view()
        view.setMinimumWidth(view.sizeHintForColumn(0) + 30)
        combo.currentIndexChanged.connect(lambda *_: self._propose_until())
        self.table.setCellWidget(row, COL_KIND, combo)
        for column, text in (
            (COL_NUMBER, item.number),
            (COL_OBTAINED, item.obtained),
            (COL_UNTIL, item.until),
            (COL_NOTE, item.note),
        ):
            self.table.setItem(row, column, QTableWidgetItem(text))
        self.table.blockSignals(False)
        self._update()
        return row

    def remove_selected(self) -> None:
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        for row in reversed(rows):
            self.table.removeRow(row)
        self._update()

    def _text(self, row: int, column: int) -> str:
        cell = self.table.item(row, column)
        return cell.text().strip() if cell is not None else ""

    def _kind(self, row: int) -> str:
        return self.table.cellWidget(row, COL_KIND).currentData()

    def deadlines(self) -> list[Deadline]:
        """The deadlines typed (dates that cannot be read left empty)."""
        found = []
        for row in range(self.table.rowCount()):
            obtained = dates.typed_day(self._text(row, COL_OBTAINED))
            until = dates.typed_day(self._text(row, COL_UNTIL))
            found.append(
                Deadline(
                    kind=self._kind(row),
                    number=self._text(row, COL_NUMBER),
                    obtained=obtained.isoformat() if obtained else "",
                    until=until.isoformat() if until else "",
                    note=self._text(row, COL_NOTE),
                )
            )
        return found

    def _changed(self, cell) -> None:
        if cell.column() == COL_OBTAINED:
            self._propose_until()
        self._update()

    def _propose_until(self) -> None:
        """An end of validity proposed for a certificate obtained on a day
        and whose validity is known, when none is typed."""
        self.table.blockSignals(True)
        for row in range(self.table.rowCount()):
            if self._text(row, COL_UNTIL):
                continue
            obtained = dates.typed_day(self._text(row, COL_OBTAINED))
            until = deadlines.default_until(self._kind(row), obtained)
            if until is not None:
                self.table.setItem(row, COL_UNTIL, QTableWidgetItem(until.isoformat()))
        self.table.blockSignals(False)
        self._update()

    def _update(self) -> None:
        """Dates that cannot be read, and the states, under the table."""
        today = date.today()
        lines = []
        for row in range(self.table.rowCount()):
            for column in (COL_OBTAINED, COL_UNTIL):
                text = self._text(row, column)
                if text and dates.typed_day(text) is None:
                    lines.append(
                        "⚠ "
                        + self.tr("Row {}: '{}' is not a date ({}).").format(
                            row + 1, text, messages.date_hint()
                        )
                    )
        for item in deadlines.urgent(self.deadlines(), today):
            lines.append(messages.deadline_line(item, today))
        self.help_label.setText("\n".join(lines))
        self.help_label.setVisible(bool(lines))
        self.remove_button.setEnabled(self.table.rowCount() > 0)
        self._fit_kinds()

    def _fit_kinds(self) -> None:
        """The column of the kinds as wide as those chosen, not as the longest
        one offered."""
        widths = [90]
        for row in range(self.table.rowCount()):
            combo = self.table.cellWidget(row, COL_KIND)
            text = combo.currentText()
            combo.setToolTip(text)
            widths.append(combo.fontMetrics().horizontalAdvance(text) + 40)
        self.table.setColumnWidth(COL_KIND, min(300, max(widths)))
