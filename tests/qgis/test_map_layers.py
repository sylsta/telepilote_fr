# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The GeoPackages behind the layers of the flight zones: kept when the
project is closed, next to it if chosen, a colleague's file left alone,
updated when a team zone changes, and the export."""

import json
import shutil

import pytest
from qgis.core import QgsCoordinateReferenceSystem, QgsProject
from qgis.gui import QgsLayerTreeMapCanvasBridge, QgsMapCanvas
from qt_helpers import destroy

from Telepilot_FR.core import map_files
from Telepilot_FR.core.zone import FlightZone, Takeoff
from Telepilot_FR.gui import map_layers, zone_map
from Telepilot_FR.gui.zones_page import ZonesPage
from Telepilot_FR.toolbelt import preferences

LON, LAT = 3.8767, 43.6108
SQUARE = [
    (LON, LAT),
    (LON + 0.002, LAT),
    (LON + 0.002, LAT + 0.002),
    (LON, LAT + 0.002),
]


@pytest.fixture
def projects():
    """Makes projects, and clears them after the test."""
    made = []

    def make():
        made.append(QgsProject())
        return made[-1]

    yield make
    for project in made:
        project.clear()


@pytest.fixture(autouse=True)
def default_location(personal_root):
    preferences.set_map_location(map_files.PERSONAL)
    yield
    preferences.set_map_location(map_files.PERSONAL)


def _page(project, **kwargs):
    return ZonesPage(
        project=project,
        edit=lambda zone, libraries, library: (zone, library),
        ask=lambda *_: True,
        flights=list,
        **kwargs,
    )


def _close(page):
    page.shutdown()
    destroy(page)


def _create(page, name="Vignes"):
    page._edit = lambda zone, libraries, library: (
        setattr(zone, "name", name) or zone,
        library,
    )
    return page.create(SQUARE, [Takeoff(LON + 0.001, LAT + 0.001, "Haut")], "drawn")


def _layer(project, kind):
    return zone_map.find_layer(project, kind)


def _names(layer):
    return sorted(feature["name"] for feature in layer.getFeatures())


def test_nothing_added_without_zone(qgis_app, personal_root, projects):
    project = projects()
    page = _page(project)
    try:
        assert not project.mapLayers()
        assert not page.export_action.isEnabled()
    finally:
        _close(page)


def test_nothing_added_at_start(qgis_app, personal_root, projects):
    project = projects()
    page = _page(project)
    try:
        _create(page)
    finally:
        _close(page)
    # QGIS starts again: the zones are listed, the project is left empty.
    project = projects()
    canvas = QgsMapCanvas()
    page = _page(project, canvas=canvas)
    try:
        assert page.tree.topLevelItemCount() == 1
        assert not project.mapLayers()
        page.reload_libraries()  # the settings applied
        assert not project.mapLayers()
        # A zone selected by the user: its layers.
        page.tree.setCurrentItem(page.tree.topLevelItem(0))
        assert len(project.mapLayers()) == 3
        # Removed, the zone still selected: Zoom puts them back.
        project.removeAllMapLayers()
        assert page.zoom_to_selected()
        assert len(project.mapLayers()) == 3
    finally:
        _close(page)
        destroy(canvas)


def test_an_empty_project_gets_metres(qgis_app, personal_root, projects):
    from Telepilot_FR.core.flight import Flight
    from Telepilot_FR.gui import flights_page

    project = QgsProject.instance()  # the one the bridge of QGIS sets up
    project.clear()
    canvas = QgsMapCanvas()
    bridge = QgsLayerTreeMapCanvasBridge(project.layerTreeRoot(), canvas)
    page = _page(project, canvas=canvas, bridge=bridge)
    log = flights_page.FlightLogPage(
        drones=list,
        zones=list,
        pilots=list,
        edit=lambda flight, libraries, library: (flight, library),
        ask=lambda *_: True,
        canvas=canvas,
        bridge=bridge,
    )
    try:
        _create(page)
        for _ in range(3):
            qgis_app.processEvents()  # the bridge works a moment later
        assert project.crs().authid() == "EPSG:2154"
        assert canvas.mapSettings().destinationCrs().authid() == "EPSG:2154"
        assert bridge.autoSetupOnFirstLayer()  # switched on again
        # The canvas shows the zone.
        x, y = canvas.extent().center().x(), canvas.extent().center().y()
        assert 700_000 < x < 800_000 and 6_200_000 < y < 6_300_000

        # The flight log in an empty project too.
        project.clear()
        flight = Flight.new("2026-12-21T14:30:00+01:00", "Lattes", None)
        flight.lon, flight.lat = LON, LAT
        log.new_flight(flight)
        assert log.show_map() is not None
        for _ in range(3):
            qgis_app.processEvents()
        assert project.crs().authid() == "EPSG:2154"

        # A project with a layer keeps its CRS.
        project.setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
        page.tree.clearSelection()
        page.tree.setCurrentItem(page.tree.topLevelItem(0))
        assert page.zoom_to_selected()
        assert project.crs().authid() == "EPSG:3857"
    finally:
        _close(log)
        _close(page)
        project.clear()
        # The bridge before its canvas: it follows the current project, and
        # the next test that changes this project would make it write in a
        # canvas already destroyed (crash of the whole run).
        destroy(bridge)
        destroy(canvas)


def test_layers_stay_with_the_project(qgis_app, personal_root, projects, tmp_path):
    project = projects()
    page = _page(project)
    try:
        _create(page)
        outlines = _layer(project, "outlines")
        path = map_layers.layer_file(outlines)
        assert path == personal_root / "map" / map_files.ZONES_FILE
        assert outlines.providerType() == "ogr" and outlines.readOnly()
        assert not outlines.startEditing()
        assert project.write(str(tmp_path / "flight.qgz"))
    finally:
        _close(page)
    # Read again without the page: the plugin is not needed to see the zones.
    again = projects()
    assert again.read(str(tmp_path / "flight.qgz"))
    outlines = _layer(again, "outlines")
    assert outlines.isValid() and outlines.readOnly()
    assert _names(outlines) == ["Vignes"]
    assert _layer(again, "takeoffs").featureCount() == 1


def test_file_next_to_the_project(qgis_app, personal_root, projects, tmp_path):
    preferences.set_map_location(map_files.PROJECT)
    project = projects()
    page = _page(project)
    try:
        _create(page)
        # Not saved yet: in the folder of the plugin, and said so.
        path = map_layers.layer_file(_layer(project, "outlines"))
        assert path.parent == personal_root / "map"
        assert not page.notice.isHidden()
        folder = tmp_path / "mission"
        folder.mkdir()
        project.setFileName(str(folder / "flight.qgz"))  # as "Save" does
        assert map_files.same_path(
            map_layers.layer_file(_layer(project, "outlines")),
            folder / map_files.ZONES_FILE,
        )
        assert page.notice.isHidden()
        assert project.write()
    finally:
        _close(page)
    # The folder moved elsewhere (sent to a colleague, copied to a tablet):
    # the project has its zones with it.
    moved = tmp_path / "elsewhere"
    shutil.copytree(folder, moved)
    shutil.rmtree(folder)
    again = projects()
    assert again.read(str(moved / "flight.qgz"))
    assert _layer(again, "outlines").isValid()
    assert _names(_layer(again, "outlines")) == ["Vignes"]


def test_the_file_of_someone_else_is_kept(
    qgis_app, personal_root, projects, tmp_path, monkeypatch
):
    preferences.set_map_location(map_files.PROJECT)
    project_file = str(tmp_path / "shared.qgz")
    project = projects()
    project.setFileName(project_file)
    page = _page(project)
    try:
        _create(page, "Theirs")
        assert project.write()
    finally:
        _close(page)
    # Somebody else: another personal library, other profile identifier.
    other = tmp_path / "other"
    monkeypatch.setattr(preferences, "personal_root", lambda: other)
    from qgis.core import QgsSettings

    QgsSettings().remove(preferences.KEY_MAP_PERSONAL_ID)
    again = projects()
    page = _page(again)
    try:
        assert again.read(project_file)
        outlines = _layer(again, "outlines")
        assert _names(outlines) == ["Theirs"]  # not emptied
        assert not page.notice.isHidden()
        assert not page.notice.replace_button.isHidden()
        _create(page, "Mine")
        assert _names(outlines) == ["Theirs"]
        # "Save as" in another folder: their file goes with the project.
        copy = tmp_path / "copy"
        copy.mkdir()
        again.setFileName(str(copy / "shared.qgz"))
        assert map_layers.layer_file(outlines).parent == copy
        assert _names(outlines) == ["Theirs"]
        # Asked for: replaced by the zones found here.
        page.notice.replace_file()
        assert _names(outlines) == ["Mine"]
        assert page.notice.isHidden()
    finally:
        _close(page)


def test_old_temporary_layers_are_replaced(qgis_app, personal_root, projects):
    from qgis.core import QgsVectorLayer

    project = projects()
    old = QgsVectorLayer("Polygon?crs=EPSG:4326", "Outlines", "memory")
    old.setCustomProperty(zone_map.LAYER_PROPERTY, zone_map.OUTLINES)
    project.addMapLayer(old)
    page = _page(project)
    try:
        _create(page)
        assert len(project.mapLayers()) == 3
        assert _layer(project, "outlines").providerType() == "ogr"
    finally:
        _close(page)


def test_a_change_of_a_colleague_is_shown(qgis_app, personal_root, projects):
    project = projects()
    page = _page(project)
    try:
        path = _create(page)
        assert not page._watcher.check()  # our own save: nothing to do
        record = json.loads(path.read_text("utf-8"))
        record["name"] = "Renamed by Ana"
        path.write_text(json.dumps(record), encoding="utf-8")
        assert page._watcher.check()
        assert _names(_layer(project, "outlines")) == ["Renamed by Ana"]
        assert page.tree.topLevelItem(0).text(0) == "Renamed by Ana"
    finally:
        _close(page)


def test_export(qgis_app, personal_root, projects, tmp_path):
    from qgis.core import QgsVectorLayer

    project = projects()
    page = _page(project, ask_export=lambda default: str(tmp_path / "out.gpkg"))
    try:
        _create(page, "Vignes")
        _create(page, "Carrière")
        assert page.export_action.isEnabled()
        written = page.export_zones()
        layer = QgsVectorLayer(f"{written}|layername=outlines", "o", "ogr")
        assert _names(layer) == ["Carrière", "Vignes"]
        assert {f["library"] for f in layer.getFeatures()} == {"Personal"}
        # Only the zones listed.
        page.filter_edit.setText("vignes")
        data = json.loads(
            page.export_zones(str(tmp_path / "out.geojson")).read_text("utf-8")
        )
        found = [
            (f["properties"]["layer"], f["properties"]["name"])
            for f in data["features"]
        ]
        assert found == [("outline", "Vignes"), ("takeoff", "Vignes – Haut")]
        kml = page.export_zones(str(tmp_path / "out.kml")).read_text("utf-8")
        assert "<name>Vignes</name>" in kml and "Carrière" not in kml
        assert "<coordinates>3.8767000,43.6108000" in kml
    finally:
        _close(page)


def test_zone_without_geometry_left_out(qgis_app, projects):
    records = zone_map.zone_records([FlightZone(name="Empty")])
    assert not any(records.values())


def test_flight_log_layer(qgis_app, personal_root, projects, tmp_path):
    from Telepilot_FR.core.flight import Flight
    from Telepilot_FR.gui import flights_page

    def noted(place, lon):
        flight = Flight.new("2026-12-21T14:30:00+01:00", place, None)
        flight.lon, flight.lat = lon, LAT
        return flight

    project = projects()
    page = flights_page.FlightLogPage(
        project=project,
        drones=list,
        zones=list,
        pilots=list,
        edit=lambda flight, libraries, library: (flight, library),
        ask=lambda *_: True,
    )
    try:
        page.new_flight(noted("Lattes", LON))
        assert not project.mapLayers()  # only asked for
        layer = page.show_map()
        assert layer.providerType() == "ogr" and layer.readOnly()
        assert map_layers.layer_file(layer).name == map_files.FLIGHTS_FILE
        # The layer then follows the log.
        page.new_flight(noted("Mauguio", LON + 0.1))
        assert layer.featureCount() == 2
        assert project.write(str(tmp_path / "log.qgz"))
    finally:
        _close(page)
    again = projects()
    assert again.read(str(tmp_path / "log.qgz"))
    layer = flights_page.find_layer(again)
    assert layer.isValid() and layer.featureCount() == 2


def test_location_changed_in_the_settings(qgis_app, personal_root, projects, tmp_path):
    from Telepilot_FR.gui.settings_page import SettingsPage

    project = projects()
    project.setFileName(str(tmp_path / "flight.qgz"))
    page = _page(project)
    settings = SettingsPage(None, on_apply=page.reload_libraries)
    try:
        _create(page)
        outlines = _layer(project, "outlines")
        assert map_layers.layer_file(outlines).parent == personal_root / "map"
        for location, folder in (
            (map_files.PROJECT, tmp_path),
            (map_files.PERSONAL, personal_root / "map"),
        ):
            combo = settings.map_location_combo
            combo.setCurrentIndex(combo.findData(location))
            settings.apply()
            assert preferences.map_location() == location
            assert map_files.same_path(map_layers.layer_file(outlines).parent, folder)
            assert _names(outlines) == ["Vignes"]
    finally:
        destroy(settings)
        _close(page)


def test_project_opened_where_the_file_is_not(
    qgis_app, personal_root, projects, tmp_path
):
    project = projects()
    page = _page(project)
    try:
        _create(page)
        assert project.write(str(tmp_path / "flight.qgz"))
    finally:
        _close(page)
    # As on another computer: the file of the layers is not there.
    (personal_root / "map" / map_files.ZONES_FILE).unlink()
    again = projects()
    page = _page(again)
    try:
        assert again.read(str(tmp_path / "flight.qgz"))
        outlines = _layer(again, "outlines")
        assert outlines.isValid() and outlines.readOnly()
        assert _names(outlines) == ["Vignes"]
        assert outlines.renderer().type() == "RuleRenderer"
        assert len(again.mapLayers()) == 3
    finally:
        _close(page)
