# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Wind forecast at a point, from the Météo-France models via Open-Meteo.

The *Wind* page of the panel shows, hour by hour, the forecast of the wind
at 10 m, 80 m and 120 m above the ground (120 m: the maximum height of
most drone flights), of the gusts at 10 m and of the direction, for the
take-off point. This module is the part without QGIS, unit tested:

* the request (:func:`forecast_url`): Open-Meteo's *Météo-France API*
  (``/v1/meteofrance``), which combines the AROME models (1.5 to 2.5 km,
  France, 2 days) with ARPEGE beyond; speeds in km/h; local time of the
  point; :data:`FORECAST_HOURS` hours from the current hour;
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

A forecast is for a model grid cell (1.5 to 2.5 km for AROME), at a given
time: it is not a measurement on site. The documentation says so, and the
anemometer on site prevails.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

#: Free service: non-commercial use only.
FREE_URL = "https://api.open-meteo.com/v1/meteofrance"
#: Server of the subscriptions (commercial use), with ``apikey``.
COMMERCIAL_URL = "https://customer-api.open-meteo.com/v1/meteofrance"

#: Heights of the wind speed, in metres above the ground.
HEIGHTS = (10, 80, 120)

#: Hourly variables asked for (Open-Meteo names).
HOURLY = (
    "wind_speed_10m",
    "wind_speed_80m",
    "wind_speed_120m",
    "wind_gusts_10m",
    "wind_direction_10m",
    "wind_direction_120m",
)

#: Hours of forecast from the current hour (AROME goes to about 2 days).
FORECAST_HOURS = 48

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
        ("forecast_hours", str(FORECAST_HOURS)),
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

    def upcoming(self, now: datetime | None = None) -> list[Hour]:
        """The hours from the current hour of the point on.

        A forecast kept from earlier (no network) holds past hours: they
        are left out. The hours are in the local time of the point
        (``timezone``); if it is unknown, every hour is kept.
        """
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
        return kept

    def age_hours(self, now: datetime | None = None) -> float | None:
        """Hours since the forecast was received (None if unknown)."""
        try:
            received = datetime.fromisoformat(self.retrieved.replace("Z", "+00:00"))
        except ValueError:
            return None
        now = now or datetime.now(received.tzinfo)
        return (now - received).total_seconds() / 3600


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
            )
        )
    return Forecast(
        lat=float(data.get("latitude", 0.0)),
        lon=float(data.get("longitude", 0.0)),
        elevation=_value([data.get("elevation")], 0),
        timezone=str(data.get("timezone") or ""),
        hours=hours,
        retrieved=retrieved,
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
