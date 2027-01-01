# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The hours of a day that the forecast favours for a flight.

An hour counts when, from its beginning to the next one, it is by day (from
sunrise to sunset, core/sun.py), without rain nor snow, and with every wind
given (10, 80 and 120 m, gusts) up to the indicative limit of the settings. The
hours that follow each other make one window, cut at sunrise and sunset.

This only reads a forecast: it says nothing of the rules, nor of the wind on
site, and the page never writes that a flight is possible. A value missing is
never taken for a good one: the hour is left out, and the day said incomplete.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from Telepilot_FR.core.sun import sun_times
from Telepilot_FR.core.wind import HEIGHTS, Forecast, Hour

#: A window shorter than this is left out (a few minutes before sunset).
MIN_WINDOW = timedelta(minutes=30)


@dataclass(frozen=True)
class Window:
    """From one local time of the point to another, the same day."""

    start: datetime
    end: datetime


@dataclass
class DayWeather:
    """What the forecast says of a day."""

    day: date
    windows: list[Window] = field(default_factory=list)
    #: Some hours of the day have no value, or not at every height.
    incomplete: bool = False


def _times(forecast: Forecast, now: datetime | None) -> dict[datetime, Hour]:
    """The hours from the current one on, by their local time."""
    return {datetime.fromisoformat(h.time): h for h in forecast.upcoming(now)}


def last_day(forecast: Forecast, now: datetime | None = None) -> date | None:
    """The last day the forecast gives something of."""
    days = [time.date() for time in _times(forecast, now)]
    return max(days) if days else None


def _wind_known(hour: Hour) -> bool:
    return hour.gusts is not None and all(
        hour.speed.get(height) is not None for height in HEIGHTS
    )


def _daylight(forecast: Forecast, day: date) -> tuple[datetime, datetime] | None:
    """Sunrise and sunset in the local time of the forecast."""
    sun = sun_times(day, forecast.lat, forecast.lon)
    if sun.sunrise is None or sun.sunset is None:
        return None
    if forecast.utc_offset_s is not None:
        zone = timezone(timedelta(seconds=forecast.utc_offset_s))
    else:
        try:
            from zoneinfo import ZoneInfo

            zone = ZoneInfo(forecast.timezone)
        except Exception:  # noqa: BLE001 - unknown zone, no tz database
            return None
    return tuple(
        moment.astimezone(zone).replace(tzinfo=None, second=0, microsecond=0)
        for moment in (sun.sunrise, sun.sunset)
    )


def is_night(forecast: Forecast, time: str) -> bool:
    """The sun is not up at all in the hour that begins at ``time``."""
    try:
        start = datetime.fromisoformat(time)
    except ValueError:
        return False
    daylight = _daylight(forecast, start.date())
    return daylight is not None and (
        start + timedelta(hours=1) <= daylight[0] or start >= daylight[1]
    )


def day_weather(
    forecast: Forecast, day: date, limit: float, now: datetime | None = None
) -> DayWeather | None:
    """The windows of ``day``, or None when the forecast says nothing of it.

    :param limit: the wind not to go above, km/h (0: the wind is not looked
        at).
    :param now: the current time (tests).
    """
    hours = _times(forecast, now)
    daylight = _daylight(forecast, day)
    if daylight is None or not any(time.date() == day for time in hours):
        return None
    sunrise, sunset = daylight
    result = DayWeather(day)
    one = timedelta(hours=1)
    for time, hour in sorted(hours.items()):
        start, end = max(time, sunrise), min(time + one, sunset)
        if time.date() != day or start >= end:
            continue
        # The rain of an hour is given with the next one; the wind, at both.
        following = hours.get(time + one)
        known = following is not None and following.precipitation is not None
        if limit > 0:
            known = known and _wind_known(hour) and _wind_known(following)
        if not known:
            result.incomplete = True
            continue
        if following.precipitation > 0:
            continue
        if limit > 0 and max(hour.highest(), following.highest()) > limit:
            continue
        if result.windows and result.windows[-1].end == start:
            start = result.windows.pop().start
        result.windows.append(Window(start, end))
    result.windows = [w for w in result.windows if w.end - w.start >= MIN_WINDOW]
    return result


def first_hour(
    forecast: Forecast, day: date, weather: DayWeather | None, now=None
) -> str | None:
    """The hour to look at first for ``day`` (as in the forecast): the one its
    first window begins in, else the first one by day, else the first one."""
    times = [time for time in sorted(_times(forecast, now)) if time.date() == day]
    if not times:
        return None
    wanted = None
    if weather is not None and weather.windows:
        wanted = weather.windows[0].start
    else:
        daylight = _daylight(forecast, day)
        if daylight is not None and daylight[1] > times[0]:
            wanted = daylight[0]
    found = times[0]
    if wanted is not None:
        found = max([t for t in times if t <= wanted], default=times[0])
    return next(h.time for h in forecast.hours if h.time[:13] == f"{found:%Y-%m-%dT%H}")
