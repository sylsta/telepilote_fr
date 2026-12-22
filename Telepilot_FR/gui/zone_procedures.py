# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The procedures of a flight zone and their deadlines (core/zone_plan.py).

::

    [x] Flights planned   from [2027-03-10 ▾] to [2027-03-12 ▾]
    Procedure       About       When                     Status     Requested …
    ZICAD derog…    Prison      ✕ late: by 2027-01-09     [To do ▾]
    Declaration…                not yet: from … to …      [To do ▾]
    [Add ▾] [Remove]
    what is late or due, dates that cannot be read

The checks of the zone bring the procedures that are requests to someone
(gui/zones_page.py ``record_checks``); others are added here. The column
*When* follows the days planned: the deadlines are computed from the first
day of the flights, the working days without the public holidays of
metropolitan France (core/workdays.py).
"""

from __future__ import annotations

from datetime import date

from qgis.PyQt.QtCore import QDate, Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
)

from Telepilot_FR.core import dates, zone_plan
from Telepilot_FR.core import procedures as rules
from Telepilot_FR.core import zone as zones
from Telepilot_FR.core.zone import FlightZone, ProcedureState
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.date_cell import DateDelegate
from Telepilot_FR.gui.list_view import user_role
from Telepilot_FR.toolbelt.compat import qenum

(
    COL_NAME,
    COL_LABEL,
    COL_WHEN,
    COL_STATUS,
    COL_REQUESTED,
    COL_OBTAINED,
    COL_UNTIL,
    COL_REFERENCE,
    COL_NOTE,
) = range(9)
#: Columns of dates (gui/date_cell.py).
DATE_COLUMNS = (COL_REQUESTED, COL_OBTAINED, COL_UNTIL)
#: Role of the code of the procedure, on the cell of its name.
CODE_ROLE = user_role(41)


def _qdate(day: date) -> QDate:
    return QDate(day.year, day.month, day.day)


def _day(value: QDate) -> date:
    return date(value.year(), value.month(), value.day())


class ZoneProceduresDialog(QDialog):
    """Edit the days planned and the procedures of a zone."""

    def __init__(self, zone: FlightZone, today: date | None = None, parent=None):
        super().__init__(parent)
        self.zone = zone
        self.today = today or date.today()
        self.setWindowTitle(self.tr("Procedures of {}").format(zone.name))
        self.resize(1000, 440)

        first, last = zone_plan.planned_days(zone)
        self.planned_check = QCheckBox(self.tr("Flights planned"))
        self.planned_check.setChecked(first is not None)
        self.first_edit = self._date_edit(first or self.today)
        self.last_edit = self._date_edit(last or first or self.today)
        self.first_edit.setToolTip(
            self.tr("First day of the flights: the deadlines are counted from it")
        )
        self.last_edit.setToolTip(
            self.tr("Last day of the flights (the first one for a single day)")
        )
        planned_row = QHBoxLayout()
        planned_row.addWidget(self.planned_check)
        planned_row.addWidget(QLabel(self.tr("from")))
        planned_row.addWidget(self.first_edit)
        planned_row.addWidget(QLabel(self.tr("to")))
        planned_row.addWidget(self.last_edit)
        planned_row.addStretch(1)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            [
                self.tr("Procedure"),
                self.tr("About"),
                self.tr("When"),
                self.tr("Status"),
                self.tr("Requested"),
                self.tr("Obtained"),
                self.tr("Valid until"),
                self.tr("Reference"),
                self.tr("Note"),
            ]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(
            qenum(QAbstractItemView, "SelectionBehavior.SelectRows")
        )
        header = self.table.horizontalHeader()
        # Nothing cut but the texts typed, which share what is left.
        header.setSectionResizeMode(qenum(QHeaderView, "ResizeMode.ResizeToContents"))
        for column in (COL_LABEL, COL_REFERENCE):
            header.setSectionResizeMode(
                column, qenum(QHeaderView, "ResizeMode.Interactive")
            )
        header.setSectionResizeMode(COL_NOTE, qenum(QHeaderView, "ResizeMode.Stretch"))
        dates_delegate = DateDelegate(self.table)
        for column in DATE_COLUMNS:
            self.table.setItemDelegateForColumn(column, dates_delegate)
        self.table.setEditTriggers(
            qenum(QAbstractItemView, "EditTrigger.AllEditTriggers")
        )
        self.table.setToolTip(
            self.tr(
                "Dates: typed ({}) or chosen in the calendar. When: by when to ask "
                "it, from the first day of the flights"
            ).format(messages.date_hint())
        )
        self.add_button = QToolButton()
        self.add_button.setText(self.tr("Add"))
        self.add_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        self.add_menu = QMenu(self)
        for code in zone_plan.MANUAL:
            action = self.add_menu.addAction(messages.zone_procedure_name(code))
            action.setData(code)
            action.triggered.connect(lambda *_, c=code: self.add(c))
        self.add_button.setMenu(self.add_menu)
        self.remove_button = QPushButton(self.tr("Remove"))
        buttons_row = QHBoxLayout()
        buttons_row.addWidget(self.add_button)
        buttons_row.addWidget(self.remove_button)
        buttons_row.addStretch(1)
        self.help_label = style.help_label("")
        self.caveat_label = style.help_label(
            self.tr(
                "Indicative deadlines, from the rules read in their sources "
                "(Checks of the Mission tab): the authorities may "
                "answer later or ask for more. Working days: every day but "
                "Sunday and the public holidays of metropolitan France."
            )
        )
        self.buttons = QDialogButtonBox(
            qenum(QDialogButtonBox, "StandardButton.Ok")
            | qenum(QDialogButtonBox, "StandardButton.Cancel")
        )
        layout = QVBoxLayout(self)
        layout.addLayout(planned_row)
        layout.addWidget(self.table, 1)
        layout.addLayout(buttons_row)
        layout.addWidget(self.help_label)
        layout.addWidget(self.caveat_label)
        layout.addWidget(self.buttons)

        for procedure in zone.procedures:
            self.add_row(procedure)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.remove_button.clicked.connect(lambda: self.remove_selected())
        self.planned_check.toggled.connect(lambda *_: self.update_when())
        self.first_edit.dateChanged.connect(lambda *_: self._first_changed())
        self.last_edit.dateChanged.connect(lambda *_: self.update_when())
        self.table.itemChanged.connect(lambda *_: self.update_when())
        self.update_when()

    def _date_edit(self, day: date) -> QDateEdit:
        edit = QDateEdit(_qdate(day))
        edit.setCalendarPopup(True)
        edit.setDisplayFormat(messages.date_format())
        return edit

    # Rows ---------------------------------------------------------------
    def add(self, code: str) -> int:
        """Add a procedure to do; return its row."""
        return self.add_row(ProcedureState(code))

    def add_row(self, procedure: ProcedureState) -> int:
        row = self.table.rowCount()
        self.table.blockSignals(True)
        self.table.insertRow(row)
        name = QTableWidgetItem(messages.zone_procedure_name(procedure.code))
        name.setData(CODE_ROLE, procedure.code)
        name.setFlags(name.flags() & ~qenum(Qt, "ItemFlag.ItemIsEditable"))
        self.table.setItem(row, COL_NAME, name)
        when = QTableWidgetItem("")
        when.setFlags(when.flags() & ~qenum(Qt, "ItemFlag.ItemIsEditable"))
        self.table.setItem(row, COL_WHEN, when)
        combo = QComboBox()
        for status in zones.STATUSES:
            combo.addItem(messages.zone_status_label(status), status)
        combo.setCurrentIndex(max(0, combo.findData(procedure.status)))
        combo.currentIndexChanged.connect(lambda *_: self.update_when())
        self.table.setCellWidget(row, COL_STATUS, combo)
        for column, text in (
            (COL_LABEL, procedure.label),
            (COL_REQUESTED, procedure.requested),
            (COL_OBTAINED, procedure.obtained),
            (COL_UNTIL, procedure.valid_until),
            (COL_REFERENCE, procedure.reference),
            (COL_NOTE, procedure.note),
        ):
            self.table.setItem(row, column, QTableWidgetItem(text))
        self.table.blockSignals(False)
        self.update_when()
        return row

    def remove_selected(self) -> None:
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        for row in reversed(rows):
            self.table.removeRow(row)
        self.update_when()

    def _text(self, row: int, column: int) -> str:
        cell = self.table.item(row, column)
        return cell.text().strip() if cell is not None else ""

    # Values -------------------------------------------------------------
    def planned(self) -> tuple[str, str]:
        """``(first, last)`` day planned, as ISO texts ("" when none)."""
        if not self.planned_check.isChecked():
            return "", ""
        first = _day(self.first_edit.date())
        last = _day(self.last_edit.date())
        if last <= first:
            return first.isoformat(), ""
        return first.isoformat(), last.isoformat()

    def procedures(self) -> list[ProcedureState]:
        """The procedures typed (dates that cannot be read left empty)."""
        found = []
        for row in range(self.table.rowCount()):

            def day(column: int, row=row) -> str:
                parsed = dates.typed_day(self._text(row, column))
                return parsed.isoformat() if parsed else ""

            found.append(
                ProcedureState(
                    code=self.table.item(row, COL_NAME).data(CODE_ROLE),
                    label=self._text(row, COL_LABEL),
                    status=self.table.cellWidget(row, COL_STATUS).currentData(),
                    requested=day(COL_REQUESTED),
                    obtained=day(COL_OBTAINED),
                    valid_until=day(COL_UNTIL),
                    reference=self._text(row, COL_REFERENCE),
                    note=self._text(row, COL_NOTE),
                )
            )
        return found

    def preview(self) -> FlightZone:
        """A copy of the zone with the values typed."""
        zone = self.zone.copy()
        zone.planned_from, zone.planned_to = self.planned()
        zone.procedures = self.procedures()
        return zone

    def apply(self) -> FlightZone:
        """Write the values typed into the zone and return it."""
        self.zone.planned_from, self.zone.planned_to = self.planned()
        self.zone.procedures = self.procedures()
        return self.zone

    # When ---------------------------------------------------------------
    def _first_changed(self) -> None:
        # The last day follows the first one when it was before it.
        if self.last_edit.date() < self.first_edit.date():
            self.last_edit.setDate(self.first_edit.date())
        self.update_when()

    def update_when(self) -> None:
        """The column When, and under the table what is late or due."""
        for widget in (self.first_edit, self.last_edit):
            widget.setEnabled(self.planned_check.isChecked())
        preview = self.preview()
        first, last = zone_plan.planned_days(preview)
        lines = []
        self.table.blockSignals(True)
        for row, procedure in enumerate(preview.procedures):
            window = zone_plan.window(procedure.code, first)
            step = zone_plan.Step(
                procedure,
                window,
                zone_plan.state(procedure, window, self.today, last),
            )
            text = messages.plan_state_text(step, self.today)
            self.table.item(row, COL_WHEN).setText(text)
            if step.state in (zone_plan.LATE, zone_plan.ENDS, zone_plan.DUE):
                lines.append(messages.plan_line(step, self.today))
            for column in DATE_COLUMNS:
                typed = self._text(row, column)
                if typed and dates.typed_day(typed) is None:
                    lines.append(
                        "⚠ "
                        + self.tr("Row {}: '{}' is not a date ({}).").format(
                            row + 1, typed, messages.date_hint()
                        )
                    )
        self.table.blockSignals(False)
        if first is None and preview.procedures:
            lines.append(
                self.tr("Tick Flights planned and give the days: the deadlines follow.")
            )
        if zone_plan.long_declaration(preview) and any(
            p.code == rules.AGGLOMERATION for p in preview.procedures
        ):
            lines.append(
                self.tr(
                    "More than 7 days planned: a declaration to the prefect needs "
                    "supporting documents (contract, agreement of the owner…)."
                )
            )
        self.help_label.setText("\n".join(lines))
        self.help_label.setVisible(bool(lines))
        self.remove_button.setEnabled(self.table.rowCount() > 0)
