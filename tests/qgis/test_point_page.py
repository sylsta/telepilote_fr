# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Point page: one take-off point for the checks and the wind."""

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle
from qgis.gui import QgsMapCanvas
from qt_helpers import destroy

from Telepilot_FR.core import offline
from Telepilot_FR.gui.point_page import PointPage

LON, LAT = 3.8767, 43.6108


class SyncRunner:
    """Records the checks asked, answers that they failed (no network)."""

    def __init__(self):
        self.calls = []

    def __call__(self, area, day, folder, on_done):
        self.calls.append(area.centre())
        on_done(None, "no network in the tests")


class FakeService:
    """Records the wind forecasts asked, answers nothing."""

    def __init__(self):
        self.urls = []

    def __call__(self, url, done):
        self.urls.append(url)
        done(None, "Host not found")


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


@pytest.fixture
def canvas():
    canvas = QgsMapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    x, y = offline.lonlat_to_mercator(LON, LAT)
    canvas.setExtent(QgsRectangle(x - 1000, y - 1000, x + 1000, y + 1000))
    yield canvas
    destroy(canvas)


def test_one_point_for_both_sections(qgis_app, personal_root, project, canvas):
    runner = SyncRunner()
    service = FakeService()
    page = PointPage(project=project, canvas=canvas, runner=runner, fetch=service)
    try:
        # The sections have no point buttons of their own: the picker of
        # the page is theirs.
        assert page.checks.picker is page.picker
        assert page.wind.picker is page.picker
        assert not page.checks.isAncestorOf(page.picker)
        assert [page.sections.tabText(i) for i in range(2)] == ["Checks", "Weather"]

        page.picker.set_point(2.35, 48.85)
        assert page.checks.check()
        assert runner.calls[0] == pytest.approx((2.35, 48.85))
        assert page.wind.refresh()
        assert "latitude=48.85" in service.urls[0]

        # One marker on the map, shown with the page.
        page.show()
        assert page.picker.marker.isVisible()
        page.hide()
        assert not page.picker.marker.isVisible()
        page.shutdown()
        assert page.picker.marker is None
    finally:
        destroy(page)


def test_map_centre_by_default(qgis_app, personal_root, project, canvas):
    runner = SyncRunner()
    page = PointPage(project=project, canvas=canvas, runner=runner)
    try:
        assert page.point() is None
        page.checks.check()
        assert page.point() == pytest.approx((LON, LAT), abs=1e-4)
        assert "43.6108° N" in page.picker.point_label.text()
    finally:
        page.shutdown()
        destroy(page)
