# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""AROME from Météo-France (core/arome.py), and the time of the Open-Meteo
hours (core/wind.py), without QGIS."""

from datetime import datetime, timedelta, timezone

import pytest

from Telepilot_FR.core import arome, wind

LON, LAT = 3.88, 43.61


def _utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def test_coverage_and_url():
    run, valid = _utc(2026, 12, 22, 9), _utc(2026, 12, 22, 15)
    assert arome.coverage_id(arome.U_WIND, run) == (
        "U_COMPONENT_OF_WIND__SPECIFIC_HEIGHT_LEVEL_ABOVE_GROUND___2026-12-22T09.00.00Z"
    )
    # The request checked on the service on 22 December 2026.
    assert arome.url(arome.GUST, run, valid, 10, (3.7, 43.5, 4.0, 43.7)) == (
        arome.BASE_URL + "?service=WCS&version=2.0.1&coverageid="
        "WIND_SPEED_GUST__SPECIFIC_HEIGHT_LEVEL_ABOVE_GROUND"
        "___2026-12-22T09.00.00Z&subset=time(2026-12-22T15:00:00Z)"
        "&subset=lat(43.50,43.70)&subset=long(3.70,4.00)&subset=height(10)"
        "&format=image/tiff"
    )
    assert arome.names(10) == (arome.U_WIND, arome.V_WIND, arome.GUST)
    assert arome.names(50) == (arome.U_WIND, arome.V_WIND)


def test_candidate_runs():
    now = _utc(2026, 12, 22, 14, 50)
    # The latest first, every 3 hours.
    runs = arome.candidate_runs(_utc(2026, 12, 22, 16), now)
    assert [run.hour for run in runs] == [12, 9, 6, 3, 0]
    # A run starts at least an hour before the time (gusts).
    assert arome.candidate_runs(_utc(2026, 12, 22, 9), now)[0].hour == 6
    # Far ahead: only the runs that go that far.
    far = arome.candidate_runs(_utc(2026, 12, 24, 12), now)
    assert [run.hour for run in far] == [12, 9]
    assert arome.candidate_runs(now + timedelta(hours=60), now) == []


def test_box_and_domain():
    assert arome.covers(LON, LAT)
    assert not arome.covers(55.5, -21.1)  # La Réunion
    west, south, east, north = arome.box(LON, LAT, 4000, 4000)
    assert (west, south, east, north) == (3.83, 43.57, 3.93, 43.65)
    assert arome.box(55.5, -21.1, 4000, 4000) is None
    # Cut at the edge of the model.
    assert arome.box(-11.99, 45.0, 4000, 4000)[0] == -12.0


def test_errors():
    assert arome.error_kind(401) == arome.ERROR_KEY
    assert arome.error_kind(429) == arome.ERROR_QUOTA
    assert arome.error_kind(404) == arome.ERROR_MISSING
    assert arome.error_kind(0) == arome.ERROR_SERVICE
    # The answer of the service for a height it does not have.
    content = (
        b'<?xml version="1.0"?><mw:fault xmlns:mw="x"><mw:code>868404</mw:code>'
        b"<mw:message>Synopsis backend error</mw:message><mw:description>"
        b'<ns0:ExceptionReport xmlns:ns0="y"><ns0:Exception><ns0:ExceptionText>'
        b"height must be in : 10 20 50 100</ns0:ExceptionText></ns0:Exception>"
        b"</ns0:ExceptionReport></mw:description></mw:fault>"
    )
    assert arome.reason(content) == "height must be in : 10 20 50 100"
    assert arome.reason(None) == "" and arome.reason(b"nothing") == ""


def test_direction():
    # The direction the wind comes from: u > 0 blows toward the east.
    assert arome.direction(5, 0) == pytest.approx(270)
    assert arome.direction(-5, 0) == pytest.approx(90)
    assert arome.direction(0, -5) == pytest.approx(0)
    assert arome.direction(0, 5) == pytest.approx(180)


def test_cells():
    u = [[0.0, 0.0], [0.0, float("nan")]]
    v = [[-5.0, -10.0], [-1.0, -1.0]]
    gusts = [[20.0, 11.0], [2.0, 2.0]]
    transform = (3.695, 0.01, 0.0, 43.705, 0.0, -0.01)
    found = arome.cells(u, v, gusts, transform, 36)
    assert len(found) == 3  # the cell without value is left out
    first = found[0]
    # Centre of the first cell, north-west.
    assert (first.lon, first.lat) == (3.7, 43.7)
    assert first.speed == pytest.approx(18.0) and first.gusts == pytest.approx(72)
    assert first.direction == pytest.approx(0)
    assert first.level == wind.OVER  # by the gusts
    assert found[2].lat == 43.69
    # Longitudes counted from 360 west of Greenwich.
    west = arome.cells([[1.0]], [[0.0]], None, (357.995, 0.01, 0, 45.0, 0, -0.01), 36)
    assert west[0].lon == -2.0 and west[0].gusts is None


def test_stride_limits_the_arrows():
    assert arome.stride(13, 9) == 1
    step = arome.stride(50, 40)
    assert step > 1
    u = [[1.0] * 50 for _ in range(40)]
    transform = (3.0, 0.01, 0, 44.0, 0, -0.01)
    assert len(arome.cells(u, u, None, transform, 36)) <= arome.MAX_ARROWS


def test_utc_of_the_hours():
    forecast = wind.parse(
        {
            "timezone": "Europe/Paris",
            "utc_offset_seconds": 3600,
            "hourly": {"time": ["2026-12-22T16:00"]},
        }
    )
    assert forecast.utc("2026-12-22T16:00") == _utc(2026, 12, 22, 15)
    assert forecast.utc("?") is None


def test_requests_of_each_map():
    wind_map = arome.requests(arome.KIND_WIND, 10)
    assert [name for name, _level, _end in wind_map] == list(arome.names(10))
    assert arome.requests(arome.KIND_TEMPERATURE, None) == ((arome.TEMPERATURE, 2, ""),)
    ((name, level, suffix),) = arome.requests(arome.KIND_PRECIPITATION, None)
    assert (name, level, suffix) == (arome.PRECIPITATION, None, "_PT1H")
    run, valid = _utc(2026, 12, 22, 12), _utc(2026, 12, 22, 18)
    url = arome.url(name, run, valid, level, (3.2, 43.2, 4.4, 44.0), suffix)
    assert "___2026-12-22T12.00.00Z_PT1H&subset=time(2026-12-22T18:00:00Z)" in url
    assert "height" not in url.split("___")[1]
    assert url.endswith("&subset=long(3.20,4.40)&format=image/tiff")


def test_celsius_from_both_units():
    assert arome.celsius([[0.8, 12.5]]) == [[0.8, 12.5]]
    assert arome.celsius([[273.15, 283.15]])[0] == pytest.approx([0.0, 10.0])


def test_values_of_a_raster():
    values = [[1.0, 2.0], [float("nan"), 4.0]]
    transform = (3.0, 0.01, 0, 44.0, 0, -0.01)
    assert arome.value_range(values) == (1.0, 4.0)
    assert arome.value_range([[float("nan")]]) is None
    assert arome.value_at(values, transform, 3.015, 43.995) == 2.0
    assert arome.value_at(values, transform, 3.015, 43.985) == 4.0
    assert arome.value_at(values, transform, 3.005, 43.985) is None  # no value
    assert arome.value_at(values, transform, 3.5, 43.995) is None  # outside
    west = (357.99, 0.01, 0, 45.0, 0, -0.01)
    assert arome.value_at(values, west, -2.005, 44.995) == 1.0
