# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the wind forecast at a point (core/wind.py)."""

from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import pytest

from Telepilot_FR.core import wind

#: An Open-Meteo answer as the service gives it (shortened to 3 hours).
ANSWER = {
    "latitude": 43.61,
    "longitude": 3.88,
    "generationtime_ms": 0.5,
    "utc_offset_seconds": 3600,
    "timezone": "Europe/Paris",
    "timezone_abbreviation": "GMT+1",
    "elevation": 27.0,
    "hourly_units": {"time": "iso8601", "wind_speed_10m": "km/h"},
    "hourly": {
        "time": ["2026-12-12T14:00", "2026-12-12T15:00", "2026-12-12T16:00"],
        "wind_speed_10m": [12.3, 20.1, None],
        "wind_speed_80m": [18.0, 30.2, 25.0],
        "wind_speed_120m": [21.5, 38.9, 27.4],
        "wind_gusts_10m": [25.2, 44.6, 31.0],
        "wind_direction_10m": [225, 270, None],
        "wind_direction_120m": [230, 275, 280],
        "temperature_2m": [11.4, 12.0, None],
        "precipitation": [0.0, 1.5, None],
    },
}


def test_free_and_commercial_urls():
    url = wind.forecast_url(43.611111, 3.876543)
    parts = urlsplit(url)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == wind.FREE_URL
    params = {k: v[0] for k, v in parse_qs(parts.query).items()}
    assert params == {
        "latitude": "43.61111",
        "longitude": "3.87654",
        "hourly": ",".join(wind.HOURLY),
        "wind_speed_unit": "kmh",
        "timezone": "auto",
        "forecast_hours": "48",
    }
    # With a key: the server of the subscriptions, and the key.
    paid = urlsplit(wind.forecast_url(43.6, 3.9, api_key="SECRET"))
    assert parts.path == paid.path
    assert paid.netloc == "customer-api.open-meteo.com"
    assert parse_qs(paid.query)["apikey"] == ["SECRET"]


def test_parse():
    forecast = wind.parse(ANSWER, "2026-12-12T13:05:00+00:00")
    assert (forecast.lat, forecast.lon, forecast.elevation) == (43.61, 3.88, 27.0)
    assert forecast.timezone == "Europe/Paris"
    assert len(forecast.hours) == 3
    first = forecast.hours[0]
    assert first.speed == {10: 12.3, 80: 18.0, 120: 21.5}
    assert (first.gusts, first.direction_10m) == (25.2, 225.0)
    assert first.label == "12 14:00"
    # Missing values stay missing.
    last = forecast.hours[2]
    assert last.speed[10] is None and last.direction_10m is None
    assert last.highest() == 31.0
    assert forecast.hours[1].highest() == 44.6


def test_temperature_and_precipitation():
    forecast = wind.parse(ANSWER)
    assert [hour.temperature for hour in forecast.hours] == [11.4, 12.0, None]
    assert [hour.precipitation for hour in forecast.hours] == [0.0, 1.5, None]
    # A forecast kept by an earlier version has neither.
    old = dict(ANSWER, hourly={"time": ["2026-12-12T14:00"]})
    assert wind.parse(old).hours[0].temperature is None
    # Asked for the table only: the grid of the arrows needs the wind.
    assert "temperature_2m,precipitation" in wind.forecast_url(43.6, 3.9)
    grid = wind.grid_url(wind.grid_points(3.9, 43.6))
    assert "wind_speed_10m" in grid and "temperature_2m" not in grid


def test_parse_errors():
    with pytest.raises(ValueError, match="Latitude"):
        wind.parse({"error": True, "reason": "Latitude must be in range"})
    with pytest.raises(ValueError):
        wind.parse({"latitude": 1})
    with pytest.raises(ValueError):
        wind.parse([])


def test_age():
    forecast = wind.parse(ANSWER, "2026-12-12T10:00:00+00:00")
    now = datetime(2026, 12, 12, 13, 30, tzinfo=timezone.utc)
    assert forecast.age_hours(now) == pytest.approx(3.5)
    assert wind.parse(ANSWER).age_hours(now) is None


def test_compass_and_arrows():
    assert [wind.compass(d) for d in (0, 22.5, 45, 90, 180, 225, 270, 359)] == [
        "N", "NNE", "NE", "E", "S", "SW", "W", "N",
    ]  # fmt: skip
    # The arrow shows where the wind goes: a north wind blows southwards.
    assert wind.arrow(0) == "↓"
    assert wind.arrow(90) == "←"
    assert wind.arrow(225) == "↗"
    assert wind.compass(None) == wind.arrow(None) == ""


def test_limit():
    assert wind.over_limit(40.0, wind.DEFAULT_LIMIT_KMH)
    assert not wind.over_limit(36.0, 36)
    assert not wind.over_limit(None, 36)
    assert not wind.over_limit(99.0, 0)  # no limit


def test_last_forecast(tmp_path):
    assert wind.load_last(tmp_path) is None
    wind.save_last(tmp_path, ANSWER, "2026-12-12T13:05:00+00:00")
    back = wind.load_last(tmp_path)
    assert back.retrieved == "2026-12-12T13:05:00+00:00"
    assert back.hours[1].gusts == 44.6
    wind.last_path(tmp_path).write_text("{broken")
    assert wind.load_last(tmp_path) is None


def test_upcoming_hours_only():
    forecast = wind.parse(ANSWER)
    # 14:20 UTC is 15:20 in Paris: from 15:00 on.
    now = datetime(2026, 12, 12, 14, 20, tzinfo=timezone.utc)
    assert [h.time[-5:] for h in forecast.upcoming(now)] == ["15:00", "16:00"]
    # No database of the time zones (Windows): the offset of the service.
    forecast.timezone = "Nowhere/Unknown"
    assert [h.time[-5:] for h in forecast.upcoming(now)] == ["15:00", "16:00"]
    forecast.utc_offset_s = None
    assert len(forecast.upcoming(now)) == 3


# ----------------------------------------------------------------------
# Wind map
# ----------------------------------------------------------------------
def test_grid_points_and_step():
    points = wind.grid_points(3.88, 43.61)
    assert len(points) == wind.GRID_SIZE**2
    # Centred on the point, west to east then south to north.
    assert points[len(points) // 2] == pytest.approx((3.88, 43.61))
    (w, s), (e, _s) = points[0], points[1]
    assert e > w
    assert points[wind.GRID_SIZE][1] > s
    # 1 km apart on the ground, both ways.
    from Telepilot_FR.core.profile import ground_distance

    assert ground_distance(w, s, e, s) == pytest.approx(1000, rel=0.01)
    north = points[wind.GRID_SIZE]
    assert ground_distance(w, s, *north) == pytest.approx(1000, rel=0.01)
    # A larger area: a wider step, by 500 m, 5 km at most.
    assert wind.grid_step() == 1000
    assert wind.grid_step(3000, 2000) == 1000
    assert wind.grid_step(7000, 1000) == 2000
    assert wind.grid_step(50_000, 0) == wind.GRID_MAX_STEP_M


def test_grid_request_and_answer():
    points = [(3.88, 43.61), (3.89, 43.62)]
    query = parse_qs(urlsplit(wind.grid_url(points)).query)
    assert query["latitude"] == ["43.61000,43.62000"]
    assert query["longitude"] == ["3.88000,3.89000"]
    assert "wind_direction_80m" in query["hourly"][0]
    # A list for several points, an object for one.
    second = dict(ANSWER, latitude=43.62, longitude=3.89)
    assert len(wind.parse_grid([ANSWER, second])) == 2
    assert len(wind.parse_grid(ANSWER)) == 1
    with pytest.raises(ValueError):
        wind.parse_grid([])
    with pytest.raises(ValueError, match="Too many"):
        wind.parse_grid({"error": True, "reason": "Too many locations"})


def test_grid_at_an_hour_and_height():
    forecasts = wind.parse_grid([ANSWER, ANSWER])
    points = [(1.0, 45.0), (2.0, 46.0)]
    cells = wind.grid_at(forecasts, points, "2026-12-12T15:00", 120, limit=36)
    # At the points asked, not at the model cell.
    assert [(c.lon, c.lat) for c in cells] == points
    first = cells[0]
    assert (first.speed, first.gusts, first.direction) == (38.9, 44.6, 275)
    assert first.level == wind.OVER
    # At 10 m the gusts count: 20 km/h but gusts of 44.6 km/h.
    assert wind.grid_at(forecasts, points, "2026-12-12T15:00", 10, 36)[0].level == (
        wind.OVER
    )
    # No direction at 80 m in this answer: the nearest height given.
    cell = wind.grid_at(forecasts, points, "2026-12-12T14:00", 80, 36)[0]
    assert cell.direction == 230 and cell.level == wind.CALM
    assert wind.grid_at(forecasts, points, "2026-12-13T00:00", 10, 36) == []


def test_levels():
    assert wind.level(None, 36) == wind.CALM
    assert wind.level(20, 36) == wind.CALM
    assert wind.level(30, 36) == wind.NEAR
    assert wind.level(36.5, 36) == wind.OVER
    assert wind.level(80, 0) == wind.CALM  # no limit set
