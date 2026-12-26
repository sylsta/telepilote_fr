# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the import of the UAS geographical zones of the SIA (ED-269)."""

import json
import math
import zipfile
from datetime import date

import pytest

from Telepilot_FR.core import sia

#: A small dataset in the shape published by the SIA (two zones: a polygon
#: zone with two volumes, and a circle).
DATASET = {
    "title": "UASZoneVersion 2026-11-26",
    "description": "",
    "features": [
        {
            "identifier": "1",
            "country": "FRA",
            "name": "[FM][R 1]",
            "type": "COMMON",
            "restriction": "PROHIBITED",
            "restrictionConditions": "",
            "region": 0,
            "reason": ["AIR_TRAFFIC", "OTHER"],
            "otherReasonInfo": "Zone réglementée",
            "regulationExemption": "",
            "uSpaceClass": "",
            "message": "Vols interdits",
            "applicability": [{"permanent": "YES"}],
            "zoneAuthority": [{"name": "DGAC", "siteURL": "https://example.org"}],
            "geometry": [
                {
                    "uomDimensions": "M",
                    "lowerLimit": 0,
                    "lowerVerticalReference": "AGL",
                    "upperLimit": 50,
                    "upperVerticalReference": "AGL",
                    "horizontalProjection": {
                        "type": "Polygon",
                        "coordinates": [[[2, 48], [2.1, 48], [2.1, 48.1], [2, 48]]],
                    },
                },
                {
                    "uomDimensions": "M",
                    "lowerLimit": 50,
                    "lowerVerticalReference": "AGL",
                    "upperLimit": 1524.5,
                    "upperVerticalReference": "AMSL",
                    "horizontalProjection": {"type": "Unknown"},
                },
            ],
        },
        {
            "identifier": "2",
            "name": "[FM][D 2]",
            "restriction": "REQ_AUTHORISATION",
            "reason": ["OTHER"],
            "applicability": [],
            "zoneAuthority": [],
            "geometry": [
                {
                    "lowerLimit": 0,
                    "lowerVerticalReference": "AGL",
                    "upperLimit": 120,
                    "upperVerticalReference": "AGL",
                    "horizontalProjection": {
                        "type": "Circle",
                        "center": [5.715, 43.931111],
                        "radius": 3700,
                    },
                }
            ],
        },
    ],
}

NAME = "UASZones_2026-11-26_202611101032.json"


def _raw(data=DATASET):
    # The SIA writes UTF-8 with a byte order mark.
    return json.dumps(data, ensure_ascii=False).encode("utf-8-sig")


def _zip(tmp_path, name=NAME, raw=None):
    path = tmp_path / "UASZones.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(name, raw if raw is not None else _raw())
    return path


def test_read_zip_with_bom(tmp_path):
    dataset = sia.read_dataset(_zip(tmp_path))
    assert dataset.effective == date(2026, 11, 26)
    assert dataset.last_day == date(2026, 12, 23)  # 28 days, inclusive
    assert dataset.zone_count == 2
    assert dataset.source_name == NAME


def test_read_json_and_date_from_title(tmp_path):
    path = tmp_path / "zones.json"
    path.write_bytes(_raw())
    assert sia.read_dataset(path).effective == date(2026, 11, 26)


@pytest.mark.parametrize(
    ("name", "raw", "message"),
    [
        (NAME, b"not json", "Not a JSON"),
        (NAME, json.dumps({"title": "x"}).encode(), "No list of zones"),
        ("UASZones.json", json.dumps({"title": "", "features": []}).encode(), "date"),
        ("readme.txt", b"", "No UASZones"),
    ],
)
def test_invalid_datasets(tmp_path, name, raw, message):
    with pytest.raises(sia.SiaFormatError, match=message):
        sia.read_dataset(_zip(tmp_path, name, raw))


def test_not_a_zip(tmp_path):
    path = tmp_path / "fake.zip"
    path.write_text("nothing", encoding="utf-8")
    with pytest.raises(sia.SiaFormatError, match="Not a ZIP"):
        sia.read_dataset(path)


def test_geojson_one_feature_per_volume():
    collection, skipped = sia.to_geojson(sia.parse(_raw(), NAME))
    assert skipped == 1  # the volume with an unknown projection
    first, circle = collection["features"]
    props = first["properties"]
    assert props["restriction"] == "PROHIBITED"
    assert props["reasons"] == "AIR_TRAFFIC, OTHER"
    assert props["permanent"] == "YES"
    assert props["authority"] == "DGAC"
    assert props["limits"] == "0 m AGL – 50 m AGL"
    assert props["effective"] == "2026-11-26"
    assert first["geometry"]["type"] == "Polygon"
    assert circle["properties"]["permanent"] == ""
    ring = circle["geometry"]["coordinates"][0]
    assert len(ring) == sia.CIRCLE_SIDES + 1 and ring[0] == ring[-1]


def test_circle_radius():
    lat = 43.931111
    ring = sia.circle_ring(5.715, lat, 3700)
    k = math.cos(math.radians(lat))
    distances = [
        math.hypot((x - 5.715) * 111_320 * k, (y - lat) * 111_132) for x, y in ring
    ]
    assert all(abs(d - 3700) < 30 for d in distances)


def test_status():
    start = date(2026, 11, 26)
    assert sia.status(start, date(2026, 11, 25)) == sia.FUTURE
    assert sia.status(start, start) == sia.CURRENT
    assert sia.status(start, date(2026, 12, 23)) == sia.CURRENT
    assert sia.status(start, date(2026, 12, 24)) == sia.OUTDATED


def test_write_and_choose_files(tmp_path):
    folder = tmp_path / "sia"
    path, count, skipped = sia.write_geojson(sia.parse(_raw(), NAME), folder)
    assert path.name == "UASZones_2026-11-26.geojson" and (count, skipped) == (2, 1)
    assert json.loads(path.read_text(encoding="utf-8"))["type"] == "FeatureCollection"
    later = dict(DATASET, title="UASZoneVersion 2026-12-24")
    sia.write_geojson(sia.parse(_raw(later), "x.json"), folder)
    assert [d for d, _ in sia.imported_files(folder)] == [
        date(2026, 11, 26),
        date(2026, 12, 24),
    ]
    assert sia.best_file(folder, date(2026, 12, 1))[0] == date(2026, 11, 26)
    assert sia.best_file(folder, date(2026, 12, 30))[0] == date(2026, 12, 24)
    assert sia.best_file(folder, date(2026, 1, 1))[0] == date(2026, 11, 26)
    assert sia.best_file(tmp_path / "none") is None


def test_limits_in_feet_are_converted():
    volume = {
        "uomDimensions": "FT",
        "lowerLimit": 0,
        "upperLimit": 1000,
        "horizontalProjection": {"type": "Circle", "center": [3, 43], "radius": 1000},
    }
    data = {"title": "2026-11-26", "features": [{"geometry": [volume]}]}
    dataset = sia.parse(json.dumps(data).encode(), "x.json")
    collection, _skipped = sia.to_geojson(dataset)
    zone = collection["features"][0]
    assert round(zone["properties"]["upper_m"], 1) == 304.8
    north = max(lat for _lon, lat in zone["geometry"]["coordinates"][0])
    assert round((north - 43) * 111195) == 305
