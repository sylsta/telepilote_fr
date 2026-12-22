# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Flight zones tab: create, edit, take-off points, map, FlyPath."""

import pytest
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtWidgets import QDialogButtonBox
from qt_helpers import destroy

from Telepilot_FR.core import offline
from Telepilot_FR.core import zone as zones
from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.zone import FlightZone, Takeoff
from Telepilot_FR.gui import zone_map
from Telepilot_FR.gui.list_view import SUBTITLE_ROLE
from Telepilot_FR.gui.zones_page import ZoneDialog, ZonesPage
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

LON, LAT = 3.8767, 43.6108
#: A square of about 160 m × 220 m near Montpellier.
SQUARE = [
    (LON, LAT),
    (LON + 0.002, LAT),
    (LON + 0.002, LAT + 0.002),
    (LON, LAT + 0.002),
]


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


class Form:
    """Stands for the dialog: names the zone, keeps the library offered."""

    def __init__(self, name="Vignes"):
        self.name = name
        self.calls = []

    def __call__(self, zone, libraries, library):
        self.calls.append((zone.copy(), libraries, library))
        zone.name = self.name
        return zone, library


def _page(project, canvas=None, form=None, flights=list):
    return ZonesPage(
        canvas=canvas,
        project=project,
        edit=form or Form(),
        ask=lambda *_: True,
        ask_text=lambda title, label, default: "Chemin",
        choose=lambda title, labels: 0 if labels else None,
        flights=flights,
    )


def _layer(project, kind):
    return zone_map.find_layer(project, kind)


def test_create_list_and_map(qgis_app, personal_root, project, canvas):
    page = _page(project, canvas)
    try:
        assert page.empty_label.isVisibleTo(page)
        path = page.create(SQUARE, [Takeoff(LON + 0.001, LAT + 0.001, "Haut")], "drawn")
        assert path is not None and path.parent.name == "zones"
        item = page.tree.topLevelItem(0)
        assert item.text(0) == "Vignes"
        subtitle = item.data(0, SUBTITLE_ROLE)
        assert "ha" in subtitle and "1 take-off(s)" in subtitle and "120 m" in subtitle
        zone = page.selected_zone()
        assert zone.origin == zones.ORIGIN_DRAWN and zone.has_outline
        assert "km around" in page.details_label.text()
        # The outlines and take-off points in the project, the zone selected
        # with the thick outline.
        outlines, takeoffs = _layer(project, "outlines"), _layer(project, "takeoffs")
        assert outlines.featureCount() == 1 and takeoffs.featureCount() == 1
        assert next(outlines.getFeatures())["selected"] == 1
        # Shown again: the same layers.
        page.refresh()
        assert len(project.mapLayers()) == 2
        assert page.zoom_to_selected()
    finally:
        page.shutdown()
        destroy(page)


def test_take_offs_and_outline(qgis_app, personal_root, project, canvas):
    page = _page(project, canvas)
    try:
        page.create(SQUARE, [], "drawn")
        assert page.add_takeoff(LON + 0.001, LAT + 0.001) is not None  # named "Chemin"
        zone = page.selected_zone()
        assert [t.name for t in zone.takeoffs] == ["Chemin"]
        assert page.takeoff_list.count() == 1
        page.takeoff_list.setCurrentRow(0)
        page.remove_takeoff()
        assert page.selected_zone().takeoffs == []
        page.add_takeoff(LON, LAT, "Bas")
        # Cleared: a zone of its take-off point.
        page.clear_outline()
        zone = page.selected_zone()
        assert not zone.has_outline
        assert "Point only" in page.tree.topLevelItem(0).data(0, SUBTITLE_ROLE)
        assert _layer(project, "outlines").featureCount() == 0
    finally:
        page.shutdown()
        destroy(page)


def test_outline_editor(qgis_app, personal_root, project, canvas):
    page = _page(project, canvas)
    try:
        page.create(SQUARE, [], "drawn")
        assert page.edit_outline()
        editor = page._editor
        assert editor.layer.isEditable()
        # Read now: the temporary layer is deleted by Finish.
        layer_id = editor.layer.id()
        assert page.finish_outline_button.isVisibleTo(page)
        assert not page.tree.isEnabled()
        # A vertex moved with QGIS's tools.
        moved = [*SQUARE[:2], (LON + 0.003, LAT + 0.003), SQUARE[3]]
        feature = next(editor.layer.getFeatures())
        editor.layer.changeGeometry(
            feature.id(),
            QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in moved]]),
        )
        page.finish_outline()
        assert page.selected_zone().outline == pytest.approx(moved)
        assert layer_id not in project.mapLayers()
        assert page.tree.isEnabled()
        # Cancelled: the zone as it was.
        page.edit_outline()
        page.cancel_outline()
        assert page.selected_zone().outline == pytest.approx(moved)
    finally:
        page.shutdown()
        destroy(page)


def test_drawing_tool(qgis_app, personal_root, project, canvas):
    page = _page(project, canvas, Form("Dessinée"))
    try:
        page.start_drawing()
        tool = page._draw_tool
        assert canvas.mapTool() is tool
        for lon, lat in SQUARE:
            tool.add(QgsPointXY(*offline.lonlat_to_mercator(lon, lat)))
        tool.add(QgsPointXY(*offline.lonlat_to_mercator(*SQUARE[-1])))  # same: ignored
        tool.remove_last()
        tool.add(QgsPointXY(*offline.lonlat_to_mercator(*SQUARE[-1])))
        assert tool.finish()
        zone = page.selected_zone()
        assert zone.name == "Dessinée"
        assert zone.outline == pytest.approx(SQUARE, abs=1e-6)
        assert canvas.mapTool() is not tool
        # Two vertices are no polygon.
        page.start_drawing()
        tool.add(QgsPointXY(0, 0))
        tool.add(QgsPointXY(10, 10))
        assert not tool.finish()
        tool.cancel()
    finally:
        page.shutdown()
        destroy(page)


def test_from_flypath_and_from_a_selection(qgis_app, personal_root, project):
    page = _page(project)
    try:
        assert page.new_from_flypath() is None  # no FlyPath mission
        group = project.layerTreeRoot().addGroup("FlyPath")
        group.setCustomProperty("flypath_group", True)
        for kind, shape in (("survey", SQUARE), ("takeoff", SQUARE[:3])):
            layer = QgsVectorLayer("Polygon?crs=EPSG:4326", kind, "memory")
            layer.setCustomProperty("flypath_kind", kind)
            feature = QgsFeature()
            feature.setGeometry(
                QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in shape]])
            )
            layer.dataProvider().addFeatures([feature])
            project.addMapLayer(layer, False)
            group.addLayer(layer)
        page.new_from_flypath()
        zone = page.selected_zone()
        assert zone.origin == zones.ORIGIN_FLYPATH
        assert len(zone.outline) == 4
        assert [t.name for t in zone.takeoffs] == ["Take-off 1"]

        parcels = QgsVectorLayer("Polygon?crs=EPSG:4326", "parcels", "memory")
        feature = QgsFeature()
        feature.setGeometry(
            QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in SQUARE]])
        )
        parcels.dataProvider().addFeatures([feature])
        assert page.new_from_selection(parcels) is None  # nothing selected
        parcels.selectAll()
        page._edit = Form("Parcelle")
        page.new_from_selection(parcels)
        assert page.selected_zone().origin == zones.ORIGIN_LAYER
        points = QgsVectorLayer("Point?crs=EPSG:4326", "points", "memory")
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(LON, LAT)))
        points.dataProvider().addFeatures([feature])
        points.selectAll()
        outline, takeoffs = zone_map.selected_shape(points)
        assert outline == [] and (takeoffs[0].lon, takeoffs[0].lat) == (LON, LAT)
    finally:
        page.shutdown()
        destroy(page)


def test_duplicate_delete_and_flights(qgis_app, personal_root, project):
    flights = []
    page = _page(project, flights=lambda: flights)
    try:
        page.create(SQUARE, [], "drawn")
        zone = page.selected_zone()
        flights.append(Flight.new(duration_min=45, zone_id=zone.id))
        page.refresh()
        assert "1 flight(s), 0.8 h" in page.details_label.text()
        page._edit = Form("Vignes bis")
        page.duplicate_selected()
        assert page.tree.topLevelItemCount() == 2
        assert page.selected_zone().name == "Vignes bis"
        assert page.delete_selected()
        assert page.tree.topLevelItemCount() == 1
        # The filter.
        page.filter_edit.setText("nothing like it")
        assert page.tree.topLevelItem(0).isHidden()
    finally:
        page.shutdown()
        destroy(page)


def test_dialog(qgis_app, personal_root):
    library = preferences.personal_library()
    zone = FlightZone(name="Terrain", category="A3", max_height_m=120)
    dialog = ZoneDialog(zone, [("Personal", library)], library)
    try:
        assert dialog.category_combo.currentData() == "A3"
        dialog.name_edit.setText("")
        ok = dialog.buttons.button(qenum(QDialogButtonBox, "StandardButton.Ok"))
        assert not ok.isEnabled()  # a zone needs a name
        dialog.name_edit.setText("Terrain bis")
        dialog.height_spin.setValue(0)
        result = dialog.apply()
        assert result.name == "Terrain bis" and result.max_height_m is None
        assert dialog.library() is library
    finally:
        destroy(dialog)


def test_use_and_last_checks(qgis_app, personal_root, project):
    page = _page(project)
    points, areas = [], []
    page.pointRequested.connect(points.append)
    page.areaRequested.connect(areas.append)
    try:
        page.create([], [Takeoff(LON, LAT, "Seul")], "drawn")
        assert page.use_point_action.isEnabled()
        assert not page.use_area_action.isEnabled()  # no outline
        assert page.use_as_point() and points[0].name == "Vignes"
        assert not page.use_as_area()
        page.create(SQUARE, [], "drawn")
        assert page.use_as_area() and areas[0].has_outline
        zone = page.selected_zone()
        assert page.record_checks(zone.id, "limited", "area") is not None
        zone = page.selected_zone()
        assert zone.last_checks["status"] == "limited"
        assert zone.last_checks["kind"] == "area"
        assert "Last checks" in page.details_label.text()
        assert page.record_checks("unknown-id", "clear") is None
    finally:
        page.shutdown()
        destroy(page)


def test_actions_of_other_plugins(qgis_app, personal_root, project):
    from Telepilot_FR import api
    from Telepilot_FR.core import zone_actions

    sent = []
    api.register_zone_action(
        "other.survey",
        "As survey area (Other)",
        sent.append,
        enabled=lambda zone: zone.has_outline,
        tooltip="help",
    )
    page = _page(project)
    try:
        page.create([], [Takeoff(LON, LAT, "Seul")], "drawn")
        page._fill_use_menu()
        entries = [a for a in page.use_menu.actions() if not a.isSeparator()]
        assert [a.text() for a in entries][2:] == ["As survey area (Other)"]
        assert not entries[2].isEnabled()  # no outline
        page.create(SQUARE, [], "drawn")
        page._fill_use_menu()
        entry = [a for a in page.use_menu.actions() if not a.isSeparator()][2]
        assert entry.isEnabled() and entry.toolTip() == "help"
        entry.trigger()
        assert [z.id for z in sent] == [page.selected_zone().id]
        # Unregistered: gone at the next opening; the plugin's own two kept.
        api.unregister_zone_action("other.survey")
        page._fill_use_menu()
        assert [a.text() for a in page.use_menu.actions()] == [
            "As take-off point (Point tab)",
            "As mission area (Mission tab)",
        ]
    finally:
        zone_actions._ACTIONS.clear()
        page.shutdown()
        destroy(page)
