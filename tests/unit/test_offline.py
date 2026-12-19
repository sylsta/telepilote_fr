# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the planning of offline areas (core/offline.py)."""

import json
import math
import sqlite3
from datetime import date

import pytest

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import offline


def _square(lon, lat, side_m):
    """Box of ``side_m`` metres on the ground centred on (lon, lat)."""
    x, y = offline.lonlat_to_mercator(lon, lat)
    half = side_m / 2 / math.cos(math.radians(lat))
    return offline.Box(x - half, y - half, x + half, y + half)


#: About 7 km by 7 km around Montpellier.
MISSION = _square(3.88, 43.61, 7_000)


# --- Web Mercator ------------------------------------------------------


def test_mercator_round_trip():
    for lon, lat in ((0, 0), (3.88, 43.61), (-61.5, 16.2), (55.5, -21.1)):
        x, y = offline.lonlat_to_mercator(lon, lat)
        back = offline.mercator_to_lonlat(x, y)
        assert back == pytest.approx((lon, lat), abs=1e-9)
    assert offline.lonlat_to_mercator(180, 0)[0] == pytest.approx(offline.HALF_WORLD)


def test_ground_size_and_margin():
    width, height = MISSION.ground_size()
    assert width == pytest.approx(7_000, rel=0.01)
    assert height == pytest.approx(7_000, rel=0.01)
    bigger = MISSION.buffered(1_000)
    assert bigger.ground_size()[0] == pytest.approx(9_000, rel=0.01)
    with pytest.raises(ValueError):
        offline.Box(1, 0, 0, 1)


def test_tile_numbering_is_xyz():
    # Zoom 1: four tiles, row 0 at the top (north).
    north_east = offline.Box(1, 1, 2, 2)
    assert offline.tile_range(north_east, 1) == (1, 1, 0, 0)
    south_west = offline.Box(-2, -2, -1, -1)
    assert offline.tile_range(south_west, 1) == (0, 0, 1, 1)
    # The whole world at zoom 2: 16 tiles; clamped at the edges.
    world = offline.Box(-offline.HALF_WORLD, -offline.HALF_WORLD,
                        offline.HALF_WORLD, offline.HALF_WORLD)  # fmt: skip
    assert offline.tile_count(world, 2) == 16
    assert len(list(offline.tiles(world, [0, 1, 2]))) == 1 + 4 + 16


def test_tiles_match_the_slippy_map_formula():
    # The usual formula of the XYZ tiles (OpenStreetMap wiki), computed
    # independently from the Mercator metres.
    for lon, lat, z in ((2.3499, 48.8530, 16), (3.88, 43.61, 12), (-1.5, 47.2, 9)):
        n = 2**z
        expected_x = int((lon + 180) / 360 * n)
        rad = math.radians(lat)
        expected_y = int((1 - math.asinh(math.tan(rad)) / math.pi) / 2 * n)
        x, y = offline.lonlat_to_mercator(lon, lat)
        x0, _, y0, _ = offline.tile_range(offline.Box(x, y, x, y), z)
        assert (x0, y0) == (expected_x, expected_y)


def test_scale_of_zoom():
    assert offline.scale_of_zoom(0) == pytest.approx(559_082_264, rel=1e-6)
    assert offline.scale_of_zoom(15) == pytest.approx(17_062, rel=1e-3)


# --- Zoom levels and estimates ----------------------------------------


def test_matrix_zooms():
    assert offline.matrix_zooms("PM_6_16") == (6, 16)
    assert offline.matrix_zooms("PM_0_19") == (0, 19)
    assert offline.matrix_zooms("PM") == (0, 19)


def test_photo_zoom_depends_on_the_area():
    assert offline.photo_max_zoom(MISSION) == 18
    large = _square(3.88, 43.61, 15_000)
    assert offline.photo_max_zoom(large) == 17
    assert offline.photo_max_zoom(large, force_z18=True) == 18


def test_zoom_levels():
    by_id = catalog.BY_ID
    assert offline.zoom_levels(by_id["orthophotos"], MISSION) == list(range(8, 19))
    assert offline.zoom_levels(by_id["plan_ign"], MISSION) == list(range(8, 18))
    # Tile matrix set PM_3_15: stops at 15.
    assert offline.zoom_levels(by_id["drone_restrictions_map"], MISSION)[-1] == 15
    # Protected areas: PM_6_16, default maximum 16.
    assert offline.zoom_levels(by_id["protected_pn"], MISSION) == list(range(8, 17))
    # LiDAR surface drawn from 1:25,000: only the zoom levels QGIS draws
    # (scale at most 1:50,000, i.e. from zoom 14).
    assert offline.zoom_levels(by_id["lidar_dsm"], MISSION) == [14, 15, 16]
    # A WMS layer: Web Mercator tiles too, from its visibility scale.
    assert offline.zoom_levels(by_id["lidar_chm"], MISSION) == [14, 15, 16]


def test_large_areas_lose_one_zoom_level():
    large = _square(3.88, 43.61, 15_000)
    by_id = catalog.BY_ID
    assert offline.max_zoom(by_id["plan_ign"], MISSION) == 17
    assert offline.max_zoom(by_id["plan_ign"], large) == 16
    assert offline.max_zoom(by_id["cadastre_map"], large) == 16
    # Never below the default maximum.
    assert offline.max_zoom(by_id["contours"], large) == 16
    assert offline.max_zoom(by_id["protected_pn"], large) == 16
    assert offline.zoom_levels(by_id["plan_ign"], large)[-1] == 16


def test_plan_of_a_mission():
    ids = ["sia_uas_zones", "osm", "orthophotos", "plan_ign", "power_lines", "nope"]
    result = offline.plan(ids, MISSION)
    assert result.local == ["sia_uas_zones"]
    # OpenStreetMap: never downloaded (tile usage policy), stays online.
    assert result.excluded == ["osm"]
    assert [layer.id for layer in result.layers] == [
        "orthophotos",
        "plan_ign",
        "power_lines",
    ]
    photos = result.layers[0]
    assert photos.tiles == sum(offline.tile_count(MISSION, z) for z in range(8, 19))
    # Orders of magnitude of the documentation: a few thousand tiles and
    # about 150 MB of photographs for a 7 km square.
    assert 3_000 < photos.tiles < 8_000
    assert 80e6 < photos.bytes < 200e6
    assert result.layers[2].bytes == offline.VECTOR_BYTES
    assert result.status() == offline.PLAN_OK
    assert result.seconds == math.ceil(
        (photos.tiles + result.layers[1].tiles + 5) / offline.REQUESTS_PER_SECOND
    )


def test_plan_thresholds():
    # 15 km a side: photographs up to zoom 17 (about 150 MB), fine; forced
    # to zoom 18, four times more: confirmation asked.
    large = _square(3.88, 43.61, 15_000)
    photos = offline.plan(["orthophotos"], large)
    assert photos.layers[0].zooms[-1] == 17
    assert photos.status() == offline.PLAN_OK
    forced = offline.plan(["orthophotos"], large, force_z18=True)
    assert forced.bytes > 3.5 * photos.bytes
    assert forced.status() == offline.PLAN_WARN
    # 40 km a side: over 1 GiB even at zoom 17, refused.
    huge = offline.plan(["orthophotos"], _square(3.88, 43.61, 40_000))
    assert huge.status() == offline.PLAN_TOO_BIG
    assert offline.plan([], MISSION).status() == offline.PLAN_OK
    # Thresholds can be given (settings).
    assert photos.status(warn=1, limit=10**12) == offline.PLAN_WARN


def test_tile_url():
    url = offline.tile_url(catalog.BY_ID["plan_ign"], 15, 16712, 11930)
    base, query = url.split("?")
    assert base == catalog.GEOPF_WMTS
    params = dict(pair.split("=", 1) for pair in query.split("&"))
    assert params == {
        "SERVICE": "WMTS",
        "REQUEST": "GetTile",
        "VERSION": "1.0.0",
        "LAYER": "GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2",
        "STYLE": "normal",
        "TILEMATRIXSET": "PM_0_19",
        "TILEMATRIX": "15",
        "TILEROW": "11930",
        "TILECOL": "16712",
        "FORMAT": "image/png",
    }
    with pytest.raises(ValueError):
        offline.tile_url(catalog.BY_ID["power_lines"], 1, 0, 0)


def test_tile_url_encodes_the_style():
    # CORINE Land Cover: a style name with spaces.
    url = offline.tile_url(catalog.BY_ID["clc18"], 10, 524, 373)
    params = dict(pair.split("=", 1) for pair in url.split("?")[1].split("&"))
    assert params["STYLE"] == "CORINE%20Land%20Cover"
    assert params["LAYER"] == "LANDCOVER.CLC18"
    assert params["TILEMATRIXSET"] == "PM_0_16"
    assert " " not in url


def test_tile_bounds():
    half = offline.HALF_WORLD
    assert offline.tile_bounds(0, 0, 0) == pytest.approx((-half, -half, half, half))
    # Zoom 1: the top left quarter.
    assert offline.tile_bounds(1, 0, 0) == pytest.approx(
        (-offline.HALF_WORLD, 0, 0, offline.HALF_WORLD)
    )
    # The tile found by tile_range holds the point it was found for.
    x, y = offline.lonlat_to_mercator(3.88, 43.61)
    box = offline.Box(x, y, x, y)
    x, _, y, _ = offline.tile_range(box, 15)
    xmin, ymin, xmax, ymax = offline.tile_bounds(15, x, y)
    assert xmin <= box.xmin < xmax and ymin < box.ymin <= ymax


def test_wms_tile_url():
    # A WMS layer is downloaded as Web Mercator tiles, one GetMap each.
    url = offline.tile_url(catalog.BY_ID["geodesy_map"], 1, 0, 0)
    base, query = url.split("?")
    assert base == catalog.GEOPF_WMS_VECTOR
    params = dict(pair.split("=", 1) for pair in query.split("&"))
    half = f"{offline.HALF_WORLD:.2f}"
    assert params == {
        "SERVICE": "WMS",
        "VERSION": "1.3.0",
        "REQUEST": "GetMap",
        "LAYERS": "GEODESIE_DATA",
        "STYLES": "",
        "CRS": "EPSG:3857",
        "BBOX": f"-{half},0.00,0.00,{half}",
        "WIDTH": "256",
        "HEIGHT": "256",
        "FORMAT": "image/png",
        "TRANSPARENT": "TRUE",
    }
    plan = offline.plan(["geodesy_map"], MISSION)
    assert plan.layers[0].tiles > 0 and not plan.excluded


# --- MBTiles ----------------------------------------------------------


def test_mbtiles(tmp_path):
    path = tmp_path / "plan.mbtiles"
    with offline.MBTilesWriter(path, "Plan IGN", "image/png", MISSION, [8, 9]) as out:
        out.put(9, 263, 186, b"PNG-A")
        out.put(9, 263, 186, b"PNG-B")  # replaced, not duplicated
    assert offline.read_tile(path, 9, 263, 186) == b"PNG-B"
    assert offline.read_tile(path, 9, 263, 187) is None
    with sqlite3.connect(str(path)) as db:
        metadata = dict(db.execute("SELECT name, value FROM metadata"))
        rows = db.execute("SELECT zoom_level, tile_column, tile_row FROM tiles")
        assert rows.fetchall() == [(9, 263, 2**9 - 1 - 186)]  # TMS rows
    assert metadata["format"] == "png"
    assert (metadata["minzoom"], metadata["maxzoom"]) == ("8", "9")
    west, south, east, north = map(float, metadata["bounds"].split(","))
    assert west < 3.88 < east and south < 43.61 < north
    # A new download replaces the file.
    with offline.MBTilesWriter(path, "x", "image/jpeg", MISSION, [8]) as out:
        pass
    assert offline.read_tile(path, 9, 263, 186) is None


# --- Areas ------------------------------------------------------------


def test_area_round_trip(tmp_path):
    folder = offline.new_area_folder(tmp_path, "Vigne Saint-Émilion")
    assert folder == tmp_path / "offline" / "vigne-saint-emilion"
    area = offline.Area(
        name="Vigne Saint-Émilion",
        folder=folder,
        created="2026-12-01T08:00:00+00:00",
        box=MISSION,
        layers={"plan_ign": "plan_ign.mbtiles", "power_lines": "power_lines.gpkg"},
        failed=["buildings"],
    )
    offline.write_area(area)
    (folder / "plan_ign.mbtiles").write_bytes(b"x")
    # A second area of the same name gets its own folder.
    assert offline.new_area_folder(tmp_path, "Vigne Saint-Émilion").name == (
        "vigne-saint-emilion-2"
    )

    back = offline.read_area(folder)
    assert back.name == area.name and back.box == MISSION
    assert back.layers == area.layers and back.failed == ["buildings"]
    assert back.path_of("plan_ign") == folder / "plan_ign.mbtiles"
    assert back.path_of("power_lines") is None  # file missing
    assert back.path_of("orthophotos") is None
    assert back.age_days(date(2026, 12, 11)) == 10
    assert not back.is_stale(date(2026, 12, 11))
    assert back.is_stale(date(2026, 12, 29))


def test_areas_newest_first_and_invalid_ignored(tmp_path):
    for name, created in (("Old", "2026-10-01T00:00:00+00:00"),
                          ("New", "2026-12-01T00:00:00+00:00")):  # fmt: skip
        folder = offline.new_area_folder(tmp_path, name)
        offline.write_area(offline.Area(name, folder, created, MISSION))
    junk = offline.offline_root(tmp_path) / "junk"
    junk.mkdir()
    (junk / offline.AREA_FILE).write_text(json.dumps({"format": "other"}))
    assert [a.name for a in offline.areas(tmp_path)] == ["New", "Old"]
    assert offline.areas(tmp_path / "nothing") == []
    assert offline.read_area(tmp_path / "nothing") is None


def test_file_names():
    assert offline.file_name(catalog.BY_ID["plan_ign"]) == "plan_ign.mbtiles"
    assert offline.file_name(catalog.BY_ID["buildings"]) == "buildings.gpkg"


def test_area_size_and_delete(tmp_path):
    folder = offline.new_area_folder(tmp_path, "To delete")
    area = offline.Area("To delete", folder, box=MISSION)
    offline.write_area(area)
    (folder / "plan_ign.mbtiles").write_bytes(b"x" * 1000)
    assert offline.area_size(area) > 1000
    # Never outside the offline root, never a folder without offline.json.
    stranger = offline.Area("x", tmp_path / "elsewhere")
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / offline.AREA_FILE).write_text("{}")
    assert not offline.delete_area(tmp_path, stranger)
    assert (tmp_path / "elsewhere").exists()
    empty = offline.offline_root(tmp_path) / "empty"
    empty.mkdir()
    assert not offline.delete_area(tmp_path, offline.Area("e", empty))
    assert empty.exists()
    assert offline.delete_area(tmp_path, area)
    assert not folder.exists()
    assert [a.name for a in offline.areas(tmp_path)] == []


def test_object_box_grows_by_the_range_of_the_bases():
    rings = catalog.BY_ID["centipede"]
    # Other layers: the area itself.
    control = catalog.BY_ID["centipede_control"]
    assert offline.object_box(control, MISSION, 50) == MISSION
    # The bases, drawn with their range: grown by at least 50 km on the
    # ground on each side (in Web Mercator, about 50 / cos(44°) = 70 km at
    # Montpellier).
    grown = offline.object_box(rings, MISSION, 50)
    assert grown.xmin < MISSION.xmin - 69_000
    assert grown.ymax > MISSION.ymax + 69_000
    assert grown.xmax - MISSION.xmax == pytest.approx(MISSION.xmin - grown.xmin)
    smaller = offline.object_box(rings, MISSION, 20)
    assert smaller.xmin > grown.xmin
