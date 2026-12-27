# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The flight log of the Drones tab: list, form, totals, CSV, map."""

import pytest
from qgis.core import QgsProject
from qt_helpers import destroy

from Telepilot_FR.core import annotators, checks
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.flight_details import FlightDetail
from Telepilot_FR.gui import flights_page, messages
from Telepilot_FR.gui.flights_page import FlightDialog, FlightLogPage
from Telepilot_FR.gui.list_view import SUBTITLE_ROLE
from Telepilot_FR.toolbelt import preferences


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


class Form:
    """Stands for the dialog: changes the flight, picks the library."""

    def __init__(self, **changes):
        self.changes = changes
        self.calls = []

    def __call__(self, flight, libraries, library):
        self.calls.append((flight, libraries, library))
        for key, value in self.changes.items():
            setattr(flight, key, value)
        flight.rename_from_fields()
        return flight, library


def _page(personal_root, project, mavic, form=None):
    library = preferences.personal_library()
    return FlightLogPage(
        drones=lambda: [(mavic, library)],
        edit=form or Form(),
        ask=lambda *_: True,
        project=project,
    )


def test_log_flights_totals_and_filters(
    qgis_app, personal_root, project, tmp_path, monkeypatch
):
    mavic = Drone(name="Mavic", class_mark="C2")
    page = _page(personal_root, project, mavic, Form(duration_min=25))
    try:
        assert page.tree.topLevelItemCount() == 0
        assert page.empty_label.isVisibleTo(page)
        first = Flight.new(
            "2026-12-20T10:00:00+01:00", "Lattes", mavic, lon=3.9, lat=43.57
        )
        assert page.new_flight(first) is not None
        second = Flight.new(
            "2026-12-21T14:30:00+01:00", "Montpellier", None, pilot="Ana"
        )
        page.new_flight(second)
        # Newest first, on two lines.
        item = page.tree.topLevelItem(0)
        assert item.text(0) == "2026-12-21 14:30 – Montpellier"
        assert "Ana" in item.data(0, SUBTITLE_ROLE)
        assert "25 min" in item.data(0, SUBTITLE_ROLE)
        # Prepared again in the Mission tab.
        asked = []
        page.repeatRequested.connect(asked.append)
        page.tree.setCurrentItem(item)
        assert page.repeat_action.isEnabled() and page.repeat_selected()
        assert asked[0].place == "Montpellier"
        # Totals of the drone, for the inventory.
        totals = page.totals[mavic.id]
        assert (totals.flights, totals.minutes) == (1, 25)
        annotation = page.annotation(mavic)
        assert annotation.badge == "1 flight(s), 0.4 h"
        # The last flight is written as the other dates of the panel (in
        # French: 20/12/2026), not as in the names of the flights.
        with monkeypatch.context() as patch:
            patch.setattr(messages, "time_text", lambda moment: f"<{moment.day}>")
            assert "last flight <20>." in page.annotation(mavic).lines[0]
        assert "1 flight(s)" in annotation.delete_warning
        assert page.annotation(Drone(name="Other")) is None
        # Filters: one drone, one pilot.
        assert page.summary_label.text() == "Shown: 2 flight(s), 0.8 h"
        page.drone_filter.setCurrentIndex(page.drone_filter.findData(mavic.id))
        assert [f.place for f in page.flights(visible_only=True)] == ["Lattes"]
        page.drone_filter.setCurrentIndex(0)
        page.pilot_filter.setCurrentIndex(page.pilot_filter.findData("Ana"))
        assert [f.place for f in page.flights(visible_only=True)] == ["Montpellier"]
        page.pilot_filter.setCurrentIndex(0)

        # CSV of the flights shown, and their points on the map.
        written = page.export_csv(str(tmp_path / "log.csv"))
        assert written.read_text("utf-8-sig").count("\n") == 3
        layer = page.show_map()
        assert layer is not None and layer.featureCount() == 1  # one with a point
        assert flights_page.find_layer(project) is layer
        page.show_map()  # again: the same layer
        assert len(project.mapLayers()) == 1

        # Edit, duplicate, delete.
        page.tree.setCurrentItem(page.tree.topLevelItem(1))
        page._edit = Form(notes="Wind 20 km/h", duration_min=30)
        assert page.edit_selected() is not None
        assert page.totals[mavic.id].minutes == 30
        lattes = next(f for f in page.flights() if f.place == "Lattes")
        assert (
            lattes.notes == "Wind 20 km/h"
            and lattes.modified_by == preferences.user_name()
        )
        page.tree.setCurrentItem(
            next(
                page.tree.topLevelItem(i)
                for i in range(page.tree.topLevelItemCount())
                if page.tree.topLevelItem(i).text(0).endswith("Lattes")
            )
        )
        page._edit = Form()
        page.duplicate_selected()
        assert page.totals[mavic.id].flights == 2
        page.tree.setCurrentItem(page.tree.topLevelItem(0))
        assert page.delete_selected()
        assert page.tree.topLevelItemCount() == 2
    finally:
        destroy(page)


def test_flight_from_checks(qgis_app, personal_root, project):
    from datetime import date

    from Telepilot_FR.core import verification
    from Telepilot_FR.core.sun import sun_times

    mavic = Drone(name="Mavic", class_mark="C2")
    form = Form()
    page = _page(personal_root, project, mavic, form)
    try:
        day = date(2026, 12, 24)
        results = tuple(
            verification.Result(c, checks.Finding(checks.CLEAR))
            for c in verification.ORDER
        )
        report = verification.Report(
            3.88, 43.61, day, results, sun_times(day, 43.61, 3.88)
        )
        page.new_from_report(report, mavic, "/tmp/sheet.pdf")
        flight, libraries, library = form.calls[0]
        assert flight.start.startswith("2026-12-24T")
        assert flight.sheet == "/tmp/sheet.pdf" and flight.drone_id == mavic.id
        # The library of the drone by default.
        assert library.personal and libraries
        assert page.tree.topLevelItemCount() == 1
    finally:
        destroy(page)


def test_dialog_round_trip(qgis_app, personal_root):
    mavic = Drone(name="Mavic", class_mark="C2")
    library = preferences.personal_library()
    flight = Flight.new(
        "2026-12-21T14:30:00+01:00",
        "Montpellier",
        mavic,
        duration_min=25,
        purpose="photo",
        batteries=2,
        lon=3.8767,
        lat=43.6108,
        checks_status=checks.LIMITED,
    )
    dialog = FlightDialog(flight, [(mavic, library)], [("Personal", library)], library)
    try:
        assert dialog.drone_combo.currentData() == mavic.id
        assert dialog.category_combo.currentData() == "A2"
        assert "43.61080° N" in dialog.point_label.text()
        assert dialog.checks_label.text().startswith("⚠")
        dialog.place_edit.setText("Lattes")
        dialog.duration_spin.setValue(0)  # unknown
        dialog.drone_combo.setCurrentIndex(0)  # no drone
        result = dialog.apply()
        assert result.place == "Lattes" and result.duration_min is None
        assert result.drone_id == "" and result.drone_name == ""
        # Named again; the time and offset of the place kept.
        assert result.name == "2026-12-21 14:30 – Lattes"
        assert result.start == "2026-12-21T14:30:00+01:00"
        assert result.purpose == "photo" and result.batteries == 2
        assert dialog.library() is library
    finally:
        destroy(dialog)


def test_drones_tab_totals_in_the_inventory(qgis_app, personal_root):
    from Telepilot_FR.gui.drones_tab import ANNOTATOR_KEY, DronesTab

    library = preferences.personal_library()
    mavic = Drone(name="Mavic", class_mark="C2")
    library.drone_store().save(mavic)
    library.flight_store().add(Flight.new(aircraft=mavic, duration_min=90))
    tab = DronesTab()
    try:
        assert [tab.sections.tabText(i) for i in range(3)] == [
            "Pilot",
            "Drone",
            "Flight log",
        ]
        subtitle = tab.inventory.tree.topLevelItem(0).data(0, SUBTITLE_ROLE)
        assert subtitle.endswith("1 flight(s), 1.5 h")
        # A second drone: plural.
        library.drone_store().save(Drone(name="Mini"))
        tab.inventory.refresh()
        assert tab.sections.tabText(1) == "Drones"
        # A new flight: the inventory follows.
        library.flight_store().add(Flight.new(aircraft=mavic, duration_min=30))
        tab.log.refresh()
        subtitle = tab.inventory.tree.topLevelItem(0).data(0, SUBTITLE_ROLE)
        assert subtitle.endswith("2 flight(s), 2.0 h")
    finally:
        tab.shutdown()
        assert ANNOTATOR_KEY not in annotators._ANNOTATORS
        destroy(tab)


def test_dialog_flight_zone(qgis_app, personal_root):
    from Telepilot_FR.core.zone import FlightZone, Takeoff

    vignes = FlightZone(
        name="Vignes", category="A3", takeoffs=[Takeoff(3.85, 43.62, "Haut")]
    )
    flight = Flight.new("2026-12-21T14:30:00+01:00")
    dialog = FlightDialog(flight, [], zones=[vignes])
    try:
        assert dialog.zone_combo.currentData() == ""  # no zone
        dialog.zone_combo.setCurrentIndex(dialog.zone_combo.findData(vignes.id))
        # Its name as place and its category, when none was set.
        assert dialog.place_edit.text() == "Vignes"
        assert dialog.category_combo.currentData() == "A3"
        result = dialog.apply()
        assert (result.zone_id, result.zone_name) == (vignes.id, "Vignes")
        assert (result.lon, result.lat) == (3.85, 43.62)  # its take-off point
    finally:
        destroy(dialog)
    # A zone no longer offered keeps its name.
    gone = Flight.new(zone_id="z-gone", zone_name="Ancienne")
    dialog = FlightDialog(gone, [], zones=[vignes])
    try:
        assert dialog.zone_combo.currentText() == "Ancienne"
        assert dialog.apply().zone_id == "z-gone"
    finally:
        destroy(dialog)


def test_the_plan_flown(qgis_app, personal_root, project):
    """Offered by another plugin when a flight is noted from a mission."""
    details = {
        "x": [FlightDetail("Nadir", 1)],
        "y": [FlightDetail("A"), FlightDetail("B")],
    }
    dialog = FlightDialog(Flight.new(), [], details=details)
    try:
        assert dialog.plan_combos["x"].currentText() == "Nadir"
        assert dialog.plan_combos["y"].currentIndex() == 0  # the pilot says
        flight = dialog.apply()
        assert flight.plugins == {"x": {"text": "Nadir", "data": 1}}
    finally:
        destroy(dialog)
    # Edited later, without the plugin: kept, or taken off.
    dialog = FlightDialog(flight.copy(), [])
    try:
        assert dialog.apply().plugins == flight.plugins
        dialog.plan_combos["x"].setCurrentIndex(0)
        assert dialog.apply().plugins == {}
    finally:
        destroy(dialog)

    page = _page(personal_root, project, Drone(name="Mavic"))
    try:
        seen = []
        edit = page._edit
        page._edit = lambda *args: seen.append(page._details) or edit(*args)
        assert page.new_from_mission(flight, details=details) is not None
        assert seen == [details] and page._details == {}
        assert "Plan flown: Nadir" in page.tree.topLevelItem(0).toolTip(0)
    finally:
        page.shutdown()
        destroy(page)


def test_numbers_and_flights_without_duration():
    from qgis.PyQt.QtCore import QLocale

    from Telepilot_FR.core import flight as flight_log
    from Telepilot_FR.gui import messages

    timed = Flight.new("2026-12-21T14:30:00+01:00", "Lattes", duration_min=90)
    untimed = Flight.new("2026-12-22T14:30:00+01:00", "Lattes")

    def shown(*flights):
        return messages.flights_text(flight_log.totals_of(flights))

    assert shown(timed) == "1 flight(s), 1.5 h"
    assert shown(untimed) == "1 flight(s), duration not noted"
    assert shown(timed, untimed) == "2 flight(s), 1.5 h (1 without duration)"
    # The numbers follow the language, as the fields where they are typed.
    before = QLocale()
    try:
        QLocale.setDefault(QLocale("fr_FR"))
        assert f"{messages.number(12.44):.1f} ha" == "12,4 ha"
        assert f"{messages.number(-0.25):+.1f} m" == "-0,2 m"
        assert messages.mass_text(4530) == "4,53 kg"
        assert shown(timed) == "1 flight(s), 1,5 h"
    finally:
        QLocale.setDefault(before)
