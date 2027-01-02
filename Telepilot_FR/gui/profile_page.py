# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Profile* section of the Mission tab: the ground, the surface and the
drone along the flight path of the FlyPath mission (core/profile.py).

Layout (narrow panel)::

    Flight   [Flight 1 (24 waypoints) ▾] [⟳]
    Height   [ 60 m ] above the take-off point, where FlyPath gives none
    [Compute the profile]
    ┌ chart: ground (brown), surface (green), drone (blue), ┐
    │ obstacles (red), 120 m above the ground (orange)      │
    └───────────────────────────────────────────────────────┘
    summary: heights above the ground and the surface, obstacles, limits

The mission is read from FlyPath's layers (its group of the layer tree,
custom property ``flypath_group``): the waypoint layer (``flypath_kind`` =
``waypoints``) gives, for each flight of the mission (``mission``), its
waypoints in order (``seq``) and, with terrain follow, their height above
the take-off point (``flight_height_m``); without it, the height set in
FlyPath is used (read from its panel, or typed here). Nothing of FlyPath is
changed.

The ground is asked to the elevation service of the Géoplateforme; the
surface (buildings and trees) is read in the LiDAR HD surface models (MNS)
downloaded in the Field section, where they cover the path. All of it runs
in a QGIS task.
"""

from __future__ import annotations

import contextlib
import math
from collections.abc import Callable

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsLayerTreeLayer,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
    QgsTask,
)
from qgis.PyQt.QtCore import (
    QCoreApplication,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    pyqtSignal,
)
from qgis.PyQt.QtGui import (
    QBrush,
    QColor,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import flypath, lidar, obstacle_height, profile
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui.list_view import text_flags
from Telepilot_FR.gui.mission_status import ALERT, BUSY, DONE, TODO, State
from Telepilot_FR.gui.verification_page import json_get
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

#: Kinds of FlyPath's waypoint and flight path layers (custom property
#: ``flypath_kind``).
FLYPATH_WAYPOINTS = "waypoints"
FLYPATH_PATH = "path"

#: After layers appear or go, before reading FlyPath's mission again: FlyPath
#: adds them one by one, then puts them in its group.
FLYPATH_DELAY_MS = 300

#: Height used when neither FlyPath nor the user gives one (m).
DEFAULT_HEIGHT_M = 60.0

WGS84 = "EPSG:4326"
LAMBERT_93 = "EPSG:2154"


# ----------------------------------------------------------------------
# The mission of FlyPath
# ----------------------------------------------------------------------
def _number(value) -> float | None:
    """A number of an attribute, None for NULL (a QVariant in PyQt5)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


class FlightPath(list):
    """The waypoints of one flight, in order."""

    #: FlyPath follows the terrain but the heights of this flight could not
    #: be read: the profile uses the height typed for all of them.
    heights_unknown = False


def _flypath_layers(project) -> list:
    group = offline_gui.flypath_group(project)
    if group is None:
        return []
    layers = [
        node.layer()
        for node in group.findLayers()
        if isinstance(node, QgsLayerTreeLayer)
    ]
    return [layer for layer in layers if layer is not None and layer.isValid()]


def _waypoint_layer(project):
    layers = _flypath_layers(project)
    for layer in layers:
        if layer.customProperty("flypath_kind") == FLYPATH_WAYPOINTS:
            return layer
    # An older FlyPath without the kind: the vector layer with a sequence
    # number and a flight number.
    for layer in layers:
        fields = getattr(layer, "fields", None)
        if fields is not None and {"seq", "mission"} <= set(fields().names()):
            return layer
    return None


def _flight_lines(project) -> dict[int, list]:
    """The points of FlyPath's flight path lines (WGS 84), by flight."""
    lines = {}
    for layer in _flypath_layers(project):
        fields = getattr(layer, "fields", None)
        if fields is None or not (
            layer.customProperty("flypath_kind") == FLYPATH_PATH
            # An older FlyPath without the kind: the lines of its group that
            # have a flight number.
            or (
                "mission" in fields().names()
                and layer.geometryType() == Qgis.GeometryType.Line
            )
        ):
            continue
        transform = QgsCoordinateTransform(
            layer.crs(), QgsCoordinateReferenceSystem(WGS84), project
        )
        names = layer.fields().names()
        for feature in layer.getFeatures():
            geometry = feature.geometry()
            if geometry is None or geometry.isEmpty():
                continue
            mission = _number(feature["mission"]) if "mission" in names else 0
            lines[int(mission or 0)] = [
                transform.transform(point) for point in geometry.asPolyline()
            ]
    return lines


def _along_line(number: int, points: list, start: profile.Waypoint) -> FlightPath:
    """A flight of which FlyPath drew the take-off point only: the points of
    its line, at the heights kept by FlyPath's panel with terrain follow."""
    heights = None
    if start.height_m is not None:
        heights = flypath.preview_heights(number)
        # Only if they are those of this line.
        if heights and (
            len(heights) != len(points) or abs(heights[0] - start.height_m) > 0.01
        ):
            heights = None
    flight = FlightPath(
        profile.Waypoint(p.x(), p.y(), heights[i] if heights else None)
        for i, p in enumerate(points)
    )
    flight.heights_unknown = start.height_m is not None and not heights
    return flight


def flypath_flights(project=None) -> list[list[profile.Waypoint]]:
    """The flights of the FlyPath mission shown in the project, each as its
    waypoints in order (WGS 84), or ``[]`` when FlyPath shows none.

    For a DJI Enterprise drone in System mode, FlyPath draws only the
    take-off point of each flight among the waypoints: the others are then
    read along its flight path line.
    """
    project = project or QgsProject.instance()
    try:
        layer = _waypoint_layer(project)
        if layer is None:
            return []
        transform = QgsCoordinateTransform(
            layer.crs(), QgsCoordinateReferenceSystem(WGS84), project
        )
        names = layer.fields().names()
        flights: dict[int, list[tuple[float, profile.Waypoint]]] = {}
        for order, feature in enumerate(layer.getFeatures()):
            geometry = feature.geometry()
            if geometry is None or geometry.isEmpty():
                continue
            point = transform.transform(geometry.asPoint())
            mission = _number(feature["mission"]) if "mission" in names else 0
            seq = _number(feature["seq"]) if "seq" in names else None
            height = (
                _number(feature["flight_height_m"])
                if "flight_height_m" in names
                else None
            )
            flights.setdefault(int(mission or 0), []).append(
                (
                    order if seq is None else seq,
                    profile.Waypoint(point.x(), point.y(), height),
                )
            )
        lines = _flight_lines(project)
        found = []
        for mission, points in sorted(flights.items()):
            flight = FlightPath(
                waypoint for _key, waypoint in sorted(points, key=lambda p: p[0])
            )
            if len(flight) == 1 and len(lines.get(mission, ())) >= 2:
                flight = _along_line(mission, lines[mission], flight[0])
            found.append(flight)
        return found
    except (AttributeError, RuntimeError, TypeError, KeyError):
        # RuntimeError: FlyPath removed its layers meanwhile.
        return []


# ----------------------------------------------------------------------
# The surface: LiDAR HD MNS downloaded in the Data section
# ----------------------------------------------------------------------
def mns_sampler(personal_root=None, project=None) -> Callable:
    """``sample(samples)``: the altitude of the surface at each sample,
    read in the LiDAR HD surface models (MNS) of the downloads that cover
    it; None where none does, and None for the whole path when no download
    covers any of it.

    The settings and the project are read here, in the main thread; the
    function returned runs in the task (it only opens the rasters).
    """
    root = personal_root or preferences.personal_root()
    transform = QgsCoordinateTransform(
        QgsCoordinateReferenceSystem(WGS84),
        QgsCoordinateReferenceSystem(LAMBERT_93),
        project or QgsProject.instance(),
    )

    def sample(samples):
        models = []
        for download in lidar.downloads(root):
            vrt = download.vrts.get("mns")
            if not vrt or not download.box_l93:
                continue
            path = download.path(vrt)
            if path.is_file():
                models.append((lidar.grid_box(download.box_l93), str(path)))
        if not models:
            return None
        providers = {}
        values = []
        for s in samples:
            point = transform.transform(QgsPointXY(s.lon, s.lat))
            value = None
            for box, path in models:
                if not (
                    box[0] <= point.x() <= box[2] and box[1] <= point.y() <= box[3]
                ):
                    continue
                if path not in providers:
                    layer = QgsRasterLayer(path, "mns", "gdal")
                    providers[path] = layer if layer.isValid() else None
                layer = providers[path]
                if layer is None:
                    continue
                read, ok = layer.dataProvider().sample(point, 1)
                if ok and _number(read) is not None:
                    value = float(read)
                    break
            values.append(value)
        return values if any(v is not None for v in values) else None

    return sample


# ----------------------------------------------------------------------
# Background task
# ----------------------------------------------------------------------
class ProfileTask(QgsTask):
    """Compute a profile (:func:`Telepilot_FR.core.profile.run`) in the
    background; ``on_done(profile, error)`` in the main thread."""

    def __init__(self, waypoints, height_m, on_done, fetch=None, surface=None):
        super().__init__(
            QCoreApplication.translate(
                "ProfilePage", "Télépilote FR: profile of the mission"
            )
        )
        self._args = (list(waypoints), float(height_m))
        self._on_done = on_done
        self._fetch = fetch or json_get
        self._surface = surface or mns_sampler()
        self.profile = None
        self.error = ""

    def run(self) -> bool:
        waypoints, height = self._args
        try:
            self.profile = profile.run(waypoints, height, self._fetch, self._surface)
        except Exception as exc:  # noqa: BLE001 - reported, never raised
            self.error = str(exc)
            return False
        return True

    def finished(self, result: bool) -> None:  # noqa: ARG002 - QgsTask API
        self._on_done(self.profile, self.error)


#: Tasks running (see :func:`task_runner`).
_RUNNING: list[ProfileTask] = []


def task_runner(waypoints, height_m, on_done) -> None:
    """Start a :class:`ProfileTask` in QGIS's task manager."""
    task = ProfileTask(waypoints, height_m, on_done)
    # Keep the Python wrapper alive until the task ends.
    _RUNNING.append(task)
    task.taskCompleted.connect(lambda: _RUNNING.remove(task))
    task.taskTerminated.connect(lambda: _RUNNING.remove(task))
    QgsApplication.taskManager().addTask(task)


# ----------------------------------------------------------------------
# The chart
# ----------------------------------------------------------------------
def _nice_step(span: float, count: int = 5) -> float:
    """A round step (1, 2 or 5 × 10ⁿ) cutting ``span`` in about ``count``."""
    if span <= 0:
        return 1.0
    raw = span / count
    power = 10 ** math.floor(math.log10(raw))
    for factor in (1, 2, 5, 10):
        if raw <= factor * power:
            return factor * power
    return 10 * power


#: Colours of the chart.
GROUND = QColor(150, 105, 60)
SURFACE = QColor(60, 140, 60)
DRONE = QColor(0, 100, 210)
OBSTACLE = QColor(200, 30, 40)
LIMIT = QColor(230, 120, 0)


class ProfileChart(QWidget):
    """The profile drawn with QPainter; the values under the mouse are
    shown in a tooltip."""

    MARGINS = (46, 10, 10, 24)  # left, top, right, bottom

    def __init__(self, parent=None):
        super().__init__(parent)
        self.profile: profile.Profile | None = None
        #: Height limit drawn as a dashed line (the 120 m of the open
        #: category, or the lower limit that applies, under the ceiling of an
        #: aerodrome if any), and its height above the ground.
        self.limit = profile.height_limit()
        self.limit_m: float = self.limit.height_m
        self.setMinimumHeight(180)
        self.setSizePolicy(
            qenum(QSizePolicy, "Policy.Expanding"),
            qenum(QSizePolicy, "Policy.Expanding"),
        )
        self.setMouseTracking(True)

    def sizeHint(self):  # noqa: N802 - Qt override
        return QSize(320, 220)

    def set_profile(
        self,
        value: profile.Profile | None,
        limit: profile.HeightLimit | float | None = None,
    ) -> None:
        """Show ``value`` with ``limit`` (a :class:`~profile.HeightLimit`, a
        height above the ground in metres, or None for the 120 m of the
        open category)."""
        self.profile = value
        if not isinstance(limit, profile.HeightLimit):
            limit = profile.HeightLimit(float(limit or profile.OPEN_MAX_HEIGHT_M))
        self.limit = limit
        self.limit_m = limit.height_m
        self.update()

    def limit_line(self) -> list[float | None]:
        """Altitude of the limit at each sample: the ground plus the height
        allowed there."""
        p = self.profile
        if p is None:
            return []
        return [
            g + allowed if g is not None else None
            for g, allowed in zip(p.ground, p.allowed(self.limit))
        ]

    # Ranges -------------------------------------------------------------
    def ranges(self) -> tuple[float, float, float, float] | None:
        """``(xmax, ymin, ymax, limit_shown)`` of the chart, or None."""
        p = self.profile
        if p is None or not p.samples:
            return None
        values = [v for v in p.ground + p.drone() if v is not None]
        if p.surface:
            values += [v for v in p.surface if v is not None]
        values += [
            g + (o.height_m or 0) for o, g in self._obstacle_grounds() if g is not None
        ]
        if not values:
            return None
        ymin, ymax = min(values), max(values)
        # The limit line only when the drone comes within 30 m of it.
        show_limit = any(
            h is not None and allowed is not None and h >= allowed - 30
            for h, allowed in zip(p.above_ground(), p.allowed(self.limit))
        )
        if show_limit:
            line = [v for v in self.limit_line() if v is not None]
            if line:
                ymax = max(ymax, max(line))
        pad = max(5.0, (ymax - ymin) * 0.08)
        return max(p.length_m, 1.0), ymin - pad, ymax + pad, float(show_limit)

    def _ground_at(self, distance: float) -> float | None:
        p = self.profile
        best = min(
            range(len(p.samples)), key=lambda i: abs(p.samples[i].distance_m - distance)
        )
        return p.ground[best]

    def _obstacle_grounds(self):
        if self.profile is None:
            return []
        return [(o, self._ground_at(o.distance_m)) for o in self.profile.obstacles]

    # Drawing ------------------------------------------------------------
    def paintEvent(self, _event):  # noqa: N802 - Qt override
        painter = QPainter(self)
        try:
            self.paint(painter, QRectF(self.rect()))
        finally:
            painter.end()

    def paint(self, painter: QPainter, rect: QRectF) -> None:
        """Draw the chart in ``rect`` (the widget, or an image)."""
        painter.setRenderHint(qenum(QPainter, "RenderHint.Antialiasing"))
        text_colour = self.palette().color(style.palette_role("WindowText"))
        grid_colour = style.muted_color(self)
        grid_colour.setAlpha(90)
        found = self.ranges()
        if found is None:
            painter.setPen(text_colour)
            painter.drawText(
                rect,
                text_flags(qenum(Qt, "AlignmentFlag.AlignCenter")),
                self.tr("No profile computed yet"),
            )
            return
        xmax, ymin, ymax, show_limit = found
        left, top, right, bottom = self.MARGINS
        plot = QRectF(
            rect.left() + left,
            rect.top() + top,
            rect.width() - left - right,
            rect.height() - top - bottom,
        )

        def px(distance):
            return plot.left() + distance / xmax * plot.width()

        def py(altitude):
            return plot.bottom() - (altitude - ymin) / (ymax - ymin) * plot.height()

        # Grid and axes.
        painter.setPen(QPen(grid_colour, 1))
        step = _nice_step(ymax - ymin, 4)
        value = math.ceil(ymin / step) * step
        while value <= ymax:
            painter.setPen(QPen(grid_colour, 1))
            painter.drawLine(
                QPointF(plot.left(), py(value)), QPointF(plot.right(), py(value))
            )
            painter.setPen(text_colour)
            painter.drawText(
                QRectF(rect.left(), py(value) - 8, left - 4, 16),
                text_flags(
                    qenum(Qt, "AlignmentFlag.AlignRight"),
                    qenum(Qt, "AlignmentFlag.AlignVCenter"),
                ),
                f"{value:.0f}",
            )
            value += step
        step = _nice_step(xmax, 4)
        value = 0.0
        while value <= xmax + 1e-6:
            painter.setPen(QPen(grid_colour, 1))
            painter.drawLine(
                QPointF(px(value), plot.top()), QPointF(px(value), plot.bottom())
            )
            painter.setPen(text_colour)
            km = messages.number(value / 1000)
            label = f"{km:g} km" if xmax >= 2000 else f"{value:.0f} m"
            painter.drawText(
                QRectF(px(value) - 40, plot.bottom() + 2, 80, bottom - 2),
                text_flags(
                    qenum(Qt, "AlignmentFlag.AlignHCenter"),
                    qenum(Qt, "AlignmentFlag.AlignTop"),
                ),
                label,
            )
            value += step

        p = self.profile
        distances = [s.distance_m for s in p.samples]

        def polyline(values):
            """Runs of known values, as polygons of points."""
            runs, run = [], QPolygonF()
            for d, v in zip(distances, values):
                if v is None:
                    if run.size():
                        runs.append(run)
                    run = QPolygonF()
                    continue
                run.append(QPointF(px(d), py(v)))
            if run.size():
                runs.append(run)
            return runs

        # The ground, filled.
        for run in polyline(p.ground):
            area = QPainterPath()
            area.moveTo(run[0].x(), plot.bottom())
            for i in range(run.size()):
                area.lineTo(run[i])
            area.lineTo(run[run.size() - 1].x(), plot.bottom())
            area.closeSubpath()
            fill = QColor(GROUND)
            fill.setAlpha(110)
            painter.fillPath(area, QBrush(fill))
            painter.setPen(QPen(GROUND, 1.5))
            painter.drawPolyline(run)
        # The surface.
        if p.surface:
            painter.setPen(QPen(SURFACE, 1.2))
            for run in polyline(p.surface):
                painter.drawPolyline(run)
        # The height limit above the ground.
        if show_limit:
            pen = QPen(LIMIT, 1.2)
            pen.setStyle(qenum(Qt, "PenStyle.DashLine"))
            painter.setPen(pen)
            for run in polyline(self.limit_line()):
                painter.drawPolyline(run)
        # Obstacles: a line crossed from the ground up, a structure as a bar
        # of its height (10 m drawn when the BD TOPO gives none).
        for obstacle, ground in self._obstacle_grounds():
            if ground is None:
                continue
            x = px(obstacle.distance_m)
            if obstacle.kind == profile.POWER_LINE:
                pen = QPen(OBSTACLE, 1.2)
                pen.setStyle(qenum(Qt, "PenStyle.DashLine"))
                painter.setPen(pen)
                height = obstacle.height_m or 25.0
            else:
                painter.setPen(QPen(OBSTACLE, 3))
                height = obstacle.height_m or 10.0
            painter.drawLine(QPointF(x, py(ground)), QPointF(x, py(ground + height)))
        # The drone, and its waypoints.
        painter.setPen(QPen(DRONE, 2))
        drone = p.drone()
        for run in polyline(drone):
            painter.drawPolyline(run)
        painter.setBrush(DRONE)
        for s, altitude in zip(p.samples, drone):
            if s.waypoint and altitude is not None:
                painter.drawEllipse(QPointF(px(s.distance_m), py(altitude)), 2.5, 2.5)

    # Tooltip --------------------------------------------------------------
    def describe_at(self, distance: float) -> str:
        """Values at the sample nearest to ``distance``."""
        p = self.profile
        i = min(
            range(len(p.samples)), key=lambda k: abs(p.samples[k].distance_m - distance)
        )
        lines = [self.tr("At {:.0f} m from the start").format(p.samples[i].distance_m)]
        ground = p.ground[i]
        if ground is not None:
            lines.append(self.tr("Ground: {:.0f} m").format(ground))
        above = p.above_ground()[i]
        if above is not None:
            lines.append(self.tr("Drone: {:.0f} m above the ground").format(above))
        clearance = p.above_surface()[i]
        if clearance is not None:
            lines.append(
                self.tr("{:.0f} m above buildings and trees").format(clearance)
            )
        return "\n".join(lines)

    def mouseMoveEvent(self, event):  # noqa: N802 - Qt override
        found = self.ranges()
        if found is None:
            return
        left, _top, right, _bottom = self.MARGINS
        width = self.width() - left - right
        position = event.position() if hasattr(event, "position") else event.pos()
        if width <= 0 or not left <= position.x() <= self.width() - right:
            QToolTip.hideText()
            return
        distance = (position.x() - left) / width * found[0]
        global_position = (
            event.globalPosition().toPoint()
            if hasattr(event, "globalPosition")
            else event.globalPos()
        )
        QToolTip.showText(global_position, self.describe_at(distance), self)


# ----------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------
class ProfilePage(QWidget):
    """The profile of a flight of the FlyPath mission."""

    #: What :meth:`flight_state` says may have changed.
    stateChanged = pyqtSignal()  # noqa: N815 - Qt signal naming

    def __init__(
        self,
        parent=None,
        project=None,
        runner: Callable | None = None,
        flights: Callable | None = None,
        altitude: Callable | None = None,
        zone: Callable | None = None,
        restriction_height: Callable | None = None,
        restriction_ceiling: Callable | None = None,
    ):
        """
        :param runner: ``runner(waypoints, height_m, on_done)``
            (:func:`task_runner`; the tests give a synchronous one).
        :param flights: returns the flights of the mission
            (:func:`flypath_flights` of the project by default).
        :param altitude: returns the flight altitude set in FlyPath, or
            None (:func:`Telepilot_FR.core.flypath.altitude` by default).
        :param zone: returns the flight zone of the mission area, or None
            (the Mission tab gives the zone chosen in its area picker):
            its height limit applies, and the path is compared with its
            outline.
        :param restriction_height: returns the lowest height limit counted
            from the ground of the drone restrictions found by the checks of
            the area, or None.
        :param restriction_ceiling: returns the lowest ceiling of an
            aerodrome found by the checks of the area (a
            :class:`~Telepilot_FR.core.profile.Ceiling`: a height counted
            from the reference altitude of the aerodrome), or None.
        """
        super().__init__(parent)
        self._project = project
        self._runner = runner or task_runner
        self._flights_of = flights or (lambda: flypath_flights(self._project))
        self._altitude = altitude or flypath.altitude
        self._zone = zone or (lambda: None)
        self._restriction_height = restriction_height or (lambda: None)
        self._restriction_ceiling = restriction_ceiling or (lambda: None)
        self._flights: list[list[profile.Waypoint]] = []
        self._flypath_altitude: float | None = None
        self._busy = False
        self._closed = False
        self._generation = 0  # of the mission: see :meth:`reset`
        self.profile: profile.Profile | None = None
        #: The limit and the zone of the profile shown, and how its path
        #: fits in the zone (None without zone).
        self.limit = profile.height_limit()
        self.zone = None
        self.fit: profile.ZoneFit | None = None
        #: The flight shown (1, 2…), for the PDF sheet.
        self.flight_number = 0
        self._computing = 0
        self._heights_unknown = False  # of the flight computed
        self._limits: tuple | None = None  # of the profile shown
        self._path: tuple | None = None  # the flight computed (_path_of)
        self._warnings: list[str] = []
        self._build_ui()
        self.read_mission()
        # A mission planned or removed while the section is shown: FlyPath's
        # tab beside this one does not hide it, so showing it reads nothing.
        self._read_timer = QTimer(self)
        self._read_timer.setSingleShot(True)
        self._read_timer.setInterval(FLYPATH_DELAY_MS)
        self._read_timer.timeout.connect(lambda: self.read_mission())
        project = self._project or QgsProject.instance()
        project.layersAdded.connect(self._layers_changed)
        project.layersRemoved.connect(self._layers_changed)

    def _layers_changed(self, *_args) -> None:
        self._read_timer.start()

    def _build_ui(self):
        self.caveat_label = style.intro_label(
            self.tr(
                "Ground, buildings, trees and drone along the FlyPath mission. "
                "Look at the place before flying."
            ),
            self.tr("The data have an accuracy of a few metres."),
            warning=True,
        )
        self.flight_combo = QComboBox()
        self.flight_combo.setToolTip(self.tr("Flight of the FlyPath mission"))
        self.reload_button = style.tool_button(
            "update", self.tr("Read the mission of FlyPath again"), self
        )
        flight_row = QHBoxLayout()
        flight_row.addWidget(self.flight_combo, 1)
        flight_row.addWidget(self.reload_button)
        self.height_spin = QDoubleSpinBox()
        self.height_spin.setRange(1, 500)
        self.height_spin.setDecimals(0)
        self.height_spin.setSuffix(" m")
        self.height_spin.setToolTip(
            self.tr(
                "Height of the drone above the take-off point, for the "
                "waypoints whose height FlyPath does not give (without terrain "
                "follow): the altitude set in FlyPath by default"
            )
        )
        form = QFormLayout()
        form.addRow(self.tr("Flight"), flight_row)
        form.addRow(self.tr("Height"), self.height_spin)
        self.compute_button = QPushButton(self.tr("Compute the profile"))
        self.compute_button.setToolTip(
            self.tr(
                "Ask the ground along the path (RGE ALTI) and the obstacles "
                "(BD TOPO), read the LiDAR HD surface models downloaded (Field "
                "section), in the background"
            )
        )
        self.chart = ProfileChart(self)
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        self.summary_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.warning_label = QLabel()
        self.warning_label.setWordWrap(True)
        self.warning_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.warning_label.setStyleSheet(
            f"color: {style.css(style.error_color(self))}; font-weight: bold;"
        )
        self.warning_label.setVisible(False)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        # It may quote the name of a flight zone, written by a colleague.
        self.status_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        layout = QVBoxLayout(self)
        layout.addWidget(self.caveat_label)
        layout.addLayout(form)
        layout.addWidget(self.compute_button)
        layout.addWidget(self.chart, 1)
        layout.addWidget(self.warning_label)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.status_label)
        self.reload_button.clicked.connect(lambda: self.read_mission())
        self.compute_button.clicked.connect(lambda: self.compute())
        self.flight_combo.currentIndexChanged.connect(lambda *_: self.refresh_state())
        self.height_spin.valueChanged.connect(lambda *_: self._show_warnings())

    # Mission --------------------------------------------------------------
    def read_mission(self) -> None:
        """Read the flights of the FlyPath mission and its altitude."""
        if self._closed:
            return
        previous = self.flight_combo.currentIndex()
        self._flights = [f for f in self._flights_of() if len(f) >= 2]
        self.flight_combo.blockSignals(True)
        self.flight_combo.clear()
        for number, flight in enumerate(self._flights, start=1):
            self.flight_combo.addItem(
                self.tr("Flight {} ({} waypoints)").format(number, len(flight))
            )
        if 0 <= previous < self.flight_combo.count():
            self.flight_combo.setCurrentIndex(previous)
        self.flight_combo.blockSignals(False)
        # The altitude of FlyPath replaces the height only when it changed
        # in FlyPath: a height typed here is kept from one reading to the
        # next.
        altitude = self._altitude()
        if altitude and altitude != self._flypath_altitude:
            self.height_spin.setValue(altitude)
        elif self.height_spin.value() <= 1:
            self.height_spin.setValue(DEFAULT_HEIGHT_M)
        self._flypath_altitude = altitude
        self.refresh_state()

    def flight(self) -> list[profile.Waypoint] | None:
        index = self.flight_combo.currentIndex()
        return self._flights[index] if 0 <= index < len(self._flights) else None

    def refresh_state(self) -> None:
        has_flight = self.flight() is not None
        self.flight_combo.setEnabled(has_flight)
        self.compute_button.setEnabled(has_flight and not self._busy)
        if not has_flight and not self._busy:
            self.status_label.setText(self._no_flight_text())
        elif not self._busy and self.profile is None:
            self.status_label.setText("")
        self._show_warnings()

    def _path_of(self, flight) -> tuple:
        """What a profile is computed from: the waypoints and, for those
        without a height of their own, the height typed."""
        points = tuple((round(w.lon, 7), round(w.lat, 7), w.height_m) for w in flight)
        typed = any(height is None for _lon, _lat, height in points)
        return points, self.height_spin.value() if typed else None

    def is_stale(self) -> bool:
        """The profile shown is no longer the one of the flight FlyPath shows:
        planned again since, or at another height. Without any mission shown,
        nothing tells it is not."""
        if self.profile is None or self._path is None or not self._flights:
            return False
        index = self.flight_number - 1
        return not (
            0 <= index < len(self._flights)
            and self._path_of(self._flights[index]) == self._path
        )

    def _show_warnings(self) -> None:
        warnings = list(self._warnings) if self.profile is not None else []
        if self.is_stale():
            warnings.insert(
                0,
                self.tr(
                    "The mission of FlyPath or the height changed since this "
                    "profile: compute it again. It is left out of the PDF sheet."
                ),
            )
        self.warning_label.setText("\n".join(warnings))
        self.warning_label.setVisible(bool(warnings))
        self.stateChanged.emit()

    def flight_state(self) -> State:
        """Where the profile of the FlyPath mission stands, in a few words."""
        if self._busy:
            return State(BUSY, self.tr("asking…"))
        if self.flight() is None:
            return State(TODO, self.tr("no flight path"), self._no_flight_text())
        if self.profile is None:
            return State(TODO, self.tr("to compute"))
        if self.is_stale():
            return State(TODO, self.tr("to compute again"), self.warning_label.text())
        if self._warnings or self.profile.errors:
            return State(
                ALERT,
                self.tr("to read"),
                "\n".join([*self._warnings, self.status_label.text()]).strip(),
            )
        return State(DONE, self.tr("computed"), self.summary_label.text())

    def _no_flight_text(self) -> str:
        """Why there is nothing to compute. With a flight zone chosen above,
        say that the zone is not enough: the profile follows a path."""
        zone = self._zone()
        if zone is None:
            return self.tr(
                "No FlyPath mission shown: plan one in FlyPath (its flight "
                "path and waypoints on the map), then read it again."
            )
        return self.tr(
            "The profile follows a flight path, which the flight zone “{}” alone "
            "does not give: plan the mission over it in FlyPath (its flight path "
            "and waypoints on the map), then read it again."
        ).format(zone.name)

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        if not self._busy:
            self.read_mission()

    def reset(self) -> None:
        """Another mission: forget the profile computed, and ignore the one
        still being computed for the previous mission."""
        self._generation += 1
        self.profile = None
        self.zone = self.fit = self._limits = self._path = None
        self._warnings = []
        self.flight_number = 0
        self.chart.set_profile(None)
        self.warning_label.clear()
        self.warning_label.setVisible(False)
        self.summary_label.clear()
        self.status_label.clear()
        self.read_mission()

    # Computing ------------------------------------------------------------
    def compute(self) -> bool:
        """Compute the profile of the flight chosen (in the background).

        :return: False if nothing was started (busy, no flight).
        """
        if self._busy:
            return False
        # FlyPath redraws its layers in place: read them as they are now.
        self.read_mission()
        flight = self.flight()
        if flight is None:
            return False
        self._busy = True
        self._computing = self.flight_combo.currentIndex() + 1
        heights_unknown = getattr(flight, "heights_unknown", False)
        path = self._path_of(flight)
        self.refresh_state()
        self.status_label.setText(self.tr("Asking the services…"))
        generation = self._generation

        def received(result, error: str) -> None:
            if result is not None and generation == self._generation:
                self._path, self._heights_unknown = path, heights_unknown
            self._received(result, error, generation)

        self._runner(
            flight,
            self.height_spin.value(),
            received,
        )
        return True

    def _received(self, result, error: str, generation: int) -> None:
        if self._closed:
            return  # the plugin was unloaded meanwhile
        self._busy = False
        if generation != self._generation:
            self.status_label.clear()  # asked for the mission left
            self.refresh_state()
            return
        self.refresh_state()
        if result is None:
            self.status_label.setText(
                self.tr("The profile failed: {}.").format(error or self.tr("no answer"))
            )
            return
        self.show_profile(result)

    def show_profile(self, result: profile.Profile) -> None:
        self.profile = result
        self.flight_number = self._computing
        zone = self._zone()
        self.zone = zone
        self._limits = self._limits_now()
        self.limit = profile.height_limit(
            zone.max_height_m if zone is not None else None,
            self._restriction_height(),
            self._restriction_ceiling(),
        )
        self.fit = (
            profile.zone_fit(result.samples, zone.outline) if zone is not None else None
        )
        self.chart.set_profile(result, self.limit)
        warnings, lines = self.texts(result)
        self._warnings = warnings
        self._show_warnings()
        self.summary_label.setText("\n".join(lines))
        self.status_label.setText(
            "\n".join(
                [self.tr("Could not be read: {}").format(e) for e in result.errors]
                + (
                    [self.tr("Many obstacles: some may be missing.")]
                    if result.truncated
                    else []
                )
            )
        )

    def _limits_now(self) -> tuple:
        """What the limits of the profile depend on, besides its path."""
        zone = self._zone()
        return (
            None if zone is None else (zone.id, zone.max_height_m, tuple(zone.outline)),
            self._restriction_height(),
            self._restriction_ceiling(),
        )

    def refresh_limits(self) -> None:
        """The place or its checks changed: the profile shown is compared with
        the limits of the place chosen now (nothing is asked)."""
        if self.profile is not None and self._limits != self._limits_now():
            self.show_profile(self.profile)

    # Texts ----------------------------------------------------------------
    def texts(self, result: profile.Profile) -> tuple[list[str], list[str]]:
        """``(warnings, summary lines)`` of a profile."""
        warnings, lines = [], []
        if self._heights_unknown:
            warnings.append(
                self.tr(
                    "FlyPath follows the terrain but does not give the heights "
                    "of this flight: the profile is computed at a constant "
                    "height above the take-off point."
                )
            )
        lines.append(
            self.tr("Flight path of {:.0f} m.").format(result.length_m)
            if result.takeoff_m is None
            else self.tr("Flight path of {:.0f} m, take-off at {:.0f} m.").format(
                result.length_m, result.takeoff_m
            )
        )
        highest = result.max_above_ground()
        lowest = result.min_above_ground()
        if highest is None:
            lines.append(self.tr("The ground could not be read: no height computed."))
        else:
            lines.append(
                self.tr("Drone from {:.0f} to {:.0f} m above the ground.").format(
                    lowest, highest
                )
            )
            limit = self.limit
            lines.append(
                self.tr("Height limit: {:.0f} m above the ground ({}).").format(
                    limit.height_m, self.limit_source(limit)
                )
            )
            ceiling = limit.ceiling
            if ceiling is not None:
                allowed = [
                    a
                    for a, g in zip(result.allowed(limit), result.ground)
                    if g is not None
                ]
                lines.append(
                    self.tr(
                        "Near an aerodrome: {:.0f} m above its reference altitude "
                        "of {:.0f} m, so at most {:.0f} m of altitude, counted "
                        "from the aerodrome and not from the ground."
                    ).format(ceiling.height_m, ceiling.reference_m, ceiling.altitude_m)
                )
                if allowed and min(allowed) < limit.height_m:
                    lines.append(
                        self.tr(
                            "With the ground under the path, it leaves from {:.0f} "
                            "to {:.0f} m above the ground."
                        ).format(
                            # Below 0, the ceiling is under the ground there.
                            max(0.0, min(allowed)),
                            max(0.0, min(max(allowed), limit.height_m)),
                        )
                    )
            for span in result.spans_above(limit):
                if span.ceiling:
                    warnings.append(
                        self.tr(
                            "Above the altitude of {:.0f} m allowed near the "
                            "aerodrome ({:.0f} m above its reference altitude of "
                            "{:.0f} m) from {:.0f} to {:.0f} m from the start, up "
                            "to {:.0f} m over it."
                        ).format(
                            ceiling.altitude_m,
                            ceiling.height_m,
                            ceiling.reference_m,
                            span.start_m,
                            span.end_m,
                            span.excess_m,
                        )
                    )
                    continue
                warnings.append(
                    self.tr(
                        "Above the limit of {:.0f} m ({}) from {:.0f} to {:.0f} m "
                        "from the start, up to {:.0f} m above the ground."
                    ).format(
                        limit.height_m,
                        self.limit_source(limit),
                        span.start_m,
                        span.end_m,
                        span.highest_m,
                    )
                )
            if lowest < 0:
                warnings.append(
                    self.tr(
                        "The ground is above the drone at {:.0f} m from the start: "
                        "the path goes into the ground (terrain follow off?)."
                    ).format(result.where(result.above_ground(), min))
                )
        clearance = result.min_above_surface()
        if result.surface is None:
            lines.append(
                self.tr(
                    "No LiDAR HD surface model covers the path (Field section): "
                    "buildings and trees are not taken into account."
                )
            )
        elif clearance is not None:
            lines.append(
                self.tr(
                    "Lowest clearance above buildings and trees: {:.0f} m, at "
                    "{:.0f} m from the start (LiDAR HD)."
                ).format(clearance, result.where(result.above_surface(), min))
            )
            if clearance < 0:
                warnings.append(
                    self.tr(
                        "Buildings or trees are above the drone at {:.0f} m from "
                        "the start."
                    ).format(result.where(result.above_surface(), min))
                )
            elif clearance < obstacle_height.MARGIN_M:
                warnings.append(
                    self.tr(
                        "The drone passes {:.0f} m above buildings or trees at "
                        "{:.0f} m from the start: less than {} m."
                    ).format(
                        clearance,
                        result.where(result.above_surface(), min),
                        obstacle_height.MARGIN_M,
                    )
                )
        known = result.surface_known()
        if result.surface is not None and known < obstacle_height.FULL_COVER:
            warnings.append(
                self.tr(
                    "The surface model covers {} % of the path only: buildings and "
                    "trees are not known on the rest."
                ).format(int(known * 100))
            )
        fit = self.fit
        if fit is not None:
            name = self.zone.name
            for start, end, farthest in fit.outside:
                warnings.append(
                    self.tr(
                        "The path leaves the flight zone '{}' from {:.0f} to {:.0f} m "
                        "from the start, up to {:.0f} m out."
                    ).format(name, start, end, farthest)
                )
            if fit.inside:
                lines.append(
                    self.tr("The path stays inside the flight zone '{}'.").format(name)
                )
            if fit.near_edge():
                lines.append(
                    self.tr(
                        "It passes {:.0f} m from the edge of the zone, at {:.0f} m "
                        "from the start: keep a margin for the positioning and "
                        "the wind."
                    ).format(fit.closest_m, fit.closest_at_m)
                )
        if not result.obstacles:
            lines.append(
                self.tr(
                    "No power line crossed, no point structure within {:.0f} m "
                    "(BD TOPO)."
                ).format(profile.OBSTACLE_BUFFER_M)
            )
        for obstacle in result.obstacles:
            lines.append(self.obstacle_text(obstacle))
        return warnings, lines

    def limit_source(self, limit: profile.HeightLimit) -> str:
        """Where a height limit comes from, in words."""
        if limit.source == profile.LIMIT_ZONE and self.zone is not None:
            return self.tr("flight zone '{}'").format(self.zone.name)
        if limit.source == profile.LIMIT_RESTRICTION:
            return self.tr("drone restriction found by the checks")
        return self.tr("open category")

    def sheet_part(self):
        """The profile shown, for the PDF sheet of the checks:
        ``(title, image, warnings, lines)``, or None if none was computed, or
        if it is no longer the one of the flight shown (:meth:`is_stale`)."""
        self.read_mission()  # planned again a moment ago, maybe
        if self.profile is None or self.is_stale():
            return None
        image = QImage(1200, 480, qenum(QImage, "Format.Format_ARGB32"))
        image.fill(QColor("white"))
        chart = ProfileChart()
        chart.set_profile(self.profile, self.limit)
        # Black texts on the white page, whatever the theme of QGIS.
        palette = chart.palette()
        palette.setColor(style.palette_role("WindowText"), QColor("black"))
        chart.setPalette(palette)
        painter = QPainter(image)
        try:
            painter.scale(2, 2)  # sharper: drawn at half size, twice
            chart.paint(painter, QRectF(0, 0, 600, 240))
        finally:
            painter.end()
        chart.deleteLater()
        warnings, lines = self.texts(self.profile)
        title = self.tr("Profile of flight {} of the FlyPath mission").format(
            self.flight_number or 1
        )
        return title, image, warnings, lines

    def obstacle_text(self, obstacle: profile.Obstacle) -> str:
        if obstacle.kind == profile.POWER_LINE:
            return (
                self.tr("Power line {} crossed at {:.0f} m from the start.")
                .format(obstacle.label, obstacle.distance_m)
                .replace("  ", " ")
            )
        if obstacle.height_m:
            return self.tr(
                "{}, {:.0f} m high, {:.0f} m from the path at {:.0f} m from the start."
            ).format(
                obstacle.label or self.tr("Structure"),
                obstacle.height_m,
                obstacle.offset_m,
                obstacle.distance_m,
            )
        return self.tr("{}, {:.0f} m from the path at {:.0f} m from the start.").format(
            obstacle.label or self.tr("Structure"),
            obstacle.offset_m,
            obstacle.distance_m,
        )

    def shutdown(self) -> None:
        """The plugin is unloaded: results arriving later are ignored."""
        self._closed = True
        self._read_timer.stop()
        project = self._project or QgsProject.instance()
        for signal in (project.layersAdded, project.layersRemoved):
            with contextlib.suppress(TypeError, RuntimeError):
                signal.disconnect(self._layers_changed)
