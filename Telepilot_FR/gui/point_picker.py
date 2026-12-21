# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The take-off point: chosen once, used by the checks and the wind.

Layout (narrow panel)::

    Point: 43.6108° N, 3.8767° E                           marked on
    [Map centre] [Pick on map] [FlyPath mission]           the map

* the point: the centre of the map, a point clicked on the map (**Pick on
  map**), or the centre of the FlyPath mission shown in the project;
* it is marked on the map (an orange circle) while the picker is shown;
* :class:`PointPicker` is shared by the two sections of the Point page
  (gui/point_page.py); the Wind and Verification pages also make their
  own when used alone (tests).
"""

from __future__ import annotations

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
)
from qgis.gui import QgsMapToolEmitPoint, QgsRubberBand
from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from Telepilot_FR.core import offline
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.toolbelt.compat import qenum

WGS84 = "EPSG:4326"


class PointPicker(QWidget):
    """The take-off point, its buttons and its marker on the map."""

    #: The point changed (``point()`` gives it).
    changed = pyqtSignal()
    #: A point could not be taken (the reason, translated).
    failed = pyqtSignal(str)

    def __init__(self, parent=None, project=None, canvas=None):
        """
        :param project: the project (the current one by default): FlyPath
            mission, coordinate transforms.
        :param canvas: the map canvas (its centre is the default point).
        """
        super().__init__(parent)
        self._project = project
        self._canvas = canvas
        self._point: tuple[float, float] | None = None  # (lon, lat) WGS 84
        self._pick_tool = None
        self._previous_tool = None
        self.marker = None
        if canvas is not None:
            self.marker = QgsRubberBand(canvas, Qgis.GeometryType.Point)
            self.marker.setColor(QColor(230, 120, 0))
            self.marker.setIcon(qenum(QgsRubberBand, "IconType.ICON_CIRCLE"))
            self.marker.setIconSize(12)
            self.marker.setWidth(3)
            self.marker.hide()

        self.point_label = QLabel()
        self.centre_button = QPushButton(self.tr("Map centre"))
        self.centre_button.setToolTip(self.tr("Use the centre of the map"))
        self.pick_button = QPushButton(self.tr("Pick on map"))
        self.pick_button.setToolTip(self.tr("Click the take-off point on the map"))
        self.flypath_button = QPushButton(self.tr("FlyPath mission"))
        self.flypath_button.setToolTip(
            self.tr("The centre of the mission shown by FlyPath")
        )
        row = QHBoxLayout()
        row.addWidget(self.centre_button)
        row.addWidget(self.pick_button)
        row.addWidget(self.flypath_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.point_label)
        layout.addLayout(row)

        self.centre_button.clicked.connect(lambda: self.use_map_centre())
        self.pick_button.clicked.connect(lambda: self.start_picking())
        self.flypath_button.clicked.connect(lambda: self.use_flypath())
        self.set_enabled(True)
        self._show_point()

    def project(self):
        return self._project or QgsProject.instance()

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self._show_marker()

    def hideEvent(self, event):  # noqa: N802 - Qt override
        super().hideEvent(event)
        if self.marker is not None:
            self.marker.hide()

    def set_enabled(self, enabled: bool) -> None:
        """Enable the buttons (Pick on map needs the canvas)."""
        self.centre_button.setEnabled(enabled)
        self.flypath_button.setEnabled(enabled)
        self.pick_button.setEnabled(enabled and self._canvas is not None)

    # ------------------------------------------------------------------
    # The point
    # ------------------------------------------------------------------
    def set_point(self, lon: float, lat: float) -> None:
        """Use (lon, lat), WGS 84 degrees, as the take-off point."""
        self._point = (lon, lat)
        self._show_point()
        self._show_marker()
        self.changed.emit()

    def point(self) -> tuple[float, float] | None:
        return self._point

    def _to_wgs84(self, x: float, y: float, crs) -> tuple[float, float]:
        transform = QgsCoordinateTransform(
            crs, QgsCoordinateReferenceSystem(WGS84), self.project()
        )
        point = transform.transform(QgsPointXY(x, y))
        return point.x(), point.y()

    def use_map_centre(self) -> bool:
        if self._canvas is None:
            return False
        centre = self._canvas.extent().center()
        crs = self._canvas.mapSettings().destinationCrs()
        self.set_point(*self._to_wgs84(centre.x(), centre.y(), crs))
        return True

    def use_flypath(self) -> bool:
        """Centre of the FlyPath mission shown in the project."""
        box = offline_gui.flypath_box(self.project())
        if box is None:
            self.failed.emit(self.tr("FlyPath shows no mission in the project."))
            return False
        self.set_point(
            *offline.mercator_to_lonlat(
                (box.xmin + box.xmax) / 2, (box.ymin + box.ymax) / 2
            )
        )
        return True

    def start_picking(self) -> None:
        """Let the user click the take-off point on the map."""
        if self._canvas is None:
            return
        if self._pick_tool is None:
            self._pick_tool = QgsMapToolEmitPoint(self._canvas)
            self._pick_tool.canvasClicked.connect(self._picked)
        current = self._canvas.mapTool()
        if current is not self._pick_tool:
            self._previous_tool = current
        self._canvas.setMapTool(self._pick_tool)

    def _picked(self, point, _button=None) -> None:
        crs = self._canvas.mapSettings().destinationCrs()
        self.set_point(*self._to_wgs84(point.x(), point.y(), crs))
        if self._previous_tool is not None:
            self._canvas.setMapTool(self._previous_tool)
        elif self._pick_tool is not None:
            self._canvas.unsetMapTool(self._pick_tool)

    def _show_point(self) -> None:
        if self._point is None:
            self.point_label.setText(self.tr("Point: centre of the map"))
            return
        lon, lat = self._point
        self.point_label.setText(
            self.tr("Point: {lat:.4f}° {ns}, {lon:.4f}° {ew}").format(
                lat=abs(lat),
                ns=self.tr("N") if lat >= 0 else self.tr("S"),
                lon=abs(lon),
                ew=self.tr("E") if lon >= 0 else self.tr("W"),
            )
        )

    def _show_marker(self) -> None:
        if self.marker is None:
            return
        if self._point is None or not self.isVisible():
            self.marker.hide()
            return
        self.marker.setToGeometry(
            QgsGeometry.fromPointXY(QgsPointXY(*self._point)),
            QgsCoordinateReferenceSystem(WGS84),
        )
        self.marker.show()

    def shutdown(self) -> None:
        """The plugin is unloaded: remove the marker and the map tool."""
        if self.marker is not None and self._canvas is not None:
            self._canvas.scene().removeItem(self.marker)
            self.marker = None
        if self._pick_tool is not None and self._canvas is not None:
            self._canvas.unsetMapTool(self._pick_tool)
            self._pick_tool = None
