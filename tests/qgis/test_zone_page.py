# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Zone page: one area for the offline layers and the data."""

import pytest
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas
from qt_helpers import destroy

from Telepilot_FR.core import offline
from Telepilot_FR.gui import area_layer
from Telepilot_FR.gui.zone_page import ZonePage


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


@pytest.fixture
def canvas():
    canvas = QgsMapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    canvas.setExtent(QgsRectangle(430_000, 5_400_000, 436_000, 5_406_000))
    yield canvas
    destroy(canvas)


def _width(box):
    return box.xmax - box.xmin


def test_one_area_for_both_sections(qgis_app, personal_root, project, canvas):
    page = ZonePage(project=project, canvas=canvas, task_manager=False)
    try:
        # The sections have no area of their own: the picker of the page
        # is theirs, shown once at the top.
        assert page.offline.picker is page.picker
        assert page.data.picker is page.picker
        assert not page.offline.isAncestorOf(page.picker)
        assert not page.data.isAncestorOf(page.picker)
        assert [page.sections.tabText(i) for i in range(2)] == ["Offline", "Data"]

        page.picker.set_drawn_extent(
            QgsRectangle(432_000, 5_402_000, 434_000, 5_404_000),
            QgsCoordinateReferenceSystem("EPSG:3857"),
        )
        # Offline: the area with its margin; data: the area alone, whatever
        # the section shown.
        drawn = page.picker.box()
        assert _width(page.offline.area_box()) > _width(drawn)
        xmin, _ymin, xmax, _ymax = page.picker.box_l93(0)
        # 2 km of Web Mercator are about 1.45 km on the ground at 43.6° N.
        assert 1_350 < xmax - xmin < 1_550

        # The outline follows the section shown: margin offline, none for
        # the data.
        page.show()
        assert page.picker.rubber_band.isVisible()
        assert page.picker.margin_m == offline.DEFAULT_MARGIN_M
        page.sections.setCurrentWidget(page.data)
        assert page.picker.margin_m == 0
        assert page.picker.rubber_band.isVisible()
        page.sections.setCurrentWidget(page.offline)
        assert page.picker.margin_m == offline.DEFAULT_MARGIN_M
        page.hide()
        assert not page.picker.rubber_band.isVisible()
    finally:
        page.shutdown()
        assert page.picker.rubber_band is None
        destroy(page)


class _AreaRunner:
    def __init__(self):
        self.areas = []

    def __call__(self, area, day, folder, on_done):
        self.areas.append(area)
        on_done(None, "no network in the tests")


def test_checks_of_the_area(qgis_app, personal_root, project, canvas):
    runner = _AreaRunner()
    page = ZonePage(project=project, canvas=canvas, task_manager=False, runner=runner)
    try:
        assert page.checks.is_area and page.checks.picker is None
        assert page.sections.tabText(2) == "Checks"
        assert page.sections.tabText(3) == "Profile"
        # Checks without margin, like the data.
        page.show()
        page.sections.setCurrentWidget(page.checks)
        assert page.picker.margin_m == 0
        # The drawn area is checked as it is.
        rect = QgsRectangle(432_000, 5_402_000, 434_000, 5_404_000)
        page.picker.set_drawn_extent(rect, QgsCoordinateReferenceSystem("EPSG:3857"))
        assert page.checks.check()
        area = runner.areas[0]
        assert not area.is_point
        assert (area.xmin, area.xmax) == pytest.approx((432_000, 434_000))
        # Too large: said, nothing asked.
        page.picker.set_drawn_extent(
            QgsRectangle(400_000, 5_400_000, 420_000, 5_404_000),
            QgsCoordinateReferenceSystem("EPSG:3857"),
        )
        assert not page.checks.check()
        assert "10 km at most" in page.checks.status_label.text()
        assert len(runner.areas) == 1
    finally:
        page.shutdown()
        destroy(page)


def test_the_offline_area_is_a_layer(qgis_app, personal_root, project, canvas):
    # A project with a layer (an empty one only gets the outline).
    other = QgsVectorLayer("Point?crs=EPSG:2154", "x", "memory")
    project.addMapLayer(other)
    page = ZonePage(project=project, canvas=canvas, task_manager=False)
    try:
        page.picker.set_drawn_extent(
            QgsRectangle(432_000, 5_402_000, 434_000, 5_404_000),
            QgsCoordinateReferenceSystem("EPSG:3857"),
        )
        assert area_layer.find(project) is None  # the tab is not shown
        project.setDirty(False)
        page.show()
        layer = area_layer.find(project)
        assert layer.name() == "Offline area (margin of 1 km)"
        assert project.layerTreeRoot().findLayer(layer.id()) is not None
        assert layer.customProperty("skipMemoryLayersCheck") == 1
        assert not project.isDirty()
        assert not page.picker.rubber_band.isVisible()
        # The margin included, and it follows the area.
        assert next(layer.getFeatures()).geometry().boundingBox().width() > 4_000
        page.picker.set_drawn_extent(
            QgsRectangle(432_000, 5_402_000, 438_000, 5_404_000),
            QgsCoordinateReferenceSystem("EPSG:3857"),
        )
        assert area_layer.find(project).id() == layer.id()
        assert layer.featureCount() == 1
        assert next(layer.getFeatures()).geometry().boundingBox().width() > 8_000
        # Data: no margin, outlined only.
        page.sections.setCurrentWidget(page.data)
        assert area_layer.find(project) is None
        assert page.picker.rubber_band.isVisible()
        page.sections.setCurrentWidget(page.offline)
        assert area_layer.find(project) is not None
        page.hide()
        assert area_layer.find(project) is None
        assert list(project.mapLayers()) == [other.id()]
    finally:
        page.shutdown()
        destroy(page)
