# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""GeoJSON and KML of the flight zones."""

import json
import xml.etree.ElementTree as ElementTree

import pytest

from Telepilot_FR.core import zone_export as export

SQUARE = [[3.0, 43.0], [3.1, 43.0], [3.1, 43.1], [3.0, 43.0]]
HOLE = [[3.02, 43.02], [3.05, 43.02], [3.05, 43.05], [3.02, 43.02]]
NS = "{http://www.opengis.net/kml/2.2}"


def items():
    return [
        export.Item(
            export.OUTLINE,
            {"type": "MultiPolygon", "coordinates": [[SQUARE]]},
            "Vignes <1>",
            {"category": "A2", "description": "", "max_height_m": 50.0},
        ),
        export.Item(
            export.TAKEOFF, {"type": "Point", "coordinates": [3.01, 43.01]}, "Haut"
        ),
        export.Item(
            export.EXCLUSION,
            {"type": "Polygon", "coordinates": [SQUARE, HOLE]},
            "Vignes",
            {"kind": "buffer"},
            "200,30,30",
        ),
    ]


def test_geojson():
    data = json.loads(export.to_geojson(items()))
    assert data["type"] == "FeatureCollection"
    assert [f["properties"]["layer"] for f in data["features"]] == list(export.LAYERS)
    assert data["features"][0]["properties"]["name"] == "Vignes <1>"
    assert data["features"][1]["geometry"]["coordinates"] == [3.01, 43.01]


def test_kml():
    text = export.to_kml(items(), "Zones & co", {export.OUTLINE: "Contours"})
    root = ElementTree.fromstring(text.encode("utf-8"))
    document = root.find(f"{NS}Document")
    assert document.find(f"{NS}name").text == "Zones & co"
    folders = document.findall(f"{NS}Folder")
    assert [f.find(f"{NS}name").text for f in folders] == [
        "Contours",
        "takeoff",
        "exclusion",
    ]
    outline = folders[0].find(f"{NS}Placemark")
    assert outline.find(f"{NS}name").text == "Vignes <1>"
    # Empty attributes are left out.
    names = [d.get("name") for d in outline.iter(f"{NS}Data")]
    assert names == ["category", "max_height_m"]
    ring = folders[2].find(f"{NS}Placemark")
    assert ring.find(f".//{NS}innerBoundaryIs") is not None
    assert "3.0000000,43.0000000" in ring.find(f".//{NS}coordinates").text
    # KML colours are aabbggrr.
    assert "<color>ff1e1ec8</color>" in text


def test_kml_refuses_other_geometries():
    bad = export.Item(export.OUTLINE, {"type": "LineString", "coordinates": []}, "x")
    with pytest.raises(ValueError):
        export.to_kml([bad], "t", {})
