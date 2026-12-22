# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Choose an area on the map: a drawn rectangle, the map view or the
FlyPath mission, outlined on the map while the widget is shown.

One row of the page::

    [Drawn rectangle ▾]  [Draw]

The area is kept in Web Mercator (core.offline.Box), as the Offline
section does (gui/offline.py gives the helpers), and given back with a
margin (:meth:`AreaPicker.area_box`) or in Lambert-93
(:meth:`AreaPicker.box_l93`). ``changed`` is emitted whenever the area may
have changed: another choice, a new rectangle, the map moved (for the map
view). Shared by the sections of the Mission tab (gui/zone_page.py); the
outline on the map includes the margin of the section shown
(``margin_m``), the area that is really taken.
"""

from __future__ import annotations

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsProject,
    QgsRectangle,
)
from qgis.gui import QgsMapToolExtent, QgsRubberBand
from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QComboBox, QHBoxLayout, QPushButton, QWidget

from Telepilot_FR.core import offline
from Telepilot_FR.gui import offline as offline_gui

#: Choices of the area.
EXTENT_DRAWN, EXTENT_MAP, EXTENT_FLYPATH = "drawn", "map", "flypath"

LAMBERT_93 = "EPSG:2154"


class AreaPicker(QWidget):
    """Combo box of the kind of area, and the button to draw it."""

    changed = pyqtSignal()

    def __init__(
        self,
        canvas=None,
        project=None,
        colour=(0, 120, 200),
        margin_m: float = 0,
        tooltip: str = "",
        parent=None,
    ):
        """
        :param canvas: the map canvas (drawing, map view, outline).
        :param project: the project (the current one by default).
        :param colour: RGB of the outline on the map.
        :param margin_m: margin added around the area on the ground (the
            default of :meth:`area_box` and :meth:`box_l93`, and outlined).
        :param tooltip: tooltip of the combo box (a generic one by default).
        """
        super().__init__(parent)
        self.margin_m = margin_m
        self._canvas = canvas
        self._project = project
        self._drawn_box: offline.Box | None = None
        self._draw_tool = None
        self._previous_tool = None
        self._outline_wanted = False

        self.combo = QComboBox()
        self.combo.addItem(self.tr("Drawn rectangle"), EXTENT_DRAWN)
        self.combo.addItem(self.tr("Map view"), EXTENT_MAP)
        self.combo.addItem(self.tr("FlyPath mission"), EXTENT_FLYPATH)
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
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.combo, 1)
        row.addWidget(self.draw_button)

        self.rubber_band = None
        if canvas is not None:
            self.rubber_band = QgsRubberBand(canvas, Qgis.GeometryType.Polygon)
            self.rubber_band.setStrokeColor(QColor(*colour))
            self.rubber_band.setFillColor(QColor(*colour, 30))
            self.rubber_band.setWidth(2)
            self.rubber_band.hide()
            # Bound method of this widget: dropped by Qt with the widget.
            canvas.extentsChanged.connect(self._canvas_moved)

        self.combo.currentIndexChanged.connect(lambda *_: self._choice_changed())
        self.draw_button.clicked.connect(lambda: self.start_drawing())
        self._update_draw_button()

    def project(self):
        return self._project or QgsProject.instance()

    def choice(self) -> str:
        return self.combo.currentData()

    # ------------------------------------------------------------------
    # The area
    # ------------------------------------------------------------------
    def box(self) -> offline.Box | None:
        """The chosen area in Web Mercator, without margin (None if none)."""
        choice = self.choice()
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
    def set_margin(self, margin_m: float) -> None:
        """Margin outlined and used by default (the Zone page sets the one
        of its section shown: offline areas have one, downloads none)."""
        self.margin_m = margin_m
        self._show_outline()

    def set_outline_visible(self, visible: bool) -> None:
        """Outline the area on the map (while the page is shown)."""
        self._outline_wanted = visible
        self._show_outline()

    def _area_changed(self) -> None:
        self._show_outline()
        self.changed.emit()

    def _show_outline(self) -> None:
        if self.rubber_band is None:
            return
        box = self.area_box() if self._outline_wanted else None
        if box is None:
            self.rubber_band.hide()
            return
        self.rubber_band.setToGeometry(
            QgsGeometry.fromRect(QgsRectangle(box.xmin, box.ymin, box.xmax, box.ymax)),
            QgsCoordinateReferenceSystem(offline_gui.WEB_MERCATOR),
        )
        self.rubber_band.show()

    def shutdown(self) -> None:
        """Remove the outline and give the map tool back."""
        if self.rubber_band is not None and self._canvas is not None:
            self.rubber_band.reset(Qgis.GeometryType.Polygon)
            self._canvas.scene().removeItem(self.rubber_band)
            self.rubber_band = None
        if (
            self._canvas is not None
            and self._draw_tool is not None
            and self._canvas.mapTool() is self._draw_tool
        ):
            self._canvas.unsetMapTool(self._draw_tool)
