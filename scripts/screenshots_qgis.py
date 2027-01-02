# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Photograph the panel of Télépilote FR; runs inside QGIS.

Started by ``screenshots.py`` (``qgis --code``), never by hand: it writes an
invented team in the libraries of the profile, and refuses any other profile
than the throw-away one made for it.

Each picture is a method of :class:`Studio` registered with ``@shot``: to add
one, write a method that brings the panel to the wanted state and calls
``window``, ``dialog`` or ``menus``. Each gives two pictures: QGIS as a whole,
which has the size asked, to the pixel (a window or a menu is shown over QGIS),
and the panel (``-panel``), the window (``-window``) or the menu (``-alone``)
alone. A picture that fails is reported and does not stop the next ones.
"""

import json
import math
import os
import time
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QImage, QMouseEvent, QPainter, QPalette
from qgis.PyQt.QtWidgets import (
    QApplication,
    QDialog,
    QDockWidget,
    QMenu,
    QScrollArea,
    QToolBar,
)
from qgis.utils import iface, plugins

ORDER = json.loads(os.environ.get("TELEPILOTE_FR_SCREENSHOTS", "{}"))

#: Seconds left to a service before the picture is taken as it is.
WAIT = 120

#: Around a window of the plugin shown over QGIS, in pixels: the margin left to
#: QGIS, and the height of the title drawn (that of the system is not ours).
MARGIN = 24
TITLE = 30

#: The pictures, in order: (name, method name).
SHOTS = []


def shot(name):
    """Register a method of Studio as the picture ``name``."""

    def register(method):
        SHOTS.append((name, method))
        return method

    return register


def pump(seconds=0.3):
    """Let QGIS work (events, drawing, answers of the services)."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)


def text(french, english):
    """The invented names: French, or English for every other language."""
    return french if ORDER["lang"] == "fr" else english


class Studio:
    """The panel, its invented team, and the camera."""

    def __init__(self):
        self.out = Path(ORDER["out"])
        self.taken, self.failed, self.notes = [], [], []
        self.finished = False
        self.current = ""
        self.main = iface.mainWindow()
        self.canvas = iface.mapCanvas()
        self.plugin = plugins["Telepilot_FR"]
        self.dock = self.plugin.dock
        self.lon, self.lat = ORDER["place"]
        self.today = date.today()
        self.day = self.today + timedelta(days=2)

    # ------------------------------------------------------------------
    # Camera
    # ------------------------------------------------------------------
    def photograph(self, widget):
        """The picture of ``widget``: one pixel per point (times --scale), even
        on a screen that has two (macOS, Windows at 150 %)."""
        scale = ORDER["scale"]
        size = widget.size() * scale
        image = QImage(size, QImage.Format.Format_RGB32)
        image.setDevicePixelRatio(scale)
        image.fill(widget.palette().color(QPalette.ColorRole.Window))
        widget.render(image)
        return image

    def hold_size(self):
        """Give QGIS the size asked: a dock that grew may have changed it."""
        size = QSize(*ORDER["size"])
        self.main.setFixedSize(size)
        pump()
        if self.main.size() != size:
            got = self.main.size()
            raise RuntimeError(
                f"QGIS is {got.width()}x{got.height()}: screen too small? (--hidden)"
            )

    def save_over_qgis(self, window, suffix=""):
        """Write ``window`` in the middle of the QGIS window, with its title,
        then alone."""
        image = self.photograph(self.main)
        inside = self.photograph(window)
        width, height = window.width(), window.height()
        left = (self.main.width() - width) // 2
        top = (self.main.height() - height - TITLE) // 2
        frame = QRect(left, top, width, height + TITLE)
        colors = window.palette()
        painter = QPainter(image)
        painter.fillRect(self.main.rect(), QColor(0, 0, 0, 70))
        painter.fillRect(frame.adjusted(-1, -1, 1, 1), QColor(0, 0, 0, 140))
        painter.fillRect(frame, colors.color(QPalette.ColorRole.Window).darker(112))
        painter.setPen(colors.color(QPalette.ColorRole.WindowText))
        painter.setFont(window.font())
        painter.drawText(
            QRect(left, top, width, TITLE),
            Qt.AlignmentFlag.AlignCenter,
            window.windowTitle(),
        )
        painter.drawImage(QPoint(left, top + TITLE), inside)
        painter.end()
        self.save(image, suffix)
        scale = ORDER["scale"]
        alone = frame.adjusted(-1, -1, 1, 1)
        corner, size = alone.topLeft() * scale, alone.size() * scale
        self.save(image.copy(QRect(corner, size)), f"{suffix}-window")

    def fit(self, window, size=None):
        """Keep ``window`` inside the picture."""
        room = QSize(
            self.main.width() - 2 * MARGIN, self.main.height() - 2 * MARGIN - TITLE
        )
        wanted = (QSize(*size) if size else window.size()).boundedTo(room)
        window.resize(wanted)
        pump(1)
        if window.width() > room.width() or window.height() > room.height():
            self.note(f"window larger than the picture: {window.windowTitle()}")

    def save(self, image, suffix=""):
        """Write ``image`` under the current name."""
        name = f"{self.current}{suffix}.png"
        if image.isNull() or not image.save(str(self.out / name)):
            raise OSError(f"cannot write {name}")
        self.taken.append(name)
        self.write_report()

    def settle(self):
        """Wait for the map and the layout, and close the notices of QGIS."""
        pump()
        end = time.monotonic() + WAIT
        while self.canvas.isDrawing() and time.monotonic() < end:
            pump(0.2)
        iface.messageBar().clearWidgets()
        self.main.statusBar().clearMessage()
        pump()

    def window(self, page, suffix=""):
        """QGIS, the panel on ``page``; then the panel alone."""
        self.dock.show_page(page)
        self.hold_size()
        self.canvas.refresh()
        self.settle()
        self.save(self.photograph(self.main), suffix)
        self.save(self.photograph(self.dock.widget()), f"{suffix}-panel")

    def dialog(self, opening, suffix="", size=None):
        """The window opened by ``opening`` over QGIS, closed without saving.

        Most windows are modal: ``opening`` only returns once they are
        closed, so that a timer takes the picture meanwhile.
        """
        self.hold_size()
        self.settle()
        problem, seen = [], []

        def look():
            window = QApplication.activeModalWidget()
            if window is None or seen:
                return
            seen.append(window)
            try:
                self.fit(window, size)
                self.save_over_qgis(window, suffix)
            except Exception as exc:  # noqa: BLE001 - said by the caller
                problem.append(exc)
            finally:
                window.reject() if isinstance(window, QDialog) else window.close()

        timer = QTimer()
        timer.timeout.connect(look)
        timer.start(300)
        try:
            opening()
        finally:
            timer.stop()
        if problem:
            raise problem[0]
        if not seen:
            raise RuntimeError("the window did not open")

    def menus(self, chain, at, first_alone=0, beside=None):
        """Menus opened one from the other, over QGIS; then alone.

        They are drawn where they would open, without being opened: a menu
        shown takes the mouse, and some systems refuse one that no click
        opened.

        :param chain: the menus, each one a submenu of the one before.
        :param at: top left corner of the first one, in the QGIS window.
        :param first_alone: the menus before this one are not in the picture
            of the menu alone.
        :param beside: what is added to it (the button of the menu).
        """
        self.hold_size()
        self.settle()
        image = self.photograph(self.main)
        room = self.main.rect().adjusted(MARGIN, MARGIN, -MARGIN, -MARGIN)
        # The menus alone: nothing of QGIS around them.
        cut = QImage(image.size(), QImage.Format.Format_ARGB32)
        cut.setDevicePixelRatio(ORDER["scale"])
        cut.fill(Qt.GlobalColor.transparent)
        alone = QRect()
        if beside is not None:
            alone = QRect(beside)
            painter = QPainter(cut)
            painter.setClipRect(beside)
            painter.drawImage(0, 0, image)
            painter.end()
        corner = QPoint(at)
        before = QRect()
        for index, menu in enumerate(chain):
            menu.ensurePolished()
            menu.resize(menu.sizeHint())
            frame = QRect(corner, menu.size())
            if frame.right() > room.right():
                # As the system does: on the other side of the menu before.
                left = before.left() - frame.width() if index else room.right()
                frame.moveLeft(min(left, room.right() - frame.width()))
            frame.moveBottom(min(frame.bottom(), room.bottom()))
            following = chain[index + 1] if index + 1 < len(chain) else None
            row = QRect()
            if following is not None:
                row = menu.actionGeometry(following.menuAction())
                row.translate(frame.topLeft())
                corner = QPoint(frame.right(), row.top() - 2)
            lit = menu.palette().color(QPalette.ColorRole.Highlight)
            lit.setAlpha(90)
            drawn = self.photograph(menu)
            for target in (image, cut) if index >= first_alone else (image,):
                painter = QPainter(target)
                painter.fillRect(frame.adjusted(-1, -1, 1, 1), QColor(0, 0, 0, 110))
                painter.drawImage(frame.topLeft(), drawn)
                painter.fillRect(row, lit)
                painter.end()
            if index >= first_alone:
                alone = alone.united(frame)
            before = frame
        self.save(image)
        scale = ORDER["scale"]
        alone = alone.adjusted(-1, -1, 1, 1).intersected(self.main.rect())
        area = QRect(alone.topLeft() * scale, alone.size() * scale)
        self.save(cut.copy(area), "-alone")

    def wait(self, ready, what):
        """Wait for a service; past WAIT seconds, note it and go on."""
        end = time.monotonic() + WAIT
        while not ready():
            if time.monotonic() > end:
                self.note(f"{what}: no answer after {WAIT} s")
                return False
            pump(0.2)
        return True

    def note(self, reason):
        """Something to look at on a picture that was taken."""
        self.notes.append((self.current, reason))

    def write_report(self):
        """After each picture: a crash of QGIS leaves what was done."""
        done = {
            "taken": self.taken,
            "notes": self.notes,
            "failed": self.failed,
            "finished": self.finished,
        }
        Path(ORDER["report"]).write_text(
            json.dumps(done, ensure_ascii=False), encoding="utf-8"
        )

    # ------------------------------------------------------------------
    # Invented team
    # ------------------------------------------------------------------
    def around(self, points):
        """Points in metres around the place, in longitude and latitude."""
        north = 111320.0
        east = north * math.cos(math.radians(self.lat))
        return [(self.lon + x / east, self.lat + y / north) for x, y in points]

    def write_team(self):
        """Drones, pilots, zones, missions and flights that do not exist."""
        from Telepilot_FR.core import deadline, exclusion
        from Telepilot_FR.core.drone import Drone
        from Telepilot_FR.core.flight import Flight
        from Telepilot_FR.core.library import Library
        from Telepilot_FR.core.library_info import create_info
        from Telepilot_FR.core.mission import Mission, Place
        from Telepilot_FR.core.pilot import Pilot
        from Telepilot_FR.core.zone import FlightZone, ProcedureState, Takeoff
        from Telepilot_FR.toolbelt import preferences

        def day(days):
            return (self.today + timedelta(days=days)).isoformat()

        def save(store, item):
            item.modified_by = pilots[0]
            store.save(item)

        pilots = ["Camille Martin", "Alex Durand"]
        preferences.set_user_name(pilots[0])
        root = Path(ORDER["team"])
        root.mkdir(parents=True)
        info = create_info(
            root, text("Équipe terrain", "Field team"), "", preferences.user_name()
        )
        team = Library(info.name, root, id=info.id)
        preferences.set_team_libraries([team])

        self.drone = Drone(
            name=text("Cartographie", "Mapping"),
            manufacturer="DJI",
            model="Mavic 3 Enterprise",
            class_mark="C2",
            mass_g=915,
            serial="EXEMPLE0001",
            operator_number="FRA0000000000000",
            registration="UAS-FR-000000",
            signalling="builtin",
            deadlines=[
                deadline.Deadline(deadline.INSURANCE, until=day(200)),
                deadline.Deadline(deadline.MAINTENANCE, until=day(35)),
            ],
        )
        small = Drone(
            name=text("Repérage", "Scouting"),
            manufacturer="DJI",
            model="Mini 4 Pro",
            class_mark="C0",
            mass_g=249,
            operator_number="FRA0000000000000",
        )
        for drone in (self.drone, small):
            save(team.drone_store(), drone)

        kinds = (deadline.OPEN_A1_A3, deadline.OPEN_A2)
        for name, left in zip(pilots, (900, 40)):
            save(
                team.pilot_store(),
                Pilot(
                    name=name,
                    certificates=[
                        deadline.Deadline(kind, until=day(left)) for kind in kinds
                    ],
                ),
            )

        outline = self.around(
            [(-150, -110), (120, -140), (190, 20), (90, 130), (-130, 100)]
        )
        takeoff = Takeoff(
            *self.around([(-120, -90)])[0], text("Chemin sud", "South track")
        )
        self.zone = FlightZone(
            name=text("Vignes de l'Hortus", "Hortus vineyards"),
            description=text(
                "Parcelles suivies chaque mois", "Plots surveyed every month"
            ),
            outline=outline,
            takeoffs=[takeoff],
            max_height_m=60,
            category="A2",
            planned_from=self.day.isoformat(),
            planned_to=day(4),
            procedures=[
                ProcedureState(
                    "other",
                    text("Accord du propriétaire", "Agreement of the owner"),
                    "obtained",
                    requested=day(-20),
                    obtained=day(-12),
                ),
                ProcedureState(
                    "other",
                    text("Information de la mairie", "Town hall informed"),
                    "requested",
                    requested=day(-3),
                ),
            ],
            exclusion=exclusion.plan("A2", self.drone, 60),
        )
        other = FlightZone(
            name=text("Falaise nord", "North cliff"),
            outline=self.around([(-900, 900), (-600, 880), (-620, 1050), (-880, 1080)]),
            max_height_m=100,
            category="A3",
        )
        for zone in (self.zone, other):
            save(team.zone_store(), zone)

        lons, lats = zip(*outline)
        place = Place(
            "zone",
            self.lon,
            self.lat,
            (min(lons), min(lats), max(lons), max(lats)),
            self.zone.id,
            self.zone.name,
        )
        self.mission = Mission(
            name=text("Orthophoto de janvier", "January orthophoto"),
            day=self.day.isoformat(),
            category="A2",
            drone_id=self.drone.id,
            drone_name=self.drone.name,
            pilot=pilots[0],
            place=place,
        )
        save(team.mission_store(), self.mission)
        done = Mission(
            name=text("Orthophoto de décembre", "December orthophoto"),
            day=day(-28),
            category="A2",
            drone_id=self.drone.id,
            drone_name=self.drone.name,
            pilot=pilots[0],
            place=place,
        )
        save(team.mission_store(), done)
        # Nothing of theirs is looked at: names for the lists and the menus.
        for name, days in (
            (text("Relevé de la falaise", "Cliff survey"), 9),
            (text("Photos après l'orage", "Photos after the storm"), -2),
        ):
            save(
                team.mission_store(),
                Mission(
                    name=name,
                    day=day(days),
                    category="A3",
                    drone_id=small.id,
                    drone_name=small.name,
                    pilot=pilots[1],
                    place=Place(
                        "zone", *other.takeoff(), other.bounds(), other.id, other.name
                    ),
                ),
            )

        flights = (
            (-28, 18, self.drone, pilots[0], done.id, "mapping", 2),
            (-28, 21, self.drone, pilots[0], done.id, "mapping", 2),
            (-41, 12, small, pilots[1], "", "photo", 1),
            (-63, 19, self.drone, pilots[1], "", "mapping", 2),
        )
        morning = (
            datetime.now()
            .astimezone()
            .replace(hour=10, minute=0, second=0, microsecond=0)
        )
        for index, (days, minutes, drone, pilot, mission, purpose, packs) in enumerate(
            flights
        ):
            start = morning + timedelta(days=days, minutes=40 * index)
            team.flight_store().add(
                Flight(
                    name=f"{start:%Y-%m-%d %H%M}",
                    start=start.isoformat(timespec="minutes"),
                    duration_min=minutes,
                    drone_id=drone.id,
                    drone_name=drone.name,
                    pilot=pilot,
                    place=self.zone.name,
                    zone_id=self.zone.id,
                    zone_name=self.zone.name,
                    mission_id=mission,
                    lon=self.lon,
                    lat=self.lat,
                    category="A2" if drone is self.drone else "A1",
                    purpose=purpose,
                    batteries=packs,
                )
            )
        self.plugin._settings_applied()
        pump(1)

    def draw_flight_path(self):
        """Layers like those FlyPath draws, for the Profile section: a survey
        flown at 55 m. FlyPath itself is not needed."""
        rows = []
        for index, y in enumerate(range(-90, 91, 30)):
            ends = [(-100, y), (100, y)]
            rows += ends if index % 2 == 0 else ends[::-1]
        points = [QgsPointXY(*p) for p in self.around([(-120, -90), *rows])]
        project = QgsProject.instance()
        group = project.layerTreeRoot().insertGroup(0, "FlyPath")
        group.setCustomProperty("flypath_group", True)

        def layer(kind, uri, name, features):
            memory = QgsVectorLayer(uri, name, "memory")
            memory.setCustomProperty("flypath_kind", kind)
            memory.setCustomProperty("skipMemoryLayersCheck", 1)
            memory.dataProvider().addFeatures(features)
            memory.updateExtents()
            project.addMapLayer(memory, False)
            group.addLayer(memory)
            return memory.fields()

        def feature(fields, geometry, values):
            made = QgsFeature(fields)
            made.setGeometry(geometry)
            made.setAttributes(values)
            return made

        point_uri = (
            "Point?crs=EPSG:4326&field=seq:integer&field=mission:integer"
            "&field=flight_height_m:double"
        )
        fields = QgsVectorLayer(point_uri, "", "memory").fields()
        layer(
            "waypoints",
            point_uri,
            text("Points de passage", "Waypoints"),
            [
                feature(fields, QgsGeometry.fromPointXY(p), [i, 0, 55.0])
                for i, p in enumerate(points)
            ],
        )
        line_uri = "LineString?crs=EPSG:4326&field=mission:integer"
        fields = QgsVectorLayer(line_uri, "", "memory").fields()
        layer(
            "path",
            line_uri,
            text("Trajet", "Flight path"),
            [feature(fields, QgsGeometry.fromPolylineXY(points), [0])],
        )

    # ------------------------------------------------------------------
    # Set-up
    # ------------------------------------------------------------------
    def prepare(self):
        """The window, the map and the team, before the first picture."""
        from Telepilot_FR.core import nextcloud

        # The synchronised folders of the person who takes the pictures are
        # looked for by the settings and the first steps: not shown.
        nextcloud.config_candidates = lambda *_args, **_kwargs: []
        self.plugin._found = []
        if ORDER["theme"]:
            QgsApplication.setUITheme(ORDER["theme"])
        iface.newProject(False)
        self.main.showNormal()
        self.hold_size()
        for dock in self.main.findChildren(QDockWidget):
            dock.setVisible(dock is self.dock or dock.objectName() == "Layers")
        self.dock.show()
        self.dock.raise_()
        layers = self.main.findChild(QDockWidget, "Layers")
        width = ORDER["size"][0]
        pump(1)
        self.main.resizeDocks(
            [layers, self.dock],
            [round(width * 0.21), round(width * 0.36)],
            Qt.Orientation.Horizontal,
        )
        self.write_team()
        if ORDER["sia"]:
            self.plugin.layers_page.import_sia(ORDER["sia"])
        self.add_layers("plan_ign")
        self.frame(700)

    def add_layers(self, *ids):
        """Add layers of the catalogue as the Layers tab does; its ticks are
        put back as they were."""
        page = self.plugin.layers_page
        ticked = page.checked_ids()
        try:
            page.set_checked(ids)
            report = page.add_checked()
        finally:
            page.set_checked(ticked)
        for title, reason in report.failed:
            self.note(f"{title}: {reason[:80]}")

    def frame(self, half_side_m):
        """The map around the place."""
        side = half_side_m
        corners = self.around([(-side, -side), (side, side)])
        project = QgsProject.instance()
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"), project.crs(), project
        )
        box = QgsRectangle(QgsPointXY(*corners[0]), QgsPointXY(*corners[1]))
        self.canvas.setExtent(transform.transformBoundingBox(box))
        self.canvas.refresh()

    def section(self, name):
        """The Mission tab on the invented mission, at one of its sections."""
        page = self.plugin.zone_page
        if not page.missions.open_by_id(self.mission.id):
            raise RuntimeError("the mission was not opened")
        self.plugin.show_mission(name)
        self.frame(450)
        pump(0.5)
        return page

    # ------------------------------------------------------------------
    # Pictures
    # ------------------------------------------------------------------
    @shot("layers")
    def layers(self):
        page = self.plugin.layers_page
        for index in range(2):  # regulation, protected areas
            page.tree.topLevelItem(index).setExpanded(True)
        self.window(page)

    @shot("zones")
    def zones(self):
        page = self.plugin.zones_page
        page.select_zone(self.zone.id)
        page.zoom_to_selected()
        self.window(page)

    def plugin_menus(self, *chain):
        """Plugins > Télépilote FR > chain; alone: what is after Plugins for
        one menu, the chain for more."""
        plugins_menu = iface.pluginMenu()
        entries = self.plugin.main_menu
        ours = next(
            entry.menu()
            for entry in plugins_menu.actions()
            if entry.menu() is not None
            and entries.new_mission in entry.menu().actions()
        )
        bar = self.main.menuBar()
        # Empty where the menu bar is that of the system (macOS).
        place = bar.actionGeometry(plugins_menu.menuAction())
        corner = bar.mapTo(self.main, place.bottomLeft())
        self.menus([plugins_menu, ours, *chain], corner, len(chain))

    @shot("menu")
    def menu(self):
        """Plugins > Télépilote FR > Open a mission."""
        missions = self.plugin.main_menu.missions_menu
        missions.rebuild()
        self.plugin_menus(missions)

    @shot("menu-layers")
    def menu_layers(self):
        """Plugins > Télépilote FR > Layers > Base maps, the one shown ticked."""
        layers = self.plugin.main_menu.layers_menu
        layers.refresh()
        self.plugin_menus(layers, layers.themes[-1][0])

    @shot("menu-button")
    def menu_button(self):
        """The arrow of the button, in the Drones toolbar."""
        toolbar = self.main.findChild(QToolBar, "DroneToolbar")
        toolbar.show()
        pump()
        button = toolbar.widgetForAction(self.plugin.action_show)
        missions = self.plugin.main_menu.button_menu
        missions.rebuild()
        place = QRect(button.mapTo(self.main, QPoint(0, 0)), button.size())
        corner = place.bottomLeft() + QPoint(0, 1)
        self.menus([missions], corner, beside=place)

    @shot("menu-map")
    def menu_map(self):
        """A right click in the flight zone: the menu is the one QGIS makes,
        photographed when it is about to be shown, then closed."""
        self.plugin.zones_page.select_zone(self.zone.id)
        self.plugin.zones_page.zoom_to_selected()
        self.dock.show_page(self.plugin.zones_page)
        iface.actionPan().trigger()
        self.hold_size()
        self.settle()
        project = QgsProject.instance()
        degrees = QgsCoordinateReferenceSystem("EPSG:4326")
        to_map = QgsCoordinateTransform(degrees, project.crs(), project)
        place = to_map.transform(QgsPointXY(self.lon, self.lat))
        pixel = self.canvas.getCoordinateTransform().transform(place)
        click = QPoint(round(pixel.x()), round(pixel.y()))
        view = self.canvas.viewport()
        problem, seen = [], []

        def about_to_show(menu, _event):
            seen.append(menu)
            try:
                ours = menu.findChildren(QMenu)[-1]
                self.menus([menu, ours], view.mapTo(self.main, click))
            except Exception as exc:  # noqa: BLE001 - said below
                problem.append(exc)
            # Once shown, it waits for a choice: none is made.
            QTimer.singleShot(0, menu.close)
            QTimer.singleShot(500, menu.close)

        self.canvas.contextMenuAboutToShow.connect(about_to_show)
        try:
            right = Qt.MouseButton.RightButton
            for kind, held in (
                (QEvent.Type.MouseButtonPress, right),
                (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton),
            ):
                where = QPointF(click), QPointF(view.mapToGlobal(click))
                event = QMouseEvent(
                    kind, *where, right, held, Qt.KeyboardModifier.NoModifier
                )
                QApplication.sendEvent(view, event)
        finally:
            self.canvas.contextMenuAboutToShow.disconnect(about_to_show)
        if problem:
            raise problem[0]
        if not seen:
            raise RuntimeError("the menu of the map did not open")

    @shot("zone-exclusion")
    def zone_exclusion(self):
        self.plugin.zones_page.select_zone(self.zone.id)
        self.dialog(self.plugin.zones_page.edit_exclusion)

    @shot("zone-procedures")
    def zone_procedures(self):
        self.plugin.zones_page.select_zone(self.zone.id)
        self.dialog(self.plugin.zones_page.edit_procedures)

    @shot("mission-checks")
    def mission_checks(self):
        page = self.section("checks")
        page.checks.check()
        self.wait(lambda: not page.checks._busy, "checks")
        if page.checks.report is not None and page.checks.report.unanswered:
            self.note("the services did not answer")
        self.window(page)

    @shot("mission-field")
    def mission_field(self):
        page = self.section("field")
        for name, section in (("-offline", page.offline), ("-data", page.data)):
            page.field.show_page(section)
            self.window(page, name)

    @shot("mission-profile")
    def mission_profile(self):
        self.draw_flight_path()
        page = self.section("profile")
        page.profile.read_mission()
        if not page.profile.compute():
            raise RuntimeError("the flight path was not read")
        self.wait(lambda: not page.profile._busy, "profile")
        if page.profile.profile is None:
            self.note(page.profile.status_label.text() or "no profile")
        # The chart is under the tallest obstacle: brought into view.
        for area in page.sections.currentWidget().findChildren(QScrollArea) or [
            page.sections.currentWidget()
        ]:
            if isinstance(area, QScrollArea):
                area.ensureWidgetVisible(page.profile.chart)
        self.window(page)

    @shot("mission-weather")
    def mission_weather(self):
        page = self.section("weather")
        page.wind.refresh()
        self.wait(lambda: not page.wind._busy, "forecast")
        if page.wind.forecast is None:
            self.note("no forecast")
        page.wind.choose_map("open-meteo")
        if page.wind.make_map():
            self.wait(lambda: not page.wind._grid_busy, "wind map")
            self.frame(2500)
        self.window(page)

    @shot("missions-list")
    def missions_list(self):
        self.dialog(self.plugin.zone_page.missions.show_all)

    @shot("team")
    def team(self):
        tab = self.plugin.drones_tab
        inventory = tab.inventory
        inventory.show_drone(self.drone.id)
        for name, section in (
            ("-pilots", tab.pilots),
            ("-drones", inventory),
            ("-flights", tab.log),
        ):
            tab.sections.setCurrentWidget(section)
            tree = getattr(section, "tree", None)
            if section is not inventory and tree is not None:
                first = tree.topLevelItem(0)
                if first is not None:
                    tree.setCurrentItem(first.child(0) or first)
            self.window(tab, name)

    @shot("drone-form")
    def drone_form(self):
        self.plugin.drones_page.show_drone(self.drone.id)
        self.dialog(self.plugin.drones_page.edit_selected)

    @shot("first-steps")
    def first_steps(self):
        self.plugin.show_first_steps()
        window = self.plugin.first_steps
        self.hold_size()
        self.fit(window)
        self.save_over_qgis(window)
        window.close()

    @shot("settings")
    def settings(self):
        self.dialog(self.plugin.open_settings, size=(1000, 850))

    @shot("about")
    def about(self):
        self.dialog(self.plugin.show_about)

    # ------------------------------------------------------------------
    def run(self):
        """Every picture asked, whatever happens to the others."""
        self.current = "start"
        self.prepare()
        only = [word.lower() for word in ORDER["only"]]
        for name, method in SHOTS:
            if only and not any(word in name for word in only):
                continue
            self.current = name
            try:
                method(self)
            except Exception as exc:  # noqa: BLE001 - reported, next one
                traceback.print_exc()
                self.failed.append((name, f"{type(exc).__name__}: {exc}"))
            self.write_report()
        if not self.taken and not self.failed:
            names = ", ".join(name for name, _method in SHOTS)
            self.failed.append((" ".join(only), f"no such picture among {names}"))


def start():
    """Take the pictures, then leave QGIS at once.

    ``os._exit``: the profile is thrown away, and a normal exit would ask to
    save the project.
    """
    studio = None
    try:
        studio = Studio()
        studio.run()
        studio.finished = True
    except Exception as exc:  # noqa: BLE001 - told by screenshots.py
        traceback.print_exc()
        if studio is not None:
            studio.failed.append((studio.current, f"{type(exc).__name__}: {exc}"))
    finally:
        if studio is not None:
            studio.write_report()
        os._exit(0)


def is_our_profile():
    """True on the throw-away profile only: the script writes in libraries."""
    if not ORDER:
        return False
    active = Path(QgsApplication.qgisSettingsDirPath()).resolve()
    return active == Path(ORDER["profile"]).resolve()


if is_our_profile():
    QTimer.singleShot(4000, start)
else:
    print("screenshots_qgis.py is started by scripts/screenshots.py")
