# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Coordinates typed, and the answers of the geocoding service."""

import json
from urllib.parse import parse_qs, urlsplit

import pytest

from Telepilot_FR.core import geocoding
from Telepilot_FR.core.geocoding import LAMBERT93, WGS84, parse_coordinates

LON, LAT = 3.813085, 43.780386


@pytest.mark.parametrize(
    "text",
    [
        "43.780386, 3.813085",
        "43.780386 3.813085",
        " 43.780386 ;  3.813085 ",
        "43,780386 3,813085",
        "43,780386 ; 3,813085",
        "3.813085, 43.780386",  # longitude first: the other is not in France
        "43.780386° N, 3.813085° E",
        "43,780386° N, 3,813085° E",
        "N43.780386 E3.813085",
        "43°46'49,39\"N 3°48'47,11\"E",
        "3.813085 E 43.780386 N",
        "43°46'49.39\"N 3°48'47.11\"E",
        "43°46’49.39”N, 3°48’47.11”E",
        "43° 46′ 49.39″ N 3° 48′ 47.11″ E",
        "43 46 49.39 N 3 48 47.11 E",
        "N 43°46.8232' E 3°48.7851'",
        "geo:43.780386,3.813085?z=15",
        "https://www.openstreetmap.org/?mlat=43.780386&mlon=3.813085#map=5/1/2",
        "https://www.openstreetmap.org/#map=15/43.780386/3.813085",
        "https://www.google.com/maps/@43.780386,3.813085,15z",
        "https://www.google.com/maps?q=43.780386,3.813085",
        "https://maps.google.com/?q=43.780386%2C3.813085",
        "https://www.google.com/maps/place/Pic/@43.7,3.7,13z/data=!3d43.780386!4d3.813085",
        "https://www.geoportail.gouv.fr/carte?c=3.813085,43.780386&z=15",
    ],
)
def test_coordinates_are_read(text):
    found = parse_coordinates(text)
    assert found is not None and found.crs == WGS84
    assert (found.x, found.y) == pytest.approx((LON, LAT), abs=1e-5)


def test_signs_and_overseas():
    for text in ("-21.115, 55.536", "21.115 S 55.536 E", "55.536 -21.115"):
        found = parse_coordinates(text)
        assert (found.x, found.y) == pytest.approx((55.536, -21.115)), text
    for text in ("48.39 N 4.49 W", "48.39 N 4.49 O", "48.39, -4.49"):
        assert parse_coordinates(text).x == pytest.approx(-4.49), text


@pytest.mark.parametrize(
    "text",
    ["768977 6282685", "6282685, 768977", "768 977 6 282 685", "768977.78;6282685.3"],
)
def test_lambert_93(text):
    found = parse_coordinates(text)
    assert found.crs == LAMBERT93
    assert (found.x, found.y) == pytest.approx((768977, 6282685), abs=1)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "pic saint loup",
        "12 rue de la Paix, 34000 Montpellier",
        "34000",
        "34000 Montpellier",
        "43.78",
        "95.0, 200.0",
        "43°75'00\"N 3°48'47\"E",  # no 75 minutes
        "43.78 N 3.81 N",
        "https://maps.app.goo.gl/abcd",
        "https://example.org/",
    ],
)
def test_what_is_not_coordinates(text):
    assert parse_coordinates(text) is None


def _feature(lon=LON, lat=LAT, **properties):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": properties,
    }


def test_places():
    """The forms answered on 2027-01-02."""
    data = {
        "type": "FeatureCollection",
        "features": [
            _feature(
                name=["Pic Saint-Loup"],
                toponym="Pic Saint-Loup",
                category=["pic", "élément topographique ou forestier"],
                city=["Valflaunès"],
                citycode=["34322"],
                depcode=["34"],
            ),
            _feature(
                toponym="CC du Grand Pic Saint-Loup",
                category=["administratif", "epci"],
                citycode=["34001", "34010"],
            ),
            _feature(
                label="Avenue du Pic Saint Loup 34090 Montpellier",
                name="Avenue du Pic Saint Loup",
                type="street",
                city="Montpellier",
                citycode="34172",
            ),
            _feature(name="Valflaunès", type="municipality", citycode="34322"),
            _feature(
                toponym="Valflaunès",
                category=["administratif", "commune"],
                depcode=["34"],
            ),
            _feature(name="Le Port", type="municipality", citycode="97407"),
            {"type": "Feature", "geometry": None, "properties": {"name": "x"}},
        ],
    }
    pic, epci, street, commune, overseas = geocoding.parse_places(data)
    assert (pic.name, pic.kind, pic.category) == (
        "Pic Saint-Loup",
        geocoding.PLACE,
        "pic",
    )
    assert (pic.city, pic.department) == ("Valflaunès", "34")
    assert epci.category == "epci"
    assert (street.name, street.kind, street.department) == (
        "Avenue du Pic Saint Loup",
        geocoding.STREET,
        "34",
    )
    assert commune.kind == geocoding.COMMUNE  # once, though in both lists
    assert commune.scale > street.scale > 0
    assert overseas.department == "974"


def test_errors_of_the_service():
    assert geocoding.parse_places({"type": "FeatureCollection", "features": []}) == []
    with pytest.raises(ValueError, match="q: too short"):
        geocoding.parse_places({"code": 400, "detail": ["q: too short"]})
    for data in ([], "x", {"a": 1}):
        with pytest.raises(ValueError):
            geocoding.parse_places(data)


def test_nearest_address():
    data = {
        "features": [
            _feature(label="590 Route du Mas Rigaud 34270 Valflaunès", distance=190)
        ]
    }
    nearest = geocoding.parse_nearest(data)
    assert nearest.label.startswith("590 Route") and nearest.distance_m == 190
    assert geocoding.parse_nearest({"features": []}) is None

    asked = []

    def fetch(url):
        asked.append(url)
        return json.dumps(data).encode()

    found = geocoding.find_nearest(LON, LAT, fetch)
    assert found.address == nearest and not found.error and len(asked) == 1
    # Nothing around is not an error; an error is said, never raised.
    found = geocoding.find_nearest(LON, LAT, lambda _url: b'{"features": []}')
    assert found == geocoding.Nearest()

    def broken(_url):
        raise OSError("HTTP 503")

    assert geocoding.find_nearest(LON, LAT, broken).error == "HTTP 503"
    assert geocoding.find_nearest(LON, LAT, lambda _url: b"<html>").error


def test_requests():
    parts = urlsplit(geocoding.search_url("  pic   saint loup "))
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == geocoding.SEARCH_URL
    query = parse_qs(parts.query)
    assert query["q"] == ["pic saint loup"] and query["index"] == ["poi,address"]
    query = parse_qs(urlsplit(geocoding.reverse_url(LON, LAT)).query)
    assert query["lon"] == ["3.813085"] and query["lat"] == ["43.780386"]
