# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Choose the place of the mission: a drawn rectangle, the map view, the
FlyPath mission, a flight zone, a line or a point, outlined on the map while the
widget is shown.

One row of the page::

    [Drawn rectangle ▾]  [Draw]
    [Flight zone ▾] [Vignes du Pic ▾]      the zones with an outline
    [FlyPath mission ▾] North field        the name typed in FlyPath
    [Line ▾]               [Draw]          a corridor:
    [Selected objects]  Half width [20 m]
    [Point ▾]                              gui/point_picker.py below:
    Point: 43.6108° N, 3.8767° E  [Flight zone ▾]
    [Map centre] [Pick on map] [FlyPath mission]
    Radius [500 m]                         offline areas and downloads only

The area is kept in Web Mercator (core.offline.Box), as the Offline
section does (gui/offline.py gives the helpers), and given back with a
margin (:meth:`AreaPicker.area_box`) or in Lambert-93
(:meth:`AreaPicker.box_l93`). ``changed`` is emitted whenever the area may
have changed: another choice, a new rectangle, the map moved (for the map
view). Shared by the sections of the Mission tab (gui/zone_page.py); the
outline on the map includes the margin of the section shown
(``margin_m``), the area that is really taken. For the offline section it is
a layer of the project (gui/area_layer.py), listed and unticked like any
other; a project with no layer yet only gets the outline, so that its CRS is
not chosen by it.

A flight zone (core/zone.py) gives its bounding rectangle to the sections
that take a rectangle (offline areas, downloads) and its polygon to the
checks (:meth:`AreaPicker.zone`); both are outlined.

A line (a road, a river, a hedge) is a corridor: the band on each side of it
is checked, its rectangle is given to the others, and the line itself to the
plugins that plan along it (:meth:`AreaPicker.line`).

A point (the take-off point) is checked as it is; the sections that take a
rectangle get the square of ``radius_m`` metres around it.

The name of the place (:meth:`AreaPicker.place_name`), when it has one, fills
the name of the offline areas and of the downloads (:class:`PlaceName`).

The weather is always asked at a point: :class:`PlacePoint` gives the one of
the place chosen, whatever its kind.
"""

from __future__ import annotations

import contextlib

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
)
from qgis.gui import QgsMapToolExtent, QgsRubberBand
from qgis.PyQt.QtCore import QObject, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import flypath, links, offline, verification
from Telepilot_FR.core.mission import FROM_FLYPATH, FROM_MAP
from Telepilot_FR.gui import area_layer, messages, style
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui.point_picker import PointPicker
from Telepilot_FR.gui.share import names_apart
from Telepilot_FR.toolbelt.compat import qenum
from Telepilot_FR.toolbelt.log_handler import WARNING, PlgLogger

#: Choices of the area.
EXTENT_DRAWN, EXTENT_MAP, EXTENT_FLYPATH, EXTENT_ZONE = (
    "drawn",
    "map",
    "flypath",
    "zone",
)
EXTENT_LINE, EXTENT_POINT = "line", "point"

#: Metres on each side of a line.
DEFAULT_HALF_WIDTH_M = 20
MAX_HALF_WIDTH_M = 500

#: Half side of the square taken around a point (offline areas, downloads).
DEFAULT_RADIUS_M = 500
MAX_RADIUS_M = 5_000

LAMBERT_93 = "EPSG:2154"

#: FlyPath adds its layers one after the other, then puts them in its group:
#: they are looked at once it is done.
FLYPATH_DELAY_MS = 200


class AreaPicker(QWidget):
    """Combo box of the kind of place, and what each kind needs."""

    changed = pyqtSignal()
    #: The name of the place is another one ("": it has none).
    nameChanged = pyqtSignal(str)  # noqa: N815 - Qt naming

    def __init__(
        self,
        canvas=None,
        project=None,
        colour=(0, 90, 220),
        margin_m: float = 0,
        tooltip: str = "",
        parent=None,
        label: str = "",
    ):
        """
        :param canvas: the map canvas (drawing, map view, outline).
        :param project: the project (the current one by default).
        :param colour: RGB of the outline on the map. A dashed line without
            fill, in a colour no ring of the third-party exclusion has
            (gui/zone_map.py ``RING_COLOURS``): the outline is not a layer and
            must not be taken for one.
        :param margin_m: margin added around the area on the ground (the
            default of :meth:`area_box` and :meth:`box_l93`, and outlined).
        :param tooltip: tooltip of the combo box (a generic one by default).
        :param label: text before the combo box (none by default).
        """
        super().__init__(parent)
        self.margin_m = margin_m
        self._canvas = canvas
        self._colour = colour
        self._project = project
        self._drawn_box: offline.Box | None = None
        self._line: tuple[tuple[float, float], ...] = ()  # (lon, lat)
        self._band: verification.Area | None = None  # around the line
        self._draw_tool = None
        self._line_tool = None
        self._previous_tool = None
        self._outline_wanted = False
        self._as_layer = False  # the area outlined is a layer
        self._has_layer = False  # a layer was asked for: to be removed
        self._point_alone = False  # a point is used without its square
        self._zones: list = []  # flight zones with an outline (set_zones)
        self._name = ""  # the last one given by nameChanged
        self._flypath_field = None  # FlyPath's Mission Name, followed
        self._flypath_shown = False  # FlyPath had a mission on the map
        self._flypath_box = None  # its extent when the area was last read
        # Where the drawn rectangle comes from, when it was not drawn here: a
        # mission reopened ("map" or "flypath") and the name of the latter.
        self._origin = ("", "")

        self.combo = QComboBox()
        self.combo.addItem(self.tr("Drawn rectangle"), EXTENT_DRAWN)
        self.combo.addItem(self.tr("Map view"), EXTENT_MAP)
        self.combo.addItem(self.tr("FlyPath mission"), EXTENT_FLYPATH)
        self.combo.addItem(self.tr("Flight zone"), EXTENT_ZONE)
        self.combo.addItem(self.tr("Line"), EXTENT_LINE)
        self.combo.addItem(self.tr("Point"), EXTENT_POINT)
        self.combo.setToolTip(
            tooltip
            or self.tr(
                "Drawn rectangle: drag it on the map (Draw). Map view: the whole "
                "map window. FlyPath mission: the layers of the mission shown "
                "by FlyPath."
            )
        )
        self.draw_button = QPushButton(self.tr("Draw"))
        self.zone_combo = QComboBox()
        self.zone_combo.setToolTip(
            self.tr("The flight zones with an outline (Flight zones tab)")
        )
        #: The name of the FlyPath mission: a text, there is only one.
        self.flypath_label = style.plain_label()
        self.flypath_label.setWordWrap(True)
        # A long name never widens the panel.
        self.flypath_label.setSizePolicy(
            qenum(QSizePolicy, "Policy.Ignored"), qenum(QSizePolicy, "Policy.Preferred")
        )
        row = QHBoxLayout()
        if label:
            row.addWidget(QLabel(label))
        row.addWidget(self.combo, 1)
        row.addWidget(self.zone_combo, 1)
        row.addWidget(self.flypath_label, 1)
        row.addWidget(self.draw_button)
        #: The take-off point, shown when the place is a point.
        self.points = PointPicker(self, project, canvas)
        self.radius_spin = QSpinBox()
        self.radius_spin.setRange(50, MAX_RADIUS_M)
        self.radius_spin.setSingleStep(100)
        self.radius_spin.setSuffix(" m")
        self.radius_spin.setValue(DEFAULT_RADIUS_M)
        self.radius_spin.setToolTip(
            self.tr(
                "Distance taken on each side of the point for the offline areas "
                "and the downloads; the checks and the weather use the point"
            )
        )
        self.radius_row = QWidget()
        radius_layout = QHBoxLayout(self.radius_row)
        radius_layout.setContentsMargins(0, 0, 0, 0)
        radius_layout.addWidget(QLabel(self.tr("Around the point")))
        radius_layout.addWidget(self.radius_spin, 1)
        self.line_button = QPushButton(self.tr("Selected objects"))
        self.line_button.setToolTip(
            self.tr(
                "The objects selected in a line layer (roads, rivers, hedges…), "
                "joined end to end"
            )
        )
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, MAX_HALF_WIDTH_M)
        self.width_spin.setSuffix(" m")
        self.width_spin.setValue(DEFAULT_HALF_WIDTH_M)
        self.width_spin.setToolTip(
            self.tr("Distance covered on each side of the line: this band is checked")
        )
        self.line_row = QWidget()
        line_layout = QHBoxLayout(self.line_row)
        line_layout.setContentsMargins(0, 0, 0, 0)
        line_layout.addWidget(self.line_button, 1)
        line_layout.addWidget(QLabel(self.tr("Half width")))
        line_layout.addWidget(self.width_spin)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row)
        layout.addWidget(self.line_row)
        layout.addWidget(self.points)
        layout.addWidget(self.radius_row)

        self.rubber_band = None
        self.zone_band = None
        if canvas is not None:
            self.rubber_band = QgsRubberBand(canvas, Qgis.GeometryType.Polygon)
            self.rubber_band.setStrokeColor(QColor(*colour))
            self.rubber_band.setFillColor(QColor(*colour, 0))
            self.rubber_band.setLineStyle(qenum(Qt, "PenStyle.DashLine"))
            self.rubber_band.setWidth(2)
            self.rubber_band.hide()
            # The polygon of a flight zone, inside its rectangle.
            self.zone_band = QgsRubberBand(canvas, Qgis.GeometryType.Polygon)
            self.zone_band.setStrokeColor(QColor(*colour))
            self.zone_band.setFillColor(QColor(*colour, 0))
            self.zone_band.setLineStyle(qenum(Qt, "PenStyle.DashLine"))
            self.zone_band.setWidth(2)
            self.zone_band.hide()
            # Bound method of this widget: dropped by Qt with the widget.
            canvas.extentsChanged.connect(self._canvas_moved)
            self.project().readProject.connect(self._project_read)
            self.project().cleared.connect(self._project_cleared)
            self.project().layersAdded.connect(self._layers_changed)
            self.project().layersRemoved.connect(self._layers_changed)

        self._flypath_timer = QTimer(self)
        self._flypath_timer.setSingleShot(True)
        self._flypath_timer.setInterval(FLYPATH_DELAY_MS)
        self._flypath_timer.timeout.connect(self._flypath_layers_changed)
        self.combo.currentIndexChanged.connect(lambda *_: self._choice_changed())
        self.zone_combo.currentIndexChanged.connect(lambda *_: self._area_changed())
        self.draw_button.clicked.connect(lambda: self.start_drawing())
        self.line_button.clicked.connect(lambda: self.use_selected_line())
        self.width_spin.valueChanged.connect(lambda *_: self._line_changed())
        self.points.changed.connect(lambda: self._point_changed())
        self.radius_spin.valueChanged.connect(lambda *_: self._point_changed())
        self._update_draw_button()

    def project(self):
        return self._project or QgsProject.instance()

    def choice(self) -> str:
        return self.combo.currentData()

    @property
    def is_point(self) -> bool:
        """The place chosen is a point, not an area."""
        return self.choice() == EXTENT_POINT

    def _set_choice(self, choice: str) -> None:
        """Another kind of place, without asking to draw it."""
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(self.combo.findData(choice))
        self.combo.blockSignals(False)
        self._update_draw_button()

    # ------------------------------------------------------------------
    # The area
    # ------------------------------------------------------------------
    def zone(self):
        """The flight zone chosen (core/zone.py), or the one of the take-off
        point chosen, or None."""
        if self.is_point:
            return self.points.zone()
        if self.choice() != EXTENT_ZONE:
            return None
        zone_id = self.zone_combo.currentData()
        return next((z for z in self._zones if z.id == zone_id), None)

    def zone_area(self) -> verification.Area | None:
        """The polygon of the flight zone chosen, or the band around the line
        (Web Mercator), or None (none for a point, even a take-off point of a
        zone)."""
        if self.choice() == EXTENT_LINE:
            return self._band
        zone = None if self.is_point else self.zone()
        return zone.area() if zone is not None else None

    def box(self) -> offline.Box | None:
        """The chosen area in Web Mercator, without margin (None if none);
        the bounding rectangle of a flight zone, the square around a
        point."""
        choice = self.choice()
        if choice == EXTENT_POINT:
            point = self.points.point_or_centre()
            if point is None:
                return None
            x, y = offline.lonlat_to_mercator(*point)
            return offline.Box(x, y, x, y).buffered(self.radius_spin.value())
        if choice in (EXTENT_ZONE, EXTENT_LINE):
            area = self.zone_area()
            if area is None:
                return None
            return offline.Box(area.xmin, area.ymin, area.xmax, area.ymax)
        if choice == EXTENT_FLYPATH:
            return offline_gui.flypath_box(self.project())
        if choice == EXTENT_DRAWN:
            return self._drawn_box
        return offline_gui.canvas_box(self._canvas, self.project())

    def area_box(self, margin_m: float | None = None) -> offline.Box | None:
        """The area grown by ``margin_m`` metres on the ground (by default
        the margin of the picker)."""
        margin = self.margin_m if margin_m is None else margin_m
        box = self.box()
        return box.buffered(margin) if box and margin else box

    def box_l93(self, margin_m: float | None = None):
        """The area in Lambert-93, ``(xmin, ymin, xmax, ymax)``, or None."""
        box = self.area_box(margin_m)
        if box is None:
            return None
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(offline_gui.WEB_MERCATOR),
            QgsCoordinateReferenceSystem(LAMBERT_93),
            self.project(),
        )
        try:
            rect = transform.transformBoundingBox(
                QgsRectangle(box.xmin, box.ymin, box.xmax, box.ymax)
            )
        except Exception:  # noqa: BLE001 - QgsCsException: outside the CRS
            return None
        return (rect.xMinimum(), rect.yMinimum(), rect.xMaximum(), rect.yMaximum())

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def _choice_changed(self) -> None:
        self._update_draw_button()
        missing = {
            EXTENT_DRAWN: self._drawn_box is None,
            EXTENT_LINE: not self._line,
        }
        if missing.get(self.choice()) and self.isVisible():
            self.start_drawing()  # nothing drawn yet: draw it now
        self._area_changed()

    def _canvas_moved(self) -> None:
        # A point not chosen yet is the centre of the map.
        if self.choice() == EXTENT_MAP or (
            self.is_point and self.points.point() is None
        ):
            self._area_changed()

    def _point_changed(self) -> None:
        if self.is_point:
            self._area_changed()

    def _update_draw_button(self) -> None:
        self.draw_button.setEnabled(
            self._canvas is not None and self.choice() in (EXTENT_DRAWN, EXTENT_LINE)
        )
        is_line = self.choice() == EXTENT_LINE
        self.draw_button.setToolTip(
            self.tr(
                "Click the vertices of the line on the map, double-click to finish; "
                "right click removes the last one"
            )
            if is_line
            else self.tr("Drag a rectangle on the map")
        )
        self.line_row.setVisible(is_line)
        is_zone = self.choice() == EXTENT_ZONE
        self.zone_combo.setVisible(is_zone)
        is_flypath = self.choice() == EXTENT_FLYPATH
        self.flypath_label.setVisible(
            is_flypath or (self.choice() == EXTENT_DRAWN and bool(self._origin[0]))
        )
        self.draw_button.setVisible(
            not is_zone and not is_flypath and not self.is_point
        )
        self.points.setVisible(self.is_point)
        self.radius_row.setVisible(self.is_point and not self._point_alone)

    # ------------------------------------------------------------------
    # Flight zones
    # ------------------------------------------------------------------
    def set_zones(self, zones) -> None:
        """The flight zones offered: those with an outline, and the take-off
        points of all. The zone chosen stays chosen if it is still there."""
        self.points.set_zones(zones)
        current = self.zone_combo.currentData()
        self._zones = [z for z in zones if z.has_outline]
        self.zone_combo.blockSignals(True)
        self.zone_combo.clear()
        names = names_apart(self._zones)
        for zone in self._zones:
            self.zone_combo.addItem(names[zone.id], zone.id)
        if not self._zones:
            self.zone_combo.addItem(self.tr("No flight zone with an outline"), "")
        index = self.zone_combo.findData(current) if current else -1
        self.zone_combo.setCurrentIndex(max(0, index))
        self.zone_combo.blockSignals(False)
        if self.choice() == EXTENT_ZONE:
            self._area_changed()
        else:
            self._show_name()  # the zone of the take-off point renamed

    def set_zone(self, zone) -> bool:
        """Choose the flight zone ``zone`` (added to the list if missing);
        False if it has no outline."""
        if not zone.has_outline:
            return False
        if all(z.id != zone.id for z in self._zones):
            self.set_zones([*self._zones, zone])
        else:
            # Its latest version.
            self._zones = [zone if z.id == zone.id else z for z in self._zones]
        self.zone_combo.blockSignals(True)
        self.zone_combo.setCurrentIndex(self.zone_combo.findData(zone.id))
        self.zone_combo.blockSignals(False)
        self._set_choice(EXTENT_ZONE)
        self._area_changed()
        return True

    def replace_zone(self, zone) -> None:
        """Another card of the zone chosen, at the same place."""
        if self.is_point:
            points = self.points
            points.set_point(*points.point(), zone, points.takeoff_name())
        else:
            self.set_zone(zone)

    def set_takeoff(self, zone, index: int = 0) -> bool:
        """Choose the take-off point ``index`` of ``zone``; False if it has
        neither a take-off point nor an outline."""
        if zone.takeoff() is None:
            return False
        self._set_choice(EXTENT_POINT)
        return self.points.use_zone(zone, index)

    def set_point(self, lon: float, lat: float, zone=None, takeoff: str = "") -> None:
        """Choose the point (lon, lat), WGS 84 degrees (a take-off point of
        ``zone``, if given)."""
        self._set_choice(EXTENT_POINT)
        self.points.set_point(lon, lat, zone, takeoff)

    def find_zone(self, zone_id: str):
        """A flight zone offered, by its identifier, or a copy of it in
        another library (core/links.py), or None."""
        return links.find([*self._zones, *self.points.zones()], zone_id)

    def zone_ids(self) -> frozenset:
        """The identifiers of the zone chosen and of its copies."""
        zone = self.zone()
        if zone is None:
            return frozenset()
        return links.ids_of(zone, [*self._zones, *self.points.zones()])

    # ------------------------------------------------------------------
    # Name of the place
    # ------------------------------------------------------------------
    def place_name(self) -> str:
        """The name of the flight zone (also of a take-off point of it), or of
        the mission shown by FlyPath; "" for a place without a name."""
        if self.choice() == EXTENT_FLYPATH:
            return flypath.mission_name() if self._flypath_shown else ""
        if self.choice() == EXTENT_DRAWN and self._origin[0]:
            return self._origin[1]
        zone = self.zone()
        return zone.name if zone is not None else ""

    def _show_name(self) -> None:
        """Show the name of the FlyPath mission, and say when the name of the
        place is another one."""
        if self.choice() == EXTENT_FLYPATH:
            self._follow_flypath()
            self._flypath_shown = offline_gui.flypath_box(self.project()) is not None
            name = self.place_name()
            if name:
                tooltip = self.tr(
                    "{}\n\nThe mission shown by FlyPath: its name is the one typed "
                    "in the panel of FlyPath (Mission Name)"
                ).format(name)
            elif self._flypath_shown:
                tooltip = self.tr(
                    "Its name can be typed in the panel of FlyPath (Mission Name)"
                )
            else:
                tooltip = self.tr("Plan the mission in FlyPath, then preview it")
            self.flypath_label.setText(
                name
                or (
                    self.tr("mission without a name")
                    if self._flypath_shown
                    else self.tr("no mission shown")
                )
            )
            self.flypath_label.setToolTip(style.tooltip(tooltip))
        if self.choice() == EXTENT_DRAWN and self._origin[0]:
            source, of = self._origin
            if source == FROM_MAP:
                text = self.tr("from the map view")
            elif of:
                text = self.tr("from FlyPath: {}").format(of)
            else:
                text = self.tr("from FlyPath")
            self.flypath_label.setText(text)
            self.flypath_label.setToolTip(
                style.tooltip(
                    self.tr(
                        "{}\n\nThe rectangle kept in the mission; what it came "
                        "from is not shown any more"
                    ).format(text)
                )
            )
        name = self.place_name()
        if name != self._name:
            self._name = name
            self.nameChanged.emit(name)

    def _follow_flypath(self) -> None:
        """Hear what is typed in FlyPath's Mission Name (another field when
        FlyPath was reloaded)."""
        field = flypath.name_field()
        if field is self._flypath_field:
            return
        self._leave_flypath()
        if field is not None:
            # Bound method of this widget: dropped by Qt with either of them.
            field.textChanged.connect(self._flypath_named)
        self._flypath_field = field

    def _leave_flypath(self) -> None:
        if self._flypath_field is not None:
            # RuntimeError: the field was destroyed with FlyPath.
            with contextlib.suppress(AttributeError, RuntimeError, TypeError):
                self._flypath_field.textChanged.disconnect(self._flypath_named)
            self._flypath_field = None

    def _flypath_named(self, _text: str = "") -> None:
        if self.choice() == EXTENT_FLYPATH:
            self._show_name()

    def _layers_changed(self, *_args) -> None:
        if self.choice() == EXTENT_FLYPATH:
            self._flypath_timer.start()

    def _flypath_layers_changed(self) -> None:
        """FlyPath now shows a mission, or no longer does."""
        if self.choice() != EXTENT_FLYPATH:
            return
        # A mission shown, removed, or planned again elsewhere.
        if offline_gui.flypath_box(self.project()) != self._flypath_box:
            self._area_changed()

    def start_drawing(self) -> None:
        """Let the user drag the rectangle, or draw the line, on the map."""
        if self._canvas is None:
            return
        if self.choice() == EXTENT_LINE:
            tool = self._line_drawing_tool()
        else:
            if self._draw_tool is None:
                self._draw_tool = QgsMapToolExtent(self._canvas)
                self._draw_tool.extentChanged.connect(self._extent_drawn)
            tool = self._draw_tool
        current = self._canvas.mapTool()
        if current not in (self._draw_tool, self._line_tool):
            self._previous_tool = current
        self._canvas.setMapTool(tool)

    def _line_drawing_tool(self):
        if self._line_tool is None:
            from Telepilot_FR.gui.zone_map import LineTool

            self._line_tool = LineTool(self._canvas)
            self._line_tool.finished.connect(self._line_drawn)
            self._line_tool.cancelled.connect(self._leave_tool)
        return self._line_tool

    def _leave_tool(self) -> None:
        """Give the map tool in use before the drawing back."""
        if self._previous_tool is not None:
            self._canvas.setMapTool(self._previous_tool)
        else:
            self._canvas.unsetMapTool(self._canvas.mapTool())

    def _extent_drawn(self, rect) -> None:
        crs = self._canvas.mapSettings().destinationCrs()
        self.set_drawn_extent(rect, crs)
        self._leave_tool()

    # ------------------------------------------------------------------
    # Line
    # ------------------------------------------------------------------
    def line(self) -> tuple[tuple[float, float], ...]:
        """The ``(lon, lat)`` vertices of the line; empty when the place is
        not a line."""
        return self._line if self.choice() == EXTENT_LINE else ()

    def set_line(self, line, half_width_m: float | None = None) -> None:
        """Choose a line of ``(lon, lat)`` vertices as the place."""
        self._line = tuple((float(lon), float(lat)) for lon, lat in line)
        if half_width_m is not None:
            self.width_spin.blockSignals(True)
            self.width_spin.setValue(round(half_width_m))
            self.width_spin.blockSignals(False)
        self._set_choice(EXTENT_LINE)
        self._line_changed()

    def _line_drawn(self, vertices) -> None:
        self.set_line(vertices)
        self._leave_tool()

    def use_selected_line(self) -> bool:
        """The objects selected in a line layer."""
        from Telepilot_FR.gui.zone_map import selected_line

        line = selected_line(self.project())
        if not line:
            PlgLogger.log(
                self.tr("Select one or more objects of a line layer first.")
                if line is None
                else self.tr(
                    "The objects selected do not make one line: select objects "
                    "that follow each other."
                ),
                WARNING,
                push=True,
            )
            return False
        self.set_line(line)
        return True

    def _line_changed(self) -> None:
        from Telepilot_FR.gui.zone_map import corridor_outline

        ring = corridor_outline(self._line, self.width_spin.value())
        self._band = verification.Area.polygon(ring) if len(ring) > 2 else None
        if self.choice() == EXTENT_LINE:
            self._area_changed()

    def origin(self) -> tuple[str, str]:
        """``(source, name)`` of a rectangle not drawn by the user: the map
        view, a FlyPath mission (core/mission.py); ``("", "")`` otherwise."""
        if self.choice() == EXTENT_MAP:
            return FROM_MAP, ""
        if self.choice() == EXTENT_FLYPATH:
            return FROM_FLYPATH, self.place_name()
        return self._origin if self.choice() == EXTENT_DRAWN else ("", "")

    def use_flypath_mission(self, name: str, box: offline.Box) -> bool:
        """Choose "FlyPath mission" if the one FlyPath shows is still the one
        named ``name`` over ``box`` (to about a metre); False otherwise."""
        shown = offline_gui.flypath_box(self.project())
        if shown is None or flypath.mission_name() != name:
            return False
        edges = ("xmin", "ymin", "xmax", "ymax")
        if any(abs(getattr(shown, e) - getattr(box, e)) > 2 for e in edges):
            return False
        self._set_choice(EXTENT_FLYPATH)
        self._area_changed()
        return True

    def clear_place(self) -> None:
        """No place chosen (a mission saved without one)."""
        self._drawn_box = None
        self._origin = ("", "")
        self._set_choice(EXTENT_DRAWN)
        self._area_changed()

    def set_drawn_extent(
        self, rect: QgsRectangle, crs, source: str = "", name: str = ""
    ) -> None:
        """Use ``rect`` (in ``crs``) as the drawn area; ``source`` and
        ``name`` say what it came from (:meth:`origin`)."""
        self._origin = (source, name)
        self._drawn_box = offline_gui.to_box(rect, crs, self.project())
        self._set_choice(EXTENT_DRAWN)
        self._area_changed()

    # ------------------------------------------------------------------
    # Outline on the map
    # ------------------------------------------------------------------
    def set_margin(
        self, margin_m: float, as_layer: bool = False, point_alone: bool = False
    ) -> None:
        """Margin outlined and used by default (the Mission tab sets the one
        of its section shown: offline areas have one, downloads none);
        ``as_layer``: show the area outlined as a layer of the project;
        ``point_alone``: a point is used as it is, its square is neither
        outlined nor set."""
        self.margin_m = margin_m
        self._as_layer = as_layer
        self._point_alone = point_alone
        self._update_draw_button()
        self._show_outline()

    def set_outline_visible(self, visible: bool) -> None:
        """Outline the area on the map (while the page is shown)."""
        self._outline_wanted = visible
        self._show_outline()
        if visible:
            self._show_name()  # FlyPath may have changed meanwhile

    def _area_changed(self) -> None:
        if self.choice() == EXTENT_FLYPATH:
            self._flypath_box = offline_gui.flypath_box(self.project())
        self._show_outline()
        self._show_name()
        self.changed.emit()

    def _project_read(self, *_args) -> None:
        # A project saved while the layer was shown holds it, empty.
        area_layer.remove(self.project())
        self._show_outline()

    def _project_cleared(self) -> None:
        self._show_outline()

    def _show_layer(self) -> bool:
        """The area as a layer if asked for and possible (True), no layer
        otherwise."""
        project = self.project()
        box = self.area_box() if self._outline_wanted and self._as_layer else None
        # Not the first layer of a project: QGIS would take its CRS.
        possible = box is not None and any(
            not layer.customProperty(area_layer.LAYER_PROPERTY)
            for layer in project.mapLayers().values()
        )
        if not possible:
            if self._has_layer:
                area_layer.remove(project)
                self._has_layer = False
            return False
        area_layer.show(
            project,
            QgsRectangle(box.xmin, box.ymin, box.xmax, box.ymax),
            self.tr("Offline area (margin of {} km)").format(
                f"{messages.number(self.margin_m / 1000):g}"
            ),
            self._colour,
        )
        self._has_layer = True
        return True

    def _show_outline(self) -> None:
        if self.rubber_band is None:
            return
        try:
            shown = self._show_layer()
        except RuntimeError:  # the project is being cleared
            return
        if shown:
            self.rubber_band.hide()
            self.zone_band.hide()
            return
        mercator = QgsCoordinateReferenceSystem(offline_gui.WEB_MERCATOR)
        area = self.zone_area() if self._outline_wanted else None
        if area is not None and area.is_polygon:
            self.zone_band.setToGeometry(
                QgsGeometry.fromPolygonXY(
                    [[QgsPointXY(x, y) for x, y in area.outline]]
                ),
                mercator,
            )
            self.zone_band.show()
        else:
            self.zone_band.hide()
        wanted = self._outline_wanted and not (self.is_point and self._point_alone)
        box = self.area_box() if wanted else None
        if box is None:
            self.rubber_band.hide()
            return
        self.rubber_band.setToGeometry(
            QgsGeometry.fromRect(QgsRectangle(box.xmin, box.ymin, box.xmax, box.ymax)),
            mercator,
        )
        self.rubber_band.show()

    def shutdown(self) -> None:
        """Remove the outline and give the map tool back."""
        self.points.shutdown()
        self._flypath_timer.stop()
        self._leave_flypath()
        if self.rubber_band is not None:  # connected with a canvas
            for signal, slot in (
                ("readProject", self._project_read),
                ("cleared", self._project_cleared),
                ("layersAdded", self._layers_changed),
                ("layersRemoved", self._layers_changed),
            ):
                with contextlib.suppress(TypeError, RuntimeError):
                    getattr(self.project(), signal).disconnect(slot)
            with contextlib.suppress(RuntimeError):
                area_layer.remove(self.project())
        if self.rubber_band is not None and self._canvas is not None:
            self.rubber_band.reset(Qgis.GeometryType.Polygon)
            self._canvas.scene().removeItem(self.rubber_band)
            self.rubber_band = None
        if self.zone_band is not None and self._canvas is not None:
            self.zone_band.reset(Qgis.GeometryType.Polygon)
            self._canvas.scene().removeItem(self.zone_band)
            self.zone_band = None
        if self._canvas is not None:
            for tool in (self._draw_tool, self._line_tool):
                if tool is not None and self._canvas.mapTool() is tool:
                    self._canvas.unsetMapTool(tool)
        if self._line_tool is not None:
            self._line_tool.remove_band()
            self._line_tool = None


class PlaceName(QObject):
    """Fills a *Name* field with the name of the place chosen in an
    :class:`AreaPicker`: the flight zone or the FlyPath mission.

    What the user types is never replaced: only an empty field, or a name put
    there by this class, follows the place."""

    def __init__(self, edit, picker: AreaPicker):
        """
        :param edit: the ``QLineEdit`` to fill.
        :param picker: the picker of the place.
        """
        super().__init__(edit)
        self._edit = edit
        self._picker = picker
        self._proposed = ""
        edit.setToolTip(
            self.tr(
                "Filled in with the name of the flight zone or of the FlyPath "
                "mission; what you type is kept"
            )
        )
        picker.nameChanged.connect(self._propose)
        self._propose(picker.place_name())

    def _propose(self, name: str) -> None:
        if self._edit.text().strip() in ("", self._proposed):
            self._fill(name)

    def _fill(self, name: str) -> None:
        self._edit.setText(name)
        self._edit.setCursorPosition(0)  # a long name is read from its start
        self._proposed = name

    def used(self) -> None:
        """What was typed has been used: back to the name of the place."""
        self._fill(self._picker.place_name())


class PlacePoint(QObject):
    """The point of the place chosen in an :class:`AreaPicker`: the point
    itself, the first take-off point of a flight zone, or else the centre of
    the area. Used by the weather (gui/wind_page.py) in the place of a
    :class:`PointPicker`, of which it has the methods it needs."""

    changed = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, picker: AreaPicker):
        super().__init__(picker)
        self._picker = picker
        self._centre: tuple[float, float] | None = None
        picker.changed.connect(lambda: self._place_changed())
        picker.points.failed.connect(self.failed)

    def _place_changed(self) -> None:
        self._centre = None
        self.changed.emit()

    @property
    def marker(self):
        return self._picker.points.marker

    @property
    def point_label(self):
        return self._picker.points.point_label

    def point(self) -> tuple[float, float] | None:
        picker = self._picker
        if picker.is_point:
            return picker.points.point()
        zone = picker.zone()
        if zone is not None:
            return zone.takeoff()
        box = picker.box()
        if box is None:
            return self._centre
        return offline.mercator_to_lonlat(
            (box.xmin + box.xmax) / 2, (box.ymin + box.ymax) / 2
        )

    @property
    def at_map_centre(self) -> bool:
        """No place is chosen: the point is the centre of the map, as it was
        when it was last used (:meth:`use_map_centre`)."""
        picker = self._picker
        return not picker.is_point and picker.zone() is None and picker.box() is None

    @property
    def is_fixed(self) -> bool:
        """The place stays where it is when the map moves."""
        return self._picker.choice() != EXTENT_MAP and not self.at_map_centre

    def describe(self) -> str:
        """Where the point is, for the user."""
        picker = self._picker
        zone = picker.zone()
        if zone is not None and zone.takeoffs and not picker.is_point:
            name = zone.takeoffs[0].name
            return (
                self.tr("take-off point {} of the zone").format(name)
                if name
                else self.tr("take-off point of the zone")
            )
        if picker.is_point:
            return (
                self.tr("point chosen")
                if picker.points.point() is not None
                else self.tr("centre of the map")
            )
        if picker.box() is None:
            return self.tr("centre of the map")
        return self.tr("centre of the area")

    def set_point(self, lon: float, lat: float) -> None:
        self._picker.set_point(lon, lat)

    def use_map_centre(self) -> bool:
        """The centre of the map: the point chosen when the place is a
        point, only used by the weather when no area is drawn."""
        if self._picker.is_point:
            return self._picker.points.use_map_centre()
        self._centre = self._picker.points.point_or_centre(centre=True)
        return self._centre is not None

    def use_flypath(self) -> bool:
        self._picker._set_choice(EXTENT_POINT)
        return self._picker.points.use_flypath()
