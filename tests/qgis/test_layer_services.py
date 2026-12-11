# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Check every online layer of the catalogue against the real services.

Skipped unless ``TELEPILOTE_NETWORK_TESTS=1``: the services may be slow or
down, which must not fail the CI of every push. GitHub runs them once a
week (.github/workflows/services.yml) to detect a renamed or withdrawn
layer; run them by hand after changing the catalogue::

    TELEPILOTE_NETWORK_TESTS=1 make test-qgis
"""

import os

import pytest

from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.gui import layer_loader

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
