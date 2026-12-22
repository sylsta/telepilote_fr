# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Pilots section, the deadlines of the drones, and the check of the
team when a flight is logged."""

from datetime import date, timedelta

from qt_helpers import destroy

from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.gui.deadlines_editor import DeadlinesEditor
from Telepilot_FR.gui.flights_page import FlightDialog
from Telepilot_FR.gui.list_view import SUBTITLE_ROLE
from Telepilot_FR.gui.pilots_page import PilotsPage
from Telepilot_FR.toolbelt import preferences

TODAY = date.today()


def _day(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


class Form:
    """Stands for the pilot dialog."""

    def __init__(self, name="Alice Martin", certificates=()):
        self.name = name
        self.certificates = list(certificates)

    def __call__(self, pilot, libraries, library):
        pilot.name = self.name
        pilot.certificates = list(self.certificates)
        return pilot, library


def test_pilots_listed_and_edited(qgis_app, personal_root):
    form = Form(
        certificates=[
            Deadline("open_a1_a3", until=_day(900)),
            Deadline("open_a2", until=_day(20)),
        ]
    )
    page = PilotsPage(edit=form, ask=lambda *_: True)
    try:
        assert page.empty_label.isVisibleTo(page)
        path = page.new_pilot()
        assert path is not None and path.parent.name == "pilots"
        subtitle = page.tree.topLevelItem(0).data(0, SUBTITLE_ROLE)
        assert subtitle == "OPEN A1/A3 certificate · ⚠ OPEN A2 (BAPD)"
        assert "⚠ until" in page.details.toPlainText()
        form.certificates = [Deadline("open_a1_a3", until=_day(-1))]
        page.edit_selected()
        assert page.selected_pilot().certificates[0].state(TODAY) == "expired"
        assert page.tree.topLevelItem(0).data(0, SUBTITLE_ROLE).startswith("✕")
        assert page.delete_selected()
        assert page.tree.topLevelItemCount() == 0
    finally:
        destroy(page)


def test_deadlines_editor_proposes_the_end(qgis_app):
    editor = DeadlinesEditor(["open_a1_a3", "insurance"])
    try:
        row = editor.add()
        editor.table.item(row, 2).setText("2023-04-02")  # obtained
        assert editor.deadlines()[0].until == "2028-04-01"  # 5 years
        row = editor.add(Deadline("insurance"))
        editor.table.item(row, 3).setText("31/12/2027")  # the day first
        assert editor.deadlines()[1].until == "2027-12-31"
        editor.table.item(row, 3).setText("next year")
        assert editor.deadlines()[1].until == ""
        assert "is not a date" in editor.help_label.text()
        editor.table.selectRow(0)
        editor.remove_selected()
        assert [d.kind for d in editor.deadlines()] == ["insurance"]
    finally:
        destroy(editor)


def test_dates_typed_or_picked(qgis_app):
    """The cell keeps the ISO date, whatever is typed; empty stays empty."""
    from qgis.PyQt.QtCore import QLocale
    from qgis.PyQt.QtWidgets import QCalendarWidget, QStyleOptionViewItem

    from Telepilot_FR.gui.date_cell import DateLineEdit

    editor = DeadlinesEditor(["insurance"], [Deadline("insurance")])
    try:
        table = editor.table
        index = table.model().index(0, 3)
        delegate = table.itemDelegateForColumn(3)
        field = delegate.createEditor(table, QStyleOptionViewItem(), index)
        delegate.setEditorData(field, index)
        assert isinstance(field, DateLineEdit) and field.text() == ""
        delegate.setModelData(field, table.model(), index)
        assert editor.deadlines()[0].until == ""
        field.setText("1/4/2028")
        delegate.setModelData(field, table.model(), index)
        assert table.item(0, 3).text() == editor.deadlines()[0].until == "2028-04-01"
        assert delegate.displayText("2028-04-01", QLocale()) == "2028-04-01"
        assert delegate.displayText("next year", QLocale()) == "next year"
        field.show_calendar()
        calendar = field.findChild(QCalendarWidget)
        assert calendar.selectedDate().month() == 4
        calendar.clicked.emit(calendar.selectedDate().addDays(1))
        assert field.iso() == "2028-04-02"
    finally:
        destroy(editor)


def test_flight_checks_the_team(qgis_app, personal_root):
    alice = Pilot(
        name="Alice Martin", certificates=[Deadline("open_a1_a3", until=_day(400))]
    )
    mavic = Drone(
        name="Mavic", class_mark="C2", deadlines=[Deadline("insurance", until=_day(-3))]
    )
    heavy = Drone(name="Survey", class_mark="C6")
    flight = Flight.new(_day(0) + "T10:00:00+01:00", pilot="alice martin")
    dialog = FlightDialog(flight, [(mavic, None), (heavy, None)], pilots=[alice])
    try:
        assert not dialog.team_label.isVisibleTo(dialog)
        dialog.category_combo.setCurrentIndex(dialog.category_combo.findData("A2"))
        dialog.drone_combo.setCurrentIndex(dialog.drone_combo.findData(mavic.id))
        issues = dialog.team_issues()
        assert any("No certificate of Alice Martin covers" in i for i in issues)
        assert any("Liability insurance of Mavic is out of date" in i for i in issues)
        dialog.category_combo.setCurrentIndex(dialog.category_combo.findData("A3"))
        assert not any("Alice" in i for i in dialog.team_issues())
        # A standard scenario: the CATS is not enough without the practical
        # training of the scenario (STS-02 for a C6 drone).
        alice.certificates.append(Deadline("cats", until=_day(900)))
        dialog.drone_combo.setCurrentIndex(dialog.drone_combo.findData(heavy.id))
        dialog.category_combo.setCurrentIndex(dialog.category_combo.findData("STS"))
        assert any(
            "No practical training certificate STS-02 for Alice Martin" in i
            for i in dialog.team_issues()
        )
        alice.certificates.append(Deadline("practical_sts02"))
        assert not any("Alice" in i for i in dialog.team_issues())
        dialog.pilot_edit.setText("Bob")
        assert any("Bob is not one of the pilots" in i for i in dialog.team_issues())
    finally:
        destroy(dialog)


def test_drones_tab_overview(qgis_app, personal_root):
    from Telepilot_FR.gui.drones_tab import DronesTab

    library = preferences.personal_library()
    library.drone_store().save(
        Drone(name="Mavic", deadlines=[Deadline("insurance", until=_day(10))])
    )
    library.pilot_store().save(
        Pilot(name="Alice", certificates=[Deadline("open_a2", until=_day(-5))])
    )
    tab = DronesTab()
    try:
        assert [tab.sections.tabText(i) for i in range(3)] == [
            "Pilot",
            "Drone",
            "Flight log",
        ]
        text = tab.deadlines_label.text()
        assert text.startswith("2 deadline(s) to watch:")
        assert "Alice – OPEN A2 (BAPD): ✕ expired on" in text
        assert "Mavic – Liability insurance: ⚠ until" in text
        subtitle = tab.inventory.tree.topLevelItem(0).data(0, SUBTITLE_ROLE)
        assert "⚠ paper to renew" in subtitle
    finally:
        tab.shutdown()
        destroy(tab)
