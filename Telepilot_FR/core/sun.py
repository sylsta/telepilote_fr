# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Sunrise, sunset and civil twilight at a place, for a day.

Pure Python (no QGIS), so that it is tested without QGIS. The algorithm is
the one of the NOAA solar calculator (Jean Meeus, *Astronomical
Algorithms*): position of the sun from the Julian century, equation of
time and declination, then the hour angle at which the centre of the sun
is at a given zenith angle. It is accurate to about a minute at the
latitudes of France, which is what a remote pilot needs; refraction and
the radius of the sun are in the standard zenith angle of 90.833°.

Times are returned in UTC (``datetime`` with ``timezone.utc``): the
Checks section shows them in the time zone of the computer.

Used by the checks (core/verification.py): sunrise and sunset, and the beginning and
end of civil twilight (sun 6° below the horizon), which frame the day.
No rule about flying at night is stated here: the page shows the times.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

#: Zenith angle of the centre of the sun at sunrise and sunset: 90° plus
#: atmospheric refraction (34') and the radius of the sun (16').
SUNRISE_ZENITH = 90.833

#: Zenith angle at the beginning and end of civil twilight (6° below the
#: horizon).
CIVIL_ZENITH = 96.0


@dataclass(frozen=True)
class SunTimes:
    """The day at a place: each time in UTC, or ``None`` when the sun does
    not cross that angle that day (polar day or night).

    :ivar dawn: beginning of civil twilight (morning).
    :ivar sunrise: sunrise.
    :ivar noon: solar noon.
    :ivar sunset: sunset.
    :ivar dusk: end of civil twilight (evening).
    """

    dawn: datetime | None
    sunrise: datetime | None
    noon: datetime
    sunset: datetime | None
    dusk: datetime | None


def _julian_century(moment: datetime) -> float:
    """Julian centuries since J2000.0 (moment in UTC)."""
    days = (moment - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds()
    return days / 86400.0 / 36525.0


def _sun(t: float) -> tuple[float, float]:
    """Declination of the sun (degrees) and equation of time (minutes) at
    the Julian century ``t`` (NOAA solar calculator)."""
    mean_longitude = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
    mean_anomaly = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    eccentricity = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    m = math.radians(mean_anomaly)
    centre = (
        math.sin(m) * (1.914602 - t * (0.004817 + 0.000014 * t))
        + math.sin(2 * m) * (0.019993 - 0.000101 * t)
        + math.sin(3 * m) * 0.000289
    )
    true_longitude = mean_longitude + centre
    omega = math.radians(125.04 - 1934.136 * t)
    apparent_longitude = true_longitude - 0.00569 - 0.00478 * math.sin(omega)
    mean_obliquity = (
        23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60
    )
    obliquity = math.radians(mean_obliquity + 0.00256 * math.cos(omega))
    declination = math.degrees(
        math.asin(math.sin(obliquity) * math.sin(math.radians(apparent_longitude)))
    )
    y = math.tan(obliquity / 2) ** 2
    l0 = math.radians(mean_longitude)
    equation = 4 * math.degrees(
        y * math.sin(2 * l0)
        - 2 * eccentricity * math.sin(m)
        + 4 * eccentricity * y * math.sin(m) * math.cos(2 * l0)
        - 0.5 * y * y * math.sin(4 * l0)
        - 1.25 * eccentricity * eccentricity * math.sin(2 * m)
    )
    return declination, equation


def _hour_angle(latitude: float, declination: float, zenith: float) -> float | None:
    """Hour angle (degrees) at which the sun is at ``zenith``, or ``None``
    if it never is that day."""
    lat = math.radians(latitude)
    dec = math.radians(declination)
    cosine = math.cos(math.radians(zenith)) / (math.cos(lat) * math.cos(dec)) - (
        math.tan(lat) * math.tan(dec)
    )
    if not -1.0 <= cosine <= 1.0:
        return None
    return math.degrees(math.acos(cosine))


def _event(
    day: date, latitude: float, longitude: float, zenith: float, rising: bool
) -> datetime | None:
    """Time (UTC) at which the sun crosses ``zenith``, rising or setting.

    The position of the sun is computed at solar noon, then again at the
    first estimate of the event: one refinement is enough for a minute.
    """
    midnight = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    sign = -1 if rising else 1
    minutes = 720 - 4 * longitude  # first guess: solar noon
    for _ in range(2):
        moment = midnight + timedelta(minutes=minutes)
        declination, equation = _sun(_julian_century(moment))
        angle = _hour_angle(latitude, declination, zenith)
        if angle is None:
            return None
        minutes = 720 - 4 * longitude - equation + sign * 4 * angle
    return midnight + timedelta(minutes=minutes)


def sun_times(day: date, latitude: float, longitude: float) -> SunTimes:
    """The sun at a place (WGS 84 degrees, east positive) on ``day``.

    :return: dawn, sunrise, solar noon, sunset and dusk, in UTC.
    """
    midnight = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    _declination, equation = _sun(
        _julian_century(midnight + timedelta(minutes=720 - 4 * longitude))
    )
    noon = midnight + timedelta(minutes=720 - 4 * longitude - equation)
    return SunTimes(
        dawn=_event(day, latitude, longitude, CIVIL_ZENITH, rising=True),
        sunrise=_event(day, latitude, longitude, SUNRISE_ZENITH, rising=True),
        noon=noon,
        sunset=_event(day, latitude, longitude, SUNRISE_ZENITH, rising=False),
        dusk=_event(day, latitude, longitude, CIVIL_ZENITH, rising=False),
    )
