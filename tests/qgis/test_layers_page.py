# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Layers page: ticks, adding to the project, SIA import.

The online layers are replaced by memory layers (``fake_factory``): these
tests never use the network. tests/qgis/test_layer_services.py checks the
real services, on demand.
"""

import json
import zipfile

import pytest
from qgis.core import QgsProject, QgsSettings, QgsVectorLayer
from qt_helpers import destroy
from sia_data import NAME, raw_dataset

from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.gui import layer_loader
from telepilote_fr.gui import layers_page as page_module
from telepilote_fr.gui.layers_page import KEY_CHECKED, LayersPage, sia_folder


def fake_factory(source, folder):
    """A valid memory layer instead of the online one (the SIA stays real)."""
    if source.kind == catalog.SIA:
        return layer_loader.make_layer(source, folder)
    return QgsVectorLayer("Polygon?crs=EPSG:4326", source.title, "memory"), None


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


@pytest.fixture
def page(personal_root, project):
    QgsSettings().remove(KEY_CHECKED)
    widget = LayersPage(project=project, factory=fake_factory)
    yield widget
    QgsSettings().remove(KEY_CHECKED)
    destroy(widget)


def _zip(tmp_path):
    path = tmp_path / "UASZones.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(NAME, raw_dataset())
    return path


def _group_ids(project):
    group = project.layerTreeRoot().findGroup(layer_loader.GROUP_NAME)
    return [
        child.layer().customProperty(layer_loader.LAYER_ID_PROPERTY)
        for child in group.children()
    ]


def test_first_use_ticks_the_flight_preparation_set(page):
    assert page.checked_ids() == catalog.flight_prep_ids()
    page.set_checked([])
    again = LayersPage(factory=fake_factory)
    assert again.checked_ids() == []  # the user's choice, even empty
    destroy(again)


def test_add_layers_in_draw_order(page, project):
    page.set_checked(["plan_ign", "power_lines", "buildings"])
    report = page.add_checked()
    assert len(report.added) == 3
    assert _group_ids(project) == ["power_lines", "buildings", "plan_ign"]
    buildings = layer_loader.layer_ids_in(project)["buildings"]
    assert buildings.hasScaleBasedVisibility()
    assert buildings.minimumScale() == 10_000
    assert buildings.metadata().licenses() == [catalog.LICENCE_OUVERTE]

    # Added again: recognised, not duplicated; a new one goes in its place.
    page.set_checked(["plan_ign", "zicad"])
    report = page.add_checked()
    assert report.present and len(report.added) == 1
    assert _group_ids(project) == ["power_lines", "buildings", "zicad", "plan_ign"]


def test_sia_missing_then_imported(page, project, tmp_path):
    page.set_checked(["sia_uas_zones"])
    report = page.add_checked()
    assert report.sia_missing and not report.added
    assert "none imported" in page.sia_label.text()

    target = page.import_sia(str(_zip(tmp_path)))
    assert target.parent == sia_folder()
    assert "2026-11-26" in page.sia_label.text()
    report = page.add_checked()
    layer = layer_loader.layer_ids_in(project)["sia_uas_zones"]
    assert layer.isValid() and layer.featureCount() == 2
    assert "2026-11-26" in layer.name()
    assert report.sia_status in ("current", "outdated", "future")

    # A newer cycle replaces the source of the layer already in the project.
    newer = json.loads(raw_dataset().decode("utf-8-sig"))
    newer["title"] = "UASZoneVersion 2099-01-01"
    path = tmp_path / "UASZones_2099-01-01_209901011200.json"
    path.write_text(json.dumps(newer), encoding="utf-8")
    page.import_sia(str(path))
    # 2099 is in the future: the cycle in force stays the 2026 one.
    assert "2026-11-26" in layer.name()


def test_invalid_import_is_reported(page, tmp_path, monkeypatch):
    logged = []
    monkeypatch.setattr(
        page_module.PlgLogger,
        "log",
        staticmethod(lambda message, *a, **k: logged.append(message)),
    )
    bad = tmp_path / "bad.zip"
    bad.write_text("x", encoding="utf-8")
    assert page.import_sia(str(bad)) is None
    assert any("Could not import" in message for message in logged)


def test_failed_layer_is_reported(page, project):
    def broken(source, folder):
        return QgsVectorLayer("not a layer", "x", "ogr"), None

    page._factory = broken
    page.set_checked(["plan_ign"])
    report = page.add_checked()
    assert report.failed and not report.added
    assert project.layerTreeRoot().findGroup(layer_loader.GROUP_NAME) is None


def test_flight_preparation_button(page, project, tmp_path):
    page.import_sia(str(_zip(tmp_path)))
    page.set_checked(["buildings"])
    report = page.add_flight_preparation()
    assert page.checked_ids() == catalog.flight_prep_ids()
    assert len(report.added) == len(catalog.flight_prep_ids())
    assert _group_ids(project)[0] == "sia_uas_zones"
