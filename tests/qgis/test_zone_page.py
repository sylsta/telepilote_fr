# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Zone page: one area for the offline layers and the data."""

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle
from qgis.gui import QgsMapCanvas
from qt_helpers import destroy

from Telepilot_FR.core import offline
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
