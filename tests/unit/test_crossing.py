# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of what crosses the perimeter of a flight zone (core/crossing.py),
with canned answers of the WFS."""

import json
from urllib.parse import parse_qs, urlsplit

from Telepilot_FR.core import crossing, exclusion, verification

#: The outer edge of a perimeter: a square of 200 m (Web Mercator).
OUTLINE = [(0, 0), (200, 0), (200, 200), (0, 200)]


def _line(*points, **properties):
    return {
        "type": "Feature",
        "properties": properties,
        "geometry": {"type": "LineString", "coordinates": [list(p) for p in points]},
    }


def _square(x, y, side=10, **properties):
    ring = [[x, y], [x + side, y], [x + side, y + side], [x, y + side], [x, y]]
    return {
        "type": "Feature",
        "properties": properties,
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


ROADS = [
    # Crosses the square: kept, by its BAN name.
    _line(
        (-50, 100),
        (250, 100),
        nature="Route à 1 chaussée",
        nom_voie_ban_gauche="Rue des Vignes",
        etat_de_l_objet="En service",
    ),
    _line(
        (-50, 120),
        (250, 120),
        nature="Route à 1 chaussée",
        nom_voie_ban_gauche="Rue des Vignes",
        etat_de_l_objet="En service",
    ),
    # A departmental road, by its number.
    _line((50, -20), (50, 220), nature="Route à 2 chaussées", cpx_numero="D17"),
    # A path inside.
    _line((10, 10), (20, 30), nature="Chemin", nom_collaboratif_gauche="Chemin vert"),
    # Outside, in a tunnel, being built, fictive: left out.
    _line((300, 0), (400, 0), nature="Route à 1 chaussée", nom_voie_ban_gauche="Loin"),
    _line(
        (-50, 50),
        (250, 50),
        nature="Route à 1 chaussée",
        position_par_rapport_au_sol="-1",
        nom_voie_ban_gauche="Tunnel",
    ),
    _line(
        (-50, 60),
        (250, 60),
        nature="Route à 1 chaussée",
        etat_de_l_objet="En construction",
        nom_voie_ban_gauche="Future",
    ),
    _line(
        (-50, 70),
        (250, 70),
        nature="Route à 1 chaussée",
        fictif=True,
        nom_voie_ban_gauche="Fictive",
    ),
]
RAILWAYS = [_line((-10, 190), (210, 190), nature="Voie ferrée principale")]
BUILDINGS = [
    _square(30, 30, usage_1="Résidentiel", nombre_de_logements=4),
    _square(150, 150, usage_1="Résidentiel", nombre_de_logements="2"),
    _square(195, 60, usage_1="Agricole"),  # astride the edge
    _square(400, 400, usage_1="Résidentiel"),  # outside
]


def _answer(features):
    return json.dumps({"type": "FeatureCollection", "features": features}).encode()


def test_urls_in_the_box_of_the_outline():
    asked = []
    crossing.find(OUTLINE, lambda url: asked.append(url) or _answer([]))
    queries = [parse_qs(urlsplit(url).query) for url in asked]
    assert [q["TYPENAMES"][0] for q in queries] == list(crossing.TYPES)
    query = queries[0]
    assert query["BBOX"] == ["0.00,0.00,200.00,200.00,EPSG:3857"]
    assert query["SRSNAME"] == ["EPSG:3857"]


def test_what_crosses_it():
    asked = []

    def fetch(url):
        asked.append(url)
        kind = parse_qs(urlsplit(url).query)["TYPENAMES"][0]
        return _answer(
            {
                crossing.ROADS_TYPE: ROADS,
                crossing.RAILWAYS_TYPE: RAILWAYS,
                crossing.BUILDINGS_TYPE: BUILDINGS,
            }[kind]
        )

    found = crossing.find(OUTLINE, fetch)
    assert len(asked) == 3
    assert found.roads == [
        {
            "name": "Rue des Vignes",
            "number": "",
            "nature": "Route à 1 chaussée",
            "count": 2,
        },
        {"name": "", "number": "D17", "nature": "Route à 2 chaussées", "count": 1},
    ]
    assert [p["name"] for p in found.paths] == ["Chemin vert"]
    assert found.railways == [
        {"nature": "Voie ferrée principale", "name": "", "count": 1}
    ]
    assert found.buildings == {"Résidentiel": 2, "Agricole": 1}
    assert found.building_count == 3 and found.dwellings == 6
    assert found.truncated == [] and found.errors == []
    assert not found.empty
    again = crossing.Crossing.from_dict(json.loads(json.dumps(found.to_dict())))
    assert again == found


def test_errors_and_truncated_answers():
    def fetch(url):
        kind = parse_qs(urlsplit(url).query)["TYPENAMES"][0]
        if kind == crossing.RAILWAYS_TYPE:
            raise OSError("HTTP 503")
        if kind == crossing.BUILDINGS_TYPE:
            return b"<ExceptionReport/>"
        return _answer([_line((-1, -1), (1, 1))] * verification.MAX_OBJECTS)

    found = crossing.find(OUTLINE, fetch)
    assert found.truncated == [crossing.ROADS_TYPE]
    assert len(found.errors) == 2
    assert any("HTTP 503" in e for e in found.errors)
    assert crossing.Crossing.from_dict("x") is None
    odd = crossing.Crossing.from_dict({"roads": "x", "buildings": {"a": "2"}})
    assert odd.roads == [] and odd.buildings == {} and odd.empty


def test_kept_with_the_plan():
    plan = exclusion.plan("A2", None, 50)
    plan.crossing = crossing.Crossing(buildings={"Résidentiel": 1}, date="2026-12-22")
    again = exclusion.Plan.from_dict(plan.to_dict())
    assert again.crossing == plan.crossing
    assert again.same_rings(plan)
    assert not again.same_rings(exclusion.plan("A2", None, 50, low_speed=True))
    assert not again.same_rings(None)
    assert "crossing" not in exclusion.plan("A3", None, 50).to_dict()
