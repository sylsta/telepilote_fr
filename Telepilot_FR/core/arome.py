# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The wind of the AROME model, asked to Météo-France itself.

The wind map draws one arrow per cell of the AROME France model (0.01°,
about 1.1 km north to south and 0.8 km west to east), at 10, 20, 50 or
100 m above the ground. This module is the part without QGIS, unit tested;
gui/arome_loader.py makes the requests and reads the rasters.

The service is the WCS of the *AROME* API of the Météo-France portal
(https://portail-api.meteofrance.fr): a free account, a subscription to the
API and a key, sent in the ``apikey`` header. The data are under the Licence
Ouverte 2.0 (any use, with the source). Observed on the service on
22 December 2026:

* a *coverage* is one variable of one run of the model:
  ``<NAME>___2026-12-22T09.00.00Z``; a run every 3 hours, published a few
  hours later, going :data:`MAX_LEAD_H` hours ahead;
* **GetCoverage** gives one time and one height of it (``subset=time(...)``,
  ``subset=height(...)``) cut to a box (``subset=lat(a,b)``,
  ``subset=long(a,b)``), as a GeoTIFF of one band, in m/s;
* the wind components are asked separately: U (toward the east) and V
  (toward the north); the gusts (``WIND_SPEED_GUST``, at 10 m only) are the
  strongest of the hour that ends at the time asked, and start one hour
  after the run;
* a wrong height or time is answered by an XML exception (HTTP 404).

The run is not asked to the service (its list of coverages weighs 2 MB):
the latest one is tried first, then the one before, and so on
(:func:`candidate_runs`).
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone

from Telepilot_FR.core import wind

#: WCS of AROME France 0.01° (GetCoverage).
BASE_URL = (
    "https://public-api.meteofrance.fr/public/arome/1.0/wcs/"
    "MF-NWP-HIGHRES-AROME-001-FRANCE-WCS/GetCoverage"
)
#: Where to get a key.
PORTAL_URL = "https://portail-api.meteofrance.fr"

_HEIGHT_LEVEL = "__SPECIFIC_HEIGHT_LEVEL_ABOVE_GROUND"
U_WIND = "U_COMPONENT_OF_WIND" + _HEIGHT_LEVEL
V_WIND = "V_COMPONENT_OF_WIND" + _HEIGHT_LEVEL
GUST = "WIND_SPEED_GUST" + _HEIGHT_LEVEL

#: Heights of the wind, metres above the ground.
HEIGHTS = (10, 20, 50, 100)
#: Height of the gusts.
GUST_HEIGHT = 10

#: Area of the model: west, south, east, north (degrees). Metropolitan
#: France and its neighbours; the overseas territories are not in it.
DOMAIN = (-12.0, 37.5, 16.0, 55.4)
#: Step of the grid, in degrees.
STEP_DEG = 0.01

RUN_EVERY_H = 3
MAX_LEAD_H = 51
#: Runs tried at most for one time, the latest first.
MAX_RUNS = 5

#: Half side of the area of the wind map around the point, in metres, and
#: its largest value (a large FlyPath mission).
HALF_SIDE_M = 4000
MAX_HALF_SIDE_M = 20000
#: Arrows drawn at most: beyond, one cell out of 2, 3... is shown.
MAX_ARROWS = 200

_METRES_PER_DEGREE = 111_320.0

# What an HTTP answer without data means.
ERROR_KEY = "key"  # refused, expired, or the API not subscribed
ERROR_QUOTA = "quota"  # too many requests in a minute
ERROR_MISSING = "missing"  # this run does not have it (yet): try another
ERROR_SERVICE = "service"  # the service or the network


def covers(lon: float, lat: float) -> bool:
    """(lon, lat) is in the area of the model."""
    west, south, east, north = DOMAIN
    return west <= lon <= east and south <= lat <= north


def names(height: int) -> tuple[str, ...]:
    """Variables asked for a map at ``height``: the two components of the
    wind, and the gusts at 10 m."""
    return (U_WIND, V_WIND, GUST) if height == GUST_HEIGHT else (U_WIND, V_WIND)


def coverage_id(name: str, run: datetime) -> str:
    """``<name>___2026-12-22T09.00.00Z``."""
    return f"{name}___{run.astimezone(timezone.utc):%Y-%m-%dT%H.%M.%SZ}"


def candidate_runs(valid: datetime, now: datetime) -> list[datetime]:
    """The runs that may give the time ``valid`` (both with a time zone),
    the latest first: every 3 hours UTC, not after ``now``, at least one
    hour before ``valid`` (the gusts start then) and at most
    :data:`MAX_LEAD_H` hours before it. Empty when ``valid`` is beyond the
    model."""
    valid, now = valid.astimezone(timezone.utc), now.astimezone(timezone.utc)
    latest = min(now, valid - timedelta(hours=1))
    run = latest.replace(
        hour=latest.hour - latest.hour % RUN_EVERY_H,
        minute=0,
        second=0,
        microsecond=0,
    )
    runs = []
    while len(runs) < MAX_RUNS and valid - run <= timedelta(hours=MAX_LEAD_H):
        runs.append(run)
        run -= timedelta(hours=RUN_EVERY_H)
    return runs


def box(
    lon: float, lat: float, half_width_m: float, half_height_m: float
) -> tuple[float, float, float, float] | None:
    """(west, south, east, north) of the area around (lon, lat), on whole
    steps of the grid and inside the model; None outside it."""
    if not covers(lon, lat):
        return None
    dlat = half_height_m / _METRES_PER_DEGREE
    dlon = half_width_m / (_METRES_PER_DEGREE * math.cos(math.radians(lat)))

    def down(value):
        return round(math.floor(value / STEP_DEG + 1e-6) * STEP_DEG, 2)

    def up(value):
        return round(math.ceil(value / STEP_DEG - 1e-6) * STEP_DEG, 2)

    west, south, east, north = DOMAIN
    return (
        max(west, down(lon - dlon)),
        max(south, down(lat - dlat)),
        min(east, up(lon + dlon)),
        min(north, up(lat + dlat)),
    )


def url(
    name: str,
    run: datetime,
    valid: datetime,
    height: int,
    area: tuple[float, float, float, float],
) -> str:
    """GetCoverage of one variable, time and height over ``area``."""
    west, south, east, north = area
    return (
        f"{BASE_URL}?service=WCS&version=2.0.1"
        f"&coverageid={coverage_id(name, run)}"
        f"&subset=time({valid.astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ})"
        f"&subset=lat({south:.2f},{north:.2f})"
        f"&subset=long({west:.2f},{east:.2f})"
        f"&subset=height({height})"
        "&format=image/tiff"
    )


def error_kind(status: int) -> str:
    """What a refused request means, from its HTTP status (0: no answer)."""
    if status in (401, 403):
        return ERROR_KEY
    if status == 429:
        return ERROR_QUOTA
    if status in (400, 404):
        return ERROR_MISSING
    return ERROR_SERVICE


_REASON = re.compile(
    r"<(?:\w+:)?(?:ExceptionText|message|description)>\s*([^<]+?)\s*</"
)


def reason(content: bytes | None) -> str:
    """The sentence of an XML error answer, "" if none is found."""
    text = (content or b"").decode("utf-8", "replace")
    found = _REASON.findall(text)
    # The last one is the most precise (the exception inside the fault).
    return found[-1][:200] if found else ""


def stride(columns: int, rows: int, most: int = MAX_ARROWS) -> int:
    """1 (every cell), or more to draw at most ``most`` arrows."""
    step = 1
    while math.ceil(columns / step) * math.ceil(rows / step) > most:
        step += 1
    return step


def direction(u: float, v: float) -> float:
    """Where the wind comes from (degrees, 0 = north, 90 = east), from its
    components toward the east (u) and the north (v)."""
    return math.degrees(math.atan2(-u, -v)) % 360


def cells(u, v, gusts, geotransform, limit: float) -> list[wind.GridCell]:
    """The arrows of the rasters.

    :param u, v: components in m/s, as rows from north to south (the arrays
        of the GeoTIFF, or lists of lists).
    :param gusts: gusts in m/s, same grid, or None.
    :param geotransform: GDAL geotransform of the rasters (corner of the
        first cell and sizes).
    :param limit: indicative limit in km/h (class of each arrow).
    """
    rows = len(u)
    columns = len(u[0]) if rows else 0
    step = stride(columns, rows)
    x0, dx, _rx, y0, _ry, dy = geotransform
    out = []
    for row in range(step // 2, rows, step):
        for column in range(step // 2, columns, step):
            east, north = float(u[row][column]), float(v[row][column])
            if not (math.isfinite(east) and math.isfinite(north)):
                continue
            speed = math.hypot(east, north) * 3.6
            gust = None
            if gusts is not None and math.isfinite(float(gusts[row][column])):
                gust = float(gusts[row][column]) * 3.6
            lon = x0 + (column + 0.5) * dx
            # A GeoTIFF made from a GRIB file may count the longitudes west
            # of Greenwich from 360.
            if lon > 180:
                lon -= 360
            strongest = max(speed, gust if gust is not None else speed)
            out.append(
                wind.GridCell(
                    lon=round(lon, 5),
                    lat=round(y0 + (row + 0.5) * dy, 5),
                    speed=speed,
                    gusts=gust,
                    direction=direction(east, north),
                    level=wind.level(strongest, limit),
                )
            )
    return out
