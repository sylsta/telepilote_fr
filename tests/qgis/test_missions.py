# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The missions saved, at the top of the Mission tab."""

from dataclasses import replace
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import QDate
from qt_helpers import destroy

from Telepilot_FR.core import checks, exclusion, links, offline, verification
from Telepilot_FR.core import procedures as rules
from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.zone import FlightZone, Takeoff
from Telepilot_FR.gui.mission_bar import ALL, MissionsDialog
from Telepilot_FR.gui.zone_page import ZonePage
from Telepilot_FR.toolbelt import preferences

LON, LAT = 3.8767, 43.6108
TODAY = date.today()


def _iso(days):
    return (TODAY + timedelta(days=days)).isoformat()


def _runner(area, day, _folder, on_done):
    on_done(
        verification.run_area(area, lambda url: b'{"features": []}', None, day)
        if not area.is_point
        else verification.run(
            *area.centre(), lambda url: b'{"features": []}', None, day
        ),
        "",
    )


@pytest.fixture
def world(qgis_app, personal_root, tmp_path, monkeypatch):
    """A Mission tab, its zone and drone, a personal and a team library."""
    project = QgsProject()
    canvas = QgsMapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    x, y = offline.lonlat_to_mercator(LON, LAT)
    canvas.setExtent(QgsRectangle(x - 1000, y - 1000, x + 1000, y + 1000))
    (tmp_path / "team").mkdir()
    team = Library("Team", tmp_path / "team")
    monkeypatch.setattr(
        preferences, "libraries", lambda: [preferences.personal_library(), team]
    )
    preferences.personal_root().mkdir(parents=True, exist_ok=True)
    zone = FlightZone(
        name="Vignes",
        outline=[(LON - 0.002, LAT), (LON + 0.002, LAT), (LON, LAT + 0.002)],
        takeoffs=[Takeoff(LON, LAT, "North")],
    )
    mavic = Drone(name="Mavic", class_mark="C2")
    w = SimpleNamespace(
        project=project, canvas=canvas, zone=zone, mavic=mavic, team=team, flights=[]
    )
    w.pages = []

    def make(zones=(zone,), drones=(mavic,)):
        page = ZonePage(
            project=project,
            canvas=canvas,
            task_manager=False,
            runner=_runner,
            drones=lambda: [(d, None) for d in drones],
            pilots=lambda: [],
            flights=lambda: [(f, None) for f in w.flights],
        )
        page.picker.set_zones(list(zones))
        page.missions._run_dialog = lambda mission, _libs, _default: (
            mission.name,
            mission.notes,
            None,
        )
        page.missions._ask = lambda *_: w.answer
        w.pages.append(page)
        return page

    w.answer = True
    w.make = make
    yield w
    for page in w.pages:
        page.shutdown()
        destroy(page)
    destroy(canvas)
    project.clear()


def _fill(w, page, days=3):
    page.picker.set_zone(w.zone)
    day = TODAY + timedelta(days=days)
    page.header.day_edit.setDate(QDate(day.year, day.month, day.day))
    page.header.drone_combo.setCurrentIndex(1)
    page.header.pilot_combo.setEditText("Alice")


def _names(page):
    combo = page.missions.combo
    return [combo.itemText(i) for i in range(combo.count()) if combo.itemText(i)]


def test_save_and_open_again(world):
    page = world.make()
    bar = page.missions
    assert _names(page) == ["New mission", "All missions…"]
    assert bar.save_button.isEnabled() and not bar.delete_action.isEnabled()
    _fill(world, page)
    path = bar.save()
    name = f"{_iso(3)} – Vignes – Mavic"
    assert path.exists() and bar.current.name == name
    assert _names(page) == ["New mission", name, "All missions…"]
    assert not bar.is_changed() and not bar.save_button.isEnabled()

    # Another session: opened from the list.
    again = world.make()
    assert again.picker.zone() is None
    again.missions.combo.setCurrentIndex(1)
    again.missions._picked()
    assert again.picker.zone() is world.zone
    assert again.header.day().isoformat() == _iso(3)
    assert again.header.drone() is world.mavic
    assert again.header.pilot_name() == "Alice"
    assert again.header.category() == "A2"
    assert not again.missions.is_changed()
    assert "Not checked yet" in again.missions.status_label.text()


def test_the_choices_fold_to_a_few_words(world):
    page = world.make()
    bar, summary = page.missions, page.summary

    def folded():
        assert page.choices_box.isHidden() == page.is_folded() != summary.isHidden()
        assert page.intro_label.isHidden() == page.is_folded()
        return page.is_folded()

    assert not folded()
    _fill(world, page)
    bar.save()
    page.checks.check()
    bar.save()
    assert not folded() and not bar.status_label.isHidden()
    bar.fold_button.click()
    assert folded() and bar.status_label.isHidden()
    text = summary.choices_label.text()
    for part in ("<b>Vignes</b>", "Mavic", "Alice", "Checked on"):
        assert part in text, part
    assert summary.alerts_label.isHidden()

    # What needs a look is told: a change not saved, a paper out of date.
    page.header.pilot_combo.setEditText("Bob")
    assert "Bob" in summary.choices_label.text()
    assert "⚠ Not saved: pilot." in summary.alerts_label.text()
    world.mavic.deadlines = [Deadline("insurance", until="2020-01-01")]
    page.header.update_team()
    page.show_procedures()
    assert "insurance of Mavic is out of date" in summary.alerts_label.text()
    bar.save()

    # A new mission shows its choices; those saved are folded again.
    path = bar.current.path
    world.answer = True
    bar.new()
    assert not folded()
    assert bar.open(path)
    assert folded()
    # A click on the summary unfolds, and is remembered.
    summary.clicked.emit()
    assert not folded() and not bar.status_label.isHidden()
    bar.new()
    bar.open(path)
    assert not folded()


def test_the_name_follows_the_day(world):
    page = world.make()
    _fill(world, page)
    old = page.missions.save()
    page.header.day_edit.setDate(QDate.currentDate().addDays(5))
    assert page.missions.is_changed() and page.missions.save_button.isEnabled()
    new = page.missions.save()
    assert page.missions.current.name == f"{_iso(5)} – Vignes – Mavic"
    assert new != old and not old.exists()


def test_checks_are_kept_but_not_their_results(world):
    page = world.make()
    _fill(world, page)
    page.missions.save()
    assert page.checks.check()
    saved = page.missions.current
    assert saved.last_checks["status"] in checks.SEVERITY
    assert saved.last_checks["day"] == _iso(3)
    assert "Check again before the flight" in page.missions.status_label.text()
    assert not page.missions.is_changed()
    page.checks.sheetSaved.emit("/tmp/sheet.pdf")
    assert page.missions.current.sheet == "/tmp/sheet.pdf"
    # Another place: its checks are not those.
    page.picker.set_point(2.35, 48.85)
    assert "Not checked yet" in page.missions.status_label.text()
    page.missions.save()
    assert page.missions.current.last_checks == {}
    # Another mission: the cards of the first are removed.
    assert page.checks.report is not None
    page.missions.new()
    assert page.checks.report is None and not page.checks.pdf_button.isEnabled()
    assert not page.checks.log_button.isEnabled()


def test_leaving_with_changes(world):
    page = world.make()
    _fill(world, page)
    path = page.missions.save()
    page.header.pilot_combo.setEditText("Bob")
    world.answer = False
    page.missions.combo.setCurrentIndex(0)
    page.missions._picked()
    assert page.missions.current is None
    assert page.missions._find(path)[0].item.pilot == "Alice"
    page.missions.open(path)
    page.header.pilot_combo.setEditText("Bob")
    world.answer = True
    page.missions.combo.setCurrentIndex(0)
    page.missions._picked()
    assert page.missions._find(path)[0].item.pilot == "Bob"


def test_points_and_rectangles(world):
    page = world.make()
    page.picker.set_takeoff(world.zone)
    point = page.missions.save()
    page.missions.new()
    page.picker.set_drawn_extent(
        QgsRectangle(432_000, 5_402_000, 434_000, 5_404_000),
        QgsCoordinateReferenceSystem("EPSG:3857"),
    )
    area = page.missions.save()
    page.missions.open(point)
    assert page.picker.is_point and page.picker.points.point() == (LON, LAT)
    assert page.picker.zone() is world.zone
    assert "Vignes (North)" in page.picker.points.point_label.text()
    page.missions.open(area)
    assert page.picker.choice() == "drawn"
    assert page.picker.box().xmin == pytest.approx(432_000, abs=0.2)


def test_zone_and_drone_of_someone_else(world):
    page = world.make()
    _fill(world, page)
    path = page.missions.save()
    other = world.make(zones=(), drones=())
    assert other.missions.open(path)
    text = other.missions.status_label.text()
    assert "Vignes is not in your libraries" in text
    assert "Mavic is not in your libraries" in text
    assert other.picker.box() is not None  # the rectangle kept
    # Saving something else keeps them.
    other.header.pilot_combo.setEditText("Bob")
    other.missions.save()
    saved = other.missions.current
    assert saved.pilot == "Bob" and saved.drone_id == world.mavic.id
    assert saved.place.zone_id == world.zone.id
    assert "Mavic is not in your libraries" in other.missions.status_label.text()


def test_flown_and_past_missions_leave_the_list(world):
    page = world.make()
    _fill(world, page)
    page.missions.save()
    world.flights.append(SimpleNamespace(mission_id=page.missions.mission_id()))
    page.missions.new()
    page.missions.refresh()
    assert _names(page) == ["New mission", "All missions…"]
    dialog = MissionsDialog(
        page.missions._entries, page.missions._flown, TODAY, lambda *_: True
    )
    try:
        row = dialog.tree.topLevelItem(0)
        assert dialog.tree.topLevelItemCount() == 1 and row.text(6) == "1"
        dialog.period_combo.setCurrentIndex(
            dialog.period_combo.findData(MissionsDialog.PAST)
        )
        assert row.isHidden()
        dialog.period_combo.setCurrentIndex(0)
        for text in ("alice", row.text(2)[:4]):  # the pilot, the place
            assert text
            dialog.search_edit.setText(text)
            assert not row.isHidden()
        dialog.tree.setCurrentItem(row)
        dialog.open_selected()
        assert page.missions.open(dialog.chosen)
    finally:
        destroy(dialog)


def test_missions_of_the_last_days_are_to_debrief(world):
    """The day after the flight: still in the list, and noted without making
    the checks again."""
    page = world.make()
    bar = page.missions
    page.picker.set_zone(world.zone)
    page.checks.check()
    paths = {}
    for days in (1, 7, 8):
        page.header.set_choices(
            TODAY - timedelta(days=days), "A3", world.mavic.id, "Alice"
        )
        if days == 1:
            page.checks.check()
        paths[days] = bar.save()
        bar.new()
    names = _names(page)
    assert len(names) == 4 and all(n.endswith("(to debrief)") for n in names[1:3])
    assert str(TODAY - timedelta(days=1)) in names[1]

    # A computer started again: no check shown.
    page = world.make()
    bar = page.missions
    logged = []
    page.checks.logFlightRequested.connect(lambda *args: logged.append(args))
    assert not page.checks.log_button.isEnabled()
    bar.open(paths[1])
    assert "Its day is over" in bar.status_label.text()
    assert page.checks.log_button.isEnabled() and page.checks.report is None
    page.checks.log_button.click()
    assert logged == [(None, world.mavic, "")]
    flight = page.debrief()
    assert flight.start[:10] == str(TODAY - timedelta(days=1))
    assert flight.zone_id == world.zone.id and flight.place == "Vignes"
    assert flight.pilot == "Alice" and flight.drone_id == world.mavic.id
    assert flight.area and flight.lon is not None
    assert flight.checks_status and flight.checks_date
    # Elsewhere in the end: the checks of the mission are not its own.
    page.picker.set_point(LON + 1, LAT)
    flight = page.debrief()
    assert flight.checks_status == "" and flight.area is None
    assert flight.lon == pytest.approx(LON + 1) and flight.zone_id == ""

    # Noted: no longer to debrief.
    bar._leave = lambda: True
    world.flights.append(SimpleNamespace(mission_id=bar.mission_id()))
    bar.new()
    bar.refresh()
    assert len(_names(page)) == 3
    dialog = MissionsDialog(bar._entries, bar._flown, TODAY, lambda *_: True)
    try:
        dialog.period_combo.setCurrentIndex(
            dialog.period_combo.findData(MissionsDialog.DEBRIEF)
        )
        rows = [dialog.tree.topLevelItem(i) for i in range(3)]
        assert [r.isHidden() for r in rows].count(False) == 2
    finally:
        destroy(dialog)


def test_texts_in_words_and_in_the_format_of_the_language(world, monkeypatch):
    from Telepilot_FR.gui import messages

    monkeypatch.setattr(messages, "date_format", lambda: "dd/MM/yyyy")
    page = world.make()
    bar = page.missions
    page.picker.set_zone(world.zone)
    page.header.day_edit.setDate(QDate(2030, 4, 1))
    bar.save()
    page.checks.check()
    text = bar.status_label.text()
    status = bar.current.last_checks["status"]
    assert f"for 01/04/2030: {messages.status_text(status)}." in text
    assert f"Checked on {TODAY:%d/%m/%Y}" in text
    # The name keeps the ISO date; whole in the tooltip, with its library.
    assert bar.current.name.startswith("2030-04-01")
    assert bar.combo.toolTip().startswith(f"{bar.current.name}\nPersonal library")
    bar.new()
    assert bar.combo.toolTip().startswith("The missions to come")
    # Days of the files, and time stamps in local time.
    assert messages.day_text("2026-12-22") == "22/12/2026"
    assert messages.day_text(None) == "" and messages.day_text("soon") == "soon"
    assert messages.local_time("2026-12-22T10:00:00+00:00").startswith("22/12/2026 ")


def test_a_copy_not_saved_is_not_lost(world):
    page = world.make()
    bar = page.missions
    asked = []
    bar._ask = lambda title, text: asked.append(text) or world.answer
    page.picker.set_zone(world.zone)
    assert bar.save_data("other", {"plan": 1})
    path = bar.current.path
    bar.duplicate()
    assert asked == [] and "choose its day" in bar.status_label.text()
    page.header.day_edit.setDate(QDate.currentDate().addDays(5))
    assert "choose its day" in bar.status_label.text()
    # Another plugin keeps something else, then the user cancels.
    dialog, bar._run_dialog = bar._run_dialog, lambda *_: None
    assert not bar.save_data("other", {"plan": 2})
    assert bar.plugin_data() == {"other": {"plan": 1}}
    # Another mission chosen: asked; the name not given: it stays.
    bar.combo.setCurrentIndex(bar.combo.findData(str(path)))
    bar._picked()
    assert len(asked) == 1 and "Save the copy of" in asked[0]
    assert bar.current is None and bar.plugin_data() == {"other": {"plan": 1}}
    bar._run_dialog = dialog
    bar.combo.setCurrentIndex(bar.combo.findData(str(path)))
    bar._picked()
    assert bar.current.path == path and bar.count() == 2
    # Refused: the other mission is opened, nothing more is asked.
    bar.duplicate()
    world.answer = False
    bar.combo.setCurrentIndex(0)
    bar._picked()
    assert len(asked) == 3 and bar.plugin_data() == {}
    bar._picked()
    assert len(asked) == 3


def test_duplicate_copy_delete(world):
    page = world.make()
    _fill(world, page)
    path = page.missions.save()
    page.missions._choose_library = lambda libraries: libraries[0]
    copied = page.missions.copy_to_library()
    assert copied.parent == world.team.missions_dir
    page.missions.duplicate()
    assert page.missions.current is None and page.picker.zone() is world.zone
    assert "choose its day" in page.missions.status_label.text()
    page.missions.open(path)
    assert page.missions.delete()
    assert not path.exists() and page.missions.current is None
    assert page.picker.zone() is world.zone  # the choices stay


def test_changed_by_a_colleague(world):
    page = world.make()
    _fill(world, page)
    path = page.missions.save()
    store = preferences.personal_library().mission_store()
    theirs = store.load(path)
    theirs.touch("Bob")
    theirs.notes = "Wind"
    store.save(theirs)
    page.missions.refresh()
    assert "changed by Bob" in page.missions.status_label.text()
    page.header.pilot_combo.setEditText("Carol")
    world.answer = False
    assert page.missions.save() is None
    assert store.load(path).notes == "Wind"


def test_procedures_of_the_zone(world):
    world.zone.add_procedure(rules.ZICAD, "Prison")
    page = world.make()
    _fill(world, page)
    assert "Prison" in page.procedures_label.text()
    asked = []
    page.proceduresRequested.connect(asked.append)
    page.procedures_label.linkActivated.emit("procedures")
    assert asked == [world.zone]
    page.picker.set_drawn_extent(
        QgsRectangle(432_000, 5_402_000, 434_000, 5_404_000),
        QgsCoordinateReferenceSystem("EPSG:3857"),
    )
    assert page.procedures_label.isHidden()


def test_all_missions_entry_opens_the_window(world):
    page = world.make()
    shown = []
    page.missions.show_all = lambda: shown.append(True)
    page.missions.combo.setCurrentIndex(page.missions.combo.findData(ALL))
    page.missions._picked()
    assert shown and page.missions.combo.currentIndex() == 0


def test_action_of_another_plugin(world, monkeypatch):
    from Telepilot_FR import api

    page = world.make()
    monkeypatch.setattr(api, "_plugin", SimpleNamespace(zone_page=page))
    assert not page.actions_row.isVisibleTo(page)
    received = []
    api.register_mission_action(
        "fpp.prepare",
        "Prepare",
        received.append,
        enabled=lambda c: bool(c.outline),
        note=lambda c: f"plan {c.data}" if c.data else "",
    )
    api.register_mission_action("fpp.open", "Open", received.append)
    try:
        ((button, note, _actions),) = page.actions_row.rows
        assert page.actions_row.isVisibleTo(page) and button.text() == "Prepare"
        page.picker.set_point(2.35, 48.85)
        assert not page.actions_row.run(_actions[0])  # no area
        assert api.current_mission().point == (2.35, 48.85)
        _fill(world, page)
        world.zone.max_height_m = 80
        button.click()
        (context,) = received
        assert context.zone is world.zone and context.drone is world.mavic
        assert len(context.outline) == 3 and context.outline[0] == pytest.approx(
            world.zone.outline[0]
        )
        assert (context.height_limit_m, context.pilot) == (80, "Alice")
        assert context.mission_id == "" and context.data is None
        page.actions_row._fill(button.menu(), _actions)
        assert [a.text() for a in button.menu().actions()] == ["Prepare", "Open"]

        # Kept in the mission, which is saved for that.
        assert api.save_mission_data("fpp", {"plan": 1})
        assert api.current_mission("fpp").data == {"plan": 1}
        assert note.text() == "plan {'plan': 1}"
        path = page.missions.current.path
        page.missions.new()
        assert note.text() == ""
        page.missions.open(path)
        assert note.text() == "plan {'plan': 1}"
        assert api.save_mission_data("fpp", None)
        assert page.missions.current.plugins == {}
    finally:
        api.unregister_mission_action("fpp.prepare")
        api.unregister_mission_action("fpp.open")
    assert page.actions_row.rows == [] and not page.actions_row.isVisibleTo(page)


def test_a_line_as_place(world):
    """A corridor: drawn or taken from selected objects, checked as a band,
    saved with the mission."""
    from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer

    from Telepilot_FR.gui.area_picker import EXTENT_LINE

    page = world.make()
    picker = page.picker
    assert not picker.use_selected_line()  # nothing selected
    layer = QgsVectorLayer("LineString?crs=EPSG:4326", "Roads", "memory")
    parts = [
        [(LON, LAT), (LON + 0.002, LAT)],
        [(LON + 0.004, LAT + 0.001), (LON + 0.002, LAT)],  # the other way round
        [(LON + 1, LAT), (LON + 1.1, LAT)],
    ]
    features = []
    for part in parts:
        feature = QgsFeature()
        feature.setGeometry(
            QgsGeometry.fromPolylineXY([QgsPointXY(x, y) for x, y in part])
        )
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    world.project.addMapLayer(layer)
    layer.selectAll()
    assert not picker.use_selected_line()  # two lines apart
    ids = sorted(f.id() for f in layer.getFeatures())
    layer.selectByIds(ids[:2])
    assert picker.use_selected_line() and picker.choice() == EXTENT_LINE
    line = picker.line()
    assert len(line) == 3 and line[1] == pytest.approx((LON + 0.002, LAT))

    # The band, 20 m on each side, is what is checked.
    area = page.checks.target_area()
    assert area.is_polygon
    _width, height = area.sides_m()
    assert height == pytest.approx(111 + 40, abs=2)  # 0.001° and twice 20 m
    context = page.mission_context()
    assert context.line == line and context.half_width_m == 20
    assert len(context.outline) > 4 and context.point is None
    picker.width_spin.setValue(50)
    assert page.checks.target_area().sides_m()[1] == pytest.approx(211, abs=2)

    # Saved, then opened again.
    bar = page.missions
    path = bar.save()
    assert not bar.is_changed()
    picker.width_spin.setValue(30)
    assert bar.is_changed()
    bar._ask = lambda *_: False
    bar.new()
    picker.set_point(LON, LAT)
    assert picker.line() == () and page.mission_context().line == ()
    assert bar.open(path)
    assert picker.width_spin.value() == 50 and len(picker.line()) == 3
    assert not bar.is_changed()


def test_a_line_drawn_on_the_map(world):
    from qgis.core import QgsPointXY

    picker = world.make().picker
    picker.combo.setCurrentIndex(picker.combo.findData("line"))
    assert picker.box() is None and not picker.line_row.isHidden()
    picker.start_drawing()
    tool = world.canvas.mapTool()
    x, y = offline.lonlat_to_mercator(LON, LAT)
    tool.add(QgsPointXY(x, y))
    assert not tool.finish()  # one vertex is no line
    tool.add(QgsPointXY(x + 100, y))
    assert tool.finish()
    assert len(picker.line()) == 2 and world.canvas.mapTool() is not tool
    assert picker.box() is not None


def test_a_copy_keeps_the_data_of_other_plugins(world):
    page = world.make()
    bar = page.missions
    page.picker.set_zone(world.zone)
    assert bar.save_data("other", {"plan": 1})
    first = bar.current.path
    bar.duplicate()
    assert bar.current is None and page.mission_context().all_data == {
        "other": {"plan": 1}
    }
    page.header.day_edit.setDate(QDate.currentDate().addDays(9))
    second = bar.save()
    assert second != first and bar.current.plugins == {"other": {"plan": 1}}
    bar.new()
    assert bar.plugin_data() == {}


def test_fly_again(world):
    """From the flight log: a copy of the mission, or the flight itself."""
    from Telepilot_FR.core.flight import Flight

    page = world.make()
    bar = page.missions
    page.picker.set_zone(world.zone)
    page.header.set_choices(date(2026, 1, 5), "A3", world.mavic.id, "Alice")
    bar.save_data("other", {"plan": 1})
    mission = bar.current.id
    bar.new()
    page.picker.set_point(LON + 1, LAT)
    assert page.repeat_flight(Flight(name="f", mission_id=mission)) == []
    assert page.picker.zone().id == world.zone.id and not page.picker.is_point
    assert page.header.day() == TODAY and page.header.category() == "A3"
    assert page.header.pilot_name() == "Alice" and bar.current is None
    assert bar.plugin_data() == {"other": {"plan": 1}}

    # Without its mission: its place, drone and pilot.
    flight = Flight(name="g", lon=LON, lat=LAT, pilot="Bob", mission_id="gone")
    assert page.repeat_flight(flight) == []
    assert page.picker.is_point and page.header.pilot_name() == "Bob"
    assert bar.plugin_data() == {} and page.header.drone() is None
    flight = Flight(name="h", drone_id="gone", drone_name="Old")
    missing = page.repeat_flight(flight)
    assert len(missing) == 2 and "Old" in missing[0] and "place" in missing[1]


def _limited(report, height):
    """``report`` with a drone restriction of ``height`` metres."""
    finding = checks.Finding(checks.LIMITED, facts={"ground_height_m": height})
    results = tuple(
        replace(r, finding=finding) if r.check == verification.RESTRICTIONS else r
        for r in report.results
    )
    return replace(report, results=results)


def test_results_of_another_place_are_not_used(world):
    """The checks of a place stay readable, greyed, but nothing takes them for
    those of the place chosen since."""
    other = FlightZone(name="Lake", outline=[(4.0, 43.0), (4.1, 43.0), (4.1, 43.1)])
    page = world.make(zones=(world.zone, other))
    page_checks = page.checks
    page.picker.set_zone(world.zone)
    assert page_checks.check()
    page_checks.show_report(_limited(page_checks.report, 30.0))
    assert page_checks.stale_label.isHidden() and page_checks.pdf_button.isEnabled()
    assert page.mission_context().height_limit_m == 30

    page.picker.set_zone(other)
    assert page_checks.is_stale() and page_checks.current_report() is None
    assert "another place (Vignes)" in page_checks.stale_label.text()
    assert not page_checks.stale_label.isHidden() and page_checks.cards
    assert not page_checks.pdf_button.isEnabled()
    assert page_checks.export_pdf("never.pdf") is None
    assert page.mission_context().height_limit_m == 120  # not the 30 m of Vignes
    # Another drone draws the cards again: still those of another place.
    page.header.drone_combo.setCurrentIndex(1)
    assert not page_checks.pdf_button.isEnabled()

    # Back to the place checked: used again, without asking.
    page.picker.set_zone(world.zone)
    assert page_checks.stale_label.isHidden() and page_checks.pdf_button.isEnabled()
    assert page.mission_context().height_limit_m == 30
    # The outline edited since is another place too.
    moved = world.zone.copy()
    moved.outline = [(x + 0.001, y) for x, y in moved.outline]
    page.picker.set_zones([moved, other])
    assert page_checks.is_stale()
    # Another mission: nothing left.
    page_checks.reset()
    assert page_checks.stale_label.isHidden() and not page_checks.cards


def test_place_changed_while_the_services_answer(world):
    """The answer is the one of the place asked, not of the mission open."""
    page = world.make()
    waiting = []
    page.checks._runner = lambda *args: waiting.append(args)
    page.picker.set_zone(world.zone)
    page.missions.save()
    done = []
    page.checks.checksDone.connect(done.append)
    page.checks.check()
    page.picker.set_point(LON + 1, LAT)
    area, day, folder, on_done = waiting[0]
    _runner(area, day, folder, on_done)
    assert page.checks.is_stale() and done == []
    assert page.missions.current.last_checks == {}


def test_checks_without_network_replace_nothing(world):
    """In the field: the last result stays with the mission and the zone."""

    def offline_runner(area, day, _folder, on_done):
        def fail(_url):
            raise OSError("no network")

        on_done(verification.run_area(area, fail, None, day), "")

    page = world.make()
    zones = []
    page.checks.zoneChecked.connect(lambda *args: zones.append(args))
    page.picker.set_zone(world.zone)
    page.missions.save()
    page.checks._runner = offline_runner
    page.checks.check()  # never checked before: shown, not kept
    assert page.checks.report.unanswered and page.checks.cards
    assert "No service answered" in page.checks.status_label.text()
    assert page.missions.current.last_checks == {} and zones == []

    page.checks._runner = _runner
    page.checks.check()
    kept = dict(page.missions.current.last_checks)
    report = page.checks.report
    assert kept and len(zones) == 1 and not report.unanswered
    page.checks._runner = offline_runner
    page.checks.check()
    assert page.checks.report is report  # those shown say more
    assert "the checks shown are those made at" in page.checks.status_label.text()
    assert page.missions.current.last_checks == kept and len(zones) == 1
    assert page.checks.check_button.isEnabled()


def test_the_profile_follows_the_limits_of_the_place(world):
    from Telepilot_FR.core import profile

    page = world.make()
    zone = world.zone.copy()
    zone.max_height_m = 50
    page.picker.set_zones([zone])
    page.picker.set_zone(zone)
    samples = [
        profile.Sample(0.0, LON, LAT, 60.0),
        profile.Sample(80.0, LON + 0.001, LAT, 60.0),
    ]
    page.profile.show_profile(profile.Profile(samples, [10.0, 10.0]))
    assert page.profile.limit.height_m == 50
    page.picker.set_point(LON + 1, LAT)
    assert page.profile.limit.height_m == 120 and page.profile.fit is None


def test_names_are_never_read_as_html(world):
    """Names come from colleagues: shown as typed."""
    from Telepilot_FR.gui import style
    from Telepilot_FR.toolbelt.log_handler import bar_text

    name = "<b>A & B</b>"
    zone = world.zone.copy()
    zone.name = name
    page = world.make(zones=[zone])
    page.picker.set_point(LON, LAT, zone, "x")
    label = page.picker.points.point_label
    plain = style.plain_label().textFormat()
    assert name in label.text() and label.textFormat() == plain
    page.missions.save()
    page.missions.current.notes = name
    page.missions.update_state()
    for tip in (page.missions.combo.toolTip(), page.missions.status_label.toolTip()):
        assert "&lt;b&gt;A &amp; B&lt;/b&gt;" in tip and "<b>" not in tip
    assert style.tooltip("A & B") == "A & B"  # no tag: plain for Qt
    assert style.menu_text(name) == "<b>A && B</b>"
    assert bar_text(f"{name}\nline 2") == "&lt;b&gt;A &amp; B&lt;/b&gt;<br>line 2"


def test_a_new_mission_is_for_today(world):
    page = world.make()
    page.picker.set_point(LON, LAT)
    page.header.day_edit.setDate(QDate.currentDate().addDays(30))
    assert page.missions.save()
    combo = page.missions.combo
    combo.setCurrentIndex(0)  # "New mission", as picked by the user
    page.missions._picked()
    assert page.missions.current is None
    assert page.header.day_edit.date() == QDate.currentDate()


def _flypath(world, monkeypatch, lon=LON, name="Vineyard"):
    """What FlyPath shows: a mission of two waypoints, and its name."""
    from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer

    from Telepilot_FR.core import flypath

    monkeypatch.setattr(flypath, "mission_name", lambda *_: name)
    world.project.removeAllMapLayers()
    world.project.layerTreeRoot().removeAllChildren()
    group = world.project.layerTreeRoot().addGroup("FlyPath")
    group.setCustomProperty("flypath_group", True)
    layer = QgsVectorLayer("Point?crs=EPSG:4326", "Waypoints", "memory")
    features = []
    for x, y in ((lon, LAT), (lon + 0.002, LAT + 0.002)):
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    layer.updateExtents()
    world.project.addMapLayer(layer, False)
    group.addLayer(layer)


def _choose(page, choice):
    page.picker.combo.setCurrentIndex(page.picker.combo.findData(choice))


def test_a_flypath_mission_is_kept_with_its_name(world, monkeypatch):
    page = world.make()
    _flypath(world, monkeypatch)
    _choose(page, "flypath")
    path = page.missions.save()
    place = page.missions.current.place
    assert (place.source, place.name) == ("flypath", "Vineyard")
    assert "Vineyard" in page.missions.current.name
    assert not page.missions.save_button.isEnabled()

    # Still shown: chosen again. No longer shown: its rectangle, and whose.
    page.missions.new()
    assert page.missions.open(path) and page.picker.choice() == "flypath"
    world.project.removeAllMapLayers()
    page.missions.new()
    assert page.missions.open(path) and page.picker.choice() == "drawn"
    assert page.picker.flypath_label.text() == "from FlyPath: Vineyard"
    assert not page.missions.is_changed()
    page.header.pilot_combo.setEditText("Bob")
    page.missions.save()
    assert page.missions.current.place == place


def test_a_flypath_mission_moved_can_be_saved(world, monkeypatch):
    page = world.make()
    _flypath(world, monkeypatch)
    _choose(page, "flypath")
    page.missions.save()
    before = page.missions.current.place
    _flypath(world, monkeypatch, lon=LON + 0.1)
    page.picker._flypath_layers_changed()  # after its delay
    assert page.missions.save_button.isEnabled()
    assert "Not saved: place." in page.missions.status_label.text()
    page.missions.save()
    assert page.missions.current.place.box != before.box


def test_a_saved_place_is_never_erased(world, monkeypatch):
    page = world.make()
    _flypath(world, monkeypatch)
    _choose(page, "flypath")
    page.missions.save()
    place = page.missions.current.place
    world.project.removeAllMapLayers()
    page.picker._flypath_layers_changed()
    assert not page.missions.is_changed()
    assert "keeps the one saved" in page.missions.status_label.text()
    page.header.pilot_combo.setEditText("Bob")
    page.missions.save()
    assert page.missions.current.place == place


def test_a_mission_without_place_opens_without_place(world):
    page = world.make()
    path = page.missions.save()
    assert page.missions.current.place is None
    page.missions.new()
    page.picker.set_point(LON, LAT)
    assert page.missions.open(path)
    assert page.picker.box() is None and not page.picker.is_point


def test_the_map_view_is_said_when_opened_again(world):
    page = world.make()
    _choose(page, "map")
    path = page.missions.save()
    page.missions.new()
    assert page.missions.open(path)
    assert page.picker.flypath_label.text() == "from the map view"
    assert not page.missions.is_changed()


def test_the_dialog_shows_what_is_kept(world):
    from Telepilot_FR.core.mission import Mission
    from Telepilot_FR.gui.mission_bar import MissionDialog

    dialog = MissionDialog(Mission(name="x", day=_iso(0)))
    assert "Place: none" in dialog.summary_label.text()
    destroy(dialog)


def test_another_mission_clears_the_profile(world):
    page = world.make()
    profile = page.profile
    cleared = []
    profile.chart.set_profile = lambda value, *_: cleared.append(value)
    profile.summary_label.setText("Flight path of 200 m.")
    page.missions.new()
    assert profile.profile is None and cleared == [None]
    assert profile.summary_label.text() == ""
    # A profile asked for the mission left is not shown.
    profile._busy = True
    profile._received(object(), "", profile._generation - 1)
    assert profile.profile is None and not profile._busy


def test_a_plan_kept_in_a_new_mission_is_named_as_in_flypath(world, monkeypatch):
    from Telepilot_FR.core import flypath

    page = world.make()
    monkeypatch.setattr(flypath, "mission_name", lambda *_: "North vineyard")
    assert page.missions.save_data("plugin", {"a": 1})
    assert page.missions.current.name == "North vineyard"
    # A name made by Télépilote FR, maybe of another day: made again.
    page.missions.new()
    monkeypatch.setattr(flypath, "mission_name", lambda *_: "2020-01-01 – Mavic")
    assert page.missions.save_data("plugin", {"a": 1})
    assert page.missions.current.name.startswith(_iso(0))


def test_the_copies_of_a_colleague_are_found(world):
    """A mission points at the cards of someone's personal library: the copies
    in the team library are used, and the file keeps what it points at."""
    w = world
    page = w.make()
    _fill(w, page)
    page.header.category_combo.setCurrentIndex(1)
    path = page.missions.save()
    # A colleague has the copies only.
    zone, mavic = links.library_copy(w.zone), links.library_copy(w.mavic)
    theirs = w.make(zones=[zone], drones=[mavic])
    assert theirs.missions.open(path)
    assert theirs.missions._missing == []
    assert theirs.picker.zone() is zone and theirs.header.drone() is mavic
    assert not theirs.missions.is_changed()
    context = theirs.mission_context()
    assert context.zone_ids == {zone.id, w.zone.id}
    assert context.drone_ids == {mavic.id, w.mavic.id}
    # The day is changed: the links are still those of the file.
    theirs.header.day_edit.setDate(theirs.header.day_edit.date().addDays(1))
    theirs.missions.save()
    saved = theirs.missions.current
    assert (saved.place.zone_id, saved.drone_id) == (w.zone.id, w.mavic.id)
    # Listed under the copy of the zone too.
    assert [m.id for m in theirs.missions.of_zone(links.ids_of(zone))] == [saved.id]


def test_a_copy_of_the_drone_is_not_another_drone(world):
    """The perimeter was computed with the card of the personal library."""
    w = world
    mavic = links.library_copy(w.mavic)
    w.zone.exclusion = exclusion.plan("A2", w.mavic, 50.0)
    page = w.make(drones=[mavic, Drone(name="Mini", class_mark="C0")])
    page.picker.set_zone(w.zone)
    assert page.header.drone() is mavic  # the one of the perimeter
    assert not any("the drone" in line for line in page.exclusion_lines(w.zone))
    page.header.choose_drone(
        next(d.id for d in page.header._drone_by_id.values() if d.name == "Mini")
    )
    assert any("the drone" in line for line in page.exclusion_lines(w.zone))


def test_the_pdf_sheet_is_kept_with_the_mission(world, tmp_path):
    """Saved anywhere on the computer, it is copied next to the mission file:
    the team has it, and it follows the mission."""
    page = world.make()
    bar = page.missions
    _fill(world, page)
    path = bar.save()
    assert page.checks.check()
    assert not bar.sheet_action.isVisible()
    mine = tmp_path / "sheet.pdf"
    mine.write_bytes(b"%PDF one")
    page.checks.sheetSaved.emit(str(mine))
    kept = path.with_suffix(".pdf")
    assert kept.read_bytes() == b"%PDF one" and bar.kept_sheet() == kept
    assert bar.sheet_action.isVisible() and not bar.is_changed()
    assert "kept with the mission" in bar.status_label.text()
    opened = []
    bar._open_file = opened.append
    bar.sheet_action.trigger()
    assert opened == [str(kept)]

    # On another computer, the flight noted takes the copy.
    mine.unlink()
    assert bar.debrief_data()[1] == str(kept)

    # Checked again without a new sheet: the earlier one stays.
    assert page.checks.check()
    assert bar.current.sheet == "" and kept.is_file()
    assert bar.debrief_data()[1] == ""

    # Another day, another name: it follows. So does a copy for the team.
    page.header.day_edit.setDate(QDate.currentDate().addDays(8))
    renamed = bar.save()
    assert renamed != path and renamed.with_suffix(".pdf").is_file()
    bar._choose_library = lambda libraries: libraries[0]
    assert bar.copy_to_library().with_suffix(".pdf").is_file()

    # Another place: it is not the sheet of this one.
    page.picker.set_point(2.35, 48.85)
    bar.save()
    assert not bar.current.sheet_kept and not renamed.with_suffix(".pdf").exists()


def test_files_of_another_plugin(world, tmp_path, monkeypatch):
    from Telepilot_FR import api

    page = world.make()
    bar = page.missions
    monkeypatch.setattr(api, "_plugin", SimpleNamespace(zone_page=page))
    _fill(world, page)
    source = tmp_path / "mission.kmz"
    source.write_bytes(b"route")
    with pytest.raises(ValueError):
        api.save_mission_data("fpp", {}, {"../x.kmz": source})
    assert api.current_mission().file("_nadir.kmz") is None
    assert api.save_mission_data("fpp", {"plan": 1}, {"_nadir.kmz": source})
    first = bar.current.path
    kept = api.current_mission().file("_nadir.kmz")
    assert kept == first.parent / f"{first.stem}_nadir.kmz"
    assert kept.read_bytes() == b"route" and not bar.is_changed()

    # Duplicated for another day: with its files.
    bar.duplicate()
    assert api.current_mission().file("_nadir.kmz") is None
    page.header.day_edit.setDate(QDate.currentDate().addDays(9))
    second = bar.save()
    assert second != first and api.current_mission().file("_nadir.kmz").is_file()
    assert kept.is_file()

    asked = []
    bar._ask = lambda _title, text: asked.append(text) or True
    assert api.save_mission_data("fpp", {"plan": 2}, {"_nadir.kmz": None})
    assert not api.current_mission().file("_nadir.kmz").exists()
    bar.open(first)
    assert bar.delete() and "files kept with it" in asked[-1]
    assert not kept.exists()


def test_checks_of_a_zone_redrawn_since(world):
    page = world.make()
    bar = page.missions
    _fill(world, page)
    page.checks.check()
    assert bar.save() and bar.current.last_checks
    larger = world.zone.copy()
    larger.redraw([(LON - 0.01, LAT), (LON + 0.01, LAT), (LON, LAT + 0.01)])
    page.picker.set_zones([larger])
    assert "outline of the flight zone changed" in bar.status_label.text()
    page.header.pilot_combo.setEditText("Bob")
    assert bar.save() and bar.current.last_checks == {}
    assert "Not checked yet" in bar.status_label.text()
