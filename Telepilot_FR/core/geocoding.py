# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Find a place from what is typed: an address, a place name, coordinates.

Without QGIS, unit tested:

* coordinates (:func:`parse_coordinates`), read without network: decimal
  degrees, degrees minutes seconds, Lambert-93 metres, or the link of a map
  (OpenStreetMap, Google Maps, cartes.gouv.fr, ``geo:``) received in a message;
* addresses and place names, asked to the geocoding service of the IGN
  Géoplateforme (:func:`search_url`, :func:`parse_places`): the Base Adresse
  Nationale for the addresses, the places of interest of the BD TOPO for the
  others (summits, hamlets, communes…), no key, 50 requests a second at most,
  Licence Ouverte 2.0;
* the address nearest to a point (:func:`reverse_url`, :func:`parse_nearest`).

Documentation of the service, read on 2027-01-02:
https://cartes.gouv.fr/aide/fr/guides-utilisateur/utiliser-les-services-de-la-geoplateforme/geocodage/

An address is not a take-off point: it may be the middle of a street or the
centre of a commune. The window says so, and the point is adjusted on the map.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

#: Page of the service and credit of its data (About page).
PAGE = (
    "https://cartes.gouv.fr/aide/fr/guides-utilisateur/"
    "utiliser-les-services-de-la-geoplateforme/geocodage/"
)
ATTRIBUTION = "IGN – Base Adresse Nationale, BD TOPO"

SEARCH_URL = "https://data.geopf.fr/geocodage/search"
REVERSE_URL = "https://data.geopf.fr/geocodage/reverse"

#: Results asked: beyond, the words typed are too vague.
MAX_PLACES = 10
#: The service refuses fewer characters.
MIN_CHARACTERS = 3

WGS84, LAMBERT93 = "EPSG:4326", "EPSG:2154"

#: Kinds of places: the types of the Base Adresse Nationale, and the others.
HOUSE, STREET, LOCALITY, COMMUNE, PLACE, COORDINATES = (
    "housenumber",
    "street",
    "locality",
    "municipality",
    "place",
    "coordinates",
)

#: Scale of the map for each kind: the place and its surroundings.
SCALES = {
    HOUSE: 2_500,
    STREET: 5_000,
    LOCALITY: 10_000,
    COMMUNE: 50_000,
    PLACE: 10_000,
    COORDINATES: 5_000,
}

#: The French territories, as (west, south, east, north) degrees: tell which of
#: two numbers is the latitude.
TERRITORIES = (
    (-5.6, 41.2, 9.8, 51.3),  # metropolitan France
    (-63.3, 14.2, -60.7, 18.3),  # Guadeloupe, Martinique, northern islands
    (-54.8, 2.0, -51.5, 5.9),  # French Guiana
    (55.1, -21.5, 55.9, -20.7),  # La Réunion
    (44.9, -13.1, 45.4, -12.5),  # Mayotte
    (-56.6, 46.6, -56.0, 47.2),  # Saint-Pierre-et-Miquelon
    (163.5, -23.0, 168.3, -19.3),  # New Caledonia
    (-155.0, -28.0, -134.0, -7.5),  # French Polynesia
    (-178.3, -14.5, -176.0, -13.1),  # Wallis and Futuna
)

#: Metropolitan France in Lambert-93, with a margin.
LAMBERT93_BOX = (0, 6_000_000, 1_350_000, 7_200_000)


@dataclass(frozen=True)
class Coordinates:
    """A point as it was written: x, y in ``crs`` (longitude, latitude in
    :data:`WGS84`)."""

    x: float
    y: float
    crs: str = WGS84


@dataclass(frozen=True)
class FoundPlace:
    """A place answered by the service."""

    name: str
    kind: str
    lon: float
    lat: float
    city: str = ""
    department: str = ""
    #: What it is, for :data:`PLACE`, in the words of the BD TOPO ("pic").
    category: str = ""

    @property
    def scale(self) -> int:
        return SCALES.get(self.kind, SCALES[PLACE])


@dataclass(frozen=True)
class NearestAddress:
    """The address nearest to a point, as the crow flies."""

    label: str
    distance_m: int


@dataclass(frozen=True)
class Nearest:
    """What the service answered about the address nearest to a point.

    :ivar address: the address, None when there is none around, or an error.
    :ivar error: why it could not be read, "" otherwise.
    """

    address: NearestAddress | None = None
    error: str = ""


# ----------------------------------------------------------------------
# Coordinates
# ----------------------------------------------------------------------
def _valid(lon: float, lat: float) -> bool:
    return abs(lon) <= 180 and abs(lat) <= 90


def _in_france(lon: float, lat: float) -> bool:
    return any(w <= lon <= e and s <= lat <= n for w, s, e, n in TERRITORIES)


def _ordered(first: float, second: float) -> Coordinates | None:
    """Two numbers without letters: latitude then longitude, as written by
    the maps, unless only the other order is in France (or exists)."""
    usual, swapped = (second, first), (first, second)
    for test in (_in_france, _valid):
        for lon, lat in (usual, swapped):
            if test(lon, lat):
                return Coordinates(lon, lat)
    return None


_NUMBER = r"[-+]?\d+(?:\.\d+)?"
_PAIR = re.compile(rf"({_NUMBER})\s*[,;/ ]\s*({_NUMBER})")


def _from_link(text: str) -> Coordinates | None:
    """The point of a map link; the order is known for each of them."""
    text = unquote(text.strip())
    if text.lower().startswith("geo:"):
        pair = _PAIR.match(text[4:])
        return _checked(float(pair[2]), float(pair[1])) if pair else None
    if not re.match(r"https?://", text, re.IGNORECASE):
        return None
    parts = urlsplit(text)
    query = {k.lower(): v[0] for k, v in parse_qs(parts.query).items()}
    # OpenStreetMap: the marker, else the view "#map=15/43.61/3.88".
    if "mlat" in query and "mlon" in query:
        try:
            return _checked(float(query["mlon"]), float(query["mlat"]))
        except ValueError:
            return None
    view = re.search(rf"map=\d+(?:\.\d+)?/({_NUMBER})/({_NUMBER})", parts.fragment)
    if view:
        return _checked(float(view[2]), float(view[1]))
    # Google Maps: the place ("!3d43.61!4d3.88"), the search, then the view.
    place = re.search(rf"!3d({_NUMBER})!4d({_NUMBER})", parts.path)
    if place:
        return _checked(float(place[2]), float(place[1]))
    for key in ("q", "query", "ll", "destination", "daddr"):
        pair = _PAIR.fullmatch(query.get(key, "").strip())
        if pair:
            return _checked(float(pair[2]), float(pair[1]))
    view = re.search(rf"@({_NUMBER}),({_NUMBER})", parts.path)
    if view:
        return _checked(float(view[2]), float(view[1]))
    # cartes.gouv.fr and the former Géoportail: "c=3.88,43.61".
    pair = _PAIR.fullmatch(query.get("c", "").strip())
    return _checked(float(pair[1]), float(pair[2])) if pair else None


def _checked(lon: float, lat: float) -> Coordinates | None:
    return Coordinates(lon, lat) if _valid(lon, lat) else None


#: An angle with its letter, before or after: degrees, then perhaps minutes and
#: seconds.
_ANGLE = (
    r"(?P<d{i}>\d+(?:\.\d+)?)\s*(?:°|º|d|\s)?\s*"
    r"(?:(?P<m{i}>\d+(?:\.\d+)?)\s*(?:'|\s)?\s*)?"
    r"(?:(?P<s{i}>\d+(?:\.\d+)?)\s*(?:\"|'')?\s*)?"
)
_AFTER = re.compile(
    _ANGLE.format(i=1)
    + r"(?P<l1>[NSEWO])[\s,;/]*"
    + _ANGLE.format(i=2)
    + r"(?P<l2>[NSEWO])",
    re.IGNORECASE,
)
_BEFORE = re.compile(
    r"(?P<l1>[NSEWO])\s*"
    + _ANGLE.format(i=1)
    + r"[\s,;/]*(?P<l2>[NSEWO])\s*"
    + _ANGLE.format(i=2),
    re.IGNORECASE,
)


def _angle(match, index: int) -> float | None:
    degrees = float(match[f"d{index}"])
    minutes = float(match[f"m{index}"] or 0)
    seconds = float(match[f"s{index}"] or 0)
    if minutes >= 60 or seconds >= 60:
        return None
    value = degrees + minutes / 60 + seconds / 3600
    return -value if match[f"l{index}"].upper() in "SWO" else value


def _with_letters(text: str) -> Coordinates | None:
    """ "43°46'49"N 3°48'47"E", "N43.78 E3.81", "43.78 N, 3.81 E"."""
    for pattern in (_AFTER, _BEFORE):
        match = pattern.fullmatch(text)
        if match is None:
            continue
        first, second = _angle(match, 1), _angle(match, 2)
        north = [match[f"l{i}"].upper() in "NS" for i in (1, 2)]
        if first is None or second is None or north[0] == north[1]:
            return None
        lat, lon = (first, second) if north[0] else (second, first)
        return _checked(lon, lat)
    return None


def parse_coordinates(text: str) -> Coordinates | None:
    """The point written in ``text``, or None if it is something else (then to
    be searched as an address)."""
    text = " ".join(text.split())
    if not text:
        return None
    if re.match(r"(https?://|geo:)", text, re.IGNORECASE):
        return _from_link(text)
    for written, plain in (
        ("′", "'"),
        ("’", "'"),
        ("‘", "'"),
        ("″", '"'),
        ("”", '"'),
        ("“", '"'),
        ("−", "-"),
    ):
        text = text.replace(written, plain)
    # Decimal commas ("43,78 3,81", "43,78° N, 3,81° E"): one in each number,
    # and no decimal point.
    if "." not in text and len(re.findall(r"\d,\d", text)) == 2:
        text = re.sub(r"(\d),(\d)", r"\1.\2", text)
    found = _with_letters(text)
    if found is not None:
        return found
    bare = text.replace("°", " ").strip()
    pair = re.fullmatch(rf"({_NUMBER})\s*(?:[,;/]\s*|\s+)({_NUMBER})", bare)
    if pair is None:
        # Lambert-93 with its thousands apart: "768 977 6 282 685".
        pair = re.fullmatch(
            r"(\d{1,3}(?: \d{3})|1 \d{3} \d{3})(?:\.\d+)?\s*[,;/ ]\s*"
            r"([67] \d{3} \d{3})(?:\.\d+)?",
            bare,
        )
        if pair is None:
            return None
    first, second = (float(pair[i].replace(" ", "")) for i in (1, 2))
    west, south, east, north = LAMBERT93_BOX
    for x, y in ((first, second), (second, first)):
        if west <= x <= east and south <= y <= north:
            return Coordinates(x, y, LAMBERT93)
    return _ordered(first, second)


# ----------------------------------------------------------------------
# Service of the Géoplateforme
# ----------------------------------------------------------------------
def search_url(text: str) -> str:
    """Address of the search of ``text`` among the addresses and the places."""
    return (
        SEARCH_URL
        + "?"
        + urlencode(
            {
                "q": " ".join(text.split())[:200],
                "index": "poi,address",
                "limit": MAX_PLACES,
            },
            safe=",",
        )
    )


def _first(value: Any) -> str:
    """The places give lists ("city": ["Valflaunès"]), the addresses texts."""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    return "" if value is None else str(value)


def _department(properties: dict) -> str:
    code = _first(properties.get("depcode"))
    if code:
        return code
    insee = _first(properties.get("citycode"))
    return insee[: 3 if insee.startswith("97") else 2]


def _point(feature: dict) -> tuple[float, float] | None:
    try:
        lon, lat = feature["geometry"]["coordinates"][:2]
        lon, lat = float(lon), float(lat)
    except (KeyError, TypeError, ValueError):
        return None
    return (lon, lat) if math.isfinite(lon + lat) and _valid(lon, lat) else None


def _features(data: Any) -> list[dict]:
    """:raises ValueError: an error of the service, or not its answer."""
    if not isinstance(data, dict):
        raise ValueError("Not an answer of the geocoding service")
    features = data.get("features")
    if not isinstance(features, list):
        detail = data.get("detail") or data.get("message") or data.get("title")
        raise ValueError(_first(detail) or "Not an answer of the geocoding service")
    return [f for f in features if isinstance(f, dict)]


def _category(properties: dict) -> str:
    """The first word says what it is, except "administratif", "epci"."""
    found = properties.get("category")
    names = [str(n) for n in found] if isinstance(found, list) else [_first(found)]
    precise = [name for name in names if name and name != "administratif"]
    return precise[0] if precise else ""


def parse_places(data: Any) -> list[FoundPlace]:
    """The places of an answer, in its order (the best first), each once.

    :raises ValueError: an error of the service, or not its answer.
    """
    places: list[FoundPlace] = []
    for feature in _features(data):
        point, properties = _point(feature), feature.get("properties")
        if point is None or not isinstance(properties, dict):
            continue
        kind, category = _first(properties.get("type")), ""
        if kind not in (HOUSE, STREET, LOCALITY, COMMUNE):
            category = _category(properties)
            kind = COMMUNE if category == "commune" else PLACE
        name = (
            _first(properties.get("name"))
            or _first(properties.get("toponym"))
            or _first(properties.get("label"))
        )
        if not name:
            continue
        place = FoundPlace(
            name,
            kind,
            *point,
            city=_first(properties.get("city")),
            department=_department(properties),
            category=category,
        )
        # A commune is in both lists.
        if kind == COMMUNE and any(
            other.kind == COMMUNE
            and other.name.casefold() == name.casefold()
            and other.department == place.department
            for other in places
        ):
            continue
        places.append(place)
    return places


def reverse_url(lon: float, lat: float) -> str:
    """Address of the request of the address nearest to a point."""
    return (
        REVERSE_URL
        + "?"
        + urlencode(
            {"lon": f"{lon:.6f}", "lat": f"{lat:.6f}", "index": "address", "limit": 1}
        )
    )


def parse_nearest(data: Any) -> NearestAddress | None:
    """The nearest address of an answer, None if there is none around.

    :raises ValueError: an error of the service, or not its answer.
    """
    for feature in _features(data):
        properties = feature.get("properties") or {}
        label = _first(properties.get("label"))
        try:
            distance = round(float(properties["distance"]))
        except (KeyError, TypeError, ValueError):
            continue
        if label:
            return NearestAddress(label, distance)
    return None


def find_nearest(lon: float, lat: float, fetch: Callable[[str], bytes]) -> Nearest:
    """The address nearest to a point, asked with its checks.

    Never raises: what could not be read is in ``error``.
    """
    try:
        data = json.loads(fetch(reverse_url(lon, lat)).decode("utf-8"))
        return Nearest(parse_nearest(data))
    except Exception as exc:  # noqa: BLE001 - said in the result
        return Nearest(error=str(exc) or type(exc).__name__)
