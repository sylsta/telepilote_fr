# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Adding the layers of the catalogue to the QGIS project.

The layers go into one sub-group per theme (*Regulation*, *Obstacles and
buildings*… :data:`Telepilot_FR.core.layer_catalog.GROUP_ORDER`), made with
its first layer: the data near the top of the layer tree, the relief and the
base maps at its bottom (gui/layer_tree.py). Inside a sub-group, they are in a
fixed order (vectors above images). Each layer carries:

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

import contextlib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from qgis.core import (
    QgsAbstractMetadataBase,
    QgsCoordinateReferenceSystem,
    QgsLayerMetadata,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import sia
from Telepilot_FR.gui import layer_tree
from Telepilot_FR.gui.layer_styles import (
    apply_labels,
    apply_style,
    set_range_min_scale,
    unfold_range_legend,
)
from Telepilot_FR.gui.layer_tree import LAYER_ID_PROPERTY
from Telepilot_FR.toolbelt import preferences

#: CRS given to an empty project when layers are added: RGF93 v1 /
#: Lambert-93, the official projection of metropolitan France.
FRANCE_CRS = "EPSG:2154"

#: Extent of metropolitan France (Corsica included) in Lambert-93, with a
#: small margin: what the map shows when layers go into an empty project.
FRANCE_EXTENT = (99_000.0, 6_040_000.0, 1_243_000.0, 7_111_000.0)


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
        (:data:`Telepilot_FR.core.sia.CURRENT`...), "" if not added.
    :ivar sia_missing: the UAS zones were asked for but none is imported.
    :ivar framed_france: the project was empty: before any layer was
        added, it was set to Lambert-93 and the map to metropolitan France
        (see :func:`frame_france`).
    """

    added: list[str] = field(default_factory=list)
    present: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    sia_status: str = ""
    sia_missing: bool = False
    framed_france: bool = False


def error_text(layer) -> str:
    """Why ``layer`` is not valid, as QGIS says it; empty when it does not.

    ``QgsError.summary()`` reads the first message without looking whether
    there is one: on an empty error it crashes QGIS itself (3.34, vector
    layers whose service does not answer). So ``isEmpty()`` comes first.
    """
    error = layer.error() if hasattr(layer, "error") else None
    return "" if error is None or error.isEmpty() else error.summary()


def find_by_property(project, key: str, value=None):
    """The first layer of ``project`` whose custom property ``key`` is set
    (``value`` None) or equals ``value``; None if there is none.

    The layers the plugin makes itself (wind map, flight log, flight
    zones…) carry such a property, so they are found again in a project
    saved and opened later, and updated instead of added twice.
    """
    for layer in project.mapLayers().values():
        found = layer.customProperty(key)
        if found if value is None else found == value:
            return layer
    return None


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
        layer = QgsVectorLayer(uri, title_of(source), provider)
        if source.subset:
            # Turned into an OGC filter by the WFS provider: only these
            # objects are asked from the service (also offline).
            layer.setSubsetString(source.subset)
        return layer, None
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
    url = catalog.info_url(source)
    if url:
        # Shown in the layer properties (Metadata, Links), next to the
        # licence; the same page as the info icon of the layer tree.
        metadata.setLinks(
            [
                QgsAbstractMetadataBase.Link(
                    QCoreApplication.translate("LayerLoader", "Page of the source"),
                    "WWW:LINK",
                    url,
                )
            ]
        )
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
    if source.vector_style == catalog.STYLE_RTK_BASE:
        # The range circles of the bases, drawn from the scale of the
        # settings (a rule of the style, not the whole layer).
        set_range_min_scale(layer, preferences.range_min_scale())
    if source.label_field:
        apply_labels(layer, source.label_field, source.vector_style)
    if source.opacity < 1:
        layer.setOpacity(source.opacity)
    min_scale = min_scale_of(source)
    if min_scale:
        # QGIS: the "minimum" scale is the most zoomed-out one (largest
        # denominator); 0 as maximum means no limit when zooming in.
        layer.setScaleBasedVisibility(True)
        layer.setMinimumScale(min_scale)
        layer.setMaximumScale(0)
    _describe(layer, source)


class _FirstLayerSetupPause:
    """Keep QGIS from setting up the map for the first layers itself.

    When the first layers go into an empty project, the bridge between the
    layer tree and the map canvas of QGIS (``QgsLayerTreeMapCanvasBridge``,
    ``iface.layerTreeCanvasBridge()``) gives the project the CRS of the
    first layer (Web Mercator or WGS 84 here) and zooms on the extent of
    all the layers (the whole world for the tiled layers). It does so a
    moment later, once the layer tree has changed (queued call). Télépilote
    FR frames France in Lambert-93 *before* adding its layers, so that the
    online services are asked for France straight away: that automatic
    setup would undo it.

    The automatic setup is switched off while the layers are added and
    switched on again as soon as the bridge has put them on the canvas
    (its ``canvasLayersChanged`` signal), so that it still works for the
    next empty project. If no layer was added, :meth:`resume` switches it
    on again at once.
    """

    def __init__(self, bridge):
        self._bridge = None
        self._slot = None
        if bridge is None or not bridge.autoSetupOnFirstLayer():
            return  # nothing to pause (no bridge in the tests, or already off)
        self._bridge = bridge
        bridge.setAutoSetupOnFirstLayer(False)
        # A plain function, not the bound method self.resume: PyQt only
        # keeps a weak reference to the object of a bound method that is
        # not a QObject, so the connection would vanish with this object
        # (a local variable of add_layers) before the bridge's queued
        # update, and the setup would stay off for good. The function is
        # kept by the connection itself, and keeps this object alive.
        self._slot = lambda *_args: self.resume()
        bridge.canvasLayersChanged.connect(self._slot)

    def resume(self) -> None:
        """Switch the automatic setup on again (once)."""
        if self._bridge is None:
            return
        bridge, self._bridge = self._bridge, None
        slot, self._slot = self._slot, None
        # Already disconnected (TypeError) or bridge gone with QGIS closing
        # (RuntimeError): nothing to undo.
        with contextlib.suppress(TypeError, RuntimeError):
            bridge.canvasLayersChanged.disconnect(slot)
        with contextlib.suppress(RuntimeError):
            bridge.setAutoSetupOnFirstLayer(True)


def add_layers(
    ids,
    project=None,
    sia_folder: Path | None = None,
    factory=None,
    canvas=None,
    bridge=None,
    crs_id: str = FRANCE_CRS,
):
    """Add the catalogue layers ``ids`` to ``project``.

    When the project has no layer yet, it is first set to Lambert-93 and
    ``canvas`` to metropolitan France, *before* the layers are added: the
    online layers are then asked for France from the start, not for the
    whole world, and QGIS's own setup for the first layers is paused
    (:class:`_FirstLayerSetupPause`).

    :param ids: catalogue identifiers, in any order.
    :param project: the project (the current one by default).
    :param sia_folder: folder of the imported UAS zones.
    :param factory: ``factory(source, sia_folder) -> (layer, date)``,
        :func:`make_layer` by default (the tests give their own).
    :param canvas: the map canvas to frame on France (None: not framed).
    :param bridge: ``iface.layerTreeCanvasBridge()`` (None in the tests
        without one).
    :param crs_id: CRS of an empty project. Another one than Lambert-93 is for
        a place overseas: the caller frames the map, not on France.
    :return: an :class:`AddReport`.
    """
    project = project or QgsProject.instance()
    factory = factory or make_layer
    report = AddReport()
    present = layer_ids_in(project)
    pause = None
    if not project.mapLayers():
        # Empty project: French projection and view first (QGIS would
        # otherwise take the CRS of the first layer, Web Mercator, and show
        # the whole world).
        pause = _FirstLayerSetupPause(bridge)
        crs = QgsCoordinateReferenceSystem(crs_id)
        project.setCrs(crs)
        report.framed_france = crs_id == FRANCE_CRS
        if canvas is not None and report.framed_france:
            frame_france(canvas)
        elif canvas is not None:
            canvas.setDestinationCrs(crs)  # without waiting for the project
    base_map = None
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
            error = error_text(layer)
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
        _place(project, layer, source)
        report.added.append(title_of(source))
        if source.theme in layer_tree.EXCLUSIVE and base_map is None:
            base_map = layer
    if base_map is not None:
        # The base map just asked for, rather than the one shown until now.
        layer_tree.show(project, base_map)
    if pause is not None and not report.added:
        # Nothing reached the layer tree: the bridge will not update the
        # canvas, so its automatic setup is switched on again now.
        pause.resume()
    return report


def _place(project, layer, source: catalog.LayerSource):
    """Put a layer of the catalogue in the project, in its place of the tree;
    its node."""
    project.addMapLayer(layer, False)
    subgroup = layer_tree.group(project, source.theme)
    node = subgroup.insertLayer(layer_tree.layer_position(subgroup, source.id), layer)
    if source.kind in (catalog.WMTS, catalog.WMS, catalog.XYZ):
        # The legend of an image layer is a large picture from the
        # service: folded by default, unfolded with the arrow when
        # needed. Vector legends (a few categories) stay unfolded.
        node.setExpanded(False)
    if source.vector_style == catalog.STYLE_RTK_BASE:
        unfold_range_legend(node)
    return node


def take_layer(project, layer_id: str):
    """Remove a catalogue layer from the project without destroying it, and
    its group when nothing is left in it.

    :return: ``(layer, was it ticked in the tree)``, for :func:`put_layer`;
        ``(None, False)`` if the project does not hold it. The layer now
        belongs to the caller.
    """
    layer = layer_ids_in(project).get(layer_id)
    if layer is None:
        return None, False
    node = project.layerTreeRoot().findLayer(layer.id())
    shown = node is not None and node.itemVisibilityChecked()
    layer = project.takeMapLayer(layer)
    theme = catalog.BY_ID[layer_id].theme
    layer_tree.drop_empty(project, theme)
    layer_tree.drop_empty(
        project,
        layer_tree.GROUND if theme in layer_tree.GROUND_THEMES else layer_tree.DATA,
    )
    if shown and theme in layer_tree.EXCLUSIVE:
        # Another base map of the project, rather than an empty map.
        left = [s for s in catalog.CATALOG if s.theme == theme]
        present = layer_ids_in(project)
        other = next((present[s.id] for s in left if s.id in present), None)
        if other is not None:
            layer_tree.show(project, other)
    return layer, shown


def put_layer(project, layer, shown: bool) -> None:
    """Put back a layer taken by :func:`take_layer`, as it was."""
    source = catalog.BY_ID[str(layer.customProperty(LAYER_ID_PROPERTY))]
    node = _place(project, layer, source)
    node.setItemVisibilityChecked(shown)


def prepare_empty_project(project, crs_id: str, canvas=None, bridge=None) -> bool:
    """Give a project with no layer yet the CRS ``crs_id``, in metres, before
    the first layers of the plugin go into it.

    QGIS would otherwise give it the CRS of those layers: data stored in
    longitude and latitude (the GeoPackages of the flight zones and of the
    flight log) would then be drawn in degrees, stretched east-west (by 1.4
    at the latitude of France: the rounded corners of a 150 m perimeter look
    like ellipses). The automatic setup of the map is paused until the layers
    are on the canvas, see :class:`_FirstLayerSetupPause`; the caller frames
    the map. The layers must be added right after.

    :return: True when the project was empty and got the CRS.
    """
    if project.mapLayers():
        return False
    _FirstLayerSetupPause(bridge)  # switches itself on again
    crs = QgsCoordinateReferenceSystem(crs_id)
    project.setCrs(crs)
    if canvas is not None:
        canvas.setDestinationCrs(crs)  # without waiting for the project
    return True


def france_extent() -> QgsRectangle:
    """Metropolitan France in Lambert-93 (:data:`FRANCE_EXTENT`)."""
    return QgsRectangle(*FRANCE_EXTENT)


def frame_france(canvas) -> None:
    """Show metropolitan France, in Lambert-93, on ``canvas``.

    The CRS is also set on the canvas: it follows the project, but only
    once QGIS has processed the change, which may come after this call;
    the extent must be given in the canvas CRS, hence that order.
    """
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem(FRANCE_CRS))
    canvas.setExtent(france_extent())
    canvas.refresh()


#: Catalogue ids whose visibility scale is set in the settings, with the
#: preference that gives it.
_SCALE_PREFERENCES = {
    "contour_lines": preferences.contour_min_scale,
}


def min_scale_of(source: catalog.LayerSource) -> int:
    """Scale denominator from which ``source`` is drawn: the one of the
    settings for the layers of :data:`_SCALE_PREFERENCES`, the catalogue's
    otherwise (0: always)."""
    preference = _SCALE_PREFERENCES.get(source.id)
    return preference() if preference is not None else source.min_scale


def apply_min_scales(project=None) -> None:
    """Give the layers of the project whose scale is set in the settings
    their current scale (the settings were saved), and the range circles of
    the Centipède bases theirs."""
    layers = layer_ids_in(project or QgsProject.instance())
    set_range_min_scale(layers.get("centipede"), preferences.range_min_scale())
    for layer_id in _SCALE_PREFERENCES:
        layer = layers.get(layer_id)
        if layer is not None:
            layer.setScaleBasedVisibility(True)
            layer.setMinimumScale(min_scale_of(catalog.BY_ID[layer_id]))
            layer.triggerRepaint()


def repaint_range(project=None) -> None:
    """Redraw the range circles of the Centipède bases (new range in the
    settings): only that layer, without asking the service again."""
    layer = layer_ids_in(project or QgsProject.instance()).get("centipede")
    if layer is not None:
        layer.triggerRepaint()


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
