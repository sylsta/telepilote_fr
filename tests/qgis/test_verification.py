# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Verification page, without network: the services are canned."""

import json
import re
from datetime import date

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import QDate
from qgis.PyQt.QtWidgets import QMenu
from qt_helpers import destroy

from Telepilot_FR.__about__ import (
    __author__,
    __uri_author__,
    __uri_documentation__,
    __uri_laboratory__,
    __uri_plugins__,
)
from Telepilot_FR.core import checks, offline, verification
from Telepilot_FR.gui import check_sheet, verification_page
from Telepilot_FR.gui.verification_page import CARD_ORDER, VerificationPage

LON, LAT = 3.8767, 43.6108
X, Y = offline.lonlat_to_mercator(LON, LAT)
K = 1 / verification.ground_scale(LAT)


def _square(cx, cy, half):
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [cx - half, cy - half],
                [cx + half, cy - half],
                [cx + half, cy + half],
                [cx - half, cy + half],
                [cx - half, cy - half],
            ]
        ],
    }


def _collection(*items):
    return json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": p, "geometry": g} for p, g in items
            ],
        }
    ).encode()


ANSWERS = {
    verification.ZICAD_TYPE: _collection(
        (
            {"site": "Prison", "comm": "X", "dateeffet": "26-06-2024"},
            _square(X, Y, 5 * K),
        )
    ),
    "patrinat_pn2:pn": _collection(
        (
            {
                "nom_site": "Cévennes",
                "id_mnhn": "FR3300004",
                "url_fiche": "https://inpn.mnhn.fr/espace/protege/FR3300004",
            },
            _square(X, Y, 5 * K),
        )
    ),
    verification.RESIDENTIAL_TYPE: _collection(
        ({"toponyme": "Hameau"}, _square(X + 110 * K, Y, 10 * K))
    ),
    verification.FOREST_TYPE: _collection(
        (
            {"iidtn_frt": "F1", "llib_frt": "Forêt domaniale X", "cdom_frt": "OUI"},
            _square(X, Y, 5 * K),
        )
    ),
    "basesrtk": _collection(
        (
            {"mp": "MTP", "ping": "active"},
            {"type": "Point", "coordinates": [LON + 0.1, LAT]},
        )
    ),
}


def fetch(url):
    for name, answer in ANSWERS.items():
        if f"={name.replace(':', '%3A')}&" in url or f"={name}&" in url:
            return answer
    return _collection()


class SyncRunner:
    """Runs the checks at once, in the main thread."""

    def __init__(self, fail=""):
        self.calls = []
        self.fail = fail

    def __call__(self, area, day, folder, on_done):
        lon, lat = area.centre()
        self.calls.append((lon, lat, day, folder, area))
        if self.fail:
            on_done(None, self.fail)
        elif area.is_point:
            on_done(verification.run(lon, lat, fetch, folder, day), "")
        else:
            on_done(verification.run_area(area, fetch, folder, day), "")


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


@pytest.fixture
def canvas():
    canvas = QgsMapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    canvas.setExtent(QgsRectangle(X - 1000, Y - 1000, X + 1000, Y + 1000))
    yield canvas
    destroy(canvas)


def _cards(page):
    return {card.check: card for card in page.cards}


def test_check_at_the_map_centre(qgis_app, personal_root, project, canvas):
    runner = SyncRunner()
    page = VerificationPage(project=project, canvas=canvas, runner=runner)
    try:
        page.day_edit.setDate(QDate(2026, 12, 21))
        assert page.check()
        lon, lat, day, _folder, _area = runner.calls[0]
        assert lon == pytest.approx(LON, abs=1e-6) and lat == pytest.approx(
            LAT, abs=1e-6
        )
        assert day == date(2026, 12, 21)
        by_check = _cards(page)
        assert set(by_check) == set(verification.ORDER)
        # The most serious first, the sun last.
        order = [CARD_ORDER.index(card.status) for card in page.cards[:-1]]
        assert order == sorted(order)
        assert page.cards[0].check == "zicad"
        assert page.cards[-1].check == "sun"
        assert page.summary_label.text().startswith("⛔ 1 · ⚠ 1")
        # Forbidden and limited: marked, unfolded.
        assert by_check["zicad"].title_label.text().startswith("⛔")
        assert by_check["zicad"].details[0][0].startswith("Prison")
        assert by_check["residential"].title_label.text().startswith("⚠")
        assert "100 m" in by_check["residential"].summary_label.text()
        # Nothing found: never a tick, folded.
        assert by_check["restrictions"].title_label.text().startswith("○")
        assert by_check["restrictions"].details == []
        # No SIA data imported: unknown, with the way to get them.
        assert by_check["sia"].title_label.text().startswith("?")
        assert "import the file" in by_check["sia"].summary_label.text()
        # The INPN page of the park, opened on a double click.
        text, link = by_check["protected"].details[0]
        assert "Cévennes" in text
        assert link.startswith("https://inpn.mnhn.fr/")
        label = by_check["protected"].detail_labels[0]
        assert label.openExternalLinks() and 'href="https://inpn' in label.text()
        assert "MTP" in by_check["centipede"].summary_label.text()
        # A forest of the State.
        assert "1 public forest" in by_check["forest"].summary_label.text()
        assert by_check["forest"].details[0][0] == "Forêt domaniale X (State forest)"
        assert by_check["sun"].title_label.text().startswith("☀")
        # The source of each row in its tooltip.
        assert "UAS.OPEN.040" in by_check["residential"].toolTip()
        for card in page.cards:
            assert "allowed" not in card.summary_label.text().lower()
    finally:
        page.shutdown()
        destroy(page)


def test_failure_and_points(qgis_app, personal_root, project, canvas):
    runner = SyncRunner(fail="boom")
    page = VerificationPage(project=project, canvas=canvas, runner=runner)
    try:
        page.set_point(2.35, 48.85)
        assert page.check()
        assert runner.calls[0][:2] == pytest.approx((2.35, 48.85))
        assert "boom" in page.status_label.text()
        assert page.check_button.isEnabled()
        assert page.cards == []
        assert not page.summary_label.isVisibleTo(page)
        # No FlyPath mission: said, the point stays.
        assert not page.picker.use_flypath()
        assert "FlyPath" in page.status_label.text()
        assert page.point() == (2.35, 48.85)
    finally:
        page.shutdown()
        destroy(page)


def test_unknown_service_is_said(qgis_app, personal_root, project, canvas, monkeypatch):
    def failing(url):
        raise OSError("Host not found")

    def runner(area, day, folder, on_done):
        on_done(verification.run(*area.centre(), failing, folder, day), "")

    page = VerificationPage(project=project, canvas=canvas, runner=runner)
    try:
        page.check()
        zicad = _cards(page)["zicad"]
        assert zicad.title_label.text().startswith("?")
        assert "Host not found" in zicad.summary_label.text()
        assert page.report.result("zicad").finding.status == checks.UNKNOWN
    finally:
        page.shutdown()
        destroy(page)


def test_task_runs_in_the_background(qgis_app, personal_root, monkeypatch):
    received = []
    task = verification_page.VerificationTask(
        verification.Area.point(LON, LAT),
        date(2026, 12, 21),
        None,
        lambda r, e: received.append((r, e)),
        fetch=fetch,
    )
    assert task.run()
    task.finished(True)
    report, error = received[0]
    assert error == "" and report.result("zicad").finding.status == checks.FORBIDDEN


def test_procedures_and_drone(qgis_app, personal_root, project, canvas):
    from Telepilot_FR.core.drone import Drone

    mavic = Drone(name="Mavic", class_mark="C2", mass_g=915, signalling="none")
    page = VerificationPage(
        project=project,
        canvas=canvas,
        runner=SyncRunner(),
        drones=lambda: [(mavic, None)],
    )
    try:
        assert [page.drone_combo.itemText(i) for i in range(2)] == [
            "No drone chosen",
            "Mavic (C2)",
        ]
        page.check()
        codes = [card.check for card in page.procedure_cards]
        # ZICAD and park core found, residential area at 100 m: their
        # procedures, then the night and the general AlphaTango reminder.
        assert codes[:2] == ["zicad", "park_core"]
        assert codes[-5:] == [
            "night",
            "prefecture",
            "gatherings",
            "private_property",
            "alphatango",
        ]
        assert "public_forest" in codes
        assert page.procedures_label.isVisibleTo(page)
        a3 = next(c for c in page.procedure_cards if c.check == "a3_distance")
        assert "Choose the drone" in a3.summary_label.text()
        # Every procedure gives its source and the day it was read.
        for card in page.procedure_cards:
            assert "2026-12-21" in card.toolTip()
        # The drone chosen changes the procedures, without asking again.
        page.drone_combo.setCurrentIndex(1)
        codes = [card.check for card in page.procedure_cards]
        assert "alphatango" not in codes
        assert {"operator", "registration", "signalling"} <= set(codes)
        a3 = next(c for c in page.procedure_cards if c.check == "a3_distance")
        assert "A2" in a3.summary_label.text()
        # Procedures after the checks, in the same column.
        layout = page.cards_layout
        assert layout.indexOf(page.cards[-1]) < layout.indexOf(page.procedures_label)
        assert layout.indexOf(page.procedures_label) < layout.indexOf(
            page.procedure_cards[0]
        )
    finally:
        page.shutdown()
        destroy(page)


def test_pdf_sheet(qgis_app, personal_root, project, canvas, tmp_path):
    from Telepilot_FR.core.drone import Drone
    from Telepilot_FR.gui import check_sheet

    mavic = Drone(
        name="Mavic",
        manufacturer="DJI",
        model="Mavic 3E",
        class_mark="C2",
        mass_g=915,
    )
    page = VerificationPage(
        project=project,
        canvas=canvas,
        runner=SyncRunner(),
        drones=lambda: [(mavic, None)],
    )
    try:
        assert not page.pdf_button.isEnabled()
        assert page.export_pdf(str(tmp_path / "none.pdf"), open_it=False) is None
        page.day_edit.setDate(QDate(2026, 12, 21))
        page.check()
        assert page.pdf_button.isEnabled()

        text = check_sheet.sheet_html(page, page.report)
        assert "Checks at the take-off point" in text
        assert "day of the flight: 2026-12-21" in text
        assert "Forbidden by the data" in text  # statuses in words
        assert "Cévennes" in text and 'href="https://inpn.mnhn.fr/' in text
        assert "ZICAD derogation" in text
        assert "never means that the flight is allowed" in text
        assert "Drone:" not in text  # no drone chosen
        # Its last lines: what made it, by whom, the documentation.
        end = text[text.index("Made with") :]
        assert f"developed by {__author__}<br/>" in re.sub("</?a[^>]*>", "", end)
        assert re.findall('href="([^"]*)"', end) == [
            __uri_plugins__,
            __uri_author__,
            __uri_laboratory__,
            __uri_documentation__,
        ]

        # A drone chosen: its line on the sheet (full_model is a property).
        page.drone_combo.setCurrentIndex(1)
        text = check_sheet.sheet_html(page, page.report)
        assert "Drone: Mavic (DJI Mavic 3E), class C2, 915 g" in text

        # The map: the size of the sheet, the point at its centre.
        image = check_sheet.render_map(page.report, project, layers=[])
        assert (image.width(), image.height()) == (
            check_sheet.MAP_SIZE.width(),
            check_sheet.MAP_SIZE.height(),
        )
        extent = check_sheet.map_extent(page.report)
        assert extent.width() / extent.height() == pytest.approx(1200 / 700)

        written = page.export_pdf(str(tmp_path / "sheet.pdf"), open_it=False)
        assert written.read_bytes().startswith(b"%PDF")
        assert "sheet.pdf" in page.status_label.text()

        # "Debrief": the report, the drone and the sheet saved.
        asked = []
        page.logFlightRequested.connect(lambda *args: asked.append(args))
        assert page.log_button.isEnabled()
        page.log_button.click()
        report, aircraft, sheet = asked[0]
        assert report is page.report and aircraft.name == "Mavic"
        assert sheet == str(written)
    finally:
        page.shutdown()
        destroy(page)


def test_contacts_cards_and_sheet(qgis_app, personal_root, project, canvas):
    from dataclasses import replace

    from Telepilot_FR.core import contacts
    from Telepilot_FR.gui import check_sheet

    page = VerificationPage(project=project, canvas=canvas, runner=SyncRunner())
    try:
        page.check()
        found = contacts.Contacts(
            (
                contacts.Contact(
                    "mairie",
                    "Mairie - Montpellier",
                    "Montpellier",
                    phones=("04 67 34 70 00",),
                    emails=("contact@montpellier.fr",),
                    address="1 place Georges-Frêche, 34000 Montpellier",
                    page="https://lannuaire.service-public.gouv.fr/x",
                ),
            ),
            (("34172", "Montpellier"),),
        )
        page.show_report(replace(page.report, contacts=found))
        assert page.contacts_label.isVisibleTo(page)
        card = page.contact_cards[0]
        assert card.title_label.text().endswith("Mairie - Montpellier")
        assert card.summary_label.text() == "Town hall, for Montpellier"
        links = [link for _text, link in card.details]
        assert "tel:0467347000" in links and "mailto:contact@montpellier.fr" in links
        assert "DILA" in card.toolTip()
        text = check_sheet.sheet_html(page, page.report)
        assert "Mairie - Montpellier" in text and 'href="tel:0467347000"' in text

        # Nothing read: said, not hidden.
        page.show_report(
            replace(page.report, contacts=contacts.Contacts(error="HTTP 403"))
        )
        assert "HTTP 403" in page.contact_cards[0].summary_label.text()
    finally:
        page.shutdown()
        destroy(page)


def test_nearest_address_on_the_page_and_the_sheet(
    qgis_app, personal_root, project, canvas
):
    from dataclasses import replace

    from Telepilot_FR.core import geocoding
    from Telepilot_FR.gui import check_sheet

    page = VerificationPage(project=project, canvas=canvas, runner=SyncRunner())
    try:
        page.check()
        # A report without it (an older one): nothing, not an empty line.
        assert "Address nearest" not in check_sheet.sheet_html(page, page.report)
        address = geocoding.NearestAddress("590 Route du Mas 34270 Valflaunès", 190)
        for nearest, text in (
            (
                geocoding.Nearest(address),
                "590 Route du Mas 34270 Valflaunès (190 m away as the crow flies)",
            ),
            (geocoding.Nearest(), "None found around"),
            (geocoding.Nearest(error="HTTP 503"), "Could not be read: HTTP 503"),
        ):
            page.show_report(replace(page.report, nearest=nearest))
            card = page.contact_cards[0]
            assert card.check == "nearest" and card.summary_label.text() == text
            assert page.contacts_label.isVisibleTo(page)
            sheet = check_sheet.sheet_html(page, page.report)
            assert f"Address nearest to the point: {text}" in sheet
            # Right under the coordinates, before the checks.
            assert sheet.index("Point: ") < sheet.index(text)
            assert sheet.index(text) < sheet.index("What the data say")
    finally:
        page.shutdown()
        destroy(page)


def test_the_task_asks_the_nearest_address(qgis_app, personal_root):
    from Telepilot_FR.gui.verification_page import VerificationTask

    reverse = {
        "features": [{"properties": {"label": "1 Rue A 34000 B", "distance": 12.4}}]
    }

    def answers(url):
        return json.dumps(reverse).encode() if "/reverse?" in url else fetch(url)

    area = verification.Area.point(LON, LAT)
    task = VerificationTask(area, None, None, lambda *_: None, fetch=answers)
    assert task.run()
    assert task.report.nearest.address.label == "1 Rue A 34000 B"
    assert task.report.nearest.address.distance_m == 12
    assert task.report.contacts is not None


def test_flight_zone_at_the_point_and_over_its_polygon(
    qgis_app, personal_root, project, canvas, tmp_path
):
    from Telepilot_FR.core.zone import FlightZone, Takeoff
    from Telepilot_FR.gui import check_sheet
    from Telepilot_FR.gui.area_picker import AreaPicker

    vignes = FlightZone(
        name="Vignes",
        outline=[
            (LON - 0.002, LAT - 0.002),
            (LON + 0.002, LAT - 0.002),
            (LON, LAT + 0.002),
        ],
        takeoffs=[Takeoff(LON, LAT, "Haut"), Takeoff(LON + 0.001, LAT, "Bas")],
    )
    # At its take-off point.
    runner = SyncRunner()
    page = VerificationPage(project=project, canvas=canvas, runner=runner)
    checked = []
    page.zoneChecked.connect(lambda *args: checked.append(args))
    try:
        page.picker.set_zones([vignes, FlightZone(name="Empty")])
        assert page.picker.zones() == [vignes]  # a zone without geometry left
        assert page.picker.zone_button.isEnabled()
        page.picker._fill_zone_menu()
        assert [a.text() for a in page.picker.zone_menu.actions()] == ["Vignes"]
        # The sub-menu of its two take-off points (a child of the menu;
        # QAction.menu() is not offered by PyQt6).
        (sub,) = page.picker.zone_menu.findChildren(QMenu)
        assert [a.text() for a in sub.actions()] == ["Haut", "Bas"]
        sub.actions()[1].trigger()
        assert page.picker.point() == (LON + 0.001, LAT)
        assert "Flight zone: Vignes (Bas)" in page.picker.point_label.text()
        assert page.check()
        assert (page.report.zone_id, page.report.zone_name) == (vignes.id, "Vignes")
        assert len(checked) == 1
        zone_id, worst, kind, found = checked[0]
        assert (zone_id, worst, kind) == (vignes.id, page.report.worst(), "point")
        assert isinstance(found, list)  # the procedures the zone keeps
        assert "Flight zone: Vignes" in check_sheet.sheet_html(page, page.report)
        # Another point leaves the zone.
        page.picker.use_map_centre()
        assert page.picker.zone() is None
        assert "Flight zone" not in page.picker.point_label.text()
    finally:
        page.shutdown()
        destroy(page)

    # Over its polygon (Mission tab).
    runner = SyncRunner()
    picker = AreaPicker(canvas=canvas, project=project)
    page = VerificationPage(
        project=project, canvas=canvas, runner=runner, area_picker=picker
    )
    try:
        picker.set_zones([vignes, FlightZone(name="Point", takeoffs=[Takeoff(1, 2)])])
        assert picker.zone_combo.count() == 1  # the zones with an outline
        assert picker.set_zone(vignes)
        assert picker.zone() is vignes and not picker.draw_button.isVisibleTo(picker)
        box = picker.box()
        assert box.xmin == pytest.approx(
            offline.lonlat_to_mercator(LON - 0.002, LAT)[0]
        )
        assert page.check()
        area = runner.calls[0][4]
        assert area.is_polygon and len(area.outline) == 3
        report = page.report
        assert report.is_area and report.zone_name == "Vignes"
        text = check_sheet.sheet_html(page, report)
        assert "polygon of 3 vertices" in text
        # The profile of the Mission tab, after the checks.
        from qgis.PyQt.QtGui import QImage

        from Telepilot_FR.toolbelt.compat import qenum

        picture = QImage(20, 10, qenum(QImage, "Format.Format_ARGB32"))
        picture.fill(0)
        extra = ("Profile of flight 1", picture, ["Too high"], ["Path of 800 m."])
        text = check_sheet.sheet_html(page, report, extra=extra)
        assert "Profile of flight 1" in text and "Too high" in text
        assert "data:image/png;base64," in text
        # Several parts, one without image (the perimeter of the zone).
        images = text.count("<img")
        perimeter = ("Third-party exclusion: Vignes", None, [], ["A2, 50 m"])
        text = check_sheet.sheet_html(page, report, extra=[extra, None, perimeter])
        assert "Profile of flight 1" in text and "Third-party exclusion: Vignes" in text
        assert text.count("<img") == images  # no image for the perimeter
        image = check_sheet.render_map(report, project, layers=[])
        assert not image.isNull()
        # The polygon outlined on the map.
        picker.set_outline_visible(True)
        assert picker.zone_band.isVisible()
    finally:
        page.shutdown()
        picker.shutdown()
        destroy(page)
        destroy(picker)


def test_another_day_asks_nothing(qgis_app, personal_root, project, canvas):
    runner = SyncRunner()
    page = VerificationPage(project=project, canvas=canvas, runner=runner)
    try:
        page.day_edit.setDate(QDate(2026, 12, 21))
        assert page.check()
        sun = _cards(page)["sun"].summary_label.text()
        checked_at = page.status_label.text()
        page.day_edit.setDate(QDate(2027, 6, 21))
        assert len(runner.calls) == 1
        assert page.report.day == date(2027, 6, 21)
        assert _cards(page)["sun"].summary_label.text() != sun
        assert page.status_label.text() == checked_at
    finally:
        page.shutdown()
        destroy(page)


def test_pilot_and_category_on_the_sheet(qgis_app, personal_root, project, canvas):
    from Telepilot_FR.gui import check_sheet

    page = VerificationPage(project=project, canvas=canvas, runner=SyncRunner())
    try:
        page.check()
        assert "Remote pilot" not in check_sheet.sheet_html(page, page.report)
        page.header.pilot_combo.setEditText("Alice")
        page.header.category_combo.setCurrentIndex(3)
        text = check_sheet.sheet_html(page, page.report)
        assert "Remote pilot: Alice" in text and "Category: A3" in text
    finally:
        page.shutdown()
        destroy(page)


def test_pdf_that_cannot_be_written_is_an_error(tmp_path):
    """Qt says nothing: the sheet was announced as saved."""
    import pytest

    target = tmp_path / "sheet.pdf"
    check_sheet.write_pdf(target, "<p>one</p>")
    assert target.read_bytes().startswith(b"%PDF")
    assert [p.name for p in tmp_path.iterdir()] == ["sheet.pdf"]
    target.unlink()
    target.mkdir()  # nothing can take its place
    (target / "x").touch()
    with pytest.raises(OSError):
        check_sheet.write_pdf(target, "<p>two</p>")


def test_import_the_uas_zones_from_their_card(
    qgis_app, personal_root, project, canvas, tmp_path
):
    """Missing or of a past cycle: a button on the card; once imported, the
    checks shown have them, without asking the services again."""
    import json

    from qgis.PyQt.QtCore import QCoreApplication
    from sia_data import raw_dataset

    from Telepilot_FR.gui import sia_files

    runner = SyncRunner()
    page = VerificationPage(project=project, canvas=canvas, runner=runner)
    asked, told = [], []
    page.siaImportRequested.connect(lambda: asked.append(True))
    page.checksDone.connect(told.append)
    try:
        page.refresh_sia()  # nothing checked yet
        assert told == []
        page.check()
        card = _cards(page)["sia"]
        assert card.action_button.text() == "Import…"
        assert card.details[0][1] == sia_files.SIA_DOWNLOAD_URL
        # Only this card has a button.
        others = [c for c in page.cards if c is not card]
        assert all(c.action_button is None for c in others)
        card.action_button.click()
        for _ in range(3):
            QCoreApplication.processEvents()
        assert asked == [True]

        data = json.loads(raw_dataset().decode("utf-8-sig"))
        today = date.today()
        data["title"] = f"UASZoneVersion {today.isoformat()}"
        path = tmp_path / "UASZones.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        assert sia_files.import_dataset(path, project) is not None
        page.refresh_sia()
        assert len(runner.calls) == 1 and len(told) == 2
        assert page.report.sia_cycle == today
        assert _cards(page)["sia"].action_button is None
    finally:
        page.shutdown()
        destroy(page)
