# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The tallest object of the area of the mission, and the height to fly above
it (top of the Profile section; core/obstacle_height.py).

Unlike the profile below, it needs no flight path: it looks at the whole
area, before the mission is planned. It reads the LiDAR HD height (MNH) and
surface (MNS) models downloaded in the Field section.
"""

from __future__ import annotations

import html
from collections.abc import Callable
from dataclasses import dataclass

from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsPointXY,
    QgsProject,
    QgsTask,
)
from qgis.gui import QgsVertexMarker
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QPushButton, QVBoxLayout, QWidget

from Telepilot_FR.core import lidar, obstacle_height, profile, terrain_models
from Telepilot_FR.gui import messages, obstacle_reader, style
from Telepilot_FR.gui.area_picker import LAMBERT_93
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

WGS84 = "EPSG:4326"


@dataclass(frozen=True)
class Request:
    """What to read, as plain values: the outline and take-off points in
    Lambert-93, and the files of the models."""

    ring: tuple
    takeoffs: tuple  # (name, x, y)
    heights: tuple  # MNH
    surfaces: tuple  # MNS
    grounds: tuple  # ground models: those of a product together, finest first


@dataclass(frozen=True)
class Found:
    """:ivar highest: of the MNH (position in Lambert-93).
    :ivar takeoffs: the tallest top above each take-off point.
    :ivar no_surface: take-off points, but no surface model for the area.
    :ivar surface_partial: the surface model covers a part of the area only.
    :ivar lowest_ground: altitude of the lowest ground of the area, None when no
        ground model covers it all.
    """

    highest: obstacle_height.Highest | None = None
    takeoffs: tuple = ()
    no_surface: bool = False
    surface_partial: bool = False
    lowest_ground: float | None = None


def _lowest_ground(request: Request) -> float | None:
    for paths in request.grounds:
        found = obstacle_reader.highest(paths, request.ring, lowest=True)
        if found is not None and found[3] >= obstacle_height.FULL_COVER:
            return found[0]
    return None


def read(request: Request) -> Found:
    """Read the models (in the background: no QGIS object used)."""
    beyond = obstacle_height.EDGE_M
    found = obstacle_reader.highest(request.heights, request.ring, beyond)
    highest = None if found is None else obstacle_height.Highest(*found)
    takeoffs, no_surface, partial, lowest = [], False, False, None
    if highest is not None and request.takeoffs:
        surface = obstacle_reader.highest(request.surfaces, request.ring, beyond)
        if surface is None:
            no_surface = True
        else:
            top, _x, _y, covered = surface
            partial = covered < obstacle_height.FULL_COVER
            lowest = _lowest_ground(request)
            models = sum(request.grounds, ())
            grounds = []
            for name, x, y in request.takeoffs:
                ground = obstacle_reader.value_at(models, x, y)
                if ground is None:
                    # No ground model there: surface less height above ground.
                    above = obstacle_reader.value_at(request.surfaces, x, y)
                    height = obstacle_reader.value_at(request.heights, x, y)
                    if above is not None and height is not None:
                        ground = above - height
                grounds.append((name, ground))
            takeoffs = obstacle_height.above_takeoffs(top, grounds)
    return Found(highest, tuple(takeoffs), no_surface, partial, lowest)


class _Task(QgsTask):
    def __init__(self, request, on_done):
        super().__init__("Télépilote FR – obstacles", qenum(QgsTask, "Flag.CanCancel"))
        self.request = request
        self.on_done = on_done
        self.found = None
        self.error = ""

    def run(self) -> bool:
        try:
            self.found = read(self.request)
        except obstacle_reader.AreaTooLargeError:
            self.error = "too_large"
        except Exception as e:  # noqa: BLE001 - reported in the block
            self.error = str(e) or type(e).__name__
        return True

    def finished(self, result: bool) -> None:
        if not result:  # cancelled in the task bar of QGIS before it started
            self.error = self.error or "cancelled"
        self.on_done(self.found, self.error)


#: Tasks running (see :func:`task_runner`).
_RUNNING: list[_Task] = []


def task_runner(request, on_done) -> None:
    """Start the reading in QGIS's task manager."""
    task = _Task(request, on_done)
    # Keep the Python wrapper alive until the task ends.
    _RUNNING.append(task)
    task.taskCompleted.connect(lambda: _RUNNING.remove(task))
    task.taskTerminated.connect(lambda: _RUNNING.remove(task))
    QgsApplication.taskManager().addTask(task)


class ObstacleBlock(QWidget):
    """Button and result."""

    def __init__(
        self,
        place: Callable,
        parent=None,
        project=None,
        canvas=None,
        runner: Callable | None = None,
    ):
        """
        :param place: returns ``(outline, zone, restriction_height_m, ceiling)``: the
            ``(lon, lat)`` outline of the area of the mission (empty without
            area), its flight zone or None, the height limit of the drone
            restrictions found by the checks or None, and the ceiling of an
            aerodrome (core/profile.py ``Ceiling``) or None.
        :param runner: ``runner(request, on_done)`` (tests: synchronous).
        """
        super().__init__(parent)
        self._place = place
        self._project = project
        self._canvas = canvas
        self._runner = runner or task_runner
        self._marker = None
        self._busy = False
        self._closed = False
        #: The result shown, and what it was computed for.
        self.found: Found | None = None
        self._key = None
        self.button = QPushButton(self.tr("Find the tallest obstacle of the area"))
        self.button.setToolTip(
            self.tr(
                "Highest object of the LiDAR HD height model (MNH) over the whole "
                "area and 10 m around it, without needing a flight path"
            )
        )
        self.label = style.WrappedHelpLabel("")
        self.label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.label.linkActivated.connect(lambda *_: self.show_on_map())
        self.label.hide()
        layout = QVBoxLayout(self)
        layout.addWidget(self.button)
        layout.addWidget(self.label)
        self.button.clicked.connect(lambda: self.compute())

    # ------------------------------------------------------------------
    def _current_key(self):
        outline, zone, *_limits = self._place()
        takeoffs = () if zone is None else tuple((t.lon, t.lat) for t in zone.takeoffs)
        return (tuple(outline), takeoffs)

    def refresh(self) -> None:
        """The place or its checks changed: a result of another place is
        removed, the limit compared again."""
        if self.found is None and not self.label.text():
            return
        if self._key != self._current_key():
            self.reset()
        elif self.found is not None:
            self._show()

    def reset(self) -> None:
        self.found = self._key = None
        self.label.clear()
        self.label.hide()
        self._remove_marker()

    def _say(self, text: str) -> None:
        self.label.setText(text)
        self.label.show()

    def _request(self) -> Request | None:
        """What to read for the place; says why when there is nothing."""
        outline, zone, *_limits = self._place()
        if len(outline) < 3:
            self._say(
                self.tr("Choose an area as the place (a flight zone, a rectangle…).")
            )
            return None
        project = self._project or QgsProject.instance()
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(WGS84),
            QgsCoordinateReferenceSystem(LAMBERT_93),
            project,
        )

        def l93(lon, lat):
            point = transform.transform(QgsPointXY(lon, lat))
            return point.x(), point.y()

        ring = tuple(l93(lon, lat) for lon, lat in outline)
        box = (
            min(x for x, _ in ring),
            min(y for _, y in ring),
            max(x for x, _ in ring),
            max(y for _, y in ring),
        )
        downloads = lidar.downloads(preferences.personal_root())

        def files(product):
            found = []
            for download in downloads:
                vrt = download.vrts.get(product)
                if not vrt or not download.box_l93:
                    continue
                if lidar.boxes_overlap(lidar.grid_box(download.box_l93), box):
                    path = download.path(vrt)
                    if path.is_file():
                        found.append(str(path))
            return tuple(found)

        heights = files("mnh")
        if not heights:
            self._say(self._no_model_text())
            return None
        takeoffs = ()
        if zone is not None:
            takeoffs = tuple(
                (t.name or str(number), *l93(t.lon, t.lat))
                for number, t in enumerate(zone.takeoffs, start=1)
            )
        grounds = tuple(filter(None, map(files, terrain_models.PRODUCTS)))
        return Request(ring, takeoffs, heights, files("mns"), grounds)

    def _no_model_text(self) -> str:
        return html.escape(
            self.tr(
                "No height model (MNH) downloaded covers the area: in Field > Data "
                "to keep, tick “Height (MNH)” and download it."
            )
        )

    def compute(self) -> bool:
        """:return: False if nothing was started."""
        if self._busy:
            return False
        self.reset()
        request = self._request()
        if request is None:
            return False
        self._key = self._current_key()
        key = self._key
        self._busy = True
        self.button.setEnabled(False)
        self._say(self.tr("Reading the models…"))
        self._runner(request, lambda found, error: self._received(key, found, error))
        return True

    def _received(self, key, found, error: str) -> None:
        if self._closed:
            return
        self._busy = False
        self.button.setEnabled(True)
        if key != self._current_key() or error == "cancelled":
            self.reset()  # asked for the place left, or given up
            return
        if error == "too_large":
            self._say(
                self.tr("The area is too large: {:.0f} km² at most around it.").format(
                    obstacle_height.MAX_BOX_KM2
                )
            )
        elif error:
            self._say(
                html.escape(self.tr("The models could not be read: {}.").format(error))
            )
        elif found is None or found.highest is None:
            self._say(self._no_model_text())
        else:
            self.found = found
            self._show()

    # ------------------------------------------------------------------
    def texts(self) -> tuple[list[str], list[str]]:
        """``(warnings, lines)`` of the result, as plain text."""
        if self.found is None:
            return [], []
        highest = self.found.highest
        _outline, zone, restriction, ceiling = self._place()
        limit = profile.height_limit(
            zone.max_height_m if zone is not None else None, restriction
        ).height_m
        minimum = obstacle_height.minimum_height(highest.value)
        warnings = []
        lines = [
            self.tr("Tallest object: {:.0f} m above the ground under it.").format(
                messages.number(max(0.0, highest.value))
            ),
            self.tr(
                "Following the terrain, fly at {} m or higher ({} m of margin)."
            ).format(minimum, obstacle_height.MARGIN_M),
        ]
        highest_needed = minimum
        lowest = self.found.lowest_ground
        for takeoff in self.found.takeoffs:
            needed = takeoff.needed_m
            highest_needed = max(highest_needed, needed)
            text = (
                self.tr(
                    "Without terrain following, from take-off point “{}”: {} m or "
                    "higher (the highest top is {:.0f} m above it)."
                )
                if takeoff.height_m >= 0
                else self.tr(
                    "Without terrain following, from take-off point “{}”: {} m or "
                    "higher (the highest top is {:.0f} m below it)."
                )
            )
            lines.append(text.format(takeoff.name, needed, abs(takeoff.height_m)))
            if lowest is not None and needed <= limit < takeoff.above(lowest):
                warnings.append(
                    self.tr(
                        "Without terrain following, from take-off point “{}”, the "
                        "drone would be up to {:.0f} m above the lowest ground of the "
                        "area: over the limit of {:.0f} m. Follow the terrain."
                    ).format(takeoff.name, takeoff.above(lowest), limit)
                )
        if ceiling is not None:
            warnings.append(
                self.tr(
                    "An aerodrome also limits the altitude here, to {:.0f} m: compute "
                    "the profile once the route is planned."
                ).format(ceiling.altitude_m)
            )
        if highest_needed > limit:
            warnings.append(
                self.tr(
                    "Above the height limit of {:.0f} m: the whole area cannot "
                    "be flown over with this margin."
                ).format(messages.number(limit))
            )
        if highest.partial:
            warnings.append(
                self.tr(
                    "The model covers {} % of the area only: taller objects may "
                    "stand elsewhere."
                ).format(int(highest.covered * 100))
            )
        elif self.found.surface_partial:
            warnings.append(
                self.tr(
                    "The surface model (MNS) covers a part of the area only: from "
                    "the take-off points, higher tops may stand elsewhere."
                )
            )
        if self.found.no_surface:
            lines.append(
                self.tr(
                    "For the height from the take-off points, download the surface "
                    "model (MNS) too."
                )
            )
        elif self.found.takeoffs and lowest is None:
            lines.append(
                self.tr(
                    "Height above the lowest ground not known: download the ground "
                    "model (MNT) of the whole area too."
                )
            )
        lines.append(
            self.tr(
                "Thin wires, cables and masts may be missing from the model: look at "
                "the place."
            )
        )
        return warnings, lines

    def _show(self) -> None:
        warnings, lines = self.texts()
        color = style.css(style.error_color(self))
        parts = [
            f'<b style="color:{color}">{html.escape(text)}</b>' for text in warnings
        ]
        parts += [html.escape(text) for text in lines]
        parts.append(f'<a href="map">{html.escape(self.tr("Show it on the map"))}</a>')
        self._say("<br>".join(parts))

    def sheet_part(self):
        """For the PDF sheet of the checks, or None without result."""
        if self.found is None or self._key != self._current_key():
            return None
        warnings, lines = self.texts()
        return self.tr("Tallest obstacle of the area"), None, warnings, lines

    # ------------------------------------------------------------------
    def show_on_map(self) -> None:
        """Mark the tallest object and centre the map on it."""
        if self.found is None or self._canvas is None:
            return
        highest = self.found.highest
        point = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem(LAMBERT_93),
            self._canvas.mapSettings().destinationCrs(),
            self._project or QgsProject.instance(),
        ).transform(QgsPointXY(highest.x, highest.y))
        self._remove_marker()
        self._marker = QgsVertexMarker(self._canvas)
        self._marker.setIconType(qenum(QgsVertexMarker, "IconType.ICON_CIRCLE"))
        self._marker.setIconSize(18)
        self._marker.setPenWidth(3)
        self._marker.setColor(QColor(220, 0, 0))
        self._marker.setCenter(point)
        self._canvas.setCenter(point)
        self._canvas.refresh()

    def _remove_marker(self) -> None:
        if self._marker is not None and self._canvas is not None:
            self._canvas.scene().removeItem(self._marker)
        self._marker = None

    def hideEvent(self, event):  # noqa: N802 - Qt override
        super().hideEvent(event)
        self._remove_marker()

    def shutdown(self) -> None:
        self._closed = True
        self._remove_marker()
