# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The hours of a day that the forecast favours (core/weather_window.py)."""

from datetime import date, datetime, timedelta, timezone

from Telepilot_FR.core import weather_window, wind

#: Montpellier in winter: sunrise 08:16, sunset 17:20 (local time).
DAY = date(2027, 1, 3)
NOW = datetime(2027, 1, 1, 17, 30, tzinfo=timezone.utc)


def _forecast(change=None, days=4):
    """A calm and dry forecast from 2027-01-01 00:00, local time.

    :param change: ``change(time, values)`` alters the values of an hour.
    """
    start = datetime(2027, 1, 1)
    hours = []
    for index in range(24 * days):
        time = start + timedelta(hours=index)
        values = {"wind": 10.0, "gusts": 20.0, "rain": 0.0}
        if change is not None:
            change(time, values)
        speed = dict.fromkeys(wind.HEIGHTS, values["wind"])
        if "high" in values:
            speed[120] = values["high"]
        hours.append(
            wind.Hour(
                time.isoformat(timespec="minutes"),
                speed,
                values["gusts"],
                precipitation=values["rain"],
            )
        )
    return wind.Forecast(43.61, 3.88, 27, "Europe/Paris", hours, utc_offset_s=3600)


def _windows(change=None, day=DAY, limit=36, now=NOW):
    found = weather_window.day_weather(_forecast(change), day, limit, now)
    return [f"{w.start:%H:%M}-{w.end:%H:%M}" for w in found.windows], found.incomplete


def _at(hours, **new):
    return lambda time, values: values.update(
        new if time.date() == DAY and time.hour in hours else {}
    )


def test_a_calm_day_is_one_window_from_sunrise_to_sunset():
    (window,), incomplete = _windows()
    start, end = window.split("-")
    assert "08:10" <= start <= "08:20" and "17:15" <= end <= "17:25"
    assert not incomplete


def test_wind_and_rain_cut_the_day():
    # Gusts at 11:00: neither the hour that ends there nor the one that begins.
    found, _ = _windows(_at([11], gusts=50.0))
    assert [w[6:] for w in found][0] == "10:00" and found[1].startswith("12:00")
    # Wind at one height only.
    assert _windows(_at([11], high=40.0))[0] == found
    # The rain given at 11:00 fell from 10:00 to 11:00.
    found, _ = _windows(_at([11], rain=0.2))
    assert found[0].endswith("-10:00") and found[1].startswith("11:00")
    # Without limit, the wind is not looked at.
    assert len(_windows(_at([11], gusts=90.0), limit=0)[0]) == 1
    assert _windows(_at(range(24), rain=1.0)) == ([], False)


def test_what_is_missing_is_never_good():
    found, incomplete = _windows(_at([11], high=None))
    assert incomplete and found[0].endswith("-10:00") and found[1].startswith("12:00")
    found, incomplete = _windows(_at([11], rain=None))
    assert incomplete and found[0].endswith("-10:00")


def test_today_begins_now_and_short_windows_are_left_out():
    now = datetime(2027, 1, 3, 13, 20, tzinfo=timezone.utc)  # 14:20 there
    (window,), _ = _windows(now=now)
    assert window.startswith("14:00")
    now = datetime(2027, 1, 3, 16, 5, tzinfo=timezone.utc)  # 20 min of day left
    assert _windows(now=now)[0] == []


def test_days_out_of_reach():
    forecast = _forecast()
    assert weather_window.last_day(forecast, NOW) == date(2027, 1, 4)
    for day in (date(2027, 1, 5), date(2026, 12, 31)):
        assert weather_window.day_weather(forecast, day, 36, NOW) is None
        assert weather_window.first_hour(forecast, day, None, NOW) is None


def test_hour_to_look_at_first():
    def first(change=None, day=DAY, now=NOW):
        forecast = _forecast(change)
        weather = weather_window.day_weather(forecast, day, 36, now)
        return weather_window.first_hour(forecast, day, weather, now)[11:]

    assert first() == "08:00"  # sunrise is in this hour
    assert first(_at(range(13), rain=1.0)) == "12:00"  # its first window
    assert first(_at(range(24), rain=1.0)) == "08:00"  # none: the day
    assert first(day=date(2027, 1, 1)) == "18:00"  # today, after sunset: now


def test_night_hours():
    forecast = _forecast()
    night = {
        h.time[11:13]
        for h in forecast.hours[:24]
        if weather_window.is_night(forecast, h.time)
    }
    assert night == {f"{h:02d}" for h in (*range(8), *range(18, 24))}
