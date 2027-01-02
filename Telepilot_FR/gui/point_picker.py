# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The take-off point: chosen once, used by the checks and the weather.

Layout (narrow panel)::

    Point: 43.6108° N, 3.8767° E  [Address…] [Flight zone ▾]  marked on
    [Map centre] [Pick on map] [FlyPath mission]               the map

* the point: the centre of the map, a point clicked on the map (**Pick on
  map**), the centre of the FlyPath mission shown in the project, an address, a
  place or coordinates (**Address…**, gui/place_dialog.py), or a
  take-off point of a flight zone (gui/zones_page.py), whose zone is then
  kept with the checks and the flight logged (:meth:`PointPicker.zone`);
* it is marked on the map (an orange circle) while the picker is shown;
* :class:`PointPicker` is part of the place of the Mission tab
  (gui/area_picker.py, choice *Point*); the Weather and Checks sections also
  make their own when used alone (tests).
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
from qgis.PyQt.QtWidgets import (
    QHBoxLayout,
    QMenu,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import offline
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui import place_dialog, style
from Telepilot_FR.gui.share import names_apart
from Telepilot_FR.toolbelt.compat import qenum

WGS84 = "EPSG:4326"


class PointPicker(QWidget):
    """The take-off point, its buttons and its marker on the map."""

    #: The point changed (``point()`` gives it).
    changed = pyqtSignal()
    #: A point could not be taken (the reason, translated).
    failed = pyqtSignal(str)
    #: The map is about to go to a place searched: (longitude, latitude).
    placeFound = pyqtSignal(float, float)  # noqa: N815 - Qt signal naming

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
        #: The flight zones offered (set_zones), and the one whose take-off
        #: point is used, with the name of that take-off point.
        self._zones: list = []
        self._zone = None
        self._takeoff_name = ""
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

        self.point_label = style.plain_label()
        self.centre_button = QPushButton(self.tr("Map centre"))
        self.centre_button.setToolTip(self.tr("Use the centre of the map"))
        self.pick_button = QPushButton(self.tr("Pick on map"))
        self.pick_button.setToolTip(self.tr("Click the take-off point on the map"))
        self.flypath_button = QPushButton(self.tr("FlyPath mission"))
        self.flypath_button.setToolTip(
            self.tr("The centre of the mission shown by FlyPath")
        )
        self.address_button = QToolButton()
        self.address_button.setText(self.tr("Address…"))
        self.address_button.setToolTip(
            self.tr("Search an address, a place name, or type coordinates")
        )
        self.zone_button = QToolButton()
        self.zone_button.setText(self.tr("Flight zone"))
        self.zone_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        self.zone_menu = QMenu(self)
        self.zone_button.setMenu(self.zone_menu)
        top = QHBoxLayout()
        top.addWidget(self.point_label, 1)
        top.addWidget(self.address_button)
        top.addWidget(self.zone_button)
        row = QHBoxLayout()
        row.addWidget(self.centre_button)
        row.addWidget(self.pick_button)
        row.addWidget(self.flypath_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(top)
        layout.addLayout(row)

        self.centre_button.clicked.connect(lambda: self.use_map_centre())
        self.pick_button.clicked.connect(lambda: self.start_picking())
        self.flypath_button.clicked.connect(lambda: self.use_flypath())
        self.address_button.clicked.connect(lambda: self.find_place())
        self.zone_menu.aboutToShow.connect(lambda: self._fill_zone_menu())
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
        self.address_button.setEnabled(enabled)
        self.flypath_button.setEnabled(enabled)
        self.pick_button.setEnabled(enabled and self._canvas is not None)
        self.zone_button.setEnabled(enabled and bool(self._zones))
        self.zone_button.setToolTip(
            self.tr("A take-off point of a flight zone")
            if self._zones
            else self.tr("No flight zone yet: create one in the Flight zones tab")
        )

    # ------------------------------------------------------------------
    # The point
    # ------------------------------------------------------------------
    def set_point(self, lon: float, lat: float, zone=None, takeoff_name="") -> None:
        """Use (lon, lat), WGS 84 degrees, as the take-off point.

        :param zone: the flight zone of this point (:meth:`use_zone`); any
            other point leaves the zone.
        """
        self._point = (lon, lat)
        self._zone = zone
        self._takeoff_name = takeoff_name if zone is not None else ""
        self._show_point()
        self._show_marker()
        self.changed.emit()

    def point(self) -> tuple[float, float] | None:
        return self._point

    def zone(self):
        """The flight zone of the point, or None (core/zone.py)."""
        return self._zone

    def takeoff_name(self) -> str:
        """The name of the take-off point of the zone, "" if none."""
        return self._takeoff_name

    # ------------------------------------------------------------------
    # Flight zones
    # ------------------------------------------------------------------
    def set_zones(self, zones) -> None:
        """The flight zones offered by the Flight zone button (those with a
        take-off point or an outline). The zone in use is replaced by its
        new version, or left if it is gone (the point stays)."""
        self._zones = [z for z in zones if z.takeoff() is not None]
        if self._zone is not None:
            found = next((z for z in self._zones if z.id == self._zone.id), None)
            self._zone = found
            if found is None:
                self._takeoff_name = ""
            self._show_point()
        self.set_enabled(self.centre_button.isEnabled())

    def zones(self) -> list:
        return list(self._zones)

    def use_zone(self, zone, index: int = 0) -> bool:
        """Take-off point ``index`` of ``zone`` (the centre of its outline
        if it has none)."""
        if index < len(zone.takeoffs):
            takeoff = zone.takeoffs[index]
            self.set_point(takeoff.lon, takeoff.lat, zone, takeoff.name)
            return True
        found = zone.takeoff()
        if found is None:
            return False
        self.set_point(*found, zone, self.tr("centre"))
        return True

    def _fill_zone_menu(self) -> None:
        """One entry per zone; a sub-menu for a zone of several take-off
        points."""
        self.zone_menu.clear()
        # clear() leaves the sub-menus made by addMenu (children of the
        # menu): removed too, or they would pile up at each opening.
        for sub in self.zone_menu.findChildren(QMenu):
            sub.deleteLater()
        names = names_apart(self._zones)
        for zone in self._zones:
            if len(zone.takeoffs) > 1:
                sub = self.zone_menu.addMenu(style.menu_text(names[zone.id]))
                for index, takeoff in enumerate(zone.takeoffs):
                    action = sub.addAction(
                        takeoff.name or self.tr("Take-off {}").format(index + 1)
                    )
                    action.triggered.connect(
                        lambda *_, z=zone, i=index: self.use_zone(z, i)
                    )
            else:
                action = self.zone_menu.addAction(style.menu_text(names[zone.id]))
                action.triggered.connect(lambda *_, z=zone: self.use_zone(z))

    def _to_wgs84(self, x: float, y: float, crs) -> tuple[float, float]:
        transform = QgsCoordinateTransform(
            crs, QgsCoordinateReferenceSystem(WGS84), self.project()
        )
        point = transform.transform(QgsPointXY(x, y))
        return point.x(), point.y()

    def point_or_centre(self, centre: bool = False) -> tuple[float, float] | None:
        """The point, or the centre of the map while none is chosen (or if
        ``centre``); None without a map."""
        if self._point is not None and not centre:
            return self._point
        if self._canvas is None:
            return None
        middle = self._canvas.extent().center()
        crs = self._canvas.mapSettings().destinationCrs()
        try:
            return self._to_wgs84(middle.x(), middle.y(), crs)
        except Exception:  # noqa: BLE001 - QgsCsException: outside the CRS
            return None

    def use_map_centre(self) -> bool:
        found = self.point_or_centre(centre=True)
        if found is None:
            return False
        self.set_point(*found)
        return True

    def find_place(self) -> bool:
        """Search an address or a place: the point, or only the map on it."""
        chosen = place_dialog.ask_place(
            (place_dialog.USE, place_dialog.CENTRE), self.window()
        )
        if chosen is None:
            return False
        action, place = chosen
        self.placeFound.emit(place.lon, place.lat)
        place_dialog.centre_map(self._canvas, place)
        if action == place_dialog.USE:
            self.set_point(place.lon, place.lat)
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
        text = self.tr("Point: {lat:.4f}° {ns}, {lon:.4f}° {ew}").format(
            lat=abs(lat),
            ns=self.tr("N") if lat >= 0 else self.tr("S"),
            lon=abs(lon),
            ew=self.tr("E") if lon >= 0 else self.tr("W"),
        )
        if self._zone is not None:
            text += "\n" + self.tr("Flight zone: {} ({})").format(
                self._zone.name, self._takeoff_name
            )
        self.point_label.setText(text)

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
