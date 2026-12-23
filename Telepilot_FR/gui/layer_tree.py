# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Where the layers of the plugin go in the layer tree of the project.

The tree is also the drawing order: what is higher hides what is lower. Every
tab adds layers, in any order, to a project that may hold layers of the user.
The place of a layer therefore depends on what it is, never on when it was
added (:data:`ORDER`, from top to bottom):

* *Télépilote FR – Flight*, what is prepared: flight zones, offline area,
  flight log, weather;
* *Télépilote FR – Data*, what is to be read (vectors, transparent maps), by
  theme;
* the layers of the user;
* *Télépilote FR – Background*, what covers the whole map, at the bottom of
  the tree: downloaded models, relief, base maps.

One base map is shown at a time, and one AROME map: on top of each other,
they cannot be read (:data:`EXCLUSIVE`, an option of the groups of QGIS that
the user can switch off).

The group of FlyPath is not ours: FlyPath puts it back at the top of the tree
each time it draws a mission, so ours only take care to come after it.

The groups are recognised by a custom property (:func:`key_of`), wherever the
user moved them and whatever they are now called; one that exists is used
where it is. Nothing is moved when a layer is added: only new groups and
layers are given a place. :func:`tidy`, asked by the user, puts everything of
the plugin back in this order.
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

#: Custom property holding the catalogue identifier of a layer.
LAYER_ID_PROPERTY = "telepilote_fr/layer_id"

#: Name of the group of the data before 0.4.0. It had no property before
#: 0.3.1 and is then known by its name.
GROUP_NAME = "Télépilote FR"

#: Groups and layers of the plugin.
FLYPATH = "flypath"
FLIGHTS = "flights"
ZONES = "zones"
OFFLINE_AREA = "offline_area"
FLIGHT_LOG = "flight_log"
WEATHER = "weather"
AROME = "arome"
DATA = "data"
GROUND = "ground"
MODELS = "models"

#: Themes of the catalogue whose layers cover the map: they go to the bottom.
GROUND_THEMES = ("relief", "base")
DATA_THEMES = tuple(t for t in catalog.GROUP_ORDER if t not in GROUND_THEMES)

#: From the top of the tree to the bottom, each group before its content.
ORDER = (
    FLYPATH,
    FLIGHTS,
    ZONES,
    OFFLINE_AREA,
    FLIGHT_LOG,
    WEATHER,
    AROME,
    DATA,
    *DATA_THEMES,
    GROUND,
    MODELS,
    *GROUND_THEMES,
)

#: The group each group is made in (the others: the root of the tree).
_PARENTS = {
    **dict.fromkeys((ZONES, OFFLINE_AREA, FLIGHT_LOG, WEATHER), FLIGHTS),
    AROME: WEATHER,
    MODELS: GROUND,
    **dict.fromkeys(DATA_THEMES, DATA),
    **dict.fromkeys(GROUND_THEMES, GROUND),
}

#: Groups showing one of their layers at a time.
EXCLUSIVE = (AROME, "base")

#: Properties of the groups that have one of their own.
_OWN_PROPERTIES = {
    "flypath_group": FLYPATH,
    "telepilote_fr_flight_zones": ZONES,
    "telepilote_fr_weather": WEATHER,
}

#: Properties of the layers that have a place of their own.
_LAYER_PROPERTIES = {
    "telepilote_fr_offline_area": OFFLINE_AREA,
    "telepilote_fr_flight_log": FLIGHT_LOG,
}

#: Properties of the layers that go in a group, and this group.
_HOMES = {
    "telepilote_fr_flight_zones": ZONES,
    "telepilote_fr_wind_map": WEATHER,
    "telepilote_fr_weather_map": AROME,
}

#: Names of the group of the downloaded models before 0.3.1.
_OLD_MODELS_NAMES = (
    "Télépilote FR – elevation models",
    "Télépilote FR – modèles d'altitude",
)


def _title(key: str) -> str:
    """Name of a new group."""
    if key in catalog.GROUP_ORDER:
        title = dict(catalog.THEMES)[key]
        return QCoreApplication.translate(catalog.CONTEXT, title)
    return {
        ZONES: QCoreApplication.translate("ZoneMap", "Flight zones"),
        WEATHER: QCoreApplication.translate("WindMap", "Weather"),
        AROME: QCoreApplication.translate("LayerTree", "AROME maps"),
        FLIGHTS: QCoreApplication.translate("LayerTree", "Télépilote FR – Flight"),
        DATA: QCoreApplication.translate("LayerTree", "Télépilote FR – Data"),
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


def group(project, key: str, content: str = ""):
    """The group ``key`` of the project, made in its place if there is none.

    :param content: what it is made for: in a project of an earlier version,
        whose groups are at the root, a new *Flight* group made for the
        weather goes below the flight zones.
    """
    found = find(project, key)
    if found is not None:
        return found
    root = project.layerTreeRoot()
    content = content or key
    parent = group(project, _PARENTS[key], content) if key in _PARENTS else root
    made = parent.insertGroup(
        _place(parent, key if key == GROUND else content, root), _title(key)
    )
    if key in catalog.GROUP_ORDER:
        made.setCustomProperty(THEME_PROPERTY, key)
    elif key in _OWN_PROPERTIES.values():
        name = next(n for n, k in _OWN_PROPERTIES.items() if k == key)
        made.setCustomProperty(name, True)
    else:
        made.setCustomProperty(GROUP_PROPERTY, key)
    if key in EXCLUSIVE:
        made.setIsMutuallyExclusive(True)
    if key in DATA_THEMES:
        # Up to six themes and their legends: folded, the tree stays short.
        made.setExpanded(False)
    return made


def insert_layer(project, layer, key: str):
    """Put a layer that has a place of its own (already in the project, not
    in the tree) there; its node."""
    parent = group(project, _PARENTS[key], key)
    return parent.insertLayer(_place(parent, key, project.layerTreeRoot()), layer)


def show(project, layer) -> None:
    """Tick a layer asked for: in a group showing one layer at a time, it takes
    the place of the one shown."""
    node = project.layerTreeRoot().findLayer(layer.id())
    if node is not None:
        node.setItemVisibilityChecked(True)


def drop_empty(project, *keys: str) -> None:
    """Remove these groups of the plugin when they hold nothing any more."""
    for key in keys:
        found = find(project, key)
        if found is not None and not found.children():
            found.parent().removeChildNode(found)


def layer_position(group, layer_id: str) -> int:
    """Where to insert the layer ``layer_id`` of the catalogue in the group of
    its theme, in the draw order.

    Layers of the sub-group that are not from the catalogue (added there by
    the user) count as "above everything": they keep their place on top.
    """
    order = catalog.draw_order(list(catalog.BY_ID))
    rank = order.index(layer_id)
    position = 0
    for index, child in enumerate(group.children()):
        layer = getattr(child, "layer", lambda: None)()
        other = layer.customProperty(LAYER_ID_PROPERTY) if layer is not None else None
        if other in catalog.BY_ID and order.index(other) > rank:
            break
        position = index + 1
    return position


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


# ----------------------------------------------------------------------
# Tidying a project up
# ----------------------------------------------------------------------
def tidy(project) -> bool:
    """Put the groups and the layers of the plugin back in the order of this
    module: those of a project made by an earlier version, moved by the user,
    or in two groups of the same kind. The layers of the user keep their
    place, or stay in the group of the plugin where they were put; the names
    given to the groups, the styles and the ticks are kept.

    :return: False when everything was already in its place.

    A node of the tree cannot be moved: a copy is inserted, then the node is
    removed (QGIS keeps the layer, found in the tree again). So no node is
    kept from one step to the next: each one looks for what it needs.
    """
    before = _outline(project)
    for key in ORDER:
        if key != FLYPATH:
            _merge(project, key)
    _bring_layers_home(project)
    for key in ORDER:
        if key in _PARENTS and _node(project, key) is not None:
            group(project, _PARENTS[key], key)
    for key in ORDER:
        if key in _PARENTS:
            _bring_group_home(project, key)
    for key in (FLIGHTS, WEATHER, DATA, GROUND):
        _sort(find(project, key))
    drop_empty(project, ZONES, AROME, WEATHER, *catalog.GROUP_ORDER, MODELS)
    drop_empty(project, FLIGHTS, DATA, GROUND)
    _sort_root(project)
    for key in (DATA, MODELS):
        found = find(project, key)
        if found is not None and found.name() in (GROUP_NAME, *_OLD_MODELS_NAMES):
            found.setCustomProperty(GROUP_PROPERTY, key)
            found.setName(_title(key))
    for key in EXCLUSIVE:
        found = find(project, key)
        if found is not None and not found.isMutuallyExclusive():
            shown = [
                index
                for index, node in enumerate(found.children())
                if node.itemVisibilityChecked()
            ]
            found.setIsMutuallyExclusive(True, shown[0] if shown else -1)
    return _outline(project) != before


def _outline(project) -> list:
    """The tree as text, to compare it."""
    return [
        (
            node.parent().name(),
            node.name(),
            key_of(node),
            isinstance(node, QgsLayerTreeGroup) and node.isMutuallyExclusive(),
        )
        for node in walk(project.layerTreeRoot())
    ]


def _node(project, key: str):
    """The group or the layer ``key`` in the tree, or None."""
    root = project.layerTreeRoot()
    return next((node for node in walk(root) if key_of(node) == key), None)


def _move(node, parent, position: int):
    """Move ``node`` before the child ``position`` of ``parent``; its copy."""
    copy = node.clone()
    parent.insertChildNode(position, copy)
    node.parent().removeChildNode(node)
    return copy


def _merge(project, key: str) -> None:
    """One group ``key``: the content of the others goes into the first."""
    while True:
        same = [
            node
            for node in walk(project.layerTreeRoot())
            if isinstance(node, QgsLayerTreeGroup) and key_of(node) == key
        ]
        if len(same) < 2:
            return
        first, other = same[0], same[1]
        while other.children():
            _move(other.children()[0], first, len(first.children()))
        other.parent().removeChildNode(other)


def _home_of(layer) -> str:
    """The group a layer of the plugin goes in, "" for any other layer."""
    layer_id = layer.customProperty(LAYER_ID_PROPERTY)
    if layer_id in catalog.BY_ID:
        return catalog.BY_ID[layer_id].theme
    return next((k for p, k in _HOMES.items() if layer.customProperty(p)), "")


def _bring_layers_home(project) -> None:
    root = project.layerTreeRoot()
    strays = {}
    for node in root.findLayers():
        home = _home_of(node.layer()) if node.layer() is not None else ""
        if home and key_of(node.parent()) != home:
            strays[node.layerId()] = home
    for layer_id, home in strays.items():
        target = group(project, home)
        node = root.findLayer(layer_id)
        catalogue_id = node.layer().customProperty(LAYER_ID_PROPERTY)
        if catalogue_id in catalog.BY_ID:
            position = layer_position(target, catalogue_id)
        else:  # the arrows above the maps, the others as they come
            position = 0 if home == WEATHER else len(target.children())
        _move(node, target, position)


def _bring_group_home(project, key: str) -> None:
    node = _node(project, key)
    if node is None or key_of(node.parent()) == _PARENTS[key]:
        return
    parent = find(project, _PARENTS[key])
    _move(node, parent, len(parent.children()))


def _sort(parent) -> None:
    """The content of a group of the plugin in the order of this module, what
    the user added there on top."""
    if parent is None:
        return
    keys = [key_of(node) for node in parent.children()]
    wanted = sorted(
        range(len(keys)), key=lambda i: ORDER.index(keys[i]) if keys[i] else -1
    )
    if wanted == list(range(len(keys))):
        return
    nodes = parent.children()
    for index in wanted:
        _move(nodes[index], parent, len(parent.children()))


def _sort_root(project) -> None:
    """The three groups at the root of the tree, around the layers of the
    user."""
    root = project.layerTreeRoot()
    top = 0
    for key in (FLYPATH, FLIGHTS, DATA):
        node = find(project, key)
        if node is None:
            continue
        if key != FLYPATH and (
            node.parent() != root or root.children().index(node) != top
        ):
            _move(node, root, top)
        # Looked for again: taking a node away from above moves the others.
        keys = [key_of(child) for child in root.children()]
        top = keys.index(key) + 1 if key in keys else top
    ground = find(project, GROUND)
    if ground is None:
        return
    children = root.children()
    if ground.parent() != root or not all(
        map(_is_base_map, children[children.index(ground) + 1 :])
    ):
        _move(ground, root, _place(root, GROUND, root))
