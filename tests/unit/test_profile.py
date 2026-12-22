# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the profile of a FlyPath mission, with canned answers."""

import json
from urllib.parse import parse_qs, urlsplit

import pytest

from Telepilot_FR.core import profile, verification
from Telepilot_FR.core.offline import lonlat_to_mercator

#: A flight of about 800 m towards the east, near Montpellier.
LON, LAT = 3.8767, 43.6108
EAST = 3.8867  # 0.01° of longitude: about 805 m at this latitude


def _flight(heights=(None, None)):
    return [
        profile.Waypoint(LON, LAT, heights[0]),
        profile.Waypoint(EAST, LAT, heights[1]),
    ]


def _collection(*items):
    return json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": p, "geometry": g} for p, g in items
            ],
        }
    ).encode()


class Services:
    """Ground rising 1 m every 10 m of longitude step, canned obstacles."""

    def __init__(self, lines=b"", points=b"", failing=()):
        self.lines = lines or _collection()
        self.points = points or _collection()
        self.failing = set(failing)
        self.asked = []

    def __call__(self, url):
        self.asked.append(url)
        query = parse_qs(urlsplit(url).query)
        if url.startswith(profile.ALTI_URL):
            if "alti" in self.failing:
                raise OSError("HTTP 503")
            lons = [float(v) for v in query["lon"][0].split("|")]
            # 100 m at the start, + 0.1 m per metre towards the east.
            values = [100 + (lon - LON) / (EAST - LON) * 80 for lon in lons]
            return json.dumps({"elevations": values}).encode()
        typename = query["TYPENAMES"][0]
        if typename in self.failing:
            raise OSError("HTTP 500")
        if typename == verification.POWER_LINES_TYPE:
            return self.lines
        return self.points


def test_ground_distance():
    assert profile.ground_distance(LON, LAT, EAST, LAT) == pytest.approx(805, abs=3)
    assert profile.ground_distance(LON, LAT, LON, LAT) == 0


def test_sample_path_every_ten_metres_waypoints_kept():
    samples = profile.sample_path(_flight((30, 60)), default_height_m=50)
    assert samples[0].distance_m == 0 and samples[0].waypoint == 1
    assert samples[-1].waypoint == 2
    assert samples[-1].distance_m == pytest.approx(805, abs=3)
    steps = [b.distance_m - a.distance_m for a, b in zip(samples, samples[1:])]
    assert max(steps) <= profile.STEP_M + 1e-9
    # Heights interpolated between the waypoints.
    middle = samples[len(samples) // 2]
    assert middle.height_m == pytest.approx(45, abs=1)


def test_sample_path_default_height_and_long_paths():
    samples = profile.sample_path(_flight(), default_height_m=50)
    assert {s.height_m for s in samples} == {50}
    loose = profile.sample_path(_flight(), 50, max_samples=11)
    assert len(loose) <= 12
    assert loose[-1].distance_m == pytest.approx(samples[-1].distance_m)
    assert profile.sample_path([], 50) == []


def test_alti_requests_and_answers():
    samples = profile.sample_path(_flight(), 50)
    urls = profile.alti_urls(samples, chunk=40)
    assert len(urls) == -(-len(samples) // 40)
    query = parse_qs(urlsplit(urls[0]).query)
    assert query["resource"] == [profile.ALTI_RESOURCE]
    assert len(query["lon"][0].split("|")) == 40
    assert profile.parse_alti(b'{"elevations": [12.5, -99999, null]}') == [
        12.5,
        None,
        None,
    ]
    # Objects when zonly is not taken into account.
    assert profile.parse_alti(b'{"elevations": [{"z": 3.0}]}') == [3.0]
    with pytest.raises(ValueError, match="Service unavailable"):
        profile.parse_alti(b"Service unavailable")


def test_power_line_crossed_and_structures_near():
    x0, y0 = lonlat_to_mercator(LON, LAT)
    x1, _ = lonlat_to_mercator(EAST, LAT)
    middle = (x0 + x1) / 2
    k = 1 / verification.ground_scale(LAT)
    line = {
        "type": "LineString",
        "coordinates": [[middle, y0 - 500], [middle, y0 + 500]],
    }
    far_line = {
        "type": "LineString",
        "coordinates": [[middle, y0 + 100 * k], [middle, y0 + 500]],
    }
    pylon = {"type": "Point", "coordinates": [x0 + 200 * k, y0 + 20 * k]}
    far = {"type": "Point", "coordinates": [x0 + 300 * k, y0 + 80 * k]}
    services = Services(
        lines=_collection(({"voltage": "63 kV"}, line), ({}, far_line)),
        points=_collection(
            ({"nature": "Pylône", "hauteur": 35}, pylon),
            ({"nature": "Antenne"}, far),
        ),
    )
    result = profile.run(_flight(), 50, services)
    assert result.errors == []
    kinds = [(o.kind, o.label) for o in result.obstacles]
    assert kinds == [("structure", "Pylône"), ("power_line", "63 kV")]
    pylon_found, line_found = result.obstacles
    assert pylon_found.distance_m == pytest.approx(200, abs=2)
    assert pylon_found.offset_m == pytest.approx(20, abs=1)
    assert pylon_found.height_m == 35
    assert line_found.distance_m == pytest.approx(result.length_m / 2, abs=2)


def test_heights_above_ground_and_surface():
    # Ground from 100 m to 180 m, drone 50 m above the take-off point: the
    # ground rises under it, down to 50 - 80 = -30 m at the end.
    surface = lambda samples: [None] + [101.0] * (len(samples) - 1)  # noqa: E731
    result = profile.run(_flight(), 50, Services(), surface=surface)
    assert result.takeoff_m == pytest.approx(100)
    assert result.max_above_ground() == pytest.approx(50)
    assert result.min_above_ground() == pytest.approx(-30, abs=0.5)
    assert result.where(result.above_ground(), min) == pytest.approx(result.length_m)
    assert result.min_above_surface() == pytest.approx(49)
    assert not result.above_open_limit()

    high = profile.run(_flight((50, 150)), 50, Services())
    assert high.surface is None
    assert high.min_above_surface() is None
    # 100 + 150 = 250 m at the end, over ground at 180 m: 70 m only.
    assert high.max_above_ground() == pytest.approx(70, abs=0.5)
    steep = profile.run(_flight((50, 250)), 50, Services())
    assert steep.above_open_limit()


def test_failures_are_reported_not_raised():
    result = profile.run(
        _flight(), 50, Services(failing={"alti", verification.POWER_LINES_TYPE})
    )
    assert result.takeoff_m is None
    assert result.max_above_ground() is None
    assert result.drone() == [None] * len(result.samples)
    assert any("RGE ALTI" in e and "503" in e for e in result.errors)
    assert any(verification.POWER_LINES_TYPE in e for e in result.errors)

    def broken(_samples):
        raise OSError("no tile")

    result = profile.run(_flight(), 50, Services(), surface=broken)
    assert result.surface is None and any("MNS" in e for e in result.errors)
    with pytest.raises(ValueError):
        profile.run(_flight()[:1], 50, Services())


def test_height_limits():
    assert profile.height_limit() == profile.HeightLimit(120, profile.LIMIT_OPEN)
    assert profile.height_limit(150) == profile.HeightLimit(120, profile.LIMIT_OPEN)
    assert profile.height_limit(80, 50) == profile.HeightLimit(
        50, profile.LIMIT_RESTRICTION
    )
    assert profile.height_limit(60, None).source == profile.LIMIT_ZONE
    # The drone climbs from 50 to 90 m above the take-off point while the
    # ground rises 80 m (Services): from 50 m above the ground to 10 m.
    result = profile.run(_flight((50, 90)), 50, Services())
    assert result.above(40) and not result.above(60)
    ((start, end, highest),) = result.spans_above(45)
    assert start == 0 and 90 < end < 110
    assert highest == pytest.approx(50)
    assert result.spans_above(60) == []


def test_zone_fit():
    samples = profile.sample_path(_flight(), 50)
    # A zone around the first 600 m of the path, its long sides 20 m away
    # (about 0.00018° of latitude).
    half = 0.00018
    west, east = LON - 0.0003, LON + 0.0075
    zone = [(west, LAT - half), (east, LAT - half), (east, LAT + half)]
    zone.append((west, LAT + half))
    fit = profile.zone_fit(samples, zone)
    ((start, end, farthest),) = fit.outside
    assert 590 < start < 620 and end == pytest.approx(samples[-1].distance_m)
    assert 180 < farthest < 210  # the last waypoint, about 195 m out
    # Inside, the last sample before leaving is close to the edge.
    assert not fit.inside and fit.near_edge(10)
    # A larger zone: inside, 20 m from its long sides at the closest.
    far = EAST + 0.001
    bigger = [(west, LAT - half), (far, LAT - half), (far, LAT + half)]
    bigger.append((west, LAT + half))
    inside = profile.zone_fit(samples, bigger)
    assert inside.inside and inside.closest_m == pytest.approx(20, abs=1)
    assert not inside.near_edge(10) and inside.near_edge(25)
    assert profile.zone_fit(samples, zone[:2]) is None
