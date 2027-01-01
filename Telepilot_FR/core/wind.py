# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Forecast at a point, from the Météo-France models via Open-Meteo.

The *Weather* page of the panel shows, hour by hour, the forecast of the
wind at 10 m, 80 m and 120 m above the ground (120 m: the maximum height of
most drone flights), of the gusts at 10 m, of the direction, of the
temperature and of the precipitation, for the take-off point. This module
is the part without QGIS, unit tested:

* the request (:func:`forecast_url`): Open-Meteo's *Météo-France API*
  (``/v1/meteofrance``), which combines the AROME models (1.5 to 2.5 km,
  France, 2 days) with ARPEGE beyond; speeds in km/h; local time of the
  point; :data:`FORECAST_DAYS` days, today included;
* the reading of the answer (:func:`parse`) into :class:`Forecast`;
* the compass point and the arrow of a direction (:func:`compass`,
  :func:`arrow`), and the indicative limit (:data:`DEFAULT_LIMIT_KMH`);
* the copy of the last forecast kept for use without network
  (:func:`save_last`, :func:`load_last`).

Terms of Open-Meteo (https://open-meteo.com/en/terms): the free service
(``api.open-meteo.com``, no key) is for **non-commercial use only**, with
fair-use limits (fewer than 10,000 calls a day); a professional use needs
a subscription and its API key, sent as ``apikey`` to the
``customer-api.open-meteo.com`` server. The data are under CC BY 4.0: the
page credits Open-Meteo and the Météo-France models. The page warns about
the free service as long as no key is set; the plugin asks for a forecast
only when the user clicks, never on its own.

The wind map can instead come from Météo-France itself, with a key of its
portal (core/arome.py).

A forecast is for a model grid cell (1.5 to 2.5 km for AROME), at a given
time: it is not a measurement on site. The documentation says so, and the
anemometer on site prevails.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

#: Free service: non-commercial use only.
FREE_URL = "https://api.open-meteo.com/v1/meteofrance"
#: Server of the subscriptions (commercial use), with ``apikey``.
COMMERCIAL_URL = "https://customer-api.open-meteo.com/v1/meteofrance"

#: Heights of the wind speed, in metres above the ground.
HEIGHTS = (10, 80, 120)

#: Hourly variables of the wind (Open-Meteo names): all the map needs.
WIND_HOURLY = (
    "wind_speed_10m",
    "wind_speed_80m",
    "wind_speed_120m",
    "wind_gusts_10m",
    "wind_direction_10m",
    "wind_direction_80m",
    "wind_direction_120m",
)
#: Hourly variables asked for the table at the point: the wind, the
#: temperature at 2 m (°C) and the precipitation of the hour before (mm,
#: rain and snow). Kept under ten: above, Open-Meteo counts a request as
#: more than one call.
HOURLY = (*WIND_HOURLY, "temperature_2m", "precipitation")

#: Days of forecast, today included: all that the service gives (AROME goes to
#: about 2 days, ARPEGE, with cells of about 10 km, to 4), for a mission of the
#: next days (core/weather_window.py).
FORECAST_DAYS = 4

#: Default indicative limit, km/h: values above are highlighted. 36 km/h
#: is 10 m/s, an order of magnitude of the wind limit of many light
#: drones. Indicative only: the limit is the one of the drone's manual,
#: and is set in the settings.
DEFAULT_LIMIT_KMH = 36

#: Value of the "format" key of the copy of the last forecast.
LAST_FORMAT = "telepilote-wind"

#: The 16 points of the compass, clockwise from the north (English
#: abbreviations; the page translates them).
COMPASS = (
    "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
)  # fmt: skip

#: Arrows pointing to where the wind goes, by eighth of a turn from north.
ARROWS = ("↓", "↙", "←", "↖", "↑", "↗", "→", "↘")


#: Wind map: a grid of GRID_SIZE × GRID_SIZE points around the point,
#: GRID_STEP_M apart (more for a large mission area, up to
#: GRID_MAX_STEP_M), asked in one request (Open-Meteo takes a list of
#: coordinates).
GRID_SIZE = 5
GRID_STEP_M = 1000
GRID_MAX_STEP_M = 5000

#: Classes of the wind map, by the speed against the limit: below
#: CALM_SHARE of the limit, up to the limit, above it.
CALM, NEAR, OVER = 0, 1, 2
CALM_SHARE = 0.75


def forecast_url(lat: float, lon: float, api_key: str = "") -> str:
    """Address of the forecast at (lat, lon), WGS 84 degrees.

    Without ``api_key``, the free (non-commercial) service; with it, the
    server of the subscriptions.
    """
    params = [
        ("latitude", f"{lat:.5f}"),
        ("longitude", f"{lon:.5f}"),
        ("hourly", ",".join(HOURLY)),
        ("wind_speed_unit", "kmh"),
        ("timezone", "auto"),
        ("forecast_days", str(FORECAST_DAYS)),
    ]
    if api_key:
        params.append(("apikey", api_key))
    base = COMMERCIAL_URL if api_key else FREE_URL
    return base + "?" + urlencode(params, safe=",")


@dataclass
class Hour:
    """Forecast for one hour; None where the model gives no value."""

    time: str  # local time of the point, "2026-12-12T14:00"
    speed: dict[int, float | None] = field(default_factory=dict)  # by height
    gusts: float | None = None
    direction_10m: float | None = None  # degrees, where the wind comes from
    direction_120m: float | None = None
    direction_80m: float | None = None
    temperature: float | None = None  # °C, at 2 m
    precipitation: float | None = None  # mm, in the hour before

    def direction(self, height: int) -> float | None:
        """Direction at ``height`` (10, 80 or 120 m); the nearest height
        given when the model has none there."""
        found = {
            10: self.direction_10m,
            80: self.direction_80m,
            120: self.direction_120m,
        }
        if found.get(height) is not None:
            return found[height]
        for other in sorted(found, key=lambda h: abs(h - height)):
            if found[other] is not None:
                return found[other]
        return None

    @property
    def label(self) -> str:
        """``"12 14:00"``: day of the month and local hour."""
        try:
            moment = datetime.fromisoformat(self.time)
        except ValueError:
            return self.time
        return f"{moment.day:02d} {moment:%H:%M}"

    def highest(self) -> float | None:
        """Highest value of the hour (any height, gusts included)."""
        values = [v for v in (*self.speed.values(), self.gusts) if v is not None]
        return max(values) if values else None


@dataclass
class Forecast:
    """A forecast at a point, as answered by Open-Meteo."""

    lat: float
    lon: float
    elevation: float | None
    timezone: str
    hours: list[Hour]
    #: When it was received (ISO 8601, UTC): its age is shown.
    retrieved: str = ""
    #: Seconds between the local time of the hours and UTC, as given by
    #: Open-Meteo (None: not given).
    utc_offset_s: int | None = None

    def utc(self, time: str) -> datetime | None:
        """An hour of the forecast (local time of the point, as in
        :attr:`Hour.time`) in UTC; None if it cannot be told."""
        try:
            local = datetime.fromisoformat(time)
            if self.utc_offset_s is not None:
                return (local - timedelta(seconds=self.utc_offset_s)).replace(
                    tzinfo=timezone.utc
                )
            from zoneinfo import ZoneInfo

            return local.replace(tzinfo=ZoneInfo(self.timezone)).astimezone(
                timezone.utc
            )
        except Exception:  # noqa: BLE001 - bad time, unknown zone
            return None

    def upcoming(self, now: datetime | None = None) -> list[Hour]:
        """The hours from the current hour of the point on.

        A forecast kept from earlier (no network) holds past hours: they
        are left out. The hours are in the local time of the point
        (``timezone``); if it is unknown, every hour is kept.
        """
        if self.utc_offset_s is not None:
            # As given by the service: Windows has no database of the zones,
            # and without it the past hours of a kept forecast were shown.
            zone = timezone(timedelta(seconds=self.utc_offset_s))
        else:
            try:
                from zoneinfo import ZoneInfo

                zone = ZoneInfo(self.timezone)
            except Exception:  # noqa: BLE001 - unknown zone, no tz database
                return list(self.hours)
        local = (now or datetime.now(zone)).astimezone(zone).replace(tzinfo=None)
        start = local.replace(minute=0, second=0, microsecond=0)
        kept = []
        for hour in self.hours:
            try:
                moment = datetime.fromisoformat(hour.time)
            except ValueError:
                continue
            if moment >= start:
                kept.append(hour)
        # The last hours of the last day may have no value yet.
        while kept and kept[-1].highest() is None:
            kept.pop()
        return kept

    def age_hours(self, now: datetime | None = None) -> float | None:
        """Hours since the forecast was received (None if unknown)."""
        try:
            received = datetime.fromisoformat(self.retrieved.replace("Z", "+00:00"))
        except ValueError:
            return None
        now = now or datetime.now(received.tzinfo)
        return (now - received).total_seconds() / 3600


def grid_step(width_m: float = 0, height_m: float = 0) -> int:
    """Distance between two points of the grid, in metres: GRID_STEP_M, or
    more to cover an area of ``width_m`` × ``height_m`` (rounded up to
    500 m, GRID_MAX_STEP_M at most)."""
    needed = max(width_m, height_m) / (GRID_SIZE - 1)
    step = max(GRID_STEP_M, math.ceil(needed / 500) * 500)
    return int(min(step, GRID_MAX_STEP_M))


def grid_points(
    lon: float, lat: float, step_m: float = GRID_STEP_M, size: int = GRID_SIZE
) -> list[tuple[float, float]]:
    """The points of the grid around (lon, lat), west to east then south
    to north, WGS 84 degrees (a degree of longitude shortened by the
    cosine of the latitude)."""
    metres_per_degree = 111_320.0
    dlat = step_m / metres_per_degree
    dlon = step_m / (metres_per_degree * math.cos(math.radians(lat)))
    half = (size - 1) / 2
    return [
        (lon + (column - half) * dlon, lat + (row - half) * dlat)
        for row in range(size)
        for column in range(size)
    ]


def grid_url(points: list[tuple[float, float]], api_key: str = "") -> str:
    """Address of the forecast at every point of the grid, in one request
    (lists of latitudes and longitudes)."""
    params = [
        ("latitude", ",".join(f"{lat:.5f}" for _lon, lat in points)),
        ("longitude", ",".join(f"{lon:.5f}" for lon, _lat in points)),
        ("hourly", ",".join(WIND_HOURLY)),
        ("wind_speed_unit", "kmh"),
        ("timezone", "auto"),
        ("forecast_days", str(FORECAST_DAYS)),
    ]
    if api_key:
        params.append(("apikey", api_key))
    base = COMMERCIAL_URL if api_key else FREE_URL
    return base + "?" + urlencode(params, safe=",")


def parse_grid(data: Any, retrieved: str = "") -> list[Forecast]:
    """Read the answer of :func:`grid_url`: a list of forecasts, one per
    point, in the order asked (a single object for a single point).

    :raises ValueError: an error answer, or not forecasts.
    """
    if isinstance(data, dict):
        return [parse(data, retrieved)]
    if not isinstance(data, list) or not data:
        raise ValueError("Not a forecast")
    return [parse(item, retrieved) for item in data]


@dataclass(frozen=True)
class GridCell:
    """The wind at a point of the grid, at one hour and one height."""

    lon: float
    lat: float
    speed: float | None
    gusts: float | None
    direction: float | None
    level: int


def level(speed: float | None, limit: float) -> int:
    """Class of a speed against the limit (:data:`CALM`, :data:`NEAR`,
    :data:`OVER`); calm when unknown or without limit."""
    if speed is None or limit <= 0:
        return CALM
    if speed > limit:
        return OVER
    return NEAR if speed > limit * CALM_SHARE else CALM


def grid_at(
    forecasts: list[Forecast],
    points: list[tuple[float, float]],
    time: str,
    height: int,
    limit: float,
) -> list[GridCell]:
    """The wind of every point of the grid at ``time`` (local time of the
    points, as in :attr:`Hour.time`) and ``height``; a point without that
    hour is left out. The class follows the higher of the speed and, at
    10 m, the gusts.

    Each cell is placed at the point asked (``points``, in the order of the
    forecasts), not at the centre of the model cell that Open-Meteo gives
    back: two points of the grid may fall in the same model cell, and
    their arrows would be drawn on top of each other.
    """
    cells = []
    for forecast, (lon, lat) in zip(forecasts, points):
        hour = next((h for h in forecast.hours if h.time == time), None)
        if hour is None:
            continue
        speed = hour.speed.get(height)
        strongest = max(
            (v for v in (speed, hour.gusts if height == 10 else None) if v is not None),
            default=None,
        )
        cells.append(
            GridCell(
                lon,
                lat,
                speed,
                hour.gusts,
                hour.direction(height),
                level(strongest, limit),
            )
        )
    return cells


def _value(values: list, index: int) -> float | None:
    try:
        value = values[index]
    except (IndexError, TypeError):
        return None
    return float(value) if isinstance(value, (int, float)) else None


def parse(data: dict[str, Any], retrieved: str = "") -> Forecast:
    """Read an Open-Meteo answer.

    :raises ValueError: if it is not a forecast (an error answer:
        ``{"error": true, "reason": ...}``, or no hourly times).
    """
    if not isinstance(data, dict):
        raise ValueError("Not a forecast")
    if data.get("error"):
        raise ValueError(str(data.get("reason") or "Error of the service"))
    hourly = data.get("hourly")
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list):
        raise ValueError("No hourly forecast in the answer")
    hours = []
    for i, time in enumerate(hourly["time"]):
        hours.append(
            Hour(
                time=str(time),
                speed={h: _value(hourly.get(f"wind_speed_{h}m"), i) for h in HEIGHTS},
                gusts=_value(hourly.get("wind_gusts_10m"), i),
                direction_10m=_value(hourly.get("wind_direction_10m"), i),
                direction_120m=_value(hourly.get("wind_direction_120m"), i),
                direction_80m=_value(hourly.get("wind_direction_80m"), i),
                temperature=_value(hourly.get("temperature_2m"), i),
                precipitation=_value(hourly.get("precipitation"), i),
            )
        )
    return Forecast(
        lat=float(data.get("latitude", 0.0)),
        lon=float(data.get("longitude", 0.0)),
        elevation=_value([data.get("elevation")], 0),
        timezone=str(data.get("timezone") or ""),
        hours=hours,
        retrieved=retrieved,
        utc_offset_s=(
            int(data["utc_offset_seconds"])
            if isinstance(data.get("utc_offset_seconds"), (int, float))
            else None
        ),
    )


def compass(degrees: float | None) -> str:
    """Point of the compass (16 points) of a direction, "" if unknown."""
    if degrees is None:
        return ""
    return COMPASS[int((degrees % 360) / 22.5 + 0.5) % 16]


def arrow(degrees: float | None) -> str:
    """Arrow showing where a wind *coming from* ``degrees`` goes."""
    if degrees is None:
        return ""
    return ARROWS[int((degrees % 360) / 45 + 0.5) % 8]


def over_limit(value: float | None, limit: float) -> bool:
    """The value is above the indicative limit (never for no value)."""
    return value is not None and limit > 0 and value > limit


# ----------------------------------------------------------------------
# Last forecast, kept for use without network
# ----------------------------------------------------------------------
def last_path(personal_root: Path) -> Path:
    """``<personal library>/wind/last.json``."""
    return Path(personal_root) / "wind" / "last.json"


def save_last(personal_root: Path, data: dict[str, Any], retrieved: str) -> Path:
    """Keep the raw answer of the last forecast, with when it came."""
    path = last_path(personal_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"format": LAST_FORMAT, "retrieved": retrieved, "answer": data}
    path.write_text(json.dumps(record, ensure_ascii=False) + "\n", "utf-8")
    return path


def load_last(personal_root: Path) -> Forecast | None:
    """The last forecast kept, or None (none, or unreadable)."""
    try:
        record = json.loads(last_path(personal_root).read_text("utf-8"))
        if record.get("format") != LAST_FORMAT:
            return None
        return parse(record["answer"], str(record.get("retrieved") or ""))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
