# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the wind forecast at a point (core/wind.py)."""

from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import pytest

from telepilote_fr.core import wind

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
    forecast.timezone = "Nowhere/Unknown"
    assert len(forecast.upcoming(now)) == 3
