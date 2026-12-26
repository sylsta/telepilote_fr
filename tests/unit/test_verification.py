# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the checks at a take-off point, with canned answers."""

import json
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from Telepilot_FR.core import checks, verification
from Telepilot_FR.core.offline import lonlat_to_mercator

#: Montpellier.
LON, LAT = 3.8767, 43.6108
X, Y = lonlat_to_mercator(LON, LAT)
#: Web Mercator metres per ground metre at the point.
K = 1 / verification.ground_scale(LAT)


def _square(cx, cy, half):
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [cx - half, cy - half],
                [cx + half, cy - half],
                [cx + half, cy + half],
                [cx - half, cy + half],
                [cx - half, cy - half],
            ]
        ],
    }


def _collection(*items):
    return json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": p, "geometry": g} for p, g in items
            ],
        }
    ).encode()


def _typename(url):
    query = parse_qs(urlsplit(url).query)
    return (query.get("TYPENAMES") or query.get("TYPENAME"))[0]


class Services:
    """Canned answers by feature type; records the URLs asked."""

    def __init__(self, answers, failing=()):
        self.answers = answers
        self.failing = set(failing)
        self.asked = []

    def __call__(self, url):
        self.asked.append(url)
        name = _typename(url)
        if name in self.failing:
            raise OSError("Connection refused")
        return self.answers.get(name, _collection())


def test_wfs_url():
    bounds = verification.Area.point(LON, LAT).grown(1000)
    url = verification.wfs_box_url("BDTOPO_V3:zone_d_habitation", bounds)
    query = parse_qs(urlsplit(url).query)
    assert url.startswith("https://data.geopf.fr/wfs/ows?")
    assert query["SRSNAME"] == ["EPSG:3857"]
    assert query["TYPENAMES"] == ["BDTOPO_V3:zone_d_habitation"]
    box = [float(v) for v in query["BBOX"][0].split(",")[:4]]
    assert query["BBOX"][0].endswith(",EPSG:3857")
    # 1 km on the ground is more Web Mercator metres at 43.6° N.
    assert box[2] - box[0] == pytest.approx(2000 * K, abs=0.02)
    assert box[0] < X < box[2] and box[1] < Y < box[3]


def test_centipede_urls():
    assert "TYPENAME=basesrtk" in verification.centipede_bases_url()
    assert "|" not in verification.centipede_bases_url()
    assert "antenna_position_control_2" in verification.centipede_control_url()


def test_features_rejects_an_error_page():
    with pytest.raises(ValueError, match="ExceptionReport"):
        verification.features(b"<ows:ExceptionReport>bad</ows:ExceptionReport>")
    assert verification.features(_collection(({"a": 1}, None))) == [
        {"type": "Feature", "properties": {"a": 1}, "geometry": None}
    ]


def test_contains_with_holes_and_multipolygons():
    outer = _square(0, 0, 10)["coordinates"][0]
    hole = _square(0, 0, 2)["coordinates"][0]
    polygon = {"type": "Polygon", "coordinates": [outer, hole]}
    assert verification.contains(polygon, 5, 5)
    assert not verification.contains(polygon, 0, 0)
    assert not verification.contains(polygon, 20, 0)
    multi = {
        "type": "MultiPolygon",
        "coordinates": [_square(100, 0, 1)["coordinates"], [outer]],
    }
    assert verification.contains(multi, 0, 0)
    assert not verification.contains({"type": "Point", "coordinates": [0, 0]}, 0, 0)


def test_distance():
    assert verification.distance(_square(0, 0, 10), 0, 0) == 0
    assert verification.distance(_square(0, 0, 10), 13, 14) == pytest.approx(5)
    line = {"type": "LineString", "coordinates": [[0, 0], [10, 0]]}
    assert verification.distance(line, 5, 3) == pytest.approx(3)
    assert verification.distance({"type": "Point", "coordinates": [3, 4]}, 0, 0) == 5
    assert verification.distance(None, 0, 0) is None


def test_haversine():
    # Montpellier – Paris, about 596 km.
    assert verification.haversine_km(3.8767, 43.6108, 2.3522, 48.8566) == (
        pytest.approx(596, abs=3)
    )


def _sia_folder(tmp_path, zones):
    folder = tmp_path / "sia"
    folder.mkdir()
    (folder / "UASZones_2026-11-26.geojson").write_text(
        _collection(*zones).decode(), encoding="utf-8"
    )
    return folder


def _answers():
    """A point in a park core, a ZPS, a ZICAD and a 50 m restriction, a
    house at 100 m, a hospital at 300 m, a power line at 200 m and two
    Centipède bases."""
    here = _square(X, Y, 5 * K)
    return {
        verification.RESTRICTIONS_TYPE: _collection(
            ({"limite": "Hauteur maximale de vol de 50 m *", "remarque": "r"}, here),
            # Next to the point, not on it: ignored.
            ({"limite": "Vol interdit *"}, _square(X + 50 * K, Y, 5 * K)),
        ),
        verification.ZICAD_TYPE: _collection(
            ({"site": "Prison", "comm": "X", "dateeffet": "26-06-2024"}, here)
        ),
        "patrinat_pn2:pn": _collection(
            ({"nom_site": "Cévennes", "url_fiche": "https://inpn.mnhn.fr/1"}, here)
        ),
        "patrinat_zps:zps": _collection(({"nom_site": "Gorges"}, here)),
        # A forest of the State cut in two objects: one line.
        verification.FOREST_TYPE: _collection(
            (
                {
                    "iidtn_frt": "F10491M",
                    "llib_frt": "Forêt domaniale de l'Aigoual",
                    "cdom_frt": "OUI",
                    "cinse_dep": "30",
                },
                here,
            ),
            (
                {"iidtn_frt": "F10491M", "llib_frt": "Forêt domaniale de l'Aigoual"},
                _square(X + 2 * K, Y, 5 * K),
            ),
        ),
        verification.RESIDENTIAL_TYPE: _collection(
            ({"toponyme": "Hameau"}, _square(X + 110 * K, Y, 10 * K))
        ),
        verification.SENSITIVE_TYPE: _collection(
            ({"nature": "Hôpital"}, _square(X, Y + 310 * K, 10 * K)),
            # Beyond 500 m: dropped.
            ({"nature": "Prison"}, _square(X, Y + 900 * K, 10 * K)),
        ),
        verification.POWER_LINES_TYPE: _collection(
            (
                {"voltage": "63 kV"},
                {
                    "type": "LineString",
                    "coordinates": [[X - 1000, Y - 200 * K], [X + 1000, Y - 200 * K]],
                },
            )
        ),
        verification.POINT_STRUCTURES_TYPE: _collection(
            (
                {"nature": "Antenne", "hauteur": 40},
                {"type": "Point", "coordinates": [X + 400 * K, Y]},
            )
        ),
        "basesrtk": _collection(
            (
                {"mp": "NEAR", "ping": "eteinte"},
                {"type": "Point", "coordinates": [LON + 0.01, LAT]},
            ),
            (
                {"mp": "MTP", "ping": "active"},
                {"type": "Point", "coordinates": [LON + 0.1, LAT]},
            ),
        ),
        "antenna_position_control_2": _collection(
            ({"mount_point": "MTP", "dif_planimetry": 0.004, "dif_elev": 0.01}, None)
        ),
    }


def test_run(tmp_path):
    folder = _sia_folder(
        tmp_path,
        [
            (
                {"identifier": "1", "name": "R 1", "restriction": "CONDITIONAL"},
                _square(LON, LAT, 0.01),
            ),
            (
                {"identifier": "2", "name": "Far", "restriction": "PROHIBITED"},
                _square(LON + 1, LAT, 0.01),
            ),
        ],
    )
    services = Services(_answers())
    seen = []
    report = verification.run(
        LON, LAT, services, folder, date(2026, 12, 21), progress=seen.append
    )
    assert seen == list(verification.ORDER)
    assert [r.check for r in report.results] == list(verification.ORDER)
    status = {r.check: r.finding.status for r in report.results}
    assert status == {
        "sia": checks.LIMITED,
        "restrictions": checks.LIMITED,
        "zicad": checks.FORBIDDEN,
        "protected": checks.NOTE,
        "forest": checks.NOTE,
        "residential": checks.LIMITED,
        "sensitive": checks.NOTE,
        "obstacles": checks.NOTE,
        "centipede": checks.CLEAR,
        "sun": checks.CLEAR,
    }
    assert report.worst() == checks.FORBIDDEN
    assert report.sia_cycle == date(2026, 11, 26)
    assert report.result("sia").finding.items[0]["name"] == "R 1"
    assert report.result("restrictions").finding.facts["max_height_m"] == 50
    names = [i["name"] for i in report.result("protected").finding.items]
    assert names == ["Cévennes", "Gorges"]
    forests = report.result("forest").finding.items
    assert [(f["name"], f["state"], f["department"]) for f in forests] == [
        ("Forêt domaniale de l'Aigoual", True, "30")
    ]
    residential = report.result("residential").finding.facts
    assert residential["distance_m"] == pytest.approx(100, abs=1)
    assert residential["name"] == "Hameau"
    sensitive = report.result("sensitive").finding.items
    assert [(i["label"], i["distance_m"]) for i in sensitive] == [("Hôpital", 300)]
    obstacles = report.result("obstacles").finding.items
    assert [(i["kind"], i["distance_m"]) for i in obstacles] == [
        ("power_line", 200),
        ("structure", 400),
    ]
    assert obstacles[1]["height_m"] == 40
    base = report.result("centipede").finding.items[0]
    assert base["mount_point"] == "MTP"
    assert base["distance_km"] == pytest.approx(8.05, abs=0.1)
    assert base["horizontal_gap_m"] == 0.004
    assert report.sun.sunrise < report.sun.sunset


def test_nothing_found_is_clear_not_allowed(tmp_path):
    folder = _sia_folder(tmp_path, [])
    report = verification.run(LON, LAT, Services({}), folder, date(2026, 12, 21))
    status = {r.check: r.finding.status for r in report.results}
    for check in ("sia", "restrictions", "zicad", "protected", "residential"):
        assert status[check] == checks.CLEAR
    assert report.result("residential").finding.facts["beyond_m"] == 1000
    # No Centipède base at all: something to read, not "clear".
    assert status["centipede"] == checks.NOTE


def test_failures_are_unknown(tmp_path):
    services = Services(
        _answers(),
        failing={verification.ZICAD_TYPE, "patrinat_rnn:rnn", "basesrtk"},
    )
    report = verification.run(LON, LAT, services, None, date(2026, 12, 21))
    zicad = report.result("zicad")
    assert zicad.finding.status == checks.UNKNOWN
    assert "Connection refused" in zicad.error
    # No SIA data imported.
    assert report.result("sia").finding.status == checks.UNKNOWN
    assert report.sia_cycle is None
    # One protected feature type failed, others answered: what was found
    # is still shown, and the error is kept.
    protected = report.result("protected")
    assert protected.finding.status == checks.NOTE
    assert "patrinat_rnn:rnn" in protected.error
    assert report.result("centipede").finding.status == checks.UNKNOWN


def test_crowded_box_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(verification, "MAX_OBJECTS", 1)
    report = verification.run(LON, LAT, Services(_answers()), None, date(2026, 12, 21))
    assert report.result("sensitive").truncated
    assert not report.result("protected").truncated


def test_touches_and_rect_distance():
    square = _square(0, 0, 10)
    # A rectangle crossing the edge, inside, around, and away.
    assert verification.touches(square, (5, -2, 20, 2))
    assert verification.touches(square, (-1, -1, 1, 1))
    assert verification.touches(square, (-50, -50, 50, 50))
    assert not verification.touches(square, (20, 20, 30, 30))
    assert verification.rect_distance(square, (13, 14, 30, 30)) == pytest.approx(5)
    # A line crossing the rectangle without a vertex inside.
    line = {"type": "LineString", "coordinates": [[-100, 0], [100, 0]]}
    assert verification.touches(line, (-1, -1, 1, 1))
    assert verification.rect_distance(line, (-1, 3, 1, 5)) == pytest.approx(3)
    # A point is a rectangle of no size: same as contains / distance.
    assert verification.touches(square, (0, 0, 0, 0))
    assert verification.rect_distance(square, (13, 14, 13, 14)) == pytest.approx(5)
    assert verification.rect_distance(None, (0, 0, 1, 1)) is None


def test_run_area(tmp_path):
    # An area of 600 m × 600 m whose corner reaches the ZICAD and the park
    # (a square of 10 m on the point), with a house 100 m west of it.
    area = verification.Area(X - 10 * K, Y - 10 * K, X + 590 * K, Y + 590 * K)
    answers = _answers()
    answers[verification.RESIDENTIAL_TYPE] = _collection(
        ({"toponyme": "Ouest"}, _square(X - 120 * K, Y, 10 * K))
    )
    services = Services(answers)
    report = verification.run_area(area, services, None, date(2026, 12, 21))
    assert report.is_area and report.area == area
    assert report.result("zicad").finding.status == checks.FORBIDDEN
    assert [i["name"] for i in report.result("protected").finding.items] == [
        "Cévennes",
        "Gorges",
    ]
    residential = report.result("residential").finding
    assert residential.status == checks.LIMITED
    assert residential.facts["distance_m"] == pytest.approx(100, abs=1)
    # The requests cover the area grown by the distances of the checks.
    url = next(u for u in services.asked if "zone_d_habitation" in u)
    box = [float(v) for v in parse_qs(urlsplit(url).query)["BBOX"][0].split(",")[:4]]
    assert box[0] == pytest.approx(area.xmin - 1000 * K, abs=0.1)
    assert box[2] == pytest.approx(area.xmax + 1000 * K, abs=0.1)
    # The sun at the centre.
    assert report.lon > LON and report.lat > LAT


def test_area_too_large():
    huge = verification.Area(X, Y, X + 20_000 * K, Y + 1_000 * K)
    with pytest.raises(verification.AreaTooLargeError):
        verification.run_area(huge, Services({}))
    assert verification.Area.point(LON, LAT).is_point


def test_polygon_outline():
    # A triangle: its bounding rectangle holds (8, 8), the triangle not.
    outline = ((0.0, 0.0), (10.0, 0.0), (0.0, 10.0))
    inside = _square(2, 2, 1)
    corner = _square(8, 8, 0.5)
    assert verification.meets_outline(inside, outline)
    assert not verification.meets_outline(corner, outline)
    assert verification.touches(corner, (0, 0, 10, 10))  # the rectangle does
    # A polygon around the triangle, a line crossing it.
    assert verification.meets_outline(_square(0, 0, 50), outline)
    line = {"type": "LineString", "coordinates": [[-5, 1], [20, 1]]}
    assert verification.meets_outline(line, outline)
    # Distances from the hypotenuse x + y = 10: (8, 8) is 6/√2 ≈ 4.24 away
    # from it, minus the half side of the square.
    assert verification.outline_distance(inside, outline) == 0
    point = {"type": "Point", "coordinates": [8, 8]}
    assert verification.outline_distance(point, outline) == pytest.approx(6 / 2**0.5)
    assert verification.outline_distance(None, outline) is None


def test_area_from_a_polygon_and_its_checks(tmp_path):
    lon, lat = LON, LAT
    # A triangle 600 m a side from the point eastwards and northwards:
    # the park at the point is met; a house in the empty corner of the
    # bounding rectangle is outside the triangle, about 280 m from it.
    from Telepilot_FR.core.offline import mercator_to_lonlat

    ring = [
        mercator_to_lonlat(X - 10 * K, Y - 10 * K),
        mercator_to_lonlat(X + 600 * K, Y - 10 * K),
        mercator_to_lonlat(X - 10 * K, Y + 600 * K),
        mercator_to_lonlat(X - 10 * K, Y - 10 * K),  # closed: dropped
    ]
    area = verification.Area.polygon(ring)
    assert area.is_polygon and len(area.outline) == 3
    assert area.lonlat()[0] == pytest.approx(ring[0][0])
    assert area.outline_lonlat()[1] == pytest.approx(ring[1])
    with pytest.raises(ValueError):
        verification.Area.polygon([(lon, lat), (lon, lat), (lon + 1, lat)])
    answers = _answers()
    answers[verification.RESIDENTIAL_TYPE] = _collection(
        ({"toponyme": "Coin"}, _square(X + 500 * K, Y + 500 * K, 10 * K))
    )
    report = verification.run_area(area, Services(answers), None, date(2026, 12, 21))
    assert report.area == area
    assert [i["name"] for i in report.result("protected").finding.items] == [
        "Cévennes",
        "Gorges",
    ]
    residential = report.result("residential").finding
    # (500, 500) to x + y = 590: 410 / √2 ≈ 290 m, minus the 10 m half side
    # of the house measured along the diagonal (≈ 14 m).
    assert 260 < residential.facts["distance_m"] < 300


def test_another_day_without_asking(tmp_path):
    here = _square(LON, LAT, 0.01)
    folder = _sia_folder(
        tmp_path, [({"identifier": "1", "restriction": "CONDITIONAL"}, here)]
    )
    (folder / "UASZones_2026-12-24.geojson").write_text(
        _collection(({"identifier": "2", "restriction": "PROHIBITED"}, here)).decode(),
        encoding="utf-8",
    )
    services = Services(_answers())
    report = verification.run(LON, LAT, services, folder, date(2026, 12, 21))
    assert report.result("sia").finding.status == checks.LIMITED
    # The same cycle: only the sun changes.
    later = verification.with_day(report, folder, date(2026, 12, 23))
    assert later.day == date(2026, 12, 23) and later.sun != report.sun
    assert later.result("sun").finding.facts["day"] == "2026-12-23"
    assert later.result("sia") is report.result("sia")
    # The next cycle: its zones; the other checks are those already made.
    later = verification.with_day(report, folder, date(2026, 12, 28))
    assert later.sia_cycle == date(2026, 12, 24)
    assert later.result("sia").finding.status == checks.FORBIDDEN
    assert later.result("zicad") is report.result("zicad")
    assert [r.check for r in later.results] == list(verification.ORDER)


def _pages(total, inside_at=None):
    """A service of ``total`` objects 900 m away, one of them on the point."""
    from urllib.parse import parse_qs, urlsplit

    def fetch(url):
        start = int(parse_qs(urlsplit(url).query).get("STARTINDEX", ["0"])[0])
        rows = [
            {
                "type": "Feature",
                "properties": {},
                "geometry": _square(X if i == inside_at else X + 900 * K, Y, 5),
            }
            for i in range(start, min(total, start + verification.MAX_OBJECTS))
        ]
        return json.dumps({"type": "FeatureCollection", "features": rows}).encode()

    return fetch


def test_objects_are_read_page_after_page(monkeypatch):
    """The nearest object may be in the second page: 701 residential areas
    around Montpellier, of which the first 500 only were read."""
    monkeypatch.setattr(verification, "MAX_OBJECTS", 3)
    ask = verification.Asker(_pages(7, inside_at=6), verification.Area.point(LON, LAT))
    near, truncated = ask.around("t", 1000)
    assert len(near) == 7 and near[0][1] == 0 and not truncated


def test_nothing_found_is_not_said_when_objects_are_missing(monkeypatch):
    monkeypatch.setattr(verification, "MAX_OBJECTS", 1)
    monkeypatch.setattr(verification, "MAX_PAGES", 2)
    report = verification.run(LON, LAT, _pages(9), None, date(2026, 12, 21))
    for check in ("restrictions", "zicad", "protected", "forest", "residential"):
        assert report.result(check).finding.status == checks.UNKNOWN, check
        assert "> 2" in report.result(check).error


def test_no_zone_in_an_outdated_cycle_is_to_read(tmp_path):
    collection = {"type": "FeatureCollection", "features": []}
    path = tmp_path / "UASZones_2026-11-26.geojson"
    path.write_text(json.dumps(collection), encoding="utf-8")
    answers = Services(_answers())
    report = verification.run(LON, LAT, answers, tmp_path, date(2026, 12, 21))
    assert report.result("sia").finding.status == checks.CLEAR
    later = verification.with_day(report, tmp_path, date(2026, 12, 28))
    assert later.sia_status == "outdated"
    assert later.result("sia").finding.status == checks.NOTE
    back = verification.with_day(later, tmp_path, date(2026, 12, 21))
    assert back.result("sia").finding.status == checks.CLEAR
