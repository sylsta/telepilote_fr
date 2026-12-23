# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""LiDAR HD tiles: grid, estimate, index, downloads on disk."""

import json
from urllib.parse import parse_qs, urlparse

from Telepilot_FR.core import lidar

# Answer of the tile index for two tiles near Montpellier (as returned by
# the Géoplateforme, addresses shortened to what is read).
WMS = (
    "https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&EXCEPTIONS=text/xml"
    "&REQUEST=GetMap&LAYERS=IGNF_LIDAR-HD_{p}_ELEVATION.ELEVATIONGRIDCOVERAGE."
    "LAMB93&FORMAT=image/geotiff&STYLES=&CRS=EPSG:2154"
    "&BBOX={x0},{y0},{x1},{y1}&WIDTH=2000&HEIGHT=2000"
    "&FILENAME=LHD_FXX_{name}_{p}_O_0M50_LAMB93_IGN69.tif"
)


def _feature(name, mnh=True):
    x, north = (int(v) for v in name.split("_"))
    bbox = dict(x0=x * 1000 - 0.25, y0=(north - 1) * 1000 + 0.25)
    bbox.update(x1=bbox["x0"] + 1000, y1=bbox["y0"] + 1000)
    props = {
        "coordonnees_nw": name.replace("_", "-"),
        "url_mnt": WMS.format(p="MNT", name=name, **bbox),
        "url_mns": WMS.format(p="MNS", name=name, **bbox),
        "url_npl": f"https://data.geopf.fr/telechargement/download/x/{name}.copc.laz",
    }
    if mnh:
        props["url_mnh"] = WMS.format(p="MNH", name=name, **bbox)
    return {"type": "Feature", "properties": props, "geometry": None}


def test_tile_names():
    # One tile, exactly on the kilometre grid: named by its NW corner.
    assert lidar.tile_names(771_000, 6_279_000, 772_000, 6_280_000) == ["0771_6280"]
    # 2 × 2 km straddling the grid: 3 × 3 tiles, north to south.
    names = lidar.tile_names(770_500, 6_278_500, 772_500, 6_280_500)
    assert names[:3] == ["0770_6281", "0771_6281", "0772_6281"]
    assert names[-1] == "0772_6279" and len(names) == 9
    # A single point: its tile.
    assert lidar.tile_names(771_400, 6_279_600, 771_400, 6_279_600) == ["0771_6280"]
    assert lidar.tile_names(1, 1, 0, 0) == []


def test_plan_and_status():
    box = (770_500, 6_278_500, 772_500, 6_280_500)
    estimate = lidar.plan(box, ["mns", "mnt"])
    assert estimate.products == ("mnt", "mns")  # page order
    assert estimate.tiles == 9 and estimate.files == 18
    assert estimate.bytes == 18 * lidar.TILE_BYTES == 18 * 16_000_000
    assert estimate.status() == lidar.PLAN_OK
    assert estimate.status(warn=100, limit=10**12) == lidar.PLAN_WARN
    assert estimate.status(warn=1, limit=2) == lidar.PLAN_TOO_BIG
    assert lidar.plan(box, []).status() == lidar.PLAN_EMPTY


def test_index_url():
    url = lidar.index_url((770_500, 6_278_500, 772_500, 6_280_500), start=1000)
    parsed = urlparse(url)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == lidar.INDEX_WFS
    params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
    assert params["TYPENAMES"] == "IGNF_LIDAR-HD_METADONNEE:metadata"
    assert params["BBOX"] == "770500.00,6278500.00,772500.00,6280500.00,EPSG:2154"
    assert params["OUTPUTFORMAT"] == "application/json"
    assert params["STARTINDEX"] == "1000"


def test_parse_index_and_file_names():
    data = {
        "type": "FeatureCollection",
        "features": [_feature("0771_6280"), _feature("0770_6281", mnh=False), {}],
    }
    tiles = lidar.parse_index(data)
    assert [t.name for t in tiles] == ["0770_6281", "0771_6280"]
    assert set(tiles[1].urls) == {"mnt", "mns", "mnh", "npl"}
    assert "mnh" not in tiles[0].urls  # no address: left out
    assert tiles[1].points_url.endswith("0771_6280.copc.laz")
    assert (
        lidar.file_name(tiles[1].urls["mnt"], "x.tif")
        == "LHD_FXX_0771_6280_MNT_O_0M50_LAMB93_IGN69.tif"
    )
    assert lidar.file_name(tiles[1].points_url, "x") == "0771_6280.copc.laz"
    assert lidar.file_name("https://h/?FILENAME=../../etc/passwd", "x") == "passwd"
    assert lidar.parse_index(None) == []


def test_downloads_on_disk(tmp_path):
    folder = lidar.new_download_folder(tmp_path, "Pic Saint-Loup")
    assert folder == tmp_path / "downloads" / "pic-saint-loup"
    record = lidar.Download(
        name="Pic Saint-Loup",
        folder=folder,
        box_l93=(770_500.0, 6_278_500.0, 772_500.0, 6_280_500.0),
        files={"mnt": ["mnt/a.tif"]},
        vrts={"mnt": "mnt.vrt"},
        missing=["0772_6279"],
    )
    lidar.write_download(record)
    (folder / "mnt").mkdir()
    (folder / "mnt" / "a.tif").write_bytes(b"12345")
    # A second one with the same name gets its own folder.
    assert lidar.new_download_folder(tmp_path, "Pic Saint-Loup").name == (
        "pic-saint-loup-2"
    )
    found = lidar.downloads(tmp_path)
    assert [d.name for d in found] == ["Pic Saint-Loup"]
    again = found[0]
    assert again.files == {"mnt": ["mnt/a.tif"]} and again.missing == ["0772_6279"]
    assert again.box_l93 == record.box_l93
    assert lidar.download_size(again) >= 5
    # Only a download folder is ever deleted.
    outsider = lidar.Download("x", tmp_path / "elsewhere")
    assert not lidar.delete_download(tmp_path, outsider)
    assert lidar.delete_download(tmp_path, again)
    assert lidar.downloads(tmp_path) == []


def test_point_cloud_estimate():
    # A point cloud tile is counted 1 GB: 9 tiles go over the default
    # limit of 5 GB.
    box = (770_500, 6_278_500, 772_500, 6_280_500)
    estimate = lidar.plan(box, ["npl"])
    assert estimate.bytes == 9 * 1_000_000_000
    assert estimate.status() == lidar.PLAN_TOO_BIG
    one = lidar.plan((771_100, 6_279_100, 771_900, 6_279_900), ["npl"])
    assert one.tiles == 1 and one.status() == lidar.PLAN_OK


def test_rge_alti():
    # On the same grid, 1000 × 1000 px of 1 m, about 4 MB a tile.
    assert lidar.tile_box("0771_6280") == (771_000, 6_279_000, 772_000, 6_280_000)
    url = lidar.rge_alti_url("0771_6280")
    params = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    assert params["LAYERS"] == "ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES"
    assert params["STYLES"] == "normal"  # raw altitudes
    assert params["BBOX"] == "771000,6279000,772000,6280000"
    assert params["WIDTH"] == params["HEIGHT"] == "1000"
    assert params["FORMAT"] == "image/geotiff"
    assert lidar.file_name(url, "x") == "RGEALTI_0771_6280_1M_LAMB93.tif"
    box = (770_500, 6_278_500, 772_500, 6_280_500)  # 9 tiles
    estimate = lidar.plan(box, ["rgealti", "mnt"])
    assert estimate.products == ("mnt", "rgealti")
    assert estimate.bytes == 9 * (16_000_000 + 4_000_000)
    # At 5 m: the same tile at 200 × 200 px, 25 times lighter.
    url5 = lidar.rge_alti_url("0771_6280", lidar.RGE_ALTI_5M)
    params5 = {k: v[0] for k, v in parse_qs(urlparse(url5).query).items()}
    assert params5["WIDTH"] == params5["HEIGHT"] == "200"
    assert params5["BBOX"] == params["BBOX"]
    assert lidar.file_name(url5, "x") == "RGEALTI_0771_6280_5M_LAMB93.tif"
    estimate5 = lidar.plan(box, ["rgealti5", "rgealti"])
    assert estimate5.products == ("rgealti", "rgealti5")
    assert estimate5.bytes == 9 * (4_000_000 + 160_000)


def test_bd_topo_estimate():
    from Telepilot_FR.core import layer_catalog as catalog

    box = (770_500, 6_278_500, 772_500, 6_280_500)  # 9 km² of grid
    estimate = lidar.plan(box, ["bdtopo"])
    assert estimate.bytes == 9 * 2_000_000
    # Only BD TOPO layers of the catalogue.
    assert all(
        catalog.BY_ID[i].layer.startswith("BDTOPO_V3:") for i in lidar.BD_TOPO_IDS
    )


def _held(tmp_path, products_tiles, **kwargs):
    """A download holding a file for each ``product: [tile, …]``."""
    record = lidar.Download(name="Vignes", folder=tmp_path / "vignes", **kwargs)
    for product, tiles in products_tiles.items():
        for tile in tiles:
            relative = f"{product}/LHD_FXX_{tile}_{product.upper()}_O_0M50.tif"
            record.path(relative).parent.mkdir(parents=True, exist_ok=True)
            record.path(relative).write_bytes(b"x")
            record.files.setdefault(product, []).append(relative)
    return record


def test_plan_counts_only_the_missing_files(tmp_path):
    box = (770_200.0, 6_279_200.0, 771_800.0, 6_279_800.0)  # two tiles
    record = _held(tmp_path, {"mnt": ["0770_6280", "0771_6280"]})
    assert lidar.tiles_held(record, "mnt") == {"0770_6280", "0771_6280"}
    estimate = lidar.plan(box, ["mnt", "mns"], record)
    assert estimate.files == 2 and estimate.bytes == 2 * lidar.TILE_BYTES
    assert lidar.plan(box, ["mnt"], record).status() == lidar.PLAN_EMPTY
    # A file removed from the disk is asked again.
    record.path(record.files["mnt"][0]).unlink()
    assert lidar.plan(box, ["mnt"], record).files == 1


def test_the_download_to_complete(tmp_path):
    box = (770_000.0, 6_279_000.0, 771_000.0, 6_280_000.0)
    record = _held(tmp_path, {}, box_l93=box)
    found = lidar.download_to_complete
    assert found([record], " vignes ", box) is record
    assert found([record], "Vignes 2", box) is None
    # The same name for another place, even next to it: another download.
    beside = (771_000.0, 6_279_000.0, 772_000.0, 6_280_000.0)
    assert found([record], "Vignes", beside) is None


def test_bd_topo_area_is_kept(tmp_path):
    box = (770_000.0, 6_279_000.0, 771_000.0, 6_280_000.0)
    record = _held(tmp_path, {}, box_l93=box, bd_topo_box=box)
    record.files[lidar.BD_TOPO] = [lidar.BD_TOPO_FILE]
    record.path(lidar.BD_TOPO_FILE).parent.mkdir(parents=True)
    record.path(lidar.BD_TOPO_FILE).write_bytes(b"x")
    lidar.write_download(record)
    read = lidar.read_download(record.folder)
    assert read.bd_topo_box == box and lidar.bd_topo_covers(read, box)
    # Incomplete (a service failed): asked again, and still so once read.
    record.bd_topo_box = None
    lidar.write_download(record)
    assert not lidar.bd_topo_covers(lidar.read_download(record.folder), box)
    # Written by an earlier version: the area of the download.
    path = record.folder / lidar.RECORD_FILE
    data = json.loads(path.read_text("utf-8"))
    del data["bdtopo_box"]
    path.write_text(json.dumps(data), "utf-8")
    assert lidar.read_download(record.folder).bd_topo_box == box


def test_damaged_record_and_grid_box(tmp_path):
    folder = tmp_path / "x"
    folder.mkdir()
    record = {"format": lidar.RECORD_FORMAT, "version": 1, "files": {"mnt": 3}}
    (folder / lidar.RECORD_FILE).write_text(json.dumps(record), "utf-8")
    assert lidar.read_download(folder) is None
    assert lidar.grid_box((1200, 3400, 1300, 4000)) == (1000, 3000, 2000, 4000)
