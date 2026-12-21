# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the sunrise, sunset and civil twilight times."""

from datetime import date, datetime, timedelta, timezone

from Telepilot_FR.core.sun import sun_times


def _local(moment: datetime, hours: int) -> str:
    """``HH:MM`` of a UTC moment shifted by ``hours``."""
    return (moment + timedelta(hours=hours)).strftime("%H:%M")


def _near(moment: datetime, expected: str, hours: int, minutes: int = 2) -> bool:
    """True if ``moment`` (UTC) is within ``minutes`` of ``expected``
    (``HH:MM`` local time, UTC + ``hours``)."""
    local = moment + timedelta(hours=hours)
    hour, minute = map(int, expected.split(":"))
    wanted = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return abs((local - wanted).total_seconds()) <= minutes * 60


def test_paris_summer_solstice():
    """Paris, 21 June 2026 (CEST): about 05:47 / 21:58, civil twilight
    about 05:05 / 22:40 (published almanac values)."""
    times = sun_times(date(2026, 6, 21), 48.8566, 2.3522)
    assert _near(times.sunrise, "05:47", 2)
    assert _near(times.sunset, "21:58", 2)
    assert _near(times.dawn, "05:05", 2)
    assert _near(times.dusk, "22:40", 2)


def test_paris_winter_solstice():
    """Paris, 21 December 2026 (CET): about 08:42 / 16:56."""
    times = sun_times(date(2026, 12, 21), 48.8566, 2.3522)
    assert _near(times.sunrise, "08:42", 1)
    assert _near(times.sunset, "16:56", 1)


def test_order_of_the_day():
    times = sun_times(date(2026, 3, 20), 43.61, 3.88)
    assert times.dawn < times.sunrise < times.noon < times.sunset < times.dusk
    assert times.noon.tzinfo == timezone.utc


def test_equinox_day_lasts_about_twelve_hours():
    times = sun_times(date(2026, 3, 20), 43.61, 3.88)
    length = times.sunset - times.sunrise
    assert timedelta(hours=12) <= length <= timedelta(hours=12, minutes=15)


def test_polar_day_has_no_sunset():
    times = sun_times(date(2026, 6, 21), 69.65, 18.96)
    assert times.sunrise is None
    assert times.sunset is None
    assert times.noon is not None


def test_overseas_longitude():
    """La Réunion (UTC+4), 21 December: about 05:30 / 19:05."""
    times = sun_times(date(2026, 12, 21), -21.115, 55.536)
    assert _local(times.sunrise, 4) < "06:00"
    assert _near(times.sunrise, "05:30", 4, 10)
    assert _near(times.sunset, "19:05", 4, 10)
