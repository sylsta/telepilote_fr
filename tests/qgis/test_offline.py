# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Offline areas with QGIS: download task, switch, extents, page section.

No network: the tiles come from a fake ``fetch`` and the objects from a
memory layer. The download task is run in the test's thread (``run`` then
``finished``), as QGIS's task manager would in the background.
"""

import pytest
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsVectorFileWriter,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import QBuffer, QByteArray, QIODevice
from qgis.PyQt.QtGui import QColor, QImage
from qt_helpers import destroy

from Telepilot_FR.core import offline
from Telepilot_FR.gui import layer_loader
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui.offline_page import OfflinePage
from Telepilot_FR.toolbelt.compat import qenum

#: Take-off point near Montpellier, and a small area around it (the margin
#: of 1 km is added by the page; the tests plan the box directly).
LON, LAT = 3.88, 43.61


def _box(half_m=300):
    x, y = offline.lonlat_to_mercator(LON, LAT)
    return offline.Box(x - half_m, y - half_m, x + half_m, y + half_m)


def _png() -> bytes:
    image = QImage(256, 256, qenum(QImage, "Format.Format_ARGB32"))
    image.fill(QColor(200, 30, 30, 128))
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(qenum(QIODevice, "OpenModeFlag.WriteOnly"))
    image.save(buffer, "PNG")
    return bytes(data)


PNG = _png()


def _points_layer(name="objects"):
    """Memory layer with one point in the area and one far away."""
    layer = QgsVectorLayer("Point?crs=EPSG:4326&field=name:string", name, "memory")
    features = []
    for label, lon, lat in (("in", LON, LAT), ("out", LON + 1, LAT + 1)):
        feature = QgsFeature(layer.fields())
        feature.setAttribute("name", label)
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


def _geojson_options():
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GeoJSON"
    return options


def _run(task):
    ok = task.run()
    task.finished(ok)
    return ok


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


def test_download_task_writes_the_area(qgis_app, tmp_path):
    box = _box()
    area_plan = offline.plan(["plan_ign", "power_lines", "sia_uas_zones"], box)
    results = []
    task = offline_gui.DownloadTask(
        "Montpellier",
        tmp_path / "montpellier",
        area_plan,
        on_done=results.append,
        fetch=lambda url: PNG,
        layer_factory=lambda source: _points_layer(),
        pause=0,
    )
    assert _run(task)
    area = results[0].area
    assert area.name == "Montpellier" and not results[0].failed
    assert set(area.layers) == {"plan_ign", "power_lines"}  # SIA: local file
    tiles = area.path_of("plan_ign")
    assert offline.read_tile(tiles, 17, *offline.tile_range(box, 17)[::2]) == PNG
    raster = QgsRasterLayer(str(tiles), "plan", "gdal")
    assert raster.isValid(), raster.error().summary()
    objects = QgsVectorLayer(f"{area.path_of('power_lines')}|layername=power_lines")
    assert objects.isValid()
    # Only the objects of the area.
    assert [f["name"] for f in objects.getFeatures()] == ["in"]


def test_missing_tiles_are_reported(qgis_app, tmp_path):
    area_plan = offline.plan(["plan_ign", "power_lines"], _box())
    task = offline_gui.DownloadTask(
        "No tiles",
        tmp_path / "no-tiles",
        area_plan,
        fetch=lambda url: None,
        layer_factory=lambda source: _points_layer(),
        pause=0,
    )
    assert _run(task)  # the objects were downloaded
    assert [layer_id for layer_id, _ in task.result.failed] == ["plan_ign"]
    assert task.result.area.layers == {"power_lines": "power_lines.gpkg"}
    assert not (tmp_path / "no-tiles" / "plan_ign.mbtiles").exists()


def test_holes_in_a_map_are_told(qgis_app, tmp_path):
    """A map kept with a few tiles missing was announced as whole."""
    answers = iter([None, None])
    task = offline_gui.DownloadTask(
        "Holes",
        tmp_path / "holes",
        offline.plan(["plan_ign"], _box()),
        fetch=lambda url: next(answers, PNG),
        pause=0,
    )
    assert _run(task) and task.result.failed == []
    ((layer_id, stored, asked),) = task.result.incomplete
    assert layer_id == "plan_ign" and stored == asked - 2


def test_cancelled_download_leaves_nothing(qgis_app, tmp_path):
    folder = tmp_path / "cancelled"
    task = offline_gui.DownloadTask(
        "Cancelled",
        folder,
        offline.plan(["plan_ign"], _box()),
        fetch=lambda url: PNG,
        pause=0,
    )
    task.cancel()
    assert not _run(task)
    assert task.result.cancelled and not folder.exists()


def _prepared_area(tmp_path) -> offline.Area:
    task = offline_gui.DownloadTask(
        "Area",
        tmp_path / "area",
        offline.plan(["plan_ign", "power_lines"], _box()),
        fetch=lambda url: PNG,
        layer_factory=lambda source: _points_layer(),
        pause=0,
    )
    assert _run(task)
    return task.result.area


def test_go_offline_and_back_online(qgis_app, tmp_path, project):
    area = _prepared_area(tmp_path)
    # "Online" layers of the project: a GeoJSON file standing for the WFS
    # service, and another MBTiles file standing for the WMTS service.
    # (Not a memory layer: the memory provider adds a new "uid" to its
    # source each time it is set, so the source could not be compared,
    # and its objects would be lost when going back.)
    online_objects = tmp_path / "online.geojson"
    error, *_ = QgsVectorFileWriter.writeAsVectorFormatV3(
        _points_layer(),
        str(online_objects),
        QgsProject.instance().transformContext(),
        _geojson_options(),
    )
    assert error == qenum(QgsVectorFileWriter, "WriterError.NoError")
    vector = QgsVectorLayer(str(online_objects), "Power lines", "ogr")
    assert vector.featureCount() == 2
    vector.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "power_lines")
    online_tiles = tmp_path / "online.mbtiles"
    with offline.MBTilesWriter(online_tiles, "x", "image/png", _box(), [10]) as out:
        x0, _, y0, _ = offline.tile_range(_box(), 10)
        out.put(10, x0, y0, PNG)
    raster = QgsRasterLayer(str(online_tiles), "Plan IGN", "gdal")
    raster.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "plan_ign")
    raster.setOpacity(0.5)
    other = _points_layer("Mine")  # not from the catalogue: untouched
    project.addMapLayers([vector, raster, other])
    vector_source, raster_source = vector.source(), raster.source()

    report = offline_gui.go_offline(project, area)
    assert sorted(report.switched) == ["Plan IGN", "Power lines"]
    assert vector.providerType() == "ogr" and "power_lines.gpkg" in vector.source()
    assert raster.source() == str(area.path_of("plan_ign"))
    assert raster.isValid() and raster.opacity() == pytest.approx(0.5)
    assert vector.featureCount() == 1
    assert other.providerType() == "memory"
    assert offline_gui.current_area(project).folder == area.folder

    report = offline_gui.go_online(project)
    assert sorted(report.switched) == ["Plan IGN", "Power lines"]
    assert vector.providerType() == "ogr" and vector.source() == vector_source
    assert vector.featureCount() == 2  # the "service" again, all its objects
    assert raster.source() == raster_source and raster.isValid()
    assert not offline_gui.is_offline(vector)
    assert offline_gui.current_area(project) is None


def test_layers_missing_from_the_area_stay_online(qgis_app, tmp_path, project):
    area = _prepared_area(tmp_path)
    buildings = _points_layer("Buildings")
    buildings.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "buildings")
    project.addMapLayer(buildings)
    report = offline_gui.go_offline(project, area)
    assert report.missing == ["Buildings"] and not report.switched
    assert buildings.providerType() == "memory"


def test_flypath_box(qgis_app, project):
    assert offline_gui.flypath_box(project) is None
    group = project.layerTreeRoot().insertGroup(0, "FlyPath")
    group.setCustomProperty("flypath_group", True)
    path = QgsVectorLayer("Point?crs=EPSG:4326", "waypoints", "memory")
    feature = QgsFeature()
    feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(LON, LAT)))
    path.dataProvider().addFeatures([feature])
    path.updateExtents()
    project.addMapLayer(path, False)
    group.addLayer(path)
    box = offline_gui.flypath_box(project)
    x, y = offline.lonlat_to_mercator(LON, LAT)
    assert box.xmin == pytest.approx(x, abs=1) and box.ymax == pytest.approx(y, abs=1)
    # A single point: the margin makes it an area.
    assert box.buffered(1_000).ground_size()[0] == pytest.approx(2_000, rel=0.01)


def test_canvas_box(qgis_app, project):
    canvas = QgsMapCanvas()
    try:
        canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
        canvas.setExtent(QgsRectangle(765_000, 6_276_000, 775_000, 6_286_000))
        box = offline_gui.canvas_box(canvas, project)
        width, height = box.ground_size()
        assert 9_000 < width < 30_000 and 9_000 < height < 30_000
    finally:
        destroy(canvas)


def test_offline_page(qgis_app, personal_root, project):
    canvas = QgsMapCanvas()
    page = OfflinePage(project=project, canvas=canvas, task_manager=False)
    page.extent_combo.setCurrentIndex(page.extent_combo.findData("map"))
    try:
        canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
        b = _box()
        canvas.setExtent(QgsRectangle(b.xmin, b.ymin, b.xmax, b.ymax))
        assert page.refresh_estimate() is None  # no catalogue layer yet
        assert not page.prepare_button.isEnabled()

        layer = _points_layer("Power lines")
        layer.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "power_lines")
        project.addMapLayer(layer)  # layersAdded: the estimate follows
        assert page.last_plan is not None
        assert page.prepare_button.isEnabled()
        assert "MB" in page.estimate_label.text()

        page.name_edit.setText("Field test")
        task = page.prepare(confirm=lambda text: True)
        assert task is not None and not page.prepare_button.isVisibleTo(page)
        task._layer_factory = lambda source: _points_layer()
        task._pause = 0
        _run(task)
        assert page.areas_tree.topLevelItemCount() == 1
        assert page.areas_tree.currentItem().text(0) == "Field test"
        assert not page.empty_label.isVisibleTo(page)

        page.use_offline()
        assert layer.providerType() == "ogr"
        assert page.online_button.isEnabled()
        assert "Field test" in page.state_label.text()
        # The area in use cannot be deleted.
        assert not page.delete_button.isEnabled()
        assert not page.delete_area(confirm=lambda text: True)
        page.back_online()
        assert layer.providerType() == "memory"
        assert not page.online_button.isEnabled()
        # Online again: it can be deleted, after confirmation.
        assert page.delete_button.isEnabled()
        assert not page.delete_area(confirm=lambda text: False)
        assert page.areas_tree.topLevelItemCount() == 1
        assert page.delete_area(confirm=lambda text: True)
        assert page.areas_tree.topLevelItemCount() == 0
        assert offline.areas(personal_root) == []
    finally:
        destroy(page)
        destroy(canvas)


def test_too_large_area_is_refused(qgis_app, personal_root, project, monkeypatch):
    canvas = QgsMapCanvas()
    page = OfflinePage(project=project, canvas=canvas, task_manager=False)
    page.extent_combo.setCurrentIndex(page.extent_combo.findData("map"))
    try:
        layer = _points_layer("Power lines")
        layer.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "power_lines")
        project.addMapLayer(layer)
        canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
        b = _box()
        canvas.setExtent(QgsRectangle(b.xmin, b.ymin, b.xmax, b.ymax))
        informed = []
        monkeypatch.setattr(
            "Telepilot_FR.gui.dialogs.inform", lambda *args: informed.append(args)
        )
        # Thresholds below the estimate of one object layer (2 MB).
        monkeypatch.setattr(
            "Telepilot_FR.toolbelt.preferences.offline_thresholds",
            lambda: (2**19, 2**20),
        )
        assert page.prepare(confirm=lambda text: True) is None
        assert informed
        # Between the two thresholds: asked, and "No" starts nothing.
        monkeypatch.setattr(
            "Telepilot_FR.toolbelt.preferences.offline_thresholds",
            lambda: (2**20, 2**30),
        )
        assert page.prepare(confirm=lambda text: False) is None
        assert page.prepare(confirm=lambda text: True) is not None
    finally:
        destroy(page)
        destroy(canvas)


def test_cancel_from_the_page(qgis_app, personal_root, project):
    canvas = QgsMapCanvas()
    page = OfflinePage(project=project, canvas=canvas, task_manager=False)
    page.extent_combo.setCurrentIndex(page.extent_combo.findData("map"))
    try:
        layer = _points_layer("Power lines")
        layer.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "power_lines")
        project.addMapLayer(layer)
        canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
        b = _box()
        canvas.setExtent(QgsRectangle(b.xmin, b.ymin, b.xmax, b.ymax))
        task = page.prepare(confirm=lambda text: True)
        # While downloading: progress and Cancel instead of the button,
        # the choices of the area locked.
        assert page.cancel_button.isVisibleTo(page)
        assert page.progress_bar.isVisibleTo(page)
        assert not page.prepare_button.isVisibleTo(page)
        assert not page.name_edit.isEnabled()
        page.cancel_download()
        assert task.isCanceled() and not page.cancel_button.isEnabled()
        _run(task)
        # Nothing left, the page ready again.
        assert task.result.cancelled
        assert offline.areas(personal_root) == []
        assert page.areas_tree.topLevelItemCount() == 0
        assert page.prepare_button.isVisibleTo(page)
        assert not page.cancel_button.isVisibleTo(page)
        assert page.name_edit.isEnabled()
    finally:
        destroy(page)
        destroy(canvas)


def test_only_visible_layers_are_taken(qgis_app, personal_root, project):
    canvas = QgsMapCanvas()
    page = OfflinePage(project=project, canvas=canvas, task_manager=False)
    try:
        page.extent_combo.setCurrentIndex(page.extent_combo.findData("map"))
        canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
        b = _box()
        canvas.setExtent(QgsRectangle(b.xmin, b.ymin, b.xmax, b.ymax))
        shown = _points_layer("Power lines")
        shown.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "power_lines")
        hidden = _points_layer("Buildings")
        hidden.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "buildings")
        project.addMapLayers([shown, hidden])
        assert page.layer_ids() == ["power_lines", "buildings"]
        project.layerTreeRoot().findLayer(hidden.id()).setItemVisibilityChecked(False)
        # The estimate follows the layer tree.
        assert page.layer_ids() == ["power_lines"]
        assert [lp.id for lp in page.last_plan.layers] == ["power_lines"]
        assert "Power lines" in page.estimate_label.toolTip()
    finally:
        destroy(page)
        destroy(canvas)


def test_drawn_rectangle_and_outline(qgis_app, personal_root, project):
    canvas = QgsMapCanvas()
    page = OfflinePage(project=project, canvas=canvas, task_manager=False)
    try:
        layer = _points_layer("Power lines")
        layer.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "power_lines")
        project.addMapLayer(layer)
        # The default: a rectangle to draw; nothing drawn yet.
        assert page.extent_combo.currentData() == "drawn"
        assert page.refresh_estimate() is None
        assert "Draw" in page.estimate_label.text()
        # Drawn in Lambert-93 (the map tool gives the map CRS).
        lambert = QgsCoordinateReferenceSystem("EPSG:2154")
        page.set_drawn_extent(
            QgsRectangle(770_000, 6_279_000, 772_000, 6_281_000), lambert
        )
        box = page.area_box()
        width, height = box.ground_size()
        # 2 km drawn, plus 1 km of margin on each side.
        assert width == pytest.approx(4_000, rel=0.02)
        assert height == pytest.approx(4_000, rel=0.02)
        assert page.last_plan is not None
        # The outline is on the map while the page is shown, not otherwise.
        page.show()
        page.refresh_estimate()
        assert page.rubber_band.isVisible()
        assert page.rubber_band.numberOfVertices() >= 4
        page.hide()
        assert not page.rubber_band.isVisible()
        page.shutdown()
        assert page.rubber_band is None
    finally:
        destroy(page)
        destroy(canvas)


def test_warns_when_no_base_map_is_taken(qgis_app, personal_root, project):
    canvas = QgsMapCanvas()
    page = OfflinePage(project=project, canvas=canvas, task_manager=False)
    try:
        page.extent_combo.setCurrentIndex(page.extent_combo.findData("map"))
        canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
        b = _box()
        canvas.setExtent(QgsRectangle(b.xmin, b.ymin, b.xmax, b.ymax))
        osm = _points_layer("OpenStreetMap")
        osm.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "osm")
        lines = _points_layer("Power lines")
        lines.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "power_lines")
        project.addMapLayers([osm, lines])
        assert page.last_plan.excluded == ["osm"]
        assert "Plan IGN" in page.estimate_label.text()
        plan_ign = _points_layer("Plan IGN")
        plan_ign.setCustomProperty(layer_loader.LAYER_ID_PROPERTY, "plan_ign")
        project.addMapLayer(plan_ign)
        assert "Plan IGN" not in page.estimate_label.text()
    finally:
        destroy(page)
        destroy(canvas)
