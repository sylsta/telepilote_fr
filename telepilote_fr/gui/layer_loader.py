# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Adding the layers of the catalogue to the QGIS project.

The layers go into the group *Télépilote FR*, at the top of the layer
tree, in one sub-group per theme (*Regulation*, *Obstacles and
buildings*, *Geodesy and RTK*, *Cadastre*, *Relief*, *Base maps*, in that
order from the top: :data:`telepilote_fr.core.layer_catalog.GROUP_ORDER`),
and inside a sub-group in a fixed order (vectors above images). Sub-groups
are created when their first layer is added. Each sub-group carries a
custom property ``telepilote_fr/theme``, so that it is found again even if
the user renamed it. Each layer carries:

* a custom property ``telepilote_fr/layer_id`` with its catalogue
  identifier, so that a layer already in the project is recognised (and
  not added twice), whatever the user renamed it to;
* its source, licence and description in its metadata (*Layer
  Properties > Metadata*), and the scale from which it is drawn for the
  heavy WFS layers;
* the style of its catalogue entry (gui/layer_styles.py).

The layers are created by :func:`make_layer`; the tests give their own
factory, so that they never depend on the network.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsLayerMetadata,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication

from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.core import sia
from telepilote_fr.gui.layer_styles import apply_style

#: Name of the group of the layer tree (not translated: it names the plugin).
GROUP_NAME = "Télépilote FR"

#: Custom property holding the catalogue identifier of a layer.
LAYER_ID_PROPERTY = "telepilote_fr/layer_id"

#: CRS given to an empty project when layers are added: RGF93 v1 /
#: Lambert-93, the official projection of metropolitan France.
FRANCE_CRS = "EPSG:2154"

#: Extent of metropolitan France (Corsica included) in Lambert-93, with a
#: small margin: what the map shows when layers go into an empty project.
FRANCE_EXTENT = (99_000.0, 6_040_000.0, 1_243_000.0, 7_111_000.0)

#: Custom property holding the theme key of a sub-group.
THEME_PROPERTY = "telepilote_fr/theme"


def title_of(source: catalog.LayerSource) -> str:
    """Translated title of a catalogue entry."""
    return QCoreApplication.translate(catalog.CONTEXT, source.title)


@dataclass
class AddReport:
    """What :func:`add_layers` did.

    :ivar added: titles of the layers added.
    :ivar present: titles of the layers already in the project.
    :ivar failed: ``(title, reason)`` of the layers that could not be added.
    :ivar sia_status: status of the UAS zones dataset used
        (:data:`telepilote_fr.core.sia.CURRENT`...), "" if not added.
    :ivar sia_missing: the UAS zones were asked for but none is imported.
    :ivar framed_france: the project was empty: it was set to Lambert-93
        and the map should show metropolitan France (see frame_france).
    """

    added: list[str] = field(default_factory=list)
    present: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    sia_status: str = ""
    sia_missing: bool = False
    framed_france: bool = False


def layer_ids_in(project) -> dict[str, object]:
    """``{catalogue id: layer}`` of the catalogue layers in ``project``."""
    found = {}
    for layer in project.mapLayers().values():
        layer_id = layer.customProperty(LAYER_ID_PROPERTY)
        if layer_id:
            found[str(layer_id)] = layer
    return found


def make_layer(source: catalog.LayerSource, sia_folder: Path):
    """Create the QGIS layer of ``source`` (not added to any project).

    :return: ``(layer, dataset date)``; the date is only set for the UAS
        zones, ``None`` otherwise. The layer may be invalid (service down,
        layer renamed): the caller checks ``isValid()``.
    """
    if source.kind == catalog.SIA:
        best = sia.best_file(sia_folder)
        if best is None:
            return None, None
        effective, path = best
        name = f"{title_of(source)} – {effective.isoformat()}"
        return QgsVectorLayer(str(path), name, "ogr"), effective
    uri, provider = catalog.qgis_uri(source)
    # Vector data: the WFS provider, or OGR for the WFS feature types
    # downloaded whole as GeoJSON (see LayerSource.geometry_type).
    if provider in ("WFS", "ogr"):
        return QgsVectorLayer(uri, title_of(source), provider), None
    return QgsRasterLayer(uri, title_of(source), provider), None


def _describe(layer, source: catalog.LayerSource) -> None:
    """Source, licence and description in the layer metadata."""
    metadata = QgsLayerMetadata(layer.metadata())
    metadata.setTitle(title_of(source))
    metadata.setAbstract(
        QCoreApplication.translate(catalog.CONTEXT, source.description)
    )
    metadata.setRights([source.attribution])
    metadata.setLicenses([QCoreApplication.translate(catalog.CONTEXT, source.licence)])
    layer.setMetadata(metadata)


def _prepare(layer, source: catalog.LayerSource) -> None:
    """Style, opacity, visibility scale, metadata and identifier."""
    layer.setCustomProperty(LAYER_ID_PROPERTY, source.id)
    if not source.legend:
        # No legend object at all: the layer tree then shows neither an
        # expand arrow nor QGIS's "no legend available" box.
        layer.setLegend(None)
    if source.vector_style:
        apply_style(layer, source.vector_style)
    if source.opacity < 1:
        layer.setOpacity(source.opacity)
    if source.min_scale:
        # QGIS: the "minimum" scale is the most zoomed-out one (largest
        # denominator); 0 as maximum means no limit when zooming in.
        layer.setScaleBasedVisibility(True)
        layer.setMinimumScale(source.min_scale)
        layer.setMaximumScale(0)
    _describe(layer, source)


def _group(project):
    """The *Télépilote FR* group, created at the top of the tree if needed."""
    root = project.layerTreeRoot()
    group = root.findGroup(GROUP_NAME)
    if group is None:
        group = root.insertGroup(0, GROUP_NAME)
    return group


def _theme_title(theme: str) -> str:
    """Translated title of a theme key."""
    title = dict(catalog.THEMES)[theme]
    return QCoreApplication.translate(catalog.CONTEXT, title)


def _theme_group(group, theme: str):
    """The sub-group of ``theme`` in ``group``, created in its place.

    Sub-groups are ordered by :data:`GROUP_ORDER`; anything else the user
    put in the group (layers, groups of their own) keeps its place on top.
    """
    for child in group.children():
        if child.customProperty(THEME_PROPERTY) == theme:
            return child
    rank = catalog.GROUP_ORDER.index(theme)
    position = 0
    for index, child in enumerate(group.children()):
        other = child.customProperty(THEME_PROPERTY)
        if other in catalog.GROUP_ORDER and catalog.GROUP_ORDER.index(other) > rank:
            break
        position = index + 1
    subgroup = group.insertGroup(position, _theme_title(theme))
    subgroup.setCustomProperty(THEME_PROPERTY, theme)
    return subgroup


def _position(group, layer_id: str) -> int:
    """Where to insert ``layer_id`` in its sub-group, in the draw order.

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


def add_layers(ids, project=None, sia_folder: Path | None = None, factory=None):
    """Add the catalogue layers ``ids`` to ``project``.

    :param ids: catalogue identifiers, in any order.
    :param project: the project (the current one by default).
    :param sia_folder: folder of the imported UAS zones.
    :param factory: ``factory(source, sia_folder) -> (layer, date)``,
        :func:`make_layer` by default (the tests give their own).
    :return: an :class:`AddReport`.
    """
    project = project or QgsProject.instance()
    factory = factory or make_layer
    report = AddReport()
    # An empty project gets the French projection once layers are added
    # (QGIS would otherwise take the CRS of the first layer, Web Mercator).
    was_empty = not project.mapLayers()
    present = layer_ids_in(project)
    group = None
    for layer_id in catalog.draw_order(ids):
        source = catalog.BY_ID[layer_id]
        if layer_id in present:
            report.present.append(title_of(source))
            continue
        layer, effective = factory(source, sia_folder)
        if layer is None:
            if source.kind == catalog.SIA:
                report.sia_missing = True
            continue
        if not layer.isValid():
            error = layer.error().summary() if hasattr(layer, "error") else ""
            report.failed.append(
                (
                    title_of(source),
                    error
                    or QCoreApplication.translate(
                        "LayerLoader", "the service did not answer"
                    ),
                )
            )
            continue
        _prepare(layer, source)
        if effective is not None:
            report.sia_status = sia.status(effective, date.today())
        project.addMapLayer(layer, False)
        group = group or _group(project)
        subgroup = _theme_group(group, source.theme)
        node = subgroup.insertLayer(_position(subgroup, layer_id), layer)
        if source.kind in (catalog.WMTS, catalog.WMS):
            # The legend of an image layer is a large picture from the
            # service: folded by default, unfolded with the arrow when
            # needed. Vector legends (a few categories) stay unfolded.
            node.setExpanded(False)
        report.added.append(title_of(source))
    if was_empty and report.added:
        project.setCrs(QgsCoordinateReferenceSystem(FRANCE_CRS))
        report.framed_france = True
    return report


def france_extent() -> QgsRectangle:
    """Metropolitan France in Lambert-93 (:data:`FRANCE_EXTENT`)."""
    return QgsRectangle(*FRANCE_EXTENT)


def frame_france(canvas) -> None:
    """Show metropolitan France, in Lambert-93, on ``canvas``.

    The CRS is also set on the canvas: it follows the project, but only
    once QGIS has processed the change, which may come after this call.
    """
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem(FRANCE_CRS))
    canvas.setExtent(france_extent())
    canvas.refresh()


def replace_sia_source(project, path: Path, effective: date) -> bool:
    """Point the UAS zones layer of ``project`` to a newly imported file.

    :return: True if the project had such a layer.
    """
    layer = layer_ids_in(project or QgsProject.instance()).get("sia_uas_zones")
    if layer is None:
        return False
    source = catalog.BY_ID["sia_uas_zones"]
    layer.setDataSource(
        str(path), f"{title_of(source)} – {effective.isoformat()}", "ogr"
    )
    apply_style(layer, source.vector_style)
    layer.triggerRepaint()
    return True
