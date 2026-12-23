# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The profile of a FlyPath mission: the ground, the surface (buildings,
trees) and the drone along its flight path, and the obstacles met.

What is computed, along the path of one flight of the mission:

* the **samples**: the waypoints, and points every :data:`STEP_M` metres
  between them (fewer when the path is long: :data:`MAX_SAMPLES` at
  most), each with its distance from the start and the height of the
  drone above the take-off point, interpolated between two waypoints;
* the **ground**: the altitude of each sample, asked to the elevation
  service of the Géoplateforme (RGE ALTI, :func:`alti_urls`), in requests
  of :data:`ALTI_CHUNK` points;
* the **surface**, if given: the altitude of the top of the buildings and
  trees, read by the caller in a LiDAR HD surface model (MNS) downloaded
  in the Data section;
* the **drone**: the altitude of the take-off point (the ground at the
  first waypoint, as FlyPath measures its heights from there) plus the
  height of the drone above it;
* the **obstacles**: the power lines that the path crosses and the point
  structures (pylons, antennas, wind turbines...) within
  :data:`OBSTACLE_BUFFER_M` of it, from the BD TOPO (the same feature
  types as the checks, :mod:`core.verification`), placed at their
  distance from the start.

The summary (:class:`Profile`) gives the highest and lowest height of the
drone above the ground, its lowest clearance above the surface and where
it goes above a height limit (:func:`height_limit`: the
:data:`OPEN_MAX_HEIGHT_M` of the open category, 120 m from the closest
point of the surface of the earth, or less: the height limit of the
flight zone, or of a drone restriction found by the checks). Near an
aerodrome, the restriction map counts its heights from the reference
altitude of the aerodrome, not from the ground: such a limit is a
:class:`Ceiling`, an altitude the drone stays under, which leaves less
height above a ground higher than the aerodrome (:meth:`HeightLimit.at`).

:func:`zone_fit` tells whether the path stays inside the outline of a
flight zone: where it leaves it, and how close to its edge it passes
(:data:`ZONE_EDGE_MARGIN_M`). It needs no service: it is computed on the
samples of the path. These figures come
from data of a few metres of accuracy: they help to prepare a flight,
they do not replace looking at the place.

Pure Python (no QGIS): :func:`run` is given a ``fetch(url) -> bytes``
function, as the checks are, and the surface as a function of the samples;
the tests pass canned answers.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

from Telepilot_FR.core import verification
from Telepilot_FR.core.offline import lonlat_to_mercator

#: Distance between two samples of the path, in metres on the ground.
STEP_M = 10.0

#: Most samples of a path: a longer path is sampled more loosely.
MAX_SAMPLES = 1000

#: Points asked in one request to the elevation service (the service takes
#: 5,000; fewer keep the address of a GET request short).
ALTI_CHUNK = 150

#: Elevation service of the Géoplateforme, and its RGE ALTI resource.
ALTI_URL = "https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json"
ALTI_RESOURCE = "ign_rge_alti_wld"

#: Page of the elevation service, and its producer (About window).
ALTI_PAGE = (
    "https://cartes.gouv.fr/aide/fr/guides-utilisateur/"
    "utiliser-les-services-de-la-geoplateforme/calcul-altimetrique/"
)
ALTI_ATTRIBUTION = "IGN – Géoplateforme"

#: Value of the elevation service outside its data.
ALTI_NO_DATA = -99999

#: Distance from the path within which the point structures are shown.
OBSTACLE_BUFFER_M = 50.0

#: Highest height above the ground in the open category (m).
OPEN_MAX_HEIGHT_M = 120.0

#: Distance to the edge of a flight zone under which the path is said to
#: pass close to it (accuracy of the positioning, drift in the wind). It is
#: also the least width of the intervention zone around the flight
#: geography in the standard scenarios of the specific category (DSAC guide
#: of the specific category, annex 5).
ZONE_EDGE_MARGIN_M = 10.0

#: Where a height limit comes from (:class:`HeightLimit`).
LIMIT_OPEN, LIMIT_ZONE, LIMIT_RESTRICTION = "open", "zone", "restriction"

#: Kinds of obstacle.
POWER_LINE = "power_line"
STRUCTURE = "structure"

Fetch = Callable[[str], bytes]


@dataclass(frozen=True)
class Waypoint:
    """A waypoint of the mission: WGS 84 degrees, and the height of the
    drone above the take-off point (None: not given by FlyPath, the
    default height of the mission is used)."""

    lon: float
    lat: float
    height_m: float | None = None


@dataclass(frozen=True)
class Sample:
    """A point of the path.

    :ivar distance_m: from the start, on the ground.
    :ivar height_m: height of the drone above the take-off point.
    :ivar waypoint: number of the waypoint (1, 2...) if it is one, else 0.
    """

    distance_m: float
    lon: float
    lat: float
    height_m: float
    waypoint: int = 0


@dataclass(frozen=True)
class Obstacle:
    """A power line crossed, or a point structure near the path.

    :ivar distance_m: from the start of the path, on the ground.
    :ivar offset_m: distance from the path (0 for a line crossed).
    :ivar height_m: height above the ground given by the BD TOPO, if any.
    """

    kind: str
    distance_m: float
    label: str = ""
    offset_m: float = 0.0
    height_m: float | None = None


@dataclass
class Profile:
    """The profile of one flight.

    :ivar ground: altitude of the ground at each sample (None: no data).
    :ivar surface: altitude of the surface at each sample, or None for the
        whole profile when no surface model covers the path.
    :ivar takeoff_m: altitude of the take-off point (the ground at the
        first sample), None if unknown.
    :ivar errors: what could not be read (the profile is shown without it).
    :ivar truncated: a request of obstacles returned its maximum of
        objects: some may be missing.
    """

    samples: list[Sample]
    ground: list[float | None]
    surface: list[float | None] | None = None
    obstacles: list[Obstacle] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    truncated: bool = False

    @property
    def takeoff_m(self) -> float | None:
        return self.ground[0] if self.ground else None

    @property
    def length_m(self) -> float:
        return self.samples[-1].distance_m if self.samples else 0.0

    def drone(self) -> list[float | None]:
        """Altitude of the drone at each sample (None if the take-off
        altitude is unknown)."""
        takeoff = self.takeoff_m
        if takeoff is None:
            return [None] * len(self.samples)
        return [takeoff + s.height_m for s in self.samples]

    def above_ground(self) -> list[float | None]:
        """Height of the drone above the ground at each sample."""
        return _differences(self.drone(), self.ground)

    def above_surface(self) -> list[float | None]:
        """Clearance of the drone above the surface at each sample."""
        if self.surface is None:
            return [None] * len(self.samples)
        return _differences(self.drone(), self.surface)

    def max_above_ground(self) -> float | None:
        return _extreme(max, self.above_ground())

    def min_above_ground(self) -> float | None:
        return _extreme(min, self.above_ground())

    def min_above_surface(self) -> float | None:
        return _extreme(min, self.above_surface())

    def surface_known(self) -> float:
        """Share of the samples where the surface is known, 0 to 1: a model may
        cover a part of the path only."""
        if not self.surface:
            return 0.0
        return sum(v is not None for v in self.surface) / len(self.surface)

    def where(self, values: Sequence[float | None], best) -> float | None:
        """Distance from the start of the extreme of ``values``."""
        found = [
            (v, s.distance_m) for v, s in zip(values, self.samples) if v is not None
        ]
        if not found:
            return None
        return best(found, key=lambda pair: pair[0])[1]

    def allowed(self, limit: HeightLimit | float) -> list[float | None]:
        """Height allowed above the ground at each sample by ``limit`` (a
        :class:`HeightLimit`, or a height in metres)."""
        if not isinstance(limit, HeightLimit):
            return [float(limit)] * len(self.samples)
        return [limit.at(ground) for ground in self.ground]

    def above(self, limit: HeightLimit | float) -> bool:
        """True if the drone goes higher than ``limit`` (a
        :class:`HeightLimit`, or a height above the ground in metres)."""
        return bool(self.spans_above(limit))

    def spans_above(self, limit: HeightLimit | float) -> list[LimitSpan]:
        """Each part of the path where the drone is higher than ``limit``
        allows (a :class:`HeightLimit`, or a height above the ground in
        metres), as a :class:`LimitSpan`."""
        ceiling = limit.ceiling if isinstance(limit, HeightLimit) else None
        spans: list[LimitSpan] = []
        current: dict[str, Any] | None = None
        for sample, height, allowed, ground in zip(
            self.samples, self.above_ground(), self.allowed(limit), self.ground
        ):
            if height is None or allowed is None or height <= allowed:
                if current is not None:
                    spans.append(LimitSpan(**current))
                    current = None
                continue
            excess = height - allowed
            # The ceiling of the aerodrome is what is passed here when it
            # leaves less than the height limits counted from the ground.
            by_ceiling = (
                ceiling is not None
                and ground is not None
                and ceiling.altitude_m - ground < limit.height_m
            )
            if current is None:
                current = {
                    "start_m": sample.distance_m,
                    "end_m": sample.distance_m,
                    "highest_m": height,
                    "excess_m": excess,
                    "ceiling": by_ceiling,
                }
                continue
            current["end_m"] = sample.distance_m
            current["highest_m"] = max(current["highest_m"], height)
            if excess > current["excess_m"]:
                current["excess_m"] = excess
                current["ceiling"] = by_ceiling
        if current is not None:
            spans.append(LimitSpan(**current))
        return spans


@dataclass(frozen=True)
class LimitSpan:
    """A part of the path where the drone is higher than the limit allows.

    :ivar start_m: where it starts, from the start of the path.
    :ivar end_m: where it ends.
    :ivar highest_m: the highest height of the drone above the ground there.
    :ivar excess_m: the most the drone goes over the limit there.
    :ivar ceiling: True if, where it goes the most over, the limit is the
        ceiling of an aerodrome (:class:`Ceiling`).
    """

    start_m: float
    end_m: float
    highest_m: float
    excess_m: float
    ceiling: bool = False


@dataclass(frozen=True)
class Ceiling:
    """A height limit of the restriction map counted from the reference
    altitude of an aerodrome (``height_m`` above ``reference_m``), not
    from the ground: the drone stays under :attr:`altitude_m` whatever the
    ground under it (arrêté « espace », articles 7.1 and 8.1; DSAC guide of
    the specific category, § 18.1 b and annex 4)."""

    height_m: float
    reference_m: float

    @property
    def altitude_m(self) -> float:
        """The altitude the drone stays under."""
        return self.reference_m + self.height_m


@dataclass(frozen=True)
class HeightLimit:
    """The height limit of a flight above the ground, where it comes from
    (:data:`LIMIT_OPEN`, :data:`LIMIT_ZONE`, :data:`LIMIT_RESTRICTION`),
    and the ceiling of an aerodrome when the checks found one."""

    height_m: float
    source: str = LIMIT_OPEN
    ceiling: Ceiling | None = None

    def at(self, ground_m: float | None) -> float:
        """The height allowed above a ground of altitude ``ground_m``: the
        height limit, or less under the ceiling of an aerodrome (the height
        limit when the ground is not known)."""
        if self.ceiling is None or ground_m is None:
            return self.height_m
        return min(self.height_m, self.ceiling.altitude_m - ground_m)


def height_limit(
    zone_m: float | None = None,
    restriction_m: float | None = None,
    ceiling: Ceiling | None = None,
) -> HeightLimit:
    """The lowest of the limits counted from the ground: the 120 m of the
    open category, the height limit of the flight zone, and the lowest
    limit counted from the ground of the drone restrictions found by the
    checks (an equal limit keeps the first); with the ceiling of an
    aerodrome, if any, which applies along the path with the ground under
    it (:meth:`HeightLimit.at`)."""
    found = [HeightLimit(OPEN_MAX_HEIGHT_M, LIMIT_OPEN)]
    if zone_m:
        found.append(HeightLimit(float(zone_m), LIMIT_ZONE))
    if restriction_m:
        found.append(HeightLimit(float(restriction_m), LIMIT_RESTRICTION))
    lowest = min(found, key=lambda limit: limit.height_m)
    return HeightLimit(lowest.height_m, lowest.source, ceiling)


def ceiling_of(facts: Mapping[str, Any] | None) -> Ceiling | None:
    """The ceiling of an aerodrome in the facts of the drone restrictions
    found by the checks (:func:`Telepilot_FR.core.checks.drone_restrictions`),
    or None."""
    if not facts:
        return None
    height = facts.get("ceiling_height_m")
    reference = facts.get("ceiling_reference_m")
    if height is None or reference is None:
        return None
    return Ceiling(float(height), float(reference))


@dataclass
class ZoneFit:
    """How the path fits in the outline of a flight zone.

    :ivar outside: ``(from, to, farthest)`` of each part of the path out of
        the zone (distances from the start; farthest from the edge, m).
    :ivar closest_m: closest distance to the edge of the samples inside.
    :ivar closest_at_m: where (distance from the start), or None.
    """

    outside: list[tuple[float, float, float]] = field(default_factory=list)
    closest_m: float | None = None
    closest_at_m: float | None = None

    @property
    def inside(self) -> bool:
        return not self.outside

    def near_edge(self, margin_m: float = ZONE_EDGE_MARGIN_M) -> bool:
        """True if the path, inside, passes closer than ``margin_m`` to the
        edge."""
        return self.closest_m is not None and self.closest_m < margin_m


def zone_fit(samples: Sequence[Sample], outline) -> ZoneFit | None:
    """How the path of ``samples`` fits in ``outline`` (WGS 84 ``(lon,
    lat)`` vertices of a flight zone); None if the outline has fewer than
    three vertices."""
    if len(outline) < 3 or not samples:
        return None
    ring = [lonlat_to_mercator(lon, lat) for lon, lat in outline]
    out_values: list[float | None] = []
    fit = ZoneFit()
    for sample in samples:
        x, y = lonlat_to_mercator(sample.lon, sample.lat)
        edge = verification.outline_edge_distance(
            x, y, ring
        ) * verification.ground_scale(sample.lat)
        if verification.inside_outline(x, y, ring):
            out_values.append(None)
            if fit.closest_m is None or edge < fit.closest_m:
                fit.closest_m, fit.closest_at_m = edge, sample.distance_m
        else:
            out_values.append(edge)
    fit.outside = _spans(samples, out_values)
    return fit


def _spans(samples, values) -> list[tuple[float, float, float]]:
    """``(from, to, largest)`` of each run of samples whose value is not
    None (distances from the start)."""
    spans: list[tuple[float, float, float]] = []
    start = largest = None
    end = 0.0
    for sample, value in zip(samples, values):
        if value is None:
            if start is not None:
                spans.append((start, end, largest))
                start = None
            continue
        if start is None:
            start, largest = sample.distance_m, value
        largest = max(largest, value)
        end = sample.distance_m
    if start is not None:
        spans.append((start, end, largest))
    return spans


def _differences(a, b) -> list[float | None]:
    return [x - y if x is not None and y is not None else None for x, y in zip(a, b)]


def _extreme(best, values: Iterable[float | None]) -> float | None:
    found = [v for v in values if v is not None]
    return best(found) if found else None


# ----------------------------------------------------------------------
# Sampling
# ----------------------------------------------------------------------
def ground_distance(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Distance on the ground between two points (haversine, metres)."""
    radius = 6_371_008.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = phi2 - phi1
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * radius * math.asin(min(1.0, math.sqrt(a)))


def sample_path(
    waypoints: Sequence[Waypoint],
    default_height_m: float,
    step_m: float = STEP_M,
    max_samples: int = MAX_SAMPLES,
) -> list[Sample]:
    """The waypoints and points between them, every ``step_m`` metres at
    most (more loosely if the path would need more than ``max_samples``).

    Positions and heights are interpolated linearly between two waypoints
    (exact enough over the few hundred metres of a leg).
    """
    if not waypoints:
        return []
    heights = [
        default_height_m if w.height_m is None else float(w.height_m) for w in waypoints
    ]
    legs = [
        ground_distance(a.lon, a.lat, b.lon, b.lat)
        for a, b in zip(waypoints, waypoints[1:])
    ]
    total = sum(legs)
    # Each leg is cut in equal parts of step at most; the waypoints are
    # always kept, so the count may slightly exceed max_samples.
    step = max(step_m, total / max(1, max_samples - len(waypoints)))
    samples = [Sample(0.0, waypoints[0].lon, waypoints[0].lat, heights[0], 1)]
    done = 0.0
    for index, leg in enumerate(legs):
        a, b = waypoints[index], waypoints[index + 1]
        parts = max(1, math.ceil(leg / step))
        for part in range(1, parts + 1):
            t = part / parts
            samples.append(
                Sample(
                    done + leg * t,
                    a.lon + (b.lon - a.lon) * t,
                    a.lat + (b.lat - a.lat) * t,
                    heights[index] + (heights[index + 1] - heights[index]) * t,
                    index + 2 if part == parts else 0,
                )
            )
        done += leg
    return samples


# ----------------------------------------------------------------------
# Ground
# ----------------------------------------------------------------------
def alti_urls(samples: Sequence[Sample], chunk: int = ALTI_CHUNK) -> list[str]:
    """Requests of the ground altitude of the samples, ``chunk`` points
    each (RGE ALTI, plain list of values)."""
    urls = []
    for start in range(0, len(samples), chunk):
        part = samples[start : start + chunk]
        params = {
            "lon": "|".join(f"{s.lon:.6f}" for s in part),
            "lat": "|".join(f"{s.lat:.6f}" for s in part),
            "resource": ALTI_RESOURCE,
            "delimiter": "|",
            "zonly": "true",
        }
        urls.append(f"{ALTI_URL}?{urlencode(params, safe='|')}")
    return urls


def parse_alti(content: bytes) -> list[float | None]:
    """Altitudes of an answer of the elevation service (``zonly``); None
    outside its data.

    :raises ValueError: not an answer of the service (its first words).
    """
    try:
        data = json.loads(content.decode("utf-8"))
        values = data["elevations"]
    except (UnicodeDecodeError, ValueError, KeyError, TypeError) as exc:
        start = content[:120].decode("utf-8", "replace").strip()
        raise ValueError(start or str(exc)) from exc
    found: list[float | None] = []
    for value in values:
        # A list of objects when zonly was not taken into account.
        if isinstance(value, Mapping):
            value = value.get("z")
        try:
            number = float(value)
        except (TypeError, ValueError):
            found.append(None)
            continue
        found.append(None if number <= ALTI_NO_DATA + 1 else number)
    return found


def ground_altitudes(samples: Sequence[Sample], fetch: Fetch) -> list[float | None]:
    """Ground altitude of every sample (requests of :func:`alti_urls`).

    :raises ValueError: an answer has not one value per point asked.
    """
    found: list[float | None] = []
    for url in alti_urls(samples):
        values = parse_alti(fetch(url))
        found.extend(values)
    if len(found) != len(samples):
        raise ValueError(f"{len(found)} altitudes for {len(samples)} points")
    return found


# ----------------------------------------------------------------------
# Obstacles
# ----------------------------------------------------------------------
def path_bounds(samples: Sequence[Sample], margin_m: float) -> tuple[float, ...]:
    """Web Mercator box of the path, grown by ``margin_m`` on the ground."""
    xs, ys = zip(*(lonlat_to_mercator(s.lon, s.lat) for s in samples))
    lat = sum(s.lat for s in samples) / len(samples)
    half = margin_m / verification.ground_scale(lat)
    return (min(xs) - half, min(ys) - half, max(xs) + half, max(ys) + half)


def _crossing(a, b, c, d) -> float | None:
    """Fraction along ab where it meets cd, or None."""
    rx, ry = b[0] - a[0], b[1] - a[1]
    sx, sy = d[0] - c[0], d[1] - c[1]
    denominator = rx * sy - ry * sx
    if denominator == 0:
        return None  # parallel (an overlap is not a crossing)
    qx, qy = c[0] - a[0], c[1] - a[1]
    t = (qx * sy - qy * sx) / denominator
    u = (qx * ry - qy * rx) / denominator
    if 0 <= t <= 1 and 0 <= u <= 1:
        return t
    return None


def _height(properties: Mapping[str, Any]) -> float | None:
    try:
        value = float(properties.get("hauteur"))
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def power_line_crossings(
    samples: Sequence[Sample], lines: Iterable[Mapping[str, Any]]
) -> list[Obstacle]:
    """The power lines (GeoJSON features in Web Mercator) that the path
    crosses, at their distance from its start."""
    path = [lonlat_to_mercator(s.lon, s.lat) for s in samples]
    found = []
    for feature in lines:
        geometry = feature.get("geometry") or {}
        properties = feature.get("properties") or {}
        label = verification.label_of(properties, "voltage", "nature")
        for line in verification.line_parts(geometry):
            for c, d in zip(line, line[1:]):
                for index, (a, b) in enumerate(zip(path, path[1:])):
                    t = _crossing(a, b, c, d)
                    if t is None:
                        continue
                    start, end = samples[index], samples[index + 1]
                    found.append(
                        Obstacle(
                            POWER_LINE,
                            start.distance_m + (end.distance_m - start.distance_m) * t,
                            label,
                            0.0,
                            _height(properties),
                        )
                    )
    found.sort(key=lambda o: o.distance_m)
    # One line drawn as two touching segments crosses the path once.
    unique: list[Obstacle] = []
    for obstacle in found:
        if not unique or abs(obstacle.distance_m - unique[-1].distance_m) > 1.0:
            unique.append(obstacle)
    return unique


def nearby_structures(
    samples: Sequence[Sample],
    points: Iterable[Mapping[str, Any]],
    buffer_m: float = OBSTACLE_BUFFER_M,
) -> list[Obstacle]:
    """The point structures (GeoJSON features in Web Mercator) within
    ``buffer_m`` of the path, at the distance from its start of their
    closest point on it."""
    path = [lonlat_to_mercator(s.lon, s.lat) for s in samples]
    found = []
    for feature in points:
        geometry = feature.get("geometry") or {}
        properties = feature.get("properties") or {}
        for point in verification.point_parts(geometry):
            if len(point) < 2:
                continue
            best = None
            for index, (a, b) in enumerate(zip(path, path[1:])):
                dx, dy = b[0] - a[0], b[1] - a[1]
                length = dx * dx + dy * dy
                t = (
                    0.0
                    if length == 0
                    else max(
                        0.0,
                        min(
                            1.0,
                            ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length,
                        ),
                    )
                )
                gap = math.hypot(point[0] - (a[0] + t * dx), point[1] - (a[1] + t * dy))
                scale = verification.ground_scale(samples[index].lat)
                gap *= scale
                if best is None or gap < best[0]:
                    start, end = samples[index], samples[index + 1]
                    along = start.distance_m + (end.distance_m - start.distance_m) * t
                    best = (gap, along)
            if best is not None and best[0] <= buffer_m:
                found.append(
                    Obstacle(
                        STRUCTURE,
                        best[1],
                        verification.label_of(properties, "nature", "toponyme"),
                        best[0],
                        _height(properties),
                    )
                )
    found.sort(key=lambda o: o.distance_m)
    return found


# ----------------------------------------------------------------------
# The whole profile
# ----------------------------------------------------------------------
def run(
    waypoints: Sequence[Waypoint],
    default_height_m: float,
    fetch: Fetch,
    surface: Callable[[Sequence[Sample]], list[float | None] | None] | None = None,
) -> Profile:
    """The profile of a flight through ``waypoints``.

    :param default_height_m: height above the take-off point of the
        waypoints without one.
    :param fetch: ``fetch(url) -> bytes``; raises on a network error.
    :param surface: altitudes of the surface at the samples, or None when
        no surface model covers them (called with the samples).
    :raises ValueError: fewer than two waypoints.
    """
    if len(waypoints) < 2:
        raise ValueError("A flight path needs two waypoints at least.")
    samples = sample_path(waypoints, default_height_m)
    profile = Profile(samples, [None] * len(samples))
    try:
        profile.ground = ground_altitudes(samples, fetch)
    except Exception as exc:  # noqa: BLE001 - reported with the profile
        profile.errors.append(f"RGE ALTI: {exc}")
    if surface is not None:
        try:
            values = surface(samples)
            if values is not None and any(v is not None for v in values):
                profile.surface = list(values)
        except Exception as exc:  # noqa: BLE001
            profile.errors.append(f"MNS: {exc}")
    bounds = path_bounds(samples, OBSTACLE_BUFFER_M)
    for feature_type, read in (
        (verification.POWER_LINES_TYPE, power_line_crossings),
        (verification.POINT_STRUCTURES_TYPE, nearby_structures),
    ):
        try:
            found = verification.features(
                fetch(verification.wfs_box_url(feature_type, bounds))
            )
            profile.truncated |= len(found) >= verification.MAX_OBJECTS
            profile.obstacles.extend(read(samples, found))
        except Exception as exc:  # noqa: BLE001
            profile.errors.append(f"{feature_type}: {exc}")
    profile.obstacles.sort(key=lambda o: o.distance_m)
    return profile
