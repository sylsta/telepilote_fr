# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""LiDAR HD downloads of the Data section, without the network: the
tile index and the tiles are given by the tests (small GeoTIFF files)."""

import pytest
from osgeo import gdal
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle
from qgis.gui import QgsMapCanvas
from qt_helpers import destroy

from Telepilot_FR.core import lidar
from Telepilot_FR.gui import layer_tree, lidar_download
from Telepilot_FR.gui.download_page import DownloadPage
from Telepilot_FR.gui.lidar_download import LidarDownloadTask
from Telepilot_FR.toolbelt import preferences

# Two kilometres of the grid near Montpellier, in Lambert-93.
BOX = (770_200.0, 6_279_200.0, 771_800.0, 6_279_800.0)


def _geotiff(tmp_path, name: str, x_km: int, north_km: int) -> bytes:
    """A 10 × 10 px GeoTIFF of one tile, as bytes."""
    path = tmp_path / name
    dataset = gdal.GetDriverByName("GTiff").Create(
        str(path), 10, 10, 1, gdal.GDT_Float32
    )
    dataset.SetGeoTransform((x_km * 1000, 100, 0, north_km * 1000, 0, -100))
    dataset.SetProjection(QgsCoordinateReferenceSystem("EPSG:2154").toWkt())
    dataset.GetRasterBand(1).Fill(42.0)
    dataset = None
    return path.read_bytes()


def _index(names):
    """Answer of the tile index for ``names``, MNT and MNS only."""
    features = []
    for name in names:
        props = {"coordonnees_nw": name.replace("_", "-")}
        for product in ("mnt", "mns"):
            props[f"url_{product}"] = (
                f"https://wms/?REQUEST=GetMap&FILENAME={name}_{product.upper()}.tif"
            )
        features.append({"type": "Feature", "properties": props, "geometry": None})
    return {"type": "FeatureCollection", "features": features}


def _fetch(tmp_path):
    def fetch(url):
        name = url.split("FILENAME=")[1]
        x, north = (int(v) for v in name.split("_")[:2])
        return _geotiff(tmp_path, f"src_{name}", x, north)

    return fetch


def _run(task):
    ok = task.run()
    task.finished(ok)
    return ok


def test_task_downloads_the_tiles_and_builds_vrts(qgis_app, tmp_path):
    # The grid has 0770_6280 and 0771_6280; only the first is published.
    results = []
    task = LidarDownloadTask(
        "Montpellier",
        tmp_path / "dl" / "montpellier",
        BOX,
        ["mnt", "mnh"],  # MNH not in the index: nothing for it
        on_done=results.append,
        fetch=_fetch(tmp_path),
        fetch_index=lambda url: _index(["0770_6280"]),
        pause=0,
    )
    assert _run(task)
    record = results[0].download
    assert record.files == {"mnt": ["mnt/0770_6280_MNT.tif"]}
    assert record.missing == ["0771_6280"]
    assert record.vrts == {"mnt": "mnt.vrt"}
    assert record.path("mnt.vrt").is_file()


def test_task_rge_alti_needs_no_index(qgis_app, tmp_path):
    # Only the RGE ALTI: every tile of the grid, no index read.
    asked = []

    def fetch(url):
        asked.append(url)
        name = url.split("FILENAME=")[1]  # RGEALTI_0770_6280_1M_LAMB93.tif
        x, north = (int(v) for v in name.split("_")[1:3])
        return _geotiff(tmp_path, f"src_{name}", x, north)

    task = LidarDownloadTask(
        "Alti",
        tmp_path / "dl" / "alti",
        BOX,
        [lidar.RGE_ALTI, lidar.RGE_ALTI_5M],
        fetch=fetch,
        fetch_index=lambda url: pytest.fail("no index for the RGE ALTI"),
        pause=0,
    )
    assert _run(task)
    record = task.result.download
    assert len(record.files[lidar.RGE_ALTI]) == 2 and record.missing == []
    assert len(record.files[lidar.RGE_ALTI_5M]) == 2
    assert record.vrts == {
        lidar.RGE_ALTI: "rgealti.vrt",
        lidar.RGE_ALTI_5M: "rgealti5.vrt",
    }
    assert all("ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES" in url for url in asked)


def test_task_point_clouds_written_to_files(qgis_app, tmp_path):
    # The point clouds go through fetch_file (streamed to the disk), get
    # no VRT, and a failed one is reported and leaves no file.
    def index(url):
        data = _index(["0770_6280", "0771_6280"])
        for feature in data["features"]:
            name = feature["properties"]["coordonnees_nw"].replace("-", "_")
            feature["properties"]["url_npl"] = f"https://dl/{name}.copc.laz"
        return data

    def fetch_file(url, path, cancelled):
        if "0771" in url:
            return False, "timeout"
        path.write_bytes(b"LAZ")
        return True, ""

    task = LidarDownloadTask(
        "Points",
        tmp_path / "dl" / "points",
        BOX,
        [lidar.POINT_CLOUD],
        fetch=lambda url: pytest.fail("no image for the point clouds"),
        fetch_index=index,
        fetch_file=fetch_file,
        pause=0,
    )
    assert _run(task)
    record = task.result.download
    assert record.files == {"npl": ["npl/0770_6280.copc.laz"]}
    assert record.vrts == {}
    assert task.result.failed == [("0771_6280.copc.laz", "timeout")]


def test_task_bd_topo_into_one_geopackage(page, project, tmp_path):
    # Each BD TOPO layer of the catalogue becomes a table of one file; a
    # layer whose service fails is reported. No index, no tiles.
    from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer

    def factory(source):
        if source.id == "runways":
            return None
        layer = QgsVectorLayer("Point?crs=EPSG:2154", source.id, "memory")
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(771_000, 6_279_500)))
        layer.dataProvider().addFeatures([feature])
        return layer

    task = LidarDownloadTask(
        "Topo",
        tmp_path / "dl" / "topo",
        BOX,
        [lidar.BD_TOPO],
        fetch=lambda url: pytest.fail("no tiles"),
        fetch_index=lambda url: pytest.fail("no index"),
        layer_factory=factory,
        pause=0,
    )
    assert _run(task)
    record = task.result.download
    assert record.files == {"bdtopo": ["bdtopo/bdtopo.gpkg"]}
    assert [title for title, _ in task.result.failed] == ["Aerodrome runways"]
    gpkg = record.path(lidar.BD_TOPO_FILE)
    # Keep the layer in a variable: a temporary one would be deleted (with
    # its provider) before subLayers() is called.
    whole = QgsVectorLayer(str(gpkg), "x", "ogr")
    tables = whole.dataProvider().subLayers()
    assert len(tables) == len(lidar.BD_TOPO_IDS) - 1
    buildings = QgsVectorLayer(f"{gpkg}|layername=buildings", "b", "ogr")
    assert buildings.isValid() and buildings.featureCount() == 1
    # In the project, with the data of their theme rather than the models,
    # the lines and the points above the buildings.
    page.add_to_project(record)
    group = layer_tree.find(project, "obstacles")
    names = [node.name() for node in group.children()]
    assert names[0] == "Power lines – Topo" and "Buildings – Topo" in names
    assert names.index("Aerodromes – Topo") > names.index("Buildings – Topo")
    assert layer_tree.find(project, layer_tree.MODELS) is None


def test_task_index_failed_or_cancelled(qgis_app, tmp_path):
    folder = tmp_path / "dl" / "x"
    task = LidarDownloadTask(
        "x", folder, BOX, ["mnt"], fetch_index=lambda url: None, pause=0
    )
    assert not _run(task) and task.result.index_failed
    task = LidarDownloadTask(
        "x",
        folder,
        BOX,
        ["mnt"],
        fetch=_fetch(tmp_path),
        fetch_index=lambda url: _index(["0770_6280"]),
        pause=0,
    )
    task.cancel()
    assert not _run(task) and task.result.cancelled
    assert not folder.exists()  # a cancelled download leaves nothing


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


@pytest.fixture
def page(personal_root, project):
    widget = DownloadPage(project=project, task_manager=False)
    yield widget
    widget.shutdown()
    destroy(widget)


def test_page_estimate_download_add_delete(page, project, tmp_path, monkeypatch):
    assert "Choose the area" in page.estimate_label.text()
    assert not page.download_lidar_button.isEnabled()
    page.picker.set_drawn_extent(
        QgsRectangle(*BOX), QgsCoordinateReferenceSystem("EPSG:2154")
    )
    estimate = page.refresh_estimate()
    # The drawn box, through Web Mercator and back: 2 to 4 tiles.
    assert 2 <= estimate.tiles <= 4 and estimate.products == ("mnt",)
    assert page.download_lidar_button.isEnabled()
    page.product_checks["mnt"].setChecked(False)
    assert "at least one" in page.estimate_label.text()
    page.product_checks["mns"].setChecked(True)

    page.name_edit.setText("Montpellier")
    task = page.download_lidar(confirm=lambda text: True)
    assert task is not None and page.download_lidar_button.isHidden()
    # The page started no task itself (task_manager=False): run it here.
    monkeypatch.setattr(task, "_fetch", _fetch(tmp_path))
    monkeypatch.setattr(task, "_fetch_index", lambda url: _index(["0770_6280"]))
    task._pause = 0
    assert _run(task)
    # Added to the project (ticked by default), listed on the page.
    group = layer_tree.find(project, layer_tree.MODELS)
    assert group is not None and len(group.findLayers()) == 1
    assert page.downloads_tree.topLevelItemCount() == 1
    assert page.selected_download().name == "Montpellier"
    assert page.delete_download(confirm=lambda text: True)
    assert lidar.downloads(preferences.personal_root()) == []


def test_page_refuses_above_the_limit(page, monkeypatch):
    monkeypatch.setattr(preferences, "download_thresholds", lambda: (1, 2))
    page.picker.set_drawn_extent(
        QgsRectangle(*BOX), QgsCoordinateReferenceSystem("EPSG:2154")
    )
    assert "Above the limit" in page.estimate_label.text()
    assert not page.download_lidar_button.isEnabled()
    assert page.download_lidar() is None


def _complete(page, tmp_path, monkeypatch, tiles):
    """Press Download and run the task here; the addresses it asked."""
    asked = []
    fetch = _fetch(tmp_path)

    def recording(url):
        asked.append(url.split("FILENAME=")[1])
        return fetch(url)

    task = page.download_lidar(confirm=lambda text: True)
    assert task is not None
    monkeypatch.setattr(task, "_fetch", recording)
    monkeypatch.setattr(task, "_fetch_index", lambda url: _index(tiles))
    task._pause = 0
    assert _run(task)
    return sorted(asked)


def test_page_same_name_adds_only_what_is_missing(page, project, tmp_path, monkeypatch):
    crs = QgsCoordinateReferenceSystem("EPSG:2154")
    page.picker.set_drawn_extent(QgsRectangle(*BOX), crs)
    tiles = lidar.tile_names(*page.picker.box_l93(0))
    page.name_edit.setText("Vignes")
    assert len(_complete(page, tmp_path, monkeypatch, tiles)) == len(tiles)

    # The same again: nothing to download, the button says so.
    page.name_edit.setText("Vignes")
    page.refresh_estimate()
    assert "already in the download" in page.estimate_label.text()
    assert not page.download_lidar_button.isEnabled()

    # A model more: only it is asked, in the same folder.
    page.product_checks["mns"].setChecked(True)
    assert "Completes the download" in page.estimate_label.text()
    asked = _complete(page, tmp_path, monkeypatch, tiles)
    assert len(asked) == len(tiles) and all("MNS" in name for name in asked)
    (record,) = lidar.downloads(preferences.personal_root())
    assert sorted(record.files) == ["mns", "mnt"]
    assert sorted(record.vrts) == ["mns", "mnt"]
    # One layer by model, the first one not added twice.
    group = layer_tree.find(project, layer_tree.MODELS)
    assert len(group.findLayers()) == 2
    assert page.add_to_project(record) == []
    # Asked again, unticked layers are shown again, and the map goes there.
    for node in group.findLayers():
        node.setItemVisibilityChecked(False)
    group.setItemVisibilityChecked(False)
    canvas = QgsMapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:2154"))
    canvas.setExtent(QgsRectangle(0, 0, 1000, 1000))
    monkeypatch.setattr(page, "_canvas", canvas)
    assert page.add_to_project(record) == []
    assert all(node.isVisible() for node in group.findLayers())
    extent = group.findLayers()[0].layer().extent()
    assert canvas.extent().intersects(extent)


def test_page_same_name_larger_area_then_cancelled(
    page, project, tmp_path, monkeypatch
):
    crs = QgsCoordinateReferenceSystem("EPSG:2154")
    page.picker.set_drawn_extent(QgsRectangle(*BOX), crs)
    first = lidar.tile_names(*page.picker.box_l93(0))
    page.name_edit.setText("Vignes")
    _complete(page, tmp_path, monkeypatch, first)
    (record,) = lidar.downloads(preferences.personal_root())
    (layer,) = project.mapLayers().values()
    width = layer.extent().width()

    xmin, ymin, xmax, ymax = BOX
    page.picker.set_drawn_extent(QgsRectangle(xmin, ymin, xmax + 2000, ymax), crs)
    larger = lidar.tile_names(*page.picker.box_l93(0))
    page.name_edit.setText("Vignes")
    # Cancelled after a first new tile: the download stays as it was.
    before = sorted(record.folder.rglob("*"))
    task = page.download_lidar(confirm=lambda text: True)
    fetch = _fetch(tmp_path)

    def cancelling(url):
        task.cancel()
        return fetch(url)

    monkeypatch.setattr(task, "_fetch", cancelling)
    monkeypatch.setattr(task, "_fetch_index", lambda url: _index(larger))
    task._pause = 0
    assert not _run(task) and task.result.cancelled
    assert lidar.read_download(record.folder) == record
    assert sorted(record.folder.rglob("*")) == before

    page.name_edit.setText("Vignes")
    asked = _complete(page, tmp_path, monkeypatch, larger)
    assert len(asked) == len(set(larger) - set(first))
    after = lidar.read_download(record.folder)
    assert len(after.files["mnt"]) == len(set(larger) | set(first))
    # The layer of the project shows the new tiles.
    assert after.vrts == {"mnt": "mnt-2.vrt"}
    assert list(project.mapLayers().values()) == [layer]
    assert layer.source().endswith("mnt-2.vrt")
    assert layer.extent().width() > width


def test_task_completes_the_bd_topo_only_when_needed(qgis_app, tmp_path):
    from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer

    asked = []

    def factory(source):
        asked.append(source.id)
        layer = QgsVectorLayer("Point?crs=EPSG:2154", source.id, "memory")
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(771_000, 6_279_500)))
        layer.dataProvider().addFeatures([feature])
        return layer

    def run(box, existing=None):
        folder = tmp_path / "dl" / "topo"
        task = LidarDownloadTask(
            "Topo",
            folder,
            box,
            [lidar.BD_TOPO],
            layer_factory=factory,
            pause=0,
            existing=existing,
        )
        assert _run(task)
        return task.result.download

    record = run(BOX)
    asked.clear()
    assert run(BOX, record).files == record.files and asked == []
    xmin, ymin, xmax, ymax = BOX
    larger = run((xmin, ymin, xmax + 2000, ymax), record)
    assert len(asked) == len(lidar.BD_TOPO_IDS)
    assert larger.files["bdtopo"] == ["bdtopo/bdtopo-2.gpkg"]
    assert larger.bd_topo_box == (xmin, ymin, xmax + 2000, ymax)


def _served(payload):
    """The address of a one-shot local server answering ``payload``."""
    import socket
    import threading

    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def answer():
        client, _address = server.accept()
        client.recv(4096)
        client.sendall(payload)
        client.close()
        server.close()

    threading.Thread(target=answer, daemon=True).start()
    return f"http://127.0.0.1:{server.getsockname()[1]}/cloud.laz"


def test_a_cut_connection_is_not_a_whole_file(tmp_path, monkeypatch):
    """A cloud of points cut in the middle was kept as complete."""
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    head = b"HTTP/1.1 200 OK\r\nContent-Length: "
    chunked = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n1000\r\nabc"
    target = tmp_path / "cloud.laz"
    for payload, whole in (
        (head + b"3\r\n\r\nabc", True),
        (head + b"5000\r\n\r\nabc", False),
        (chunked, False),
    ):
        ok, reason = lidar_download.download_to_file(
            _served(payload), target, lambda: False
        )
        assert ok is whole and target.exists() is whole and bool(reason) is not whole
        target.unlink(missing_ok=True)


def test_full_disk_is_reported(tmp_path, monkeypatch):
    """The task answers, and keeps the files already written."""
    from pathlib import Path

    written = []
    write_bytes = Path.write_bytes

    def full(self, data):
        if self.suffix == ".tif":
            written.append(self)
            if len(written) == 2:
                raise OSError(28, "No space left on device")
        return write_bytes(self, data)

    monkeypatch.setattr(Path, "write_bytes", full)
    done = []
    task = lidar_download.LidarDownloadTask(
        "t",
        tmp_path / "t",
        (770000, 6280000, 772900, 6280900),
        ("rgealti",),
        on_done=done.append,
        fetch=lambda _url: b"x",
        pause=0,
    )
    task.finished(task.run())
    assert len(written) == 2  # the third tile is not asked for nothing
    assert "No space" in done[0].failed[0][1]
    assert len(done[0].download.files["rgealti"]) == 1
