# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Check every online layer of the catalogue against the real services.

Skipped unless ``TELEPILOTE_NETWORK_TESTS=1``: the services may be slow or
down, which must not fail the CI of every push. GitHub runs them once a
week (.github/workflows/services.yml) to detect a renamed or withdrawn
layer, or a change of the Open-Meteo answer of the Wind page; run them by
hand after changing the catalogue::

    TELEPILOTE_NETWORK_TESTS=1 make test-qgis
"""

import json
import os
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
