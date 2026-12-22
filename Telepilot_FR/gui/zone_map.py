# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The flight zones on the map (Zones tab, gui/zones_page.py).

* :class:`PolygonTool`: draws an outline: a click adds a vertex, a double
  click finishes (three vertices at least), a right click removes the last
  vertex, Escape gives up. The vertices are given back in WGS 84.
* :func:`show_zones`: the outlines and the take-off points of the zones in
  two memory layers of a group of the project, *Flight zones* (made once,
  then their features replaced: their style is never replaced), the zone
  selected drawn with a thick outline; and in a third one, *Third-party
  exclusion*, the rings kept free of uninvolved persons around the zones
  that have them (:func:`exclusion_rings`: buffers of the outline drawn
  in a projection in metres, core/exclusion.py ``metric_crs``).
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

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureRequest,
    QgsGeometry,
    QgsLayerTreeLayer,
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

from Telepilot_FR.core import exclusion
from Telepilot_FR.core.zone import FlightZone, Takeoff
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui.layer_loader import find_by_property
from Telepilot_FR.gui.layer_styles import fill_symbol, halo
from Telepilot_FR.toolbelt.compat import qenum

WGS84 = "EPSG:4326"

#: Custom property of the group and layers of the flight zones.
LAYER_PROPERTY = "telepilote_fr_flight_zones"
OUTLINES, TAKEOFFS, EXCLUSION = "outlines", "takeoffs", "exclusion"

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

    def __init__(self, canvas):
        super().__init__(canvas)
        self._canvas = canvas
        self.points: list[QgsPointXY] = []  # map coordinates
        self.band = QgsRubberBand(canvas, Qgis.GeometryType.Polygon)
        self.band.setColor(QColor(0, 120, 90, 200))
        self.band.setFillColor(QColor(0, 120, 90, 40))
        self.band.setWidth(2)
        self.setCursor(qenum(Qt, "CursorShape.CrossCursor"))

    def _redraw(self, moving: QgsPointXY | None = None) -> None:
        self.band.reset(Qgis.GeometryType.Polygon)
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
        """Give the polygon back (three distinct vertices at least)."""
        vertices = self.vertices()
        if len(set(vertices)) < 3:
            return False
        self.reset()
        self.finished.emit(vertices)
        return True

    def cancel(self) -> None:
        self.reset()
        self.cancelled.emit()

    def reset(self) -> None:
        self.points = []
        self.band.reset(Qgis.GeometryType.Polygon)

    def deactivate(self):
        self.band.reset(Qgis.GeometryType.Polygon)
        super().deactivate()

    def remove_band(self) -> None:
        """Take the rubber band off the map (the tool is no longer used)."""
        self.band.reset(Qgis.GeometryType.Polygon)
        scene = self._canvas.scene()
        if scene is not None:
            scene.removeItem(self.band)


# ----------------------------------------------------------------------
# The layers of the zones
# ----------------------------------------------------------------------
def find_layer(project, kind: str):
    """The layer ``kind`` (:data:`OUTLINES` or :data:`TAKEOFFS`) of the
    flight zones in ``project``, or None."""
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


def _make_layers(project):
    """The group and the two layers, made once."""
    root = project.layerTreeRoot()
    group = next(
        (g for g in root.findGroups() if g.customProperty(LAYER_PROPERTY)), None
    )
    if group is None:
        group = root.insertGroup(
            0, QCoreApplication.translate("ZoneMap", "Flight zones")
        )
        group.setCustomProperty(LAYER_PROPERTY, True)
    outlines = QgsVectorLayer(
        "Polygon?crs=EPSG:4326&field=id:string(64)&field=name:string(120)"
        "&field=selected:integer",
        QCoreApplication.translate("ZoneMap", "Outlines"),
        "memory",
    )
    outlines.setCustomProperty(LAYER_PROPERTY, OUTLINES)
    root_rule = QgsRuleBasedRenderer.Rule(None)
    root_rule.appendChild(
        QgsRuleBasedRenderer.Rule(
            fill_symbol(f"{COLOUR},35", f"{COLOUR},255", "1.2"),
            0,
            0,
            '"selected" = 1',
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
    outlines.setRenderer(QgsRuleBasedRenderer(root_rule))
    outlines.setLabeling(_labeling())
    outlines.setLabelsEnabled(True)
    takeoffs = QgsVectorLayer(
        "Point?crs=EPSG:4326&field=id:string(64)&field=name:string(120)",
        QCoreApplication.translate("ZoneMap", "Take-off points"),
        "memory",
    )
    takeoffs.setCustomProperty(LAYER_PROPERTY, TAKEOFFS)
    takeoffs.renderer().setSymbol(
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
    for layer in (takeoffs, outlines):
        project.addMapLayer(layer, False)
        group.addLayer(layer)
    return outlines, takeoffs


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


def _make_exclusion_layer(project, group):
    """The layer of the rings, made once, under the outlines."""
    layer = QgsVectorLayer(
        "Polygon?crs=EPSG:4326&field=id:string(64)&field=name:string(120)"
        "&field=kind:string(20)&field=width_m:double&field=outer_m:double"
        "&field=rule:string(40)&field=scenario:string(20)",
        QCoreApplication.translate("ZoneMap", "Third-party exclusion"),
        "memory",
    )
    layer.setCustomProperty(LAYER_PROPERTY, EXCLUSION)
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
    project.addMapLayer(layer, False)
    group.addLayer(layer)  # last: drawn under the outlines
    return layer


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


def show_zones(zones, selected_id: str = "", project=None):
    """Put the outlines and take-off points of ``zones`` in the layers of
    the flight zones (made once, then updated).

    :return: ``(outlines, takeoffs)`` layers.
    """
    project = project or QgsProject.instance()
    outlines, takeoffs = find_layer(project, OUTLINES), find_layer(project, TAKEOFFS)
    if outlines is None or takeoffs is None:
        outlines, takeoffs = _make_layers(project)
    rings_layer = find_layer(project, EXCLUSION)
    if rings_layer is None:
        group = next(
            (
                g
                for g in project.layerTreeRoot().findGroups()
                if g.customProperty(LAYER_PROPERTY)
            ),
            None,
        )
        if group is not None:
            rings_layer = _make_exclusion_layer(project, group)
    polygons, points, rings = [], [], []
    for zone in zones:
        if zone.has_outline:
            feature = QgsFeature(outlines.fields())
            feature.setGeometry(
                QgsGeometry.fromPolygonXY(
                    [[QgsPointXY(lon, lat) for lon, lat in zone.outline]]
                )
            )
            feature.setAttributes([zone.id, zone.name, int(zone.id == selected_id)])
            polygons.append(feature)
        for takeoff in zone.takeoffs:
            feature = QgsFeature(takeoffs.fields())
            feature.setGeometry(
                QgsGeometry.fromPointXY(QgsPointXY(takeoff.lon, takeoff.lat))
            )
            feature.setAttributes([zone.id, takeoff.name])
            points.append(feature)
        if rings_layer is not None:
            for ring, outer_m, geometry in exclusion_rings(zone, project):
                feature = QgsFeature(rings_layer.fields())
                feature.setGeometry(geometry)
                feature.setAttributes(
                    [
                        zone.id,
                        zone.name,
                        ring.kind,
                        ring.width_m,
                        outer_m,
                        ring.rule,
                        zone.exclusion.scenario,
                    ]
                )
                rings.append(feature)
    layers = [(outlines, polygons), (takeoffs, points)]
    if rings_layer is not None:
        layers.append((rings_layer, rings))
    for layer, features in layers:
        layer.dataProvider().truncate()
        layer.dataProvider().addFeatures(features)
        layer.updateExtents()
        layer.triggerRepaint()
    return outlines, takeoffs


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
        self.layer.startEditing()
        if iface is not None:
            iface.setActiveLayer(self.layer)
            action = getattr(iface, "actionVertexTool", None)
            if action is not None:
                action().trigger()

    def outline(self) -> list[tuple[float, float]]:
        """The outline as edited (the largest polygon, exterior ring)."""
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
        if self.layer.isEditable():
            self.layer.rollBack()
        self.project.removeMapLayer(self.layer.id())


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
