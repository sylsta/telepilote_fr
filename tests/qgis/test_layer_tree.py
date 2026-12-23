# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The place of the layers in the project (gui/layer_tree.py): what they are
decides, not the order of the clicks."""

import itertools

import pytest
from qgis.core import QgsLayerTreeGroup, QgsProject, QgsRasterLayer, QgsVectorLayer

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.gui import layer_loader, layer_tree

TILES = "type=xyz&url=https://tile.example.org/{z}/{x}/{y}.png"


@pytest.fixture
def project(qgis_app):
    project = QgsProject()
    yield project
    project.clear()


def _layer(project, name, mark=""):
    layer = QgsVectorLayer("Point?crs=EPSG:4326", name, "memory")
    if mark:
        layer.setCustomProperty(mark, True)
    project.addMapLayer(layer, False)
    return layer


def _tiles(project, name):
    """An online base map: never asked for anything here."""
    layer = QgsRasterLayer(TILES, name, "wms")
    project.addMapLayer(layer, False)
    return layer


def _tree(group):
    """``[name, [name, [...]], ...]``: a list after the name of a group."""
    found = []
    for node in group.children():
        found.append(node.name())
        if isinstance(node, QgsLayerTreeGroup):
            found.append(_tree(node))
    return found


def _names(project):
    return [node.name() for node in project.layerTreeRoot().children()]


def _make(project, what):
    """What each tab does."""
    if what == "zones":
        layer_tree.group(project, layer_tree.ZONES)
    elif what == "weather":
        layer_tree.group(project, layer_tree.WEATHER)
    elif what == "models":
        layer_tree.group(project, layer_tree.MODELS)
    elif what == "area":
        layer = _layer(project, "Area", "telepilote_fr_offline_area")
        layer_tree.insert_layer(project, layer, layer_tree.OFFLINE_AREA)
    else:
        layer_loader.add_layers(
            ["osm", "power_lines", "zicad"],
            project,
            factory=lambda source, _folder: (
                QgsVectorLayer("Point?crs=EPSG:4326", source.id, "memory"),
                None,
            ),
        )


def test_every_order_gives_the_same_tree(qgis_app):
    trees = set()
    for order in itertools.permutations(
        ("zones", "weather", "models", "area", "layers")
    ):
        project = QgsProject()
        project.layerTreeRoot().addLayer(_layer(project, "Mine"))
        for what in order:
            _make(project, what)
        trees.add(str(_tree(project.layerTreeRoot())))
        project.clear()
    assert trees == {
        str(
            [
                "Flight zones",
                [],
                "Area",
                "Weather",
                [],
                "Télépilote FR",
                ["Regulation", ["zicad"], "Obstacles and buildings", ["power_lines"]],
                "Mine",
                "Télépilote FR – Background",
                ["Downloaded models", [], "Base maps", ["osm"]],
            ]
        )
    }


def test_flypath_stays_on_top(project):
    group = project.layerTreeRoot().insertGroup(0, "FlyPath")
    group.setCustomProperty("flypath_group", True)
    for what in ("weather", "zones", "area"):
        _make(project, what)
    assert _names(project) == ["FlyPath", "Flight zones", "Area", "Weather"]


def test_above_the_base_maps_of_the_user_only(project):
    root = project.layerTreeRoot()
    for layer in (_layer(project, "Plots"), _tiles(project, "Aerial")):
        root.addLayer(layer)
    root.addGroup("Maps").addLayer(_tiles(project, "Streets"))
    layer_tree.group(project, "base")
    # Below the plots, but not hidden by the images at the bottom.
    assert _names(project) == ["Plots", "Télépilote FR – Background", "Aerial", "Maps"]


def test_groups_renamed_and_moved_are_used(project):
    root = project.layerTreeRoot()
    for what in ("layers", "zones", "weather", "models"):
        _make(project, what)
    keys = ("zones", "weather", "data", "obstacles", "ground", "models", "base")
    for key in keys:
        layer_tree.find(project, key).setName(f"My {key}")
    site = root.addGroup("Site")
    for key in ("zones", "data"):
        node = layer_tree.find(project, key)
        site.addChildNode(node.clone())
        root.removeChildNode(node)
    before = _tree(root)
    for key in keys:
        assert layer_tree.group(project, key).name() == f"My {key}"
    assert _tree(root) == before
    # A new theme goes in the group renamed, in its order.
    layer_tree.group(project, "protected")
    assert [g.name() for g in layer_tree.find(project, "data").children()] == [
        "Regulation",
        "Protected areas",
        "My obstacles",
    ]


def test_a_project_made_before(project):
    """One group for the themes, down to the base maps, and the models in a
    group known by its name: used as they are, nothing is moved."""
    root = project.layerTreeRoot()
    old = root.addGroup("Télépilote FR")
    for theme in ("obstacles", "base"):
        old.addGroup(theme).setCustomProperty("telepilote_fr/theme", theme)
    models = root.insertGroup(0, "Télépilote FR – modèles d'altitude")
    assert layer_tree.group(project, layer_tree.MODELS) == models
    layer_tree.group(project, "base")
    layer_tree.group(project, "regulation")
    layer_tree.group(project, layer_tree.ZONES)
    assert _tree(root) == [
        "Flight zones",
        [],
        "Télépilote FR – modèles d'altitude",
        [],
        "Télépilote FR",
        ["Regulation", [], "obstacles", [], "base", []],
    ]


def test_what_the_user_adds_in_a_theme_stays_on_top(project):
    data = layer_tree.group(project, layer_tree.DATA)
    data.addLayer(_layer(project, "Mine"))
    layer_tree.group(project, "obstacles")
    layer_tree.group(project, "regulation")
    assert [n.name() for n in data.children()] == [
        "Mine",
        "Regulation",
        "Obstacles and buildings",
    ]


def test_saved_and_opened_again(project, tmp_path):
    for what in ("layers", "zones", "models"):
        _make(project, what)
    before = _tree(project.layerTreeRoot())
    assert project.write(str(tmp_path / "p.qgz"))
    again = QgsProject()
    assert again.read(str(tmp_path / "p.qgz"))
    for what in ("zones", "models"):
        _make(again, what)
    layer_tree.group(again, "base")
    assert _tree(again.layerTreeRoot()) == before
    again.clear()


def test_every_theme_has_a_place():
    assert set(catalog.GROUP_ORDER) <= set(layer_tree.ORDER)
    # The page of the layers shows the themes in the order of the tree.
    themes = [key for key in layer_tree.ORDER if key in catalog.GROUP_ORDER]
    assert themes == list(catalog.GROUP_ORDER)
