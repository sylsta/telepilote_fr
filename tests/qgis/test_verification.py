# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Verification page, without network: the services are canned."""

import json
from datetime import date

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import QDate
from qt_helpers import destroy

from Telepilot_FR.core import checks, offline, verification
from Telepilot_FR.gui import verification_page
from Telepilot_FR.gui.verification_page import LINK_ROLE, VerificationPage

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
                "url_fiche": "https://inpn.mnhn.fr/espace/protege/FR3300004",
            },
            _square(X, Y, 5 * K),
        )
    ),
    verification.RESIDENTIAL_TYPE: _collection(
        ({"toponyme": "Hameau"}, _square(X + 110 * K, Y, 10 * K))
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

    def __call__(self, lon, lat, day, folder, on_done):
        self.calls.append((lon, lat, day, folder))
        if self.fail:
            on_done(None, self.fail)
        else:
            on_done(verification.run(lon, lat, fetch, folder, day), "")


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


def _rows(page):
    tree = page.tree
    return [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]


def test_check_at_the_map_centre(qgis_app, personal_root, project, canvas):
    runner = SyncRunner()
    page = VerificationPage(project=project, canvas=canvas, runner=runner)
    try:
        page.day_edit.setDate(QDate(2026, 12, 21))
        assert page.check()
        lon, lat, day, _folder = runner.calls[0]
        assert lon == pytest.approx(LON, abs=1e-6) and lat == pytest.approx(
            LAT, abs=1e-6
        )
        assert day == date(2026, 12, 21)
        rows = _rows(page)
        assert len(rows) == len(verification.ORDER)
        by_check = dict(zip(verification.ORDER, rows))
        # Forbidden and limited: marked, unfolded.
        assert by_check["zicad"].text(0).startswith("⛔")
        assert by_check["zicad"].isExpanded()
        assert by_check["residential"].text(0).startswith("⚠")
        assert "100 m" in by_check["residential"].text(1)
        # Nothing found: never a tick, folded.
        assert by_check["restrictions"].text(0).startswith("○")
        assert not by_check["restrictions"].isExpanded()
        # No SIA data imported: unknown, with the way to get them.
        assert by_check["sia"].text(0).startswith("?")
        assert "Download" in by_check["sia"].text(1)
        # The INPN page of the park, opened on a double click.
        park = by_check["protected"].child(0)
        assert "Cévennes" in park.text(1)
        assert park.data(1, LINK_ROLE).startswith("https://inpn.mnhn.fr/")
        assert "MTP" in by_check["centipede"].text(1)
        assert by_check["sun"].text(0).startswith("☀")
        # The source of each row in its tooltip.
        assert "UAS.OPEN.040" in by_check["residential"].toolTip(0)
        for row in rows:
            assert "allowed" not in row.text(1).lower()
    finally:
        page.shutdown()
        destroy(page)


def test_failure_and_points(qgis_app, personal_root, project, canvas):
    runner = SyncRunner(fail="boom")
    page = VerificationPage(
        project=project, canvas=canvas, runner=runner, wind_point=lambda: (2.35, 48.85)
    )
    try:
        assert page.use_wind_point()
        assert page.point() == (2.35, 48.85)
        assert page.check()
        assert "boom" in page.status_label.text()
        assert page.check_button.isEnabled()
        assert page.tree.topLevelItemCount() == 0
    finally:
        page.shutdown()
        destroy(page)


def test_no_wind_point(qgis_app, personal_root, project, canvas):
    page = VerificationPage(project=project, canvas=canvas, wind_point=lambda: None)
    try:
        assert not page.use_wind_point()
        assert page.point() is None
    finally:
        page.shutdown()
        destroy(page)


def test_unknown_service_is_said(qgis_app, personal_root, project, canvas, monkeypatch):
    def failing(url):
        raise OSError("Host not found")

    def runner(lon, lat, day, folder, on_done):
        on_done(verification.run(lon, lat, failing, folder, day), "")

    page = VerificationPage(project=project, canvas=canvas, runner=runner)
    try:
        page.check()
        zicad = _rows(page)[verification.ORDER.index("zicad")]
        assert zicad.text(0).startswith("?")
        assert "Host not found" in zicad.text(1)
        assert page.report.result("zicad").finding.status == checks.UNKNOWN
    finally:
        page.shutdown()
        destroy(page)


def test_task_runs_in_the_background(qgis_app, personal_root, monkeypatch):
    received = []
    task = verification_page.VerificationTask(
        LON,
        LAT,
        date(2026, 12, 21),
        None,
        lambda r, e: received.append((r, e)),
        fetch=fetch,
    )
    assert task.run()
    task.finished(True)
    report, error = received[0]
    assert error == "" and report.result("zicad").finding.status == checks.FORBIDDEN
