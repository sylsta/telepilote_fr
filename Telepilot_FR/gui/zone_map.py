# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The flight zones on the map (Zones tab, gui/zones_page.py).

* :class:`PolygonTool`: draws an outline: a click adds a vertex, a double
  click finishes (three vertices at least), a right click removes the last
  vertex, Escape gives up. The vertices are given back in WGS 84.
* :func:`show_zones`: the outlines and the take-off points of the zones in
  two layers of a group of the project, *Flight zones*, and in a third one,
  *Third-party exclusion*, the rings kept free of uninvolved persons around
  the zones that have them (:func:`exclusion_rings`: buffers of the outline
  drawn in a projection in metres, core/exclusion.py ``metric_crs``). The
  three layers read one GeoPackage (gui/map_layers.py), rewritten from the
  libraries and read-only: they stay when QGIS is closed, and can be used
  without the plugin. The layers are made once, then only their content
  changes: their style is never replaced. The zone selected is drawn with a
  thick outline, told by a layer variable (no rewrite of the file).
* :class:`OutlineEditor`: the outline of a zone put in a temporary layer
  in editing mode, for QGIS's vertex tool (snapping, undo); finishing
  reads it back, cancelling leaves the zone as it was.
* :func:`flypath_zone`: the outline and the take-off points of the FlyPath
  mission shown (its survey area, ``flypath_kind`` = ``survey``, and the
  take-off areas it computed, ``takeoff``: one point at the centre of
  each); :func:`selected_shape`: the polygon or point selected in the
  active layer; :func:`feature_shape`: an object chosen in a layer
  (:func:`zone_layers`, :func:`feature_labels`, dialog of
  gui/layer_feature_dialog.py).

Nothing of FlyPath is changed: its layers are only read.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsExpressionContextUtils,
    QgsFeature,
    QgsFeatureRequest,
    QgsGeometry,
    QgsLayerTreeLayer,
    QgsMapLayerLegendUtils,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPointXY,
    QgsProject,
    QgsRuleBasedRenderer,
    QgsTextFormat,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.gui import QgsMapTool, QgsRubberBand
from qgis.PyQt.QtCore import QCoreApplication, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor

from Telepilot_FR.core import exclusion, map_files, zone_export
from Telepilot_FR.core.zone import FlightZone, Takeoff
from Telepilot_FR.gui import layer_tree, map_layers
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui.layer_loader import find_by_property, prepare_empty_project
from Telepilot_FR.gui.layer_styles import fill_symbol, halo
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

WGS84 = "EPSG:4326"

#: Custom property of the group and layers of the flight zones.
LAYER_PROPERTY = "telepilote_fr_flight_zones"
OUTLINES, TAKEOFFS, EXCLUSION = "outlines", "takeoffs", "exclusion"

#: Layer variable of the outlines: identifier of the zone selected.
SELECTED_VARIABLE = "telepilote_selected_zone"

#: The tables of the GeoPackage, in the order the layers are put in the
#: group (the last is drawn under the others).
TABLES = {
    TAKEOFFS: map_layers.Table(
        "takeoffs",
        "Point",
        "&field=id:string(64)&field=name:string(120)&field=zone:string(120)"
        "&field=library:string(80)",
    ),
    OUTLINES: map_layers.Table(
        "outlines",
        "MultiPolygon",
        "&field=id:string(64)&field=name:string(120)&field=description:string(2000)"
        "&field=category:string(10)&field=max_height_m:double"
        "&field=library:string(80)",
    ),
    EXCLUSION: map_layers.Table(
        "exclusion",
        "MultiPolygon",
        "&field=id:string(64)&field=name:string(120)&field=library:string(80)"
        "&field=kind:string(20)&field=width_m:double&field=outer_m:double"
        "&field=rule:string(40)&field=scenario:string(20)",
    ),
}

#: Segments of a quarter circle in the buffers of the rings.
BUFFER_SEGMENTS = 12

#: Fill and outline colours of the rings, by kind (core/exclusion.py).
RING_COLOURS = {
    exclusion.INTERVENTION: "230,140,0",
    exclusion.BUFFER: "200,30,30",
    exclusion.KEEP_AWAY: "120,60,160",
    exclusion.MARGIN: "110,110,110",
}

#: Colour of the flight zones (outline and take-off points).
COLOUR = "0,120,90"


def _to_wgs84(crs, project=None) -> QgsCoordinateTransform:
    return QgsCoordinateTransform(
        crs, QgsCoordinateReferenceSystem(WGS84), project or QgsProject.instance()
    )


# ----------------------------------------------------------------------
# Drawing an outline
# ----------------------------------------------------------------------
class PolygonTool(QgsMapTool):
    """Draw a polygon on the map; ``finished(vertices)`` in WGS 84, or
    ``cancelled``."""

    finished = pyqtSignal(list)
    cancelled = pyqtSignal()

    #: What is drawn, and its distinct vertices at least.
    SHAPE = Qgis.GeometryType.Polygon
    MINIMUM = 3

    def __init__(self, canvas):
        super().__init__(canvas)
        self._canvas = canvas
        self.points: list[QgsPointXY] = []  # map coordinates
        self.band = QgsRubberBand(canvas, self.SHAPE)
        self.band.setColor(QColor(0, 120, 90, 200))
        self.band.setFillColor(QColor(0, 120, 90, 40))
        self.band.setWidth(2)
        self.setCursor(qenum(Qt, "CursorShape.CrossCursor"))

    def _redraw(self, moving: QgsPointXY | None = None) -> None:
        self.band.reset(self.SHAPE)
        for point in [*self.points, *([moving] if moving else [])]:
            self.band.addPoint(point, False)
        self.band.show()
        self.band.updatePosition()
        self.band.update()

    def canvasMoveEvent(self, event):  # noqa: N802 - Qt override
        if self.points:
            self._redraw(event.mapPoint())

    def canvasReleaseEvent(self, event):  # noqa: N802 - Qt override
        if event.button() == qenum(Qt, "MouseButton.RightButton"):
            self.remove_last()
            return
        if event.button() == qenum(Qt, "MouseButton.LeftButton"):
            self.add(event.mapPoint())

    def canvasDoubleClickEvent(self, event):  # noqa: N802 - Qt override
        # The release before the double click added the vertex already.
        self.finish()

    def keyPressEvent(self, event):  # noqa: N802 - Qt override
        if event.key() == qenum(Qt, "Key.Key_Escape"):
            self.cancel()
        elif event.key() in (
            qenum(Qt, "Key.Key_Backspace"),
            qenum(Qt, "Key.Key_Delete"),
        ):
            self.remove_last()

    def add(self, point: QgsPointXY) -> None:
        if self.points and self.points[-1] == point:
            return  # the second release of a double click
        self.points.append(QgsPointXY(point))
        self._redraw()

    def remove_last(self) -> None:
        if self.points:
            self.points.pop()
        self._redraw()

    def vertices(self) -> list[tuple[float, float]]:
        """The vertices drawn, in WGS 84."""
        transform = _to_wgs84(self._canvas.mapSettings().destinationCrs())
        found = []
        for point in self.points:
            wgs = transform.transform(point)
            found.append((round(wgs.x(), 7), round(wgs.y(), 7)))
        return found

    def finish(self) -> bool:
        """Give the shape back, if it has enough vertices."""
        vertices = self.vertices()
        if len(set(vertices)) < self.MINIMUM:
            return False
        self.reset()
        self.finished.emit(vertices)
        return True

    def cancel(self) -> None:
        self.reset()
        self.cancelled.emit()

    def reset(self) -> None:
        self.points = []
        self.band.reset(self.SHAPE)

    def deactivate(self):
        self.band.reset(self.SHAPE)
        super().deactivate()

    def remove_band(self) -> None:
        """Take the rubber band off the map (the tool is no longer used)."""
        self.band.reset(self.SHAPE)
        scene = self._canvas.scene()
        if scene is not None:
            scene.removeItem(self.band)


class LineTool(PolygonTool):
    """Draw a line on the map, as a polygon is drawn."""

    SHAPE = Qgis.GeometryType.Line
    MINIMUM = 2


# ----------------------------------------------------------------------
# The layers of the zones
# ----------------------------------------------------------------------
def find_layer(project, kind: str):
    """The layer ``kind`` (:data:`OUTLINES`, :data:`TAKEOFFS` or
    :data:`EXCLUSION`) of the flight zones in ``project``, or None."""
    return find_by_property(project, LAYER_PROPERTY, kind)


def _labeling() -> QgsVectorLayerSimpleLabeling:
    settings = QgsPalLayerSettings()
    settings.fieldName = "name"
    text = QgsTextFormat()
    text.setSize(8)
    text.setColor(QColor(0, 80, 60))
    halo(text)
    settings.setFormat(text)
    return QgsVectorLayerSimpleLabeling(settings)


def layer_name(kind: str) -> str:
    """Name of a layer in the project."""
    return {
        OUTLINES: QCoreApplication.translate("ZoneMap", "Outlines"),
        TAKEOFFS: QCoreApplication.translate("ZoneMap", "Take-off points"),
        EXCLUSION: QCoreApplication.translate("ZoneMap", "Third-party exclusion"),
    }[kind]


def _group(project):
    """The group *Flight zones*, made once (gui/layer_tree.py)."""
    return layer_tree.group(project, layer_tree.ZONES)


def _style_outlines(layer) -> None:
    root_rule = QgsRuleBasedRenderer.Rule(None)
    root_rule.appendChild(
        QgsRuleBasedRenderer.Rule(
            fill_symbol(f"{COLOUR},35", f"{COLOUR},255", "1.2"),
            0,
            0,
            f'"id" = @{SELECTED_VARIABLE}',
            QCoreApplication.translate("ZoneMap", "Zone selected"),
        )
    )
    other = QgsRuleBasedRenderer.Rule(
        fill_symbol(f"{COLOUR},15", f"{COLOUR},200", "0.5"),
        0,
        0,
        "",
        QCoreApplication.translate("ZoneMap", "Flight zone"),
    )
    other.setIsElse(True)
    root_rule.appendChild(other)
    layer.setRenderer(QgsRuleBasedRenderer(root_rule))
    layer.setLabeling(_labeling())
    layer.setLabelsEnabled(True)


def _style_takeoffs(layer) -> None:
    layer.renderer().setSymbol(
        QgsMarkerSymbol.createSimple(
            {
                "name": "star",
                "color": f"{COLOUR},230",
                "outline_color": "255,255,255,230",
                "outline_width": "0.3",
                "size": "4",
            }
        )
    )


def _style_exclusion(layer) -> None:
    root_rule = QgsRuleBasedRenderer.Rule(None)
    for kind in (
        exclusion.INTERVENTION,
        exclusion.BUFFER,
        exclusion.KEEP_AWAY,
        exclusion.MARGIN,
    ):
        colour = RING_COLOURS[kind]
        root_rule.appendChild(
            QgsRuleBasedRenderer.Rule(
                fill_symbol(f"{colour},45", f"{colour},230", "0.5"),
                0,
                0,
                f"\"kind\" = '{kind}'",
                ring_label(kind),
            )
        )
    layer.setRenderer(QgsRuleBasedRenderer(root_rule))


_STYLES = {
    OUTLINES: _style_outlines,
    TAKEOFFS: _style_takeoffs,
    EXCLUSION: _style_exclusion,
}


def ring_label(kind: str) -> str:
    """Legend text of a kind of ring."""
    return {
        exclusion.INTERVENTION: QCoreApplication.translate(
            "ZoneMap", "Intervention zone"
        ),
        exclusion.BUFFER: QCoreApplication.translate(
            "ZoneMap", "Free of uninvolved persons"
        ),
        exclusion.KEEP_AWAY: QCoreApplication.translate(
            "ZoneMap", "No residential area within it (A3)"
        ),
        exclusion.MARGIN: QCoreApplication.translate("ZoneMap", "Extra margin"),
    }.get(kind, kind)


def exclusion_rings(zone: FlightZone, project=None) -> list:
    """The rings of the perimeter of ``zone`` (core/exclusion.py Plan) as
    WGS 84 polygons: ``[(ring, distance of its outer edge, geometry)]``,
    each geometry the buffer of the outline at its outer edge minus the
    buffer at its inner edge, drawn in a projection in metres. Empty
    without outline or plan."""
    plan = zone.exclusion
    if plan is None or not zone.has_outline:
        return []
    project = project or QgsProject.instance()
    lons = [lon for lon, _lat in zone.outline]
    lats = [lat for _lon, lat in zone.outline]
    crs = QgsCoordinateReferenceSystem(
        exclusion.metric_crs(sum(lons) / len(lons), sum(lats) / len(lats))
    )
    wgs84 = QgsCoordinateReferenceSystem(WGS84)
    outline = QgsGeometry.fromPolygonXY(
        [[QgsPointXY(lon, lat) for lon, lat in zone.outline]]
    )
    outline.transform(QgsCoordinateTransform(wgs84, crs, project))
    if not outline.isGeosValid():
        outline = outline.makeValid()
    back = QgsCoordinateTransform(crs, wgs84, project)
    found, inner = [], QgsGeometry(outline)
    for ring, outer_m in plan.outer_edges():
        if ring.width_m <= 0:
            continue
        grown = outline.buffer(outer_m, BUFFER_SEGMENTS)
        part = grown.difference(inner)
        inner = grown
        part.transform(back)
        found.append((ring, outer_m, part))
    return found


def exclusion_outer(zone: FlightZone, project=None) -> list[tuple[float, float]]:
    """The outer edge of the perimeter of ``zone`` as Web Mercator vertices
    (not closed), for the search of what crosses it (core/crossing.py):
    the outline grown by the distance of the outer edge, or the outline
    itself without ring; [] without outline."""
    if not zone.has_outline:
        return []
    project = project or QgsProject.instance()
    plan = zone.exclusion
    total = plan.total_m() if plan is not None else 0.0
    lons = [lon for lon, _lat in zone.outline]
    lats = [lat for _lon, lat in zone.outline]
    crs = QgsCoordinateReferenceSystem(
        exclusion.metric_crs(sum(lons) / len(lons), sum(lats) / len(lats))
    )
    geometry = QgsGeometry.fromPolygonXY(
        [[QgsPointXY(lon, lat) for lon, lat in zone.outline]]
    )
    geometry.transform(
        QgsCoordinateTransform(QgsCoordinateReferenceSystem(WGS84), crs, project)
    )
    if not geometry.isGeosValid():
        geometry = geometry.makeValid()
    if total > 0:
        geometry = geometry.buffer(total, BUFFER_SEGMENTS)
    geometry.transform(
        QgsCoordinateTransform(crs, QgsCoordinateReferenceSystem("EPSG:3857"), project)
    )
    polygons = (
        geometry.asMultiPolygon() if geometry.isMultipart() else [geometry.asPolygon()]
    )
    polygons = [p for p in polygons if p and p[0]]
    if not polygons:
        return []
    largest = max(polygons, key=lambda p: QgsGeometry.fromPolygonXY(p).area())
    ring = [(point.x(), point.y()) for point in largest[0]]
    return ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring


class Shown(NamedTuple):
    """What :func:`show_zones` did."""

    outlines: object
    takeoffs: object
    path: Path  # the GeoPackage of the layers
    foreign: bool = False  # left as it was: from libraries not available here
    pending_save: bool = False  # to go next to the project once saved


def zone_records(zones, tokens: dict | None = None, project=None) -> dict:
    """The content of the tables: ``{table: [(geometry, attributes)]}``.

    :param tokens: ``{zone id: token of its library}`` (core/map_files.py).
    """
    tokens = tokens or {}
    records: dict = {table.name: [] for table in TABLES.values()}
    for zone in zones:
        library = tokens.get(zone.id, "")
        if zone.has_outline:
            records[TABLES[OUTLINES].name].append(
                (
                    QgsGeometry.fromPolygonXY(
                        [[QgsPointXY(lon, lat) for lon, lat in zone.outline]]
                    ),
                    {
                        "id": zone.id,
                        "name": zone.name,
                        "description": zone.description,
                        "category": zone.category,
                        "max_height_m": zone.max_height_m,
                        "library": library,
                    },
                )
            )
        for takeoff in zone.takeoffs:
            records[TABLES[TAKEOFFS].name].append(
                (
                    QgsGeometry.fromPointXY(QgsPointXY(takeoff.lon, takeoff.lat)),
                    {
                        "id": zone.id,
                        "name": takeoff.name,
                        "zone": zone.name,
                        "library": library,
                    },
                )
            )
        for ring, outer_m, geometry in exclusion_rings(zone, project):
            records[TABLES[EXCLUSION].name].append(
                (
                    geometry,
                    {
                        "id": zone.id,
                        "name": zone.name,
                        "library": library,
                        "kind": ring.kind,
                        "width_m": ring.width_m,
                        "outer_m": outer_m,
                        "rule": ring.rule,
                        "scenario": zone.exclusion.scenario,
                    },
                )
            )
    return records


def show_zones(
    zones,
    selected_id: str = "",
    project=None,
    *,
    tokens: dict | None = None,
    own=(),
    create: bool = True,
    relocate: bool = False,
    force: bool = False,
    canvas=None,
    bridge=None,
    hidden=(),
) -> Shown | None:
    """Put ``zones`` in the GeoPackage of the flight zones and show it in the
    layers of the group (made once, then updated).

    :param tokens: ``{zone id: token of its library}``; ``own``: the tokens
        of the libraries available here (core/map_files.py).
    :param create: add the layers to a project that has none (only when there
        is something to show).
    :param relocate: the location of the file was just changed in the
        settings.
    :param force: rewrite a file holding zones of other libraries.
    :param canvas: map canvas, and ``bridge``
        (``iface.layerTreeCanvasBridge()``): a project with no layer yet is
        set to a CRS in metres before the layers are added.
    :param hidden: identifiers of the zones not to draw. They stay in the
        file (a project of a team holds them all): the layers filter them.
    :return: None when the project has no layers and gets none.
    :raises map_layers.MapFileError: when the file cannot be written.
    """
    project = project or QgsProject.instance()
    layers = {kind: find_layer(project, kind) for kind in TABLES}
    # Layers of an earlier version: temporary ones, replaced.
    memory = [
        kind
        for kind, layer in layers.items()
        if layer is not None and layer.providerType() == "memory"
    ]
    had = any(layer is not None for layer in layers.values())
    records = zone_records(zones, tokens, project)
    if not had and (not create or not any(records.values())):
        return None
    for kind in memory:
        project.removeMapLayer(layers[kind].id())
        layers[kind] = None
    current = next(
        (
            found
            for found in (map_layers.layer_file(layer) for layer in layers.values())
            if found is not None
        ),
        None,
    )
    path, foreign = map_layers.put(
        project.fileName(),
        map_files.ZONES_FILE,
        list(TABLES.values()),
        records,
        own=own,
        current=current,
        relocate=relocate,
        force=force,
    )

    if not project.mapLayers():
        _prepare_project(project, records, canvas, bridge)
    group = None
    for kind, table in TABLES.items():
        layer = layers[kind]
        if layer is None:
            if kind == EXCLUSION and not records[table.name]:
                continue  # added with the first perimeter
            layer = map_layers.new_layer(path, table, layer_name(kind))
            layer.setCustomProperty(LAYER_PROPERTY, kind)
            _STYLES[kind](layer)
            project.addMapLayer(layer, False)
            group = group or _group(project)
            group.addLayer(layer)
            layers[kind] = layer
        elif not map_layers.point_to(layer, path, table):
            _STYLES[kind](layer)
        map_layers.reload(layer)
    for layer in layers.values():
        if layer is not None:
            _hide(layer, hidden)
    if layers[EXCLUSION] is not None:
        _list_present_rings(project, layers[EXCLUSION], records)
    outlines = layers[OUTLINES]
    QgsExpressionContextUtils.setLayerVariable(outlines, SELECTED_VARIABLE, selected_id)
    outlines.triggerRepaint()
    return Shown(
        outlines,
        layers[TAKEOFFS],
        path,
        foreign,
        map_files.save_needed(preferences.map_location(), project.fileName()),
    )


#: Start of the filter of a layer of the zones: another one is the user's.
_HIDDEN_FILTER = '"id" NOT IN ('


def _hide(layer, ids) -> None:
    """Filter the zones ``ids`` out of ``layer``."""
    wanted = ""
    if ids:
        quoted = ", ".join("'{}'".format(i.replace("'", "''")) for i in sorted(ids))
        wanted = f"{_HIDDEN_FILTER}{quoted})"
    current = layer.subsetString()
    if current != wanted and (wanted or current.startswith(_HIDDEN_FILTER)):
        layer.setSubsetString(wanted)
        layer.triggerRepaint()


def _list_present_rings(project, layer, records: dict) -> None:
    """In the legend of the third-party exclusion, only the kinds of ring
    that a zone has (an A3 perimeter has no intervention zone): the style is
    left as it is, only the list of the legend changes."""
    node = project.layerTreeRoot().findLayer(layer.id())
    renderer = layer.renderer()
    if node is None or not isinstance(renderer, QgsRuleBasedRenderer):
        return  # removed from the tree, or restyled by the user
    present = {a["kind"] for _g, a in records.get(TABLES[EXCLUSION].name, [])}
    items = renderer.legendSymbolItems()
    order = []
    for index, item in enumerate(items):
        rule = renderer.rootRule().findRuleByKey(item.ruleKey())
        expression = rule.filterExpression() if rule is not None else ""
        kind = next((k for k in RING_COLOURS if f"'{k}'" in expression), None)
        if kind is None or kind in present:  # a rule of the user: kept
            order.append(index)
    current = (
        QgsMapLayerLegendUtils.legendNodeOrder(node)
        if QgsMapLayerLegendUtils.hasLegendNodeOrder(node)
        else list(range(len(items)))
    )
    if order != current:
        QgsMapLayerLegendUtils.setLegendNodeOrder(node, order)
        layer.legendChanged.emit()


def _prepare_project(project, records: dict, canvas, bridge) -> None:
    """A project in metres for the first layers, around the zones."""
    for found in records.values():
        for geometry, _attributes in found:
            centre = geometry.boundingBox().center()  # WGS 84
            crs_id = exclusion.metric_crs(centre.x(), centre.y())
            prepare_empty_project(project, crs_id, canvas, bridge)
            return


# ----------------------------------------------------------------------
# Export to a file
# ----------------------------------------------------------------------
def export_items(records: dict) -> list:
    """The records of :func:`zone_records` as objects of a GeoJSON or KML
    file (core/zone_export.py)."""
    items = []
    for kind, layer in (
        (OUTLINES, zone_export.OUTLINE),
        (TAKEOFFS, zone_export.TAKEOFF),
        (EXCLUSION, zone_export.EXCLUSION),
    ):
        for geometry, attributes in records.get(TABLES[kind].name, []):
            properties = dict(attributes)
            name, colour = properties.pop("name", ""), COLOUR
            if kind == TAKEOFFS:
                name = " – ".join(p for p in (properties["zone"], name) if p)
            elif kind == EXCLUSION:
                name = f"{name} – {ring_label(properties['kind'])}"
                colour = RING_COLOURS.get(properties["kind"], COLOUR)
            items.append(
                zone_export.Item(
                    layer,
                    json.loads(geometry.asJson(7)),
                    name,
                    properties,
                    colour,
                )
            )
    return items


def export_zones(zones, path: Path, libraries: dict | None = None, project=None):
    """Write ``zones`` (outlines, take-off points, third-party exclusion) in
    the file ``path``: GeoPackage, GeoJSON or KML, by its extension.

    :param libraries: ``{zone id: name of its library}``, written as is.
    :raises OSError: when the file cannot be written.
    """
    records = zone_records(zones, libraries, project)
    path, suffix = Path(path), Path(path).suffix.lower()
    if suffix == ".gpkg":
        tables = list(TABLES.values())
        map_layers.create(path, tables)
        map_layers.write(path, tables, records)
        return
    items = export_items(records)
    title = QCoreApplication.translate("ZoneMap", "Flight zones")
    if suffix == ".kml":
        folders = {
            zone_export.OUTLINE: layer_name(OUTLINES),
            zone_export.TAKEOFF: layer_name(TAKEOFFS),
            zone_export.EXCLUSION: layer_name(EXCLUSION),
        }
        text = zone_export.to_kml(items, title, folders)
    else:
        text = zone_export.to_geojson(items)
    path.write_text(text, encoding="utf-8")


# ----------------------------------------------------------------------
# Editing an outline with QGIS's tools
# ----------------------------------------------------------------------
class OutlineEditor:
    """The outline of a zone in a temporary layer, in editing mode."""

    def __init__(self, zone: FlightZone, project=None, iface=None):
        self.project = project or QgsProject.instance()
        self.iface = iface
        self.layer = QgsVectorLayer(
            "Polygon?crs=EPSG:4326",
            QCoreApplication.translate("ZoneMap", "Outline of {}").format(zone.name),
            "memory",
        )
        feature = QgsFeature(self.layer.fields())
        feature.setGeometry(
            QgsGeometry.fromPolygonXY(
                [[QgsPointXY(lon, lat) for lon, lat in zone.outline]]
            )
        )
        self.layer.dataProvider().addFeatures([feature])
        self.project.addMapLayer(self.layer)
        self._layer_id = self.layer.id()
        self.layer.startEditing()
        if iface is not None:
            iface.setActiveLayer(self.layer)
            action = getattr(iface, "actionVertexTool", None)
            if action is not None:
                action().trigger()

    @property
    def is_lost(self) -> bool:
        """The temporary layer left the project before the end (another
        project opened, layer removed by hand): QGIS deleted it, and it can
        no longer be read."""
        return self.project.mapLayer(self._layer_id) is None

    def outline(self) -> list[tuple[float, float]]:
        """The outline as edited (the largest polygon, exterior ring)."""
        if self.is_lost:
            return []
        feature = next(self.layer.getFeatures(), None)
        if feature is None:
            return []
        return exterior_ring(feature.geometry())

    def finish(self) -> list[tuple[float, float]]:
        """Read the outline back and remove the temporary layer."""
        outline = self.outline()
        self._close()
        return outline

    def cancel(self) -> None:
        self._close()

    def _close(self) -> None:
        if self.is_lost:
            return
        if self.layer.isEditable():
            self.layer.rollBack()
        self.project.removeMapLayer(self._layer_id)


# ----------------------------------------------------------------------
# Geometries from FlyPath and from a selection
# ----------------------------------------------------------------------
def exterior_ring(geometry: QgsGeometry, transform=None) -> list[tuple[float, float]]:
    """The exterior ring of the largest polygon of ``geometry``, not
    closed, transformed by ``transform`` if given; ``[]`` if none."""
    if geometry is None or geometry.isEmpty():
        return []
    geometry = QgsGeometry(geometry)
    if transform is not None:
        geometry.transform(transform)
    if geometry.type() != Qgis.GeometryType.Polygon:
        return []
    polygons = (
        geometry.asMultiPolygon() if geometry.isMultipart() else [geometry.asPolygon()]
    )
    polygons = [p for p in polygons if p and p[0]]
    if not polygons:
        return []
    largest = max(polygons, key=lambda p: QgsGeometry.fromPolygonXY(p).area())
    ring = [(round(p.x(), 7), round(p.y(), 7)) for p in largest[0]]
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring = ring[:-1]
    return ring


def flypath_zone(project=None) -> tuple[list, list[Takeoff]] | None:
    """``(outline, take-off points)`` of the FlyPath mission shown, or None
    when FlyPath shows no survey area nor take-off area."""
    project = project or QgsProject.instance()
    group = offline_gui.flypath_group(project)
    if group is None:
        return None
    layers = {}
    for node in group.findLayers():
        if isinstance(node, QgsLayerTreeLayer) and node.layer() is not None:
            layers[node.layer().customProperty("flypath_kind")] = node.layer()
    outline: list = []
    survey = layers.get("survey")
    if survey is not None:
        transform = _to_wgs84(survey.crs(), project)
        geometries = [f.geometry() for f in survey.getFeatures()]
        if geometries:
            outline = exterior_ring(QgsGeometry.unaryUnion(geometries), transform)
    takeoffs = []
    takeoff = layers.get("takeoff")
    if takeoff is not None:
        transform = _to_wgs84(takeoff.crs(), project)
        for number, feature in enumerate(takeoff.getFeatures(), start=1):
            centre = feature.geometry().pointOnSurface()
            if centre.isEmpty():
                continue
            centre.transform(transform)
            point = centre.asPoint()
            takeoffs.append(
                Takeoff(
                    round(point.x(), 7),
                    round(point.y(), 7),
                    QCoreApplication.translate("ZoneMap", "Take-off {}").format(number),
                )
            )
    if not outline and not takeoffs:
        return None
    return outline, takeoffs


def selected_shape(layer, project=None) -> tuple[list, list[Takeoff]] | None:
    """``(outline, take-off points)`` from the first object selected in
    ``layer``: its polygon, or its point as take-off point; None if
    nothing usable is selected."""
    if layer is None or not hasattr(layer, "selectedFeatures"):
        return None
    features = layer.selectedFeatures()
    if not features:
        return None
    return feature_shape(layer, features[0], project)


def feature_shape(layer, feature, project=None) -> tuple[list, list[Takeoff]] | None:
    """``(outline, take-off points)`` of ``feature`` of ``layer``: its
    polygon (the largest part of a multi-polygon), or its point as take-off
    point; None for another geometry or none."""
    if feature is None or not feature.hasGeometry():
        return None
    transform = _to_wgs84(layer.crs(), project)
    geometry = QgsGeometry(feature.geometry())
    kind = geometry.type()
    if kind == Qgis.GeometryType.Polygon:
        outline = exterior_ring(geometry, transform)
        return (outline, []) if outline else None
    if kind == Qgis.GeometryType.Point:
        geometry.transform(transform)
        point = geometry.centroid().asPoint()
        return [], [Takeoff(round(point.x(), 7), round(point.y(), 7))]
    return None


# ----------------------------------------------------------------------
# Lines (corridors)
# ----------------------------------------------------------------------
def selected_line(project=None) -> list[tuple[float, float]] | None:
    """The line selected in the project, ``(lon, lat)`` vertices: the objects
    selected in the first line layer that has some, joined end to end (a road
    is often several objects). None when nothing is selected, ``[]`` when the
    objects do not make one line."""
    project = project or QgsProject.instance()
    for layer in project.mapLayers().values():
        if (
            not isinstance(layer, QgsVectorLayer)
            or layer.geometryType() != Qgis.GeometryType.Line
            or not layer.selectedFeatureCount()
        ):
            continue
        parts = []
        for feature in layer.selectedFeatures():
            shape = feature.geometry()
            if shape.isMultipart():
                parts += shape.asMultiPolyline()
            elif not shape.isEmpty():
                parts.append(shape.asPolyline())
        joined = QgsGeometry.fromMultiPolylineXY(parts).mergeLines()
        joined.transform(_to_wgs84(layer.crs(), project))
        lines = joined.asMultiPolyline() if joined.isMultipart() else None
        if lines is None:
            lines = [joined.asPolyline()]
        lines = [line for line in lines if len(line) > 1]
        if len(lines) != 1:
            return []
        return [(round(p.x(), 7), round(p.y(), 7)) for p in lines[0]]
    return None


def corridor_outline(line, half_width_m: float) -> list[tuple[float, float]]:
    """The band of ``half_width_m`` metres on each side of a line of
    ``(lon, lat)`` vertices, rounded at its ends: its exterior ring."""
    if len(line) < 2:
        return []
    metric = QgsCoordinateReferenceSystem(exclusion.metric_crs(*line[0]))
    project = QgsProject.instance()
    shape = QgsGeometry.fromPolylineXY([QgsPointXY(*point) for point in line])
    shape.transform(
        QgsCoordinateTransform(QgsCoordinateReferenceSystem(WGS84), metric, project)
    )
    return exterior_ring(
        shape.buffer(half_width_m, BUFFER_SEGMENTS), _to_wgs84(metric, project)
    )


# ----------------------------------------------------------------------
# An object chosen in a layer
# ----------------------------------------------------------------------
#: Objects listed at most for one layer (a cadastre may have millions):
#: beyond, select the object on the map (From the object selected).
MAX_FEATURES = 5000

#: Fields giving the name of an object, most likely first (BD TOPO, ONF,
#: INPN, Admin Express, cadastre, OpenStreetMap…).
NAME_FIELDS = (
    "name",
    "nom",
    "nom_site",
    "llib_frt",
    "nom_officiel",
    "toponyme",
    "libelle",
    "label",
    "titre",
    "title",
    "id",
    "idu",
    "fid",
)


def zone_layers(project=None) -> list:
    """The vector layers of the project whose objects can become a flight
    zone (polygons and points), by name; the layers of the flight zones
    themselves left out."""
    project = project or QgsProject.instance()
    found = []
    for layer in project.mapLayers().values():
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            continue
        if layer.customProperty(LAYER_PROPERTY):
            continue
        if layer.geometryType() in (Qgis.GeometryType.Polygon, Qgis.GeometryType.Point):
            found.append(layer)
    return sorted(found, key=lambda layer: layer.name().casefold())


def guess_name_field(layer) -> str:
    """The field most likely to hold the names of the objects ("" if the
    layer has no field)."""
    names = [field.name() for field in layer.fields()]
    by_lower = {name.lower(): name for name in names}
    for candidate in NAME_FIELDS:
        if candidate in by_lower:
            return by_lower[candidate]
    # Else the first text field, else the first one.
    for field in layer.fields():
        kind = field.typeName().lower()
        if any(word in kind for word in ("string", "text", "char")):
            return field.name()
    return names[0] if names else ""


def feature_labels(layer, field: str = "", limit: int = MAX_FEATURES):
    """``([(feature id, label), ...], total)``: the objects of ``layer``
    named by ``field`` (their identifier when empty), sorted by label, at
    most ``limit`` of them, and how many the layer has."""
    request = QgsFeatureRequest()
    index = layer.fields().indexOf(field) if field else -1
    request.setSubsetOfAttributes([index] if index >= 0 else [])
    no_geometry = _no_geometry_flag()
    if no_geometry is not None:
        request.setFlags(no_geometry)
    request.setLimit(limit)
    labels = []
    for feature in layer.getFeatures(request):
        value = feature.attribute(index) if index >= 0 else None
        text = "" if value is None or str(value) == "NULL" else str(value).strip()
        labels.append((feature.id(), text or f"#{feature.id()}"))
    # Two objects of the same name are told apart by their identifier: the
    # dialog finds the object by its text.
    texts = [text for _fid, text in labels]
    labels = [
        (fid, f"{text} (#{fid})" if texts.count(text) > 1 else text)
        for fid, text in labels
    ]
    labels.sort(key=lambda item: item[1].casefold())
    return labels, layer.featureCount()


def _no_geometry_flag():
    """The "no geometry" flag of a feature request (named differently in
    QGIS 3.34 and in later versions), or None."""
    flags = getattr(Qgis, "FeatureRequestFlag", None)
    if flags is not None and hasattr(flags, "NoGeometry"):
        return flags.NoGeometry
    return getattr(QgsFeatureRequest, "NoGeometry", None)
