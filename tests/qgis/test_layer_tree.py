# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The place of the layers in the project (gui/layer_tree.py): what they are
decides, not the order of the clicks."""

import itertools

import pytest
from qgis.core import (
    QgsLayerTreeGroup,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsVectorLayer,
)
from qt_helpers import destroy

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.gui import area_layer, layer_loader, layer_tree
from Telepilot_FR.gui.layers_page import LayersPage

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
                "Télépilote FR – Flight",
                ["Flight zones", [], "Area", "Weather", []],
                "Télépilote FR – Data",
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
    assert _names(project) == ["FlyPath", "Télépilote FR – Flight"]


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
    keys = (
        "flights",
        "zones",
        "weather",
        "data",
        "obstacles",
        "ground",
        "models",
        "base",
    )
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
        "Télépilote FR – Flight",
        ["Flight zones", []],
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


def test_the_weather_of_an_older_project_goes_below_its_zones(project):
    zones = project.layerTreeRoot().addGroup("Flight zones")
    zones.setCustomProperty("telepilote_fr_flight_zones", True)
    layer_tree.group(project, layer_tree.AROME)
    assert _tree(project.layerTreeRoot()) == [
        "Flight zones",
        [],
        "Télépilote FR – Flight",
        ["Weather", ["AROME maps", []]],
    ]


def test_one_base_map_at_a_time(project):
    def add(*ids):
        layer_loader.add_layers(
            ids,
            project,
            factory=lambda source, _folder: (
                QgsVectorLayer("Point?crs=EPSG:4326", source.id, "memory"),
                None,
            ),
        )

    def shown():
        group = layer_tree.find(project, "base")
        return [n.name() for n in group.children() if n.isVisible()]

    # Two at once: the first of the page. Then the last one asked for.
    add("osm", "plan_ign")
    assert shown() == ["osm"]
    add("osm", "orthophotos")
    assert shown() == ["orthophotos"]
    # An option of the group: the user can show several.
    layer_tree.find(project, "base").setIsMutuallyExclusive(False)
    for node in layer_tree.find(project, "base").children():
        node.setItemVisibilityChecked(True)
    add("clc18")
    assert len(shown()) == 4


def test_themes_folded(project):
    _make(project, "layers")
    assert not layer_tree.find(project, "obstacles").isExpanded()
    assert layer_tree.find(project, "base").isExpanded()


def _marked(project, name, mark, value=True):
    layer = _layer(project, name)
    layer.setCustomProperty(mark, value)
    return layer


def _untidy(project):
    """A project of 0.3.0: a base map loaded after the zones, two groups for
    the same thing, layers moved by the user."""
    root = project.layerTreeRoot()
    models = root.addGroup("Télépilote FR – modèles d'altitude")
    models.addLayer(_layer(project, "MNT")).setItemVisibilityChecked(False)
    old = root.addGroup("Télépilote FR")
    old.addLayer(_layer(project, "Mine, in the group"))
    for theme, layer_id in (("obstacles", "power_lines"), ("base", "osm")):
        group = old.addGroup(theme)
        group.setCustomProperty("telepilote_fr/theme", theme)
        group.addLayer(_marked(project, layer_id, "telepilote_fr/layer_id", layer_id))
    old.children()[2].addLayer(
        _marked(project, "plan_ign", "telepilote_fr/layer_id", "plan_ign")
    )
    root.addLayer(_layer(project, "Plots"))
    zones = root.addGroup("My zones")
    zones.setCustomProperty("telepilote_fr_flight_zones", True)
    zones.addLayer(_marked(project, "Outlines", "telepilote_fr_flight_zones"))
    site = root.addGroup("Site")
    again = site.addGroup("Flight zones")
    again.setCustomProperty("telepilote_fr_flight_zones", True)
    again.addLayer(_marked(project, "Take-offs", "telepilote_fr_flight_zones"))
    site.addLayer(_marked(project, "zicad", "telepilote_fr/layer_id", "zicad"))
    site.addLayer(_marked(project, "Log", "telepilote_fr_flight_log"))
    weather = root.insertGroup(0, "Weather")
    weather.setCustomProperty("telepilote_fr_weather", True)
    weather.addLayer(_marked(project, "Rain", "telepilote_fr_weather_map", "rain"))
    weather.addLayer(_marked(project, "Wind", "telepilote_fr_wind_map"))
    root.addLayer(_tiles(project, "Aerial"))
    flypath = root.insertGroup(3, "FlyPath")
    flypath.setCustomProperty("flypath_group", True)


TIDY = [
    "FlyPath",
    [],
    "Télépilote FR – Flight",
    [
        "My zones",
        ["Outlines", "Take-offs"],
        "Log",
        "Weather",
        ["Wind", "AROME maps", ["Rain"]],
    ],
    "Télépilote FR – Data",
    ["Mine, in the group", "Regulation", ["zicad"], "obstacles", ["power_lines"]],
    "Plots",
    "Site",
    [],
    "Télépilote FR – Background",
    ["Downloaded models", ["MNT"], "base", ["osm", "plan_ign"]],
    "Aerial",
]


def test_tidy(project, qgis_app):
    _untidy(project)
    layers = set(project.mapLayers())
    assert layer_tree.tidy(project)
    # What the registry of the project does later, for the nodes removed.
    qgis_app.processEvents()
    root = project.layerTreeRoot()
    names = _tree(root)
    assert names == TIDY
    # No layer lost, the ticks kept, one base map shown.
    assert set(project.mapLayers()) == layers
    assert len(root.findLayers()) == len(layers)
    shown = {node.name(): node.itemVisibilityChecked() for node in root.findLayers()}
    assert not shown["MNT"] and shown["osm"] and not shown["plan_ign"]
    assert shown["Outlines"] and shown["zicad"]
    # Nothing left to do.
    assert not layer_tree.tidy(project)
    assert _tree(root) == names


def test_tidy_leaves_the_projects_of_others(project):
    root = project.layerTreeRoot()
    root.addGroup("Site").addLayer(_layer(project, "Plots"))
    root.addLayer(_tiles(project, "Aerial"))
    before = _tree(root)
    assert not layer_tree.tidy(project)
    assert _tree(root) == before


def test_tidy_from_the_tab(project):
    page = LayersPage(project=project)
    try:
        _untidy(project)
        assert page.tidy() and not page.tidy()
        assert layer_tree.find(project, "base").isMutuallyExclusive()
    finally:
        destroy(page)


def test_the_offline_area_leaves_no_empty_group(project):
    area_layer.show(project, QgsRectangle(0, 0, 10, 10), "Area", (0, 0, 200))
    assert _names(project) == ["Télépilote FR – Flight"]
    area_layer.remove(project)
    assert _names(project) == [] and not project.isDirty()
