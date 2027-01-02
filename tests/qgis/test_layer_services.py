# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Check every online layer of the catalogue against the real services.

Also the other services the plugin reads: tiles of the offline areas and
of the Data section, Open-Meteo (Weather section and wind map), the checks (the
fields of the ONF forests among them), the directory of the town halls
and the elevation service of the Profile section.

Skipped unless ``TELEPILOTE_NETWORK_TESTS=1``: the services may be slow or
down, which must not fail the CI of every push. GitHub runs them once a
week (.github/workflows/services.yml) to detect a renamed or withdrawn
layer, or a changed answer; run them by hand after changing the catalogue
or a service (or GitHub: Actions > Online services > Run workflow)::

    TELEPILOTE_NETWORK_TESTS=1 make test-qgis
"""

import json
import os
import urllib.error
import urllib.request

import pytest

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import offline, wind
from Telepilot_FR.gui import layer_loader

pytestmark = pytest.mark.skipif(
    os.environ.get("TELEPILOTE_NETWORK_TESTS") != "1",
    reason="network tests: set TELEPILOTE_NETWORK_TESTS=1",
)


@pytest.mark.parametrize(
    "source",
    [s for s in catalog.CATALOG if s.kind != catalog.SIA],
    ids=lambda s: s.id,
)
def test_service_answers(qgis_app, source, tmp_path):
    layer, _ = layer_loader.make_layer(source, tmp_path)
    assert layer.isValid(), layer.error().summary()
    if source.kind == catalog.WFS:
        # A valid vector layer may still have come in as a table without
        # geometry (generic geometry type, see LayerSource.geometry_type):
        # nothing would be drawn.
        assert layer.isSpatial(), f"{source.id}: no geometry"


@pytest.mark.parametrize(
    "source",
    [s for s in catalog.CATALOG if s.kind == catalog.WMS],
    ids=lambda s: s.id,
)
def test_wms_tile_for_offline(source):
    """A WMS layer is taken offline tile by tile (GetMap of each tile's
    bounds): one tile over Montpellier at zoom 14 must come back as an
    image, not as a service exception."""
    x, y = offline.lonlat_to_mercator(3.88, 43.61)
    x0, _, y0, _ = offline.tile_range(offline.Box(x, y, x, y), 14)
    url = offline.tile_url(source, 14, x0, y0)
    request = urllib.request.Request(url, headers={"User-Agent": "telepilote_fr-ci"})
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
        assert response.headers.get_content_type().startswith("image/")
        assert response.read(8) == b"\x89PNG\r\n\x1a\n"


def test_lidar_hd_tile_index():
    """The LiDAR HD tile index still answers with the address of each
    model (Data section of the Mission tab): one tile near Montpellier."""
    from Telepilot_FR.core import lidar

    box = (771_200.0, 6_279_200.0, 771_800.0, 6_279_800.0)
    request = urllib.request.Request(
        lidar.index_url(box), headers={"User-Agent": "telepilote_fr-ci"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
        data = json.loads(response.read().decode("utf-8"))
    tiles = lidar.parse_index(data)
    assert [t.name for t in tiles] == ["0771_6280"]
    assert set(tiles[0].urls) == set(lidar.PRODUCTS)


def test_rge_alti_tile():
    """One RGE ALTI tile of the Data section comes back as a GeoTIFF."""
    from Telepilot_FR.core import lidar

    request = urllib.request.Request(
        lidar.rge_alti_url("0771_6280"), headers={"User-Agent": "telepilote_fr-ci"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
        assert response.headers.get_content_type().startswith("image/")
        assert response.read(4) in (b"II*\x00", b"MM\x00*")


def test_open_meteo_wind_forecast():
    """The free Open-Meteo service still answers the request of the Wind
    page with every variable (one request a week: fair use)."""
    url = wind.forecast_url(43.61, 3.88)
    request = urllib.request.Request(url, headers={"User-Agent": "telepilote_fr-ci"})
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
        data = json.loads(response.read().decode("utf-8"))
    forecast = wind.parse(data)
    assert len(forecast.hours) >= 24
    first = forecast.hours[0]
    assert all(first.speed[h] is not None for h in wind.HEIGHTS)
    assert first.gusts is not None and first.direction_10m is not None
    # ARPEGE beyond AROME: the third day too, for a mission of the next days.
    later = forecast.hours[60]
    assert all(later.speed[h] is not None for h in wind.HEIGHTS)
    assert later.gusts is not None and later.precipitation is not None


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "telepilote_fr-ci"})
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
        return response.read()


def test_checks_at_a_point():
    """The services of the Verification page answer as expected: no check
    is unknown at Montpellier (except the UAS zones, not imported here)."""
    from Telepilot_FR.core import checks, verification

    report = verification.run(3.8767, 43.6108, _get)
    unknown = [
        (r.check, r.error)
        for r in report.results
        if r.finding.status == checks.UNKNOWN and r.check != verification.SIA
    ]
    assert unknown == []


def test_town_hall_contacts():
    """The directory of Service-Public.gouv.fr gives the town hall of
    Montpellier, with a phone number (the shape of its fields is read as
    core/contacts.py expects)."""
    from Telepilot_FR.core import contacts, verification

    found = contacts.find(verification.Area.point(3.8767, 43.6108), _get)
    assert found.error == ""
    assert ("34172", "Montpellier") in found.communes
    town_halls = [c for c in found.contacts if c.kind == contacts.TOWN_HALL]
    assert town_halls and town_halls[0].phones


def test_public_forest_fields():
    """The ONF layer of the public forests still has the fields read by the
    checks (core/checks.py public_forests): the Gorges de Franchard are in
    the forêt domaniale de Fontainebleau, a forest of the State."""
    from Telepilot_FR.core import checks, verification

    report = verification.run(2.6150, 48.4135, _get)
    (result,) = [r for r in report.results if r.check == verification.FOREST]
    assert result.error == ""
    assert result.finding.status == checks.NOTE
    forest = result.finding.items[0]
    assert "fontainebleau" in forest["name"].lower()
    assert forest["code"] and forest["state"] is True
    # Written "77" or "077": only the number is checked.
    assert forest["department"].lstrip("0") == "77"


def test_ground_altitude_service():
    """The elevation service of the Géoplateforme answers the requests of
    the Profile section (core/profile.py): every sample of a short path
    near Montpellier has a ground altitude, in a plausible range."""
    from Telepilot_FR.core import profile

    waypoints = [profile.Waypoint(3.8767, 43.6108), profile.Waypoint(3.8800, 43.6130)]
    samples = profile.sample_path(waypoints, 50)
    altitudes = []
    for url in profile.alti_urls(samples):
        altitudes += profile.parse_alti(_get(url))
    assert len(altitudes) == len(samples)
    assert all(a is not None and 0 < a < 200 for a in altitudes)


def test_open_meteo_wind_grid():
    """The free Open-Meteo service answers the request of the wind map in
    one call for every point of the grid (a list, in the order asked)."""
    points = wind.grid_points(3.88, 43.61)
    forecasts = wind.parse_grid(json.loads(_get(wind.grid_url(points))))
    assert len(forecasts) == len(points)
    time = forecasts[0].hours[0].time
    cells = wind.grid_at(forecasts, points, time, 10, 30)
    assert len(cells) == len(points)
    assert all(c.speed is not None and c.direction is not None for c in cells)


def test_what_crosses_a_perimeter():
    """The BD TOPO still has the fields read by core/crossing.py: around
    the Place de la Comédie in Montpellier, named streets and residential
    buildings meet a square of 200 m."""
    from Telepilot_FR.core import crossing

    x, y = offline.lonlat_to_mercator(3.8797, 43.6085)
    outline = [
        (x - 100, y - 100),
        (x + 100, y - 100),
        (x + 100, y + 100),
        (x - 100, y + 100),
    ]
    found = crossing.find(outline, _get)
    assert found.errors == []
    assert any(road["name"] for road in found.roads)
    assert found.building_count > 0
    assert any(use for use in found.buildings)


@pytest.mark.skipif(
    not os.environ.get("METEOFRANCE_API_KEY"),
    reason="AROME: set METEOFRANCE_API_KEY (a key of portail-api.meteofrance.fr)",
)
def test_arome_wind_from_meteofrance():
    """Météo-France still answers the requests of the AROME wind map
    (core/arome.py): the three rasters at 10 m around Montpellier, of one
    recent run, read into arrows."""
    from datetime import datetime, timezone

    from Telepilot_FR.core import arome
    from Telepilot_FR.gui import arome_loader

    def request(url, key, done):
        asked = urllib.request.Request(url, headers={"apikey": key})
        try:
            with urllib.request.urlopen(asked, timeout=90) as answer:  # noqa: S310
                done(answer.status, answer.read(), "")
        except urllib.error.HTTPError as error:
            done(error.code, error.read(), str(error))

    valid = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    area = arome.box(3.88, 43.61, arome.HALF_SIDE_M, arome.HALF_SIDE_M)
    answers = []
    loader = arome_loader.AromeLoader(request)
    loader.load(valid, 10, area, os.environ["METEOFRANCE_API_KEY"], answers.append)
    (result,) = answers
    assert isinstance(result, arome_loader.Rasters), result
    cells = arome.cells(result.u, result.v, result.gusts, result.geotransform, 36)
    assert cells and all(c.gusts is not None for c in cells)
    assert all(3.7 < c.lon < 4.1 and 43.5 < c.lat < 43.7 for c in cells)


@pytest.mark.skipif(
    not os.environ.get("METEOFRANCE_API_KEY"),
    reason="METEOFRANCE_API_KEY is not set",
)
def test_arome_grids_from_meteofrance():
    """The temperature, precipitation and visibility of AROME are still
    there, with the units expected."""
    from datetime import datetime, timezone

    from Telepilot_FR.core import arome
    from Telepilot_FR.gui import arome_loader

    def request(url, key, done):
        asked = urllib.request.Request(url, headers={"apikey": key})
        try:
            with urllib.request.urlopen(asked, timeout=90) as answer:  # noqa: S310
                done(answer.status, answer.read(), "")
        except urllib.error.HTTPError as error:
            done(error.code, error.read(), str(error))

    valid = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    area = arome.box(3.88, 43.61, 3000, 3000)
    loader = arome_loader.AromeLoader(request)
    bounds = {
        arome.KIND_TEMPERATURE: (-50, 60),
        arome.KIND_PRECIPITATION: (0, 500),
        arome.KIND_VISIBILITY: (0, 100_000),
    }
    for kind, (low, high) in bounds.items():
        answers = []
        key = os.environ["METEOFRANCE_API_KEY"]
        loader.load(valid, None, area, key, answers.append, kind=kind)
        (result,) = answers
        assert isinstance(result, arome_loader.Grid), (kind, result)
        values = result.values
        if kind == arome.KIND_TEMPERATURE:
            values = arome.celsius(values)
        lowest, highest = arome.value_range(values)
        assert low <= lowest <= highest <= high, kind


def test_search_of_a_place():
    """The geocoding service still answers addresses and places together, and
    the address nearest to a point."""
    from Telepilot_FR.core import geocoding

    data = json.loads(_get(geocoding.search_url("pic saint loup")))
    pic = next(p for p in geocoding.parse_places(data) if p.category == "pic")
    assert (pic.city, pic.department) == ("Valflaunès", "34")
    assert abs(pic.lon - 3.813) < 0.02 and abs(pic.lat - 43.780) < 0.02
    nearest = geocoding.parse_nearest(
        json.loads(_get(geocoding.reverse_url(3.8385, 43.7892)))
    )
    assert "Valflaunès" in nearest.label and nearest.distance_m < 1000
