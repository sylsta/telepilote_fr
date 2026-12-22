# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Choose an area on the map: a drawn rectangle, the map view, the
FlyPath mission or a flight zone, outlined on the map while the widget is
shown.

One row of the page::

    [Drawn rectangle ▾]  [Draw]
    [Flight zone ▾] [Vignes du Pic ▾]      the zones with an outline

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
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QComboBox, QHBoxLayout, QPushButton, QWidget

from Telepilot_FR.core import offline, verification
from Telepilot_FR.gui import area_layer
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.toolbelt.compat import qenum

#: Choices of the area.
EXTENT_DRAWN, EXTENT_MAP, EXTENT_FLYPATH, EXTENT_ZONE = (
    "drawn",
    "map",
    "flypath",
    "zone",
)

LAMBERT_93 = "EPSG:2154"


class AreaPicker(QWidget):
    """Combo box of the kind of area, and the button to draw it."""

    changed = pyqtSignal()

    def __init__(
        self,
        canvas=None,
        project=None,
        colour=(0, 90, 220),
        margin_m: float = 0,
        tooltip: str = "",
        parent=None,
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
        """
        super().__init__(parent)
        self.margin_m = margin_m
        self._canvas = canvas
        self._colour = colour
        self._project = project
        self._drawn_box: offline.Box | None = None
        self._draw_tool = None
        self._previous_tool = None
        self._outline_wanted = False
        self._as_layer = False  # the area outlined is a layer
        self._has_layer = False  # a layer was asked for: to be removed
        self._zones: list = []  # flight zones with an outline (set_zones)

        self.combo = QComboBox()
        self.combo.addItem(self.tr("Drawn rectangle"), EXTENT_DRAWN)
        self.combo.addItem(self.tr("Map view"), EXTENT_MAP)
        self.combo.addItem(self.tr("FlyPath mission"), EXTENT_FLYPATH)
        self.combo.addItem(self.tr("Flight zone"), EXTENT_ZONE)
        self.combo.setToolTip(
            tooltip
            or self.tr(
                "Drawn rectangle: drag it on the map (Draw). Map view: the whole "
                "map window. FlyPath mission: the layers of the mission shown "
                "by FlyPath."
            )
        )
        self.draw_button = QPushButton(self.tr("Draw"))
        self.draw_button.setToolTip(self.tr("Drag a rectangle on the map"))
        self.zone_combo = QComboBox()
        self.zone_combo.setToolTip(
            self.tr("The flight zones with an outline (Flight zones tab)")
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.combo, 1)
        row.addWidget(self.zone_combo, 1)
        row.addWidget(self.draw_button)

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

        self.combo.currentIndexChanged.connect(lambda *_: self._choice_changed())
        self.zone_combo.currentIndexChanged.connect(lambda *_: self._area_changed())
        self.draw_button.clicked.connect(lambda: self.start_drawing())
        self._update_draw_button()

    def project(self):
        return self._project or QgsProject.instance()

    def choice(self) -> str:
        return self.combo.currentData()

    # ------------------------------------------------------------------
    # The area
    # ------------------------------------------------------------------
    def zone(self):
        """The flight zone chosen (core/zone.py), or None."""
        if self.choice() != EXTENT_ZONE:
            return None
        zone_id = self.zone_combo.currentData()
        return next((z for z in self._zones if z.id == zone_id), None)

    def zone_area(self) -> verification.Area | None:
        """The polygon of the flight zone chosen (Web Mercator), or None."""
        zone = self.zone()
        return zone.area() if zone is not None else None

    def box(self) -> offline.Box | None:
        """The chosen area in Web Mercator, without margin (None if none);
        the bounding rectangle of a flight zone."""
        choice = self.choice()
        if choice == EXTENT_ZONE:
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
        if (
            self.choice() == EXTENT_DRAWN
            and self._drawn_box is None
            and self.isVisible()
        ):
            self.start_drawing()  # nothing drawn yet: draw it now
        self._area_changed()

    def _canvas_moved(self) -> None:
        if self.choice() == EXTENT_MAP:
            self._area_changed()

    def _update_draw_button(self) -> None:
        self.draw_button.setEnabled(
            self._canvas is not None and self.choice() == EXTENT_DRAWN
        )
        is_zone = self.choice() == EXTENT_ZONE
        self.zone_combo.setVisible(is_zone)
        self.draw_button.setVisible(not is_zone)

    # ------------------------------------------------------------------
    # Flight zones
    # ------------------------------------------------------------------
    def set_zones(self, zones) -> None:
        """The flight zones offered: those with an outline. The zone chosen
        stays chosen if it is still there."""
        current = self.zone_combo.currentData()
        self._zones = [z for z in zones if z.has_outline]
        self.zone_combo.blockSignals(True)
        self.zone_combo.clear()
        for zone in self._zones:
            self.zone_combo.addItem(zone.name, zone.id)
        if not self._zones:
            self.zone_combo.addItem(self.tr("No flight zone with an outline"), "")
        index = self.zone_combo.findData(current) if current else -1
        self.zone_combo.setCurrentIndex(max(0, index))
        self.zone_combo.blockSignals(False)
        if self.choice() == EXTENT_ZONE:
            self._area_changed()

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
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(self.combo.findData(EXTENT_ZONE))
        self.combo.blockSignals(False)
        self._update_draw_button()
        self._area_changed()
        return True

    def start_drawing(self) -> None:
        """Let the user drag the rectangle of the area on the map."""
        if self._canvas is None:
            return
        if self._draw_tool is None:
            self._draw_tool = QgsMapToolExtent(self._canvas)
            self._draw_tool.extentChanged.connect(self._extent_drawn)
        current = self._canvas.mapTool()
        if current is not self._draw_tool:
            self._previous_tool = current
        self._canvas.setMapTool(self._draw_tool)

    def _extent_drawn(self, rect) -> None:
        crs = self._canvas.mapSettings().destinationCrs()
        self.set_drawn_extent(rect, crs)
        if self._previous_tool is not None:
            self._canvas.setMapTool(self._previous_tool)
        else:
            self._canvas.unsetMapTool(self._draw_tool)

    def set_drawn_extent(self, rect: QgsRectangle, crs) -> None:
        """Use ``rect`` (in ``crs``) as the drawn area."""
        self._drawn_box = offline_gui.to_box(rect, crs, self.project())
        index = self.combo.findData(EXTENT_DRAWN)
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(index)
        self.combo.blockSignals(False)
        self._update_draw_button()
        self._area_changed()

    # ------------------------------------------------------------------
    # Outline on the map
    # ------------------------------------------------------------------
    def set_margin(self, margin_m: float, as_layer: bool = False) -> None:
        """Margin outlined and used by default (the Zone page sets the one
        of its section shown: offline areas have one, downloads none);
        ``as_layer``: show the area outlined as a layer of the project."""
        self.margin_m = margin_m
        self._as_layer = as_layer
        self._show_outline()

    def set_outline_visible(self, visible: bool) -> None:
        """Outline the area on the map (while the page is shown)."""
        self._outline_wanted = visible
        self._show_outline()

    def _area_changed(self) -> None:
        self._show_outline()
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
                f"{self.margin_m / 1000:g}"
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
        box = self.area_box() if self._outline_wanted else None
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
        if self.rubber_band is not None:  # connected with a canvas
            for signal, slot in (
                ("readProject", self._project_read),
                ("cleared", self._project_cleared),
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
        if (
            self._canvas is not None
            and self._draw_tool is not None
            and self._canvas.mapTool() is self._draw_tool
        ):
            self._canvas.unsetMapTool(self._draw_tool)
