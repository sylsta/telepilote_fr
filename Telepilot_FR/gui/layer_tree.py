# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Where the layers of the plugin go in the layer tree of the project.

The tree is also the drawing order: what is higher hides what is lower. Every
tab adds layers, in any order, to a project that may hold layers of the user.
The place of a layer therefore depends on what it is, never on when it was
added (:data:`ORDER`, from top to bottom):

* the flight prepared: flight zones, offline area, flight log, weather;
* the data to read (vectors, transparent maps), in the group *Télépilote FR*;
* the layers of the user;
* what covers the whole map, in the group *Télépilote FR – Background*, at the
  bottom of the tree: downloaded models, relief, base maps.

The group of FlyPath is not ours: FlyPath puts it back at the top of the tree
each time it draws a mission, so ours only take care to come after it.

The groups are recognised by a custom property (:func:`key_of`), wherever the
user moved them and whatever they are now called; one that exists is used
where it is. Nothing is ever moved here: only new groups and layers are given
a place.
"""

from __future__ import annotations

from collections.abc import Iterator

from qgis.core import QgsLayerTreeGroup, QgsLayerTreeLayer, QgsRasterLayer
from qgis.PyQt.QtCore import QCoreApplication

from Telepilot_FR.core import layer_catalog as catalog

#: Custom property of a group of the plugin: its key in :data:`ORDER`.
GROUP_PROPERTY = "telepilote_fr/group"

#: Custom property holding the theme key of a sub-group of the catalogue.
THEME_PROPERTY = "telepilote_fr/theme"

#: Name of the group of the data. It names the plugin, so it is not
#: translated; it had no property before 0.3.1 and is then known by its name.
GROUP_NAME = "Télépilote FR"

#: Groups and layers of the plugin.
FLYPATH = "flypath"
ZONES = "zones"
OFFLINE_AREA = "offline_area"
FLIGHT_LOG = "flight_log"
WEATHER = "weather"
DATA = "data"
GROUND = "ground"
MODELS = "models"

#: Themes of the catalogue whose layers cover the map: they go to the bottom.
GROUND_THEMES = ("relief", "base")
DATA_THEMES = tuple(t for t in catalog.GROUP_ORDER if t not in GROUND_THEMES)

#: From the top of the tree to the bottom, each group before its content.
ORDER = (
    FLYPATH,
    ZONES,
    OFFLINE_AREA,
    FLIGHT_LOG,
    WEATHER,
    DATA,
    *DATA_THEMES,
    GROUND,
    MODELS,
    *GROUND_THEMES,
)

#: The group each group is made in (the others: the root of the tree).
_PARENTS = {
    MODELS: GROUND,
    **dict.fromkeys(DATA_THEMES, DATA),
    **dict.fromkeys(GROUND_THEMES, GROUND),
}

#: Properties of the groups that have one of their own.
_OWN_PROPERTIES = {
    "flypath_group": FLYPATH,
    "telepilote_fr_flight_zones": ZONES,
    "telepilote_fr_weather": WEATHER,
}

#: Properties of the layers that are not in a group.
_LAYER_PROPERTIES = {
    "telepilote_fr_offline_area": OFFLINE_AREA,
    "telepilote_fr_flight_log": FLIGHT_LOG,
}

#: Names of the group of the downloaded models before 0.3.1.
_OLD_MODELS_NAMES = (
    "Télépilote FR – elevation models",
    "Télépilote FR – modèles d'altitude",
)


def _title(key: str) -> str:
    """Name of a new group."""
    if key == DATA:
        return GROUP_NAME
    if key in catalog.GROUP_ORDER:
        title = dict(catalog.THEMES)[key]
        return QCoreApplication.translate(catalog.CONTEXT, title)
    return {
        ZONES: QCoreApplication.translate("ZoneMap", "Flight zones"),
        WEATHER: QCoreApplication.translate("WindMap", "Weather"),
        MODELS: QCoreApplication.translate("LayerTree", "Downloaded models"),
        GROUND: QCoreApplication.translate("LayerTree", "Télépilote FR – Background"),
    }[key]


def key_of(node) -> str:
    """What a node of the tree is for the plugin, "" for anything else."""
    if isinstance(node, QgsLayerTreeLayer):
        layer = node.layer()
        if layer is None:
            return ""
        return next(
            (k for p, k in _LAYER_PROPERTIES.items() if layer.customProperty(p)), ""
        )
    for name in (GROUP_PROPERTY, THEME_PROPERTY):
        key = node.customProperty(name)
        if key in ORDER:
            return str(key)
    for name, key in _OWN_PROPERTIES.items():
        if node.customProperty(name):
            return key
    if node.name() == GROUP_NAME:
        return DATA
    return MODELS if node.name() in _OLD_MODELS_NAMES else ""


def walk(group) -> Iterator:
    """Every node below ``group``, those near the root first."""
    waiting = list(group.children())
    while waiting:
        node = waiting.pop(0)
        yield node
        if isinstance(node, QgsLayerTreeGroup):
            waiting.extend(node.children())


def find(project, key: str):
    """The group ``key`` of the project, wherever it is, or None."""
    return next(
        (
            node
            for node in walk(project.layerTreeRoot())
            if isinstance(node, QgsLayerTreeGroup) and key_of(node) == key
        ),
        None,
    )


def group(project, key: str):
    """The group ``key`` of the project, made in its place if there is none."""
    found = find(project, key)
    if found is not None:
        return found
    root = project.layerTreeRoot()
    parent = group(project, _PARENTS[key]) if key in _PARENTS else root
    made = parent.insertGroup(_place(parent, key, root), _title(key))
    if key in catalog.GROUP_ORDER:
        made.setCustomProperty(THEME_PROPERTY, key)
    elif key in _OWN_PROPERTIES.values():
        name = next(n for n, k in _OWN_PROPERTIES.items() if k == key)
        made.setCustomProperty(name, True)
    else:
        made.setCustomProperty(GROUP_PROPERTY, key)
    return made


def insert_layer(project, layer, key: str):
    """Put a layer that has no group of its own (already in the project, not
    in the tree) in its place; its node."""
    root = project.layerTreeRoot()
    return root.insertLayer(_place(root, key, root), layer)


def _place(parent, key: str, root) -> int:
    """Where a new group or layer ``key`` goes in ``parent``."""
    children = parent.children()
    if key == GROUND:
        # Below everything, except the online base maps of the user at the
        # very bottom: the one asked for would be hidden by them.
        position = len(children)
        while position and _is_base_map(children[position - 1]):
            position -= 1
        return position
    rank = ORDER.index(key)
    lower = -1  # the last child holding something that goes above
    upper = len(children)  # the first one holding what goes below
    for index, child in enumerate(children):
        keys = [key_of(node) for node in (child, *walk(child))]
        ranks = [ORDER.index(k) for k in keys if k]
        if any(r < rank for r in ranks):
            lower = index
        if upper == len(children) and any(r > rank for r in ranks):
            upper = index
    if parent is not root:
        # In a group of the plugin, what the user added stays on top.
        return upper
    # At the root: as high as possible, so above the layers of the user, but
    # never under what would hide it.
    return min(lower + 1, upper)


def _is_base_map(node) -> bool:
    """An online image layer, or a group that holds nothing else."""
    if isinstance(node, QgsLayerTreeGroup):
        children = node.children()
        return bool(children) and not key_of(node) and all(map(_is_base_map, children))
    layer = node.layer()
    if layer is None or key_of(node):
        return False
    if isinstance(layer, QgsRasterLayer):
        return layer.providerType() in ("wms", "arcgismapserver")
    return type(layer).__name__ == "QgsVectorTileLayer"
