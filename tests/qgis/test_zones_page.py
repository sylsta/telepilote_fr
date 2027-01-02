# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Flight zones tab: create, edit, take-off points, map, FlyPath."""

import pytest
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsExpressionContextUtils,
    QgsFeature,
    QgsGeometry,
    QgsLayerTreeModel,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtWidgets import QDialogButtonBox
from qt_helpers import destroy

from Telepilot_FR.core import annotators, exclusion, offline, zone_actions
from Telepilot_FR.core import zone as zones
from Telepilot_FR.core.annotators import ZoneAnnotation
from Telepilot_FR.core.crossing import Crossing
from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.mission import Mission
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


def _page(project, canvas=None, form=None, flights=list, ask=lambda *_: True):
    return ZonesPage(
        canvas=canvas,
        project=project,
        edit=form or Form(),
        ask=ask,
        ask_text=lambda title, label, default: "Chemin",
        choose=lambda title, labels: 0 if labels else None,
        flights=flights,
    )


def _layer(project, kind):
    return zone_map.find_layer(project, kind)


def _legend(project, layer):
    model = QgsLayerTreeModel(project.layerTreeRoot())
    node = project.layerTreeRoot().findLayer(layer.id())
    return [item.data(0) for item in model.layerLegendNodes(node)]  # text


def test_create_list_and_map(qgis_app, personal_root, project, canvas):
    page = _page(project, canvas)
    try:
        assert page.empty_label.isVisibleTo(page)
        path = page.create(SQUARE, [Takeoff(LON + 0.001, LAT + 0.001, "Haut")], "drawn")
        assert path is not None and path.parent.name == "zones"
        item = page.tree.topLevelItem(0)
        assert item.text(0) == "Vignes"
        subtitle = item.data(0, SUBTITLE_ROLE)
        assert "ha" in subtitle and "1 take-off" in subtitle and "120 m" in subtitle
        zone = page.selected_zone()
        assert zone.origin == zones.ORIGIN_DRAWN and zone.has_outline
        assert "km around" in page.details_label.text()
        # The outlines and take-off points in the project, the zone selected
        # with the thick outline; no layer of the third-party exclusion
        # without a perimeter.
        outlines, takeoffs = _layer(project, "outlines"), _layer(project, "takeoffs")
        assert outlines.featureCount() == 1 and takeoffs.featureCount() == 1
        assert next(outlines.getFeatures())["id"] == zone.id
        scope = QgsExpressionContextUtils.layerScope(outlines)
        assert scope.variable(zone_map.SELECTED_VARIABLE) == zone.id
        # Shown again: the same two layers.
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


def test_what_crosses_the_exclusion_searched_elsewhere(
    qgis_app, personal_root, project, canvas
):
    """By "Check everything" of the Mission tab: kept with the zone, unless its
    rings changed meanwhile."""
    page = _page(project, canvas)
    try:
        page.create(SQUARE, [], "drawn")
        zone = page.selected_zone().copy()
        zone.exclusion = exclusion.plan("A3", None, 60)
        _zone, library, _entry = page._selected()
        page.refresh(page._save(zone, library))
        searched = page.selected_zone().exclusion
        assert page.record_crossing("unknown", searched, Crossing()) is None
        found = Crossing(paths=[{"name": "GR 60", "nature": "Sentier", "count": 1}])
        assert page.record_crossing(zone.id, searched, found) is not None
        kept = page.selected_zone().exclusion.crossing
        assert [path["name"] for path in kept.paths] == ["GR 60"]
        other = exclusion.plan("A3", None, 60, margin_m=20)
        assert page.record_crossing(zone.id, other, Crossing()) is None
        assert page.selected_zone().exclusion.crossing.paths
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
        # Results over this outline.
        zone = page.selected_zone()
        zone.last_checks = {"status": "ok", "date": "2026-12-23", "kind": "area"}
        zone.exclusion = exclusion.plan("A3", None, 60)
        zone.exclusion.crossing = Crossing()
        # A vertex moved with QGIS's tools.
        moved = [*SQUARE[:2], (LON + 0.003, LAT + 0.003), SQUARE[3]]
        feature = next(editor.layer.getFeatures())
        editor.layer.changeGeometry(
            feature.id(),
            QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in moved]]),
        )
        page.finish_outline()
        assert page.selected_zone().outline == pytest.approx(moved)
        # They are not those of the new one.
        zone = page.selected_zone()
        assert zone.last_checks == {} and zone.exclusion.crossing is None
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
        assert "1 flight, 0.8 h" in page.details_label.text()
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


def test_procedures_and_their_deadlines(qgis_app, personal_root, project):
    """The checks bring the procedures the zone keeps; Procedures… gives
    the days planned, and the list and the details show what is late."""
    from datetime import date

    from Telepilot_FR.core import procedures as rules
    from Telepilot_FR.gui.zone_procedures import (
        COL_STATUS,
        COL_WHEN,
        ZoneProceduresDialog,
    )

    today = date(2027, 1, 20)
    edited = []

    def plan(zone):
        edited.append(zone)
        zone.planned_from, zone.planned_to = "2027-03-10", "2027-03-12"
        return zone

    page = ZonesPage(
        project=project,
        edit=Form(),
        ask=lambda *_: True,
        flights=list,
        edit_procedures=plan,
        today=lambda: today,
    )
    try:
        page.create(SQUARE, [], "drawn")
        zone = page.selected_zone()
        found = [(rules.ZICAD, "Prison"), (rules.AGGLOMERATION, "")]
        assert page.record_checks(zone.id, "forbidden", "area", found) is not None
        zone = page.selected_zone()
        assert [(p.code, p.status) for p in zone.procedures] == [
            (rules.ZICAD, zones.TODO),
            (rules.AGGLOMERATION, zones.TODO),
        ]
        # Again: nothing added, where they stand kept.
        page.record_checks(zone.id, "forbidden", "area", found)
        assert len(page.selected_zone().procedures) == 2
        assert page.procedures_button.isEnabled()
        assert page.edit_procedures() is not None
        zone = page.selected_zone()
        assert zone.planned_from == "2027-03-10"
        details = page.details_label.text()
        assert "Flights planned from 2027-03-10 to 2027-03-12" in details
        assert "ZICAD" not in details
        # Those still open have their own lines, the late ones in colour.
        text = page.procedures_label.text()
        late, waiting = text.split("<br>")[1:]
        assert "ZICAD derogation (Prison): ✕ late: by 2027-01-09" in late
        assert late.startswith("<span") and not waiting.startswith("<span")
        assert "Declaration to the prefect: not yet: from" in waiting
        over = zone.copy()
        for procedure in over.procedures:
            procedure.status = zones.OBTAINED
        assert page.procedures_text(over) == "Procedures: ✓ finished: 2"
        over.procedures = []
        assert page.procedures_text(over) == ""
        item = page.tree.topLevelItem(0)
        assert "✕ procedure" in item.data(0, SUBTITLE_ROLE)
    finally:
        page.shutdown()
        destroy(page)

    # The dialog itself.
    dialog = ZoneProceduresDialog(zone, today)
    try:
        assert dialog.planned_check.isChecked()
        assert dialog.table.rowCount() == 2
        assert dialog.table.item(0, COL_WHEN).text().startswith("✕ late")
        assert "ZICAD derogation (Prison)" in dialog.help_label.text()
        # Requested: no longer late.
        combo = dialog.table.cellWidget(0, COL_STATUS)
        combo.setCurrentIndex(combo.findData(zones.REQUESTED))
        assert dialog.table.item(0, COL_WHEN).text() == "requested"
        row = dialog.add(rules.NIGHT)
        assert (
            dialog.table.item(row, COL_WHEN).text().startswith("to ask by 2027-02-08")
        )
        # A week and a day: the declaration needs supporting documents.
        from qgis.PyQt.QtCore import QDate

        dialog.last_edit.setDate(QDate(2027, 3, 17))
        assert "More than 7 days planned" in dialog.help_label.text()
        dialog.planned_check.setChecked(False)
        assert dialog.planned() == ("", "")
        assert "Tick Flights planned" in dialog.help_label.text()
        result = dialog.apply()
        assert [p.code for p in result.procedures] == [
            rules.ZICAD,
            rules.AGGLOMERATION,
            rules.NIGHT,
        ]
        assert result.procedures[0].status == zones.REQUESTED
        assert result.planned_from == ""
    finally:
        destroy(dialog)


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
            "Take-off point (Mission tab)",
            "Area (Mission tab)",
        ]
    finally:
        zone_actions._ACTIONS.clear()
        page.shutdown()
        destroy(page)


def _parcels(project, names=("B 12", "A 7", "A 7", None)):
    """A layer of square parcels in Lambert-93, named in a field "nom"."""
    layer = QgsVectorLayer(
        "Polygon?crs=EPSG:2154&field=nom:string(20)&field=surface:double",
        "Parcelles",
        "memory",
    )
    features = []
    for index, name in enumerate(names):
        x, y = 770_000 + index * 100, 6_280_000
        feature = QgsFeature(layer.fields())
        feature.setAttributes([name, 1.0])
        feature.setGeometry(
            QgsGeometry.fromPolygonXY(
                [[QgsPointXY(x + dx, y + dy) for dx, dy in ((0, 0), (50, 0), (50, 50))]]
            )
        )
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer)
    return layer


def test_layers_and_names(qgis_app, personal_root, project):
    from Telepilot_FR.gui.layer_feature_dialog import LayerFeatureDialog

    parcels = _parcels(project)
    lines = QgsVectorLayer("LineString?crs=EPSG:4326", "Lignes", "memory")
    project.addMapLayer(lines)
    page = _page(project)
    try:
        page.create(SQUARE, [], "drawn")  # the layers of the flight zones
        assert zone_map.zone_layers(project) == [parcels]  # no lines, no zones
        assert zone_map.guess_name_field(parcels) == "nom"
        labels, total = zone_map.feature_labels(parcels, "nom")
        assert total == 4
        assert [text for _fid, text in labels][:2] == ["#4", "A 7 (#2)"]
        assert "B 12" in [text for _fid, text in labels]
        # The dialog: the active layer, the object selected in it.
        parcels.selectByIds([1])
        dialog = LayerFeatureDialog([parcels], parcels)
        try:
            assert dialog.field_combo.currentText() == "nom"
            assert dialog.label() == "B 12" and dialog.feature_id() == 1
            assert "4 objects" in dialog.count_label.text()
            dialog.feature_combo.setEditText("nothing")
            assert dialog.feature_id() is None
            ok = dialog.buttons.button(qenum(QDialogButtonBox, "StandardButton.Ok"))
            assert not ok.isEnabled()
        finally:
            destroy(dialog)
    finally:
        page.shutdown()
        destroy(page)


def test_new_zone_from_a_layer(qgis_app, personal_root, project):
    parcels = _parcels(project)
    form = Form("B 12 - vignes")
    page = _page(project, form=form)
    page._pick_feature = lambda layers: (layers[0], 1, "B 12")
    try:
        assert page.new_from_layer() is not None
        proposed = form.calls[-1][0]
        assert proposed.name == "B 12"  # the name of the object, proposed
        zone = page.selected_zone()
        assert zone.origin == zones.ORIGIN_LAYER and len(zone.outline) == 3
        lon, lat = zone.outline[0]
        assert 3.0 < lon < 4.5 and 43.0 < lat < 44.5  # Lambert-93 to WGS 84
        page._pick_feature = lambda layers: None  # cancelled
        assert page.new_from_layer() is None
        project.removeMapLayer(parcels.id())
        assert page.new_from_layer() is None  # no layer to choose
    finally:
        page.shutdown()
        destroy(page)


def test_third_party_exclusion(qgis_app, personal_root, project):
    """The perimeter kept in the zone, its rings drawn in metres around the
    outline, in the layer of the group; removed."""
    import math

    from qgis.core import QgsCoordinateTransform

    from Telepilot_FR.core import exclusion
    from Telepilot_FR.core.drone import Drone
    from Telepilot_FR.gui.exclusion_dialog import REMOVE

    c5 = Drone(name="M3E C5", class_mark="C5", mass_g=1050)
    answers = [exclusion.plan("STS", c5, 60)]
    page = ZonesPage(
        project=project,
        edit=Form(),
        ask=lambda *_: True,
        flights=list,
        edit_exclusion=lambda zone: answers.pop(0),
    )
    try:
        page.create([], [Takeoff(LON, LAT, "Seul")], "drawn")
        assert not page.exclusion_button.isEnabled()  # no outline
        assert "draw the outline first" in page.exclusion_label.text()
        page.create(SQUARE, [], "drawn")
        assert page.exclusion_button.isEnabled()
        assert page.exclusion_label.text() == "Third-party exclusion: not set"
        assert page.edit_exclusion() is not None
        zone = page.selected_zone()
        assert zone.exclusion.scenario == "STS-01"
        assert (
            "Third-party exclusion: STS-01, 60 m, M3E C5: 25 m around the zone"
            in page.exclusion_label.text()
        )
        assert "not searched yet" in page.exclusion_label.text()
        rings = zone_map.exclusion_rings(zone, project)
        assert [(ring.kind, outer) for ring, outer, _g in rings] == [
            (exclusion.INTERVENTION, 10),
            (exclusion.BUFFER, 25),
        ]
        # The intervention ring: about the perimeter × 10 m + π × 10² m².
        to_metres = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"),
            QgsCoordinateReferenceSystem("EPSG:2154"),
            project,
        )
        outline = QgsGeometry.fromPolygonXY([[QgsPointXY(*v) for v in SQUARE]])
        outline.transform(to_metres)
        ring = QgsGeometry(rings[0][2])
        ring.transform(to_metres)
        expected = outline.length() * 10 + math.pi * 100
        assert ring.area() == pytest.approx(expected, rel=0.02)
        assert not ring.intersects(outline.buffer(-1, 4))  # nothing inside
        layer = zone_map.find_layer(project, zone_map.EXCLUSION)
        assert layer is not None and layer.featureCount() == 2
        # The legend: only the rings there are (STS-01: not the A3 one).
        assert _legend(project, layer) == [
            "Intervention zone",
            "Free of uninvolved persons",
        ]
        # Removed.
        answers.append(REMOVE)
        assert page.edit_exclusion() is not None
        assert page.selected_zone().exclusion is None
        assert layer.featureCount() == 0
        assert _legend(project, layer) == []
    finally:
        page.shutdown()
        destroy(page)


def test_exclusion_dialog(qgis_app):
    from Telepilot_FR.core.drone import Drone
    from Telepilot_FR.gui.exclusion_dialog import ExclusionDialog

    c2 = Drone(name="Mavic", class_mark="C2", mass_g=915)
    c6 = Drone(name="Wing", class_mark="C6", mass_g=8000)
    zone = FlightZone(name="Vignes", outline=SQUARE, category="A2", max_height_m=50)
    dialog = ExclusionDialog(zone, [c2, c6])
    try:
        assert dialog.category_combo.currentData() == "A2"
        assert dialog.height_spin.value() == 50
        assert "30 m from uninvolved persons (A2)" in dialog.rings_label.text()
        assert dialog.low_speed_check.isEnabled()
        dialog.low_speed_check.setChecked(True)
        assert "5 m from uninvolved persons, low speed mode active" in (
            dialog.rings_label.text()
        )
        assert not dialog.remove_button.isVisibleTo(dialog)
        dialog.category_combo.setCurrentIndex(dialog.category_combo.findData("STS"))
        dialog.drone_combo.setCurrentIndex(dialog.drone_combo.findData(c6.id))
        assert not dialog.low_speed_check.isEnabled()
        assert "distance after the flight termination" in dialog.issues_label.text()
        plan = dialog.plan()
        assert plan.scenario == "STS-02" and plan.drone_name == "Wing"
        assert plan.date and not plan.low_speed
    finally:
        destroy(dialog)
    zone.exclusion = plan
    dialog = ExclusionDialog(zone, [c2, c6])
    try:
        assert dialog.remove_button.isVisibleTo(dialog)
        assert dialog.drone_combo.currentData() == c6.id
        dialog.remove_button.click()
        assert dialog.removed
    finally:
        destroy(dialog)


def test_what_crosses_the_perimeter(qgis_app):
    """The outer edge in Web Mercator, the search from the dialog (kept as
    long as the rings do not change), and the part of the PDF sheet."""
    from Telepilot_FR.core import crossing, exclusion, verification
    from Telepilot_FR.gui.exclusion_dialog import ExclusionDialog, sheet_part

    zone = FlightZone(name="Vignes", outline=SQUARE, category="A2", max_height_m=50)
    zone.exclusion = exclusion.plan("A2", None, 50)
    outer = zone_map.exclusion_outer(zone)
    x0, _y0 = offline.lonlat_to_mercator(LON, LAT)
    # 30 m on the ground to the west of the outline, in Web Mercator.
    west = min(x for x, _y in outer)
    assert west == pytest.approx(x0 - 30 / verification.ground_scale(LAT), abs=1)
    assert outer[0] != outer[-1]  # not closed
    assert zone_map.exclusion_outer(FlightZone(name="Point")) == []

    calls = []

    def runner(outline, on_done):
        calls.append(outline)
        on_done(
            crossing.Crossing(
                roads=[
                    {
                        "name": "Rue des Vignes",
                        "number": "",
                        "nature": "Route à 1 chaussée",
                        "count": 2,
                    }
                ],
                buildings={"Résidentiel": 3},
                dwellings=5,
            ),
            "",
        )

    dialog = ExclusionDialog(zone, [], runner=runner)
    try:
        assert "Not searched" in dialog.crossing_label.text()
        assert dialog.search()
        assert len(calls) == 1 and len(calls[0]) > 8
        text = dialog.crossing_label.text()
        assert "Roads (1): Rue des Vignes" in text
        assert "Buildings (3): Résidentiel 3 · 5 dwellings" in text
        assert dialog.plan().crossing is not None
        dialog.low_speed_check.setChecked(True)  # other rings
        assert "The rings changed: search again." in dialog.crossing_label.text()
        assert dialog.plan().crossing is None
        dialog.low_speed_check.setChecked(False)
        plan = dialog.plan()
        assert plan.crossing is not None and plan.crossing.date
    finally:
        destroy(dialog)
    zone.exclusion = plan
    title, image, warnings, lines = sheet_part(zone)
    assert title == "Third-party exclusion: Vignes" and image is None
    assert warnings == []
    assert "What crosses it:" in lines
    assert any(line.startswith("Roads (1)") for line in lines)
    assert sheet_part(FlightZone(name="Bare")) is None and sheet_part(None) is None


def test_zones_ticked_are_drawn_and_framed(
    qgis_app, personal_root, project, canvas, monkeypatch
):
    from Telepilot_FR.toolbelt import preferences

    preferences.set_hidden_zones(set())
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    form = Form()
    page = _page(project, canvas, form)
    try:
        for name, lon in (("West", 3.0), ("East", 5.0)):
            form.name = name
            square = [(lon, 43), (lon + 0.01, 43), (lon + 0.01, 43.01)]
            assert page.create(square, [], "drawn")
        east, west = [page.tree.topLevelItem(i) for i in range(2)]

        def framed(lon):
            """Whether the map shows the zone at this longitude."""
            to_map = QgsCoordinateTransform(
                QgsCoordinateReferenceSystem("EPSG:4326"),
                canvas.mapSettings().destinationCrs(),
                project,
            )
            return canvas.extent().contains(to_map.transform(QgsPointXY(lon, 43.005)))

        checked, unchecked = east.checkState(0), None
        layer = _layer(project, zone_map.OUTLINES)
        assert layer.featureCount() == 2

        page.all_check.click()  # all were ticked: none
        assert layer.featureCount() == 0
        unchecked = east.checkState(0)
        assert unchecked != checked
        west.setCheckState(0, checked)
        assert layer.featureCount() == 1
        assert framed(3.005)
        assert not framed(5.005)
        east.setCheckState(0, checked)
        assert layer.featureCount() == 2 and layer.subsetString() == ""
        assert framed(5.005)
        # Remembered, and ticked again when the zone is asked for.
        east.setCheckState(0, unchecked)
        page.refresh()
        east = page.tree.topLevelItem(0)
        assert east.checkState(0) == unchecked and layer.featureCount() == 1
        page.show_zone(page._items()[0][1].id)
        assert east.checkState(0) == checked and layer.featureCount() == 2
    finally:
        preferences.set_hidden_zones(set())
        destroy(page)


def test_the_specific_guide_is_always_a_source(qgis_app):
    """Listed in the exclusion dialog even for the open category."""
    from Telepilot_FR.core import exclusion
    from Telepilot_FR.gui.exclusion_dialog import ExclusionDialog

    zone = FlightZone(name="Source", outline=SQUARE)
    dialog = ExclusionDialog(zone, [])
    try:
        dialog.category_combo.setCurrentIndex(dialog.category_combo.findData("A3"))
        assert exclusion.SOURCES["specific"][1] in dialog.sources_label.text()
    finally:
        dialog.deleteLater()


def test_what_other_plugins_keep_for_a_zone(qgis_app, personal_root, project):
    """Listed under it, opened by a click, told before it is deleted."""
    questions, opened, errors = [], [], []
    flights = []
    page = _page(
        project,
        flights=lambda: flights,
        ask=lambda _title, text: questions.append(text),
    )

    def annotate(zone, ids):
        def fail():
            raise RuntimeError("boom")

        if zone.id not in ids or zone.name != "Vignes":
            return None
        entries = [(f"<Preset> {i}", lambda i=i: opened.append(i)) for i in range(5)]
        return ZoneAnnotation("Presets", [*entries, ("No", fail)], "6 presets.")

    zone_actions.set_error_handler(lambda key, exc: errors.append((key, str(exc))))
    annotators.register_zone("test", annotate)
    try:
        page.set_missions(lambda ids: [Mission(name="M")])
        page.create(SQUARE, [], "drawn")
        zone = page.selected_zone()
        text = page.annotations_label.text()
        assert text.startswith("Presets: 6<br>") and "&lt;Preset&gt; 0" in text
        assert "(and 1 more)" in text
        page.annotations_label.linkActivated.emit("2")
        page.annotations_label.linkActivated.emit("5")
        assert opened == [2] and errors == [("Presets", "boom")]
        flights.append(Flight.new(duration_min=45, zone_id=zone.id))
        page.refresh()
        assert not page.delete_selected()  # the answer is no
        for part in ("1 mission", "1 flight", "6 presets."):
            assert part in questions[0]
        annotators.unregister_zone("test")
        page.show_annotations()
        assert page.annotations_label.isHidden()
    finally:
        annotators.unregister_zone("test")
        zone_actions.set_error_handler(None)
        page.shutdown()
        destroy(page)


@pytest.mark.parametrize("end", ["finish_outline", "cancel_outline"])
def test_outline_whose_layer_left_the_project(
    qgis_app, personal_root, project, canvas, end
):
    """Another project opened while an outline is edited: QGIS deletes the
    temporary layer, and neither Finish nor Cancel ended the editing."""
    page = _page(project, canvas)
    try:
        page.create(SQUARE, [], "drawn")
        page.edit_outline()
        project.clear()
        getattr(page, end)()
        assert page._editor is None and page.tree.isEnabled()
        assert bool(page.status_label.text()) is (end == "finish_outline")
        assert page.selected_zone().outline == pytest.approx(SQUARE)
        assert page.edit_outline()  # and it can start again
        page.cancel_outline()
    finally:
        page.shutdown()
        destroy(page)
