# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Flight log* section of the Team tab (core/flight.py).

Layout (narrow panel)::

    [New flight…] [All drones ▾] [All pilots ▾]
    ┌─────────────────────────────────────────────┐
    │ 21/12/2026 14:30 – Montpellier              │  two-line list,
    │   Mavic · S. Théry · 25 min · A2 · ⚠        │  newest first
    └─────────────────────────────────────────────┘
    [        Edit…        ] [⋯]   Duplicate, Delete, Export CSV, Map
    Libraries: Personal, Team

* the flights of every available library, newest first, filtered by
  drone and by pilot;
* a new flight is written in the library chosen (the library of its drone
  by default: a team drone, the team log); "Debrief" of the
  checks opens the same form filled in (:meth:`FlightLogPage.new_from_report`);
* the totals of each drone (flights, hours) are shown in the inventory
  through the annotators (:meth:`FlightLogPage.annotation`), with a
  warning when a drone with flights is deleted;
* **Export CSV** writes the flights shown; **Map** puts their take-off
  points in a layer of the project (:func:`show_on_map`), which reads a
  GeoPackage rewritten by the plugin (core/map_files.py says where) and then
  follows the list: flights added or changed, also by a colleague.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPointXY,
    QgsProject,
    QgsTextFormat,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import (
    QCoreApplication,
    QDate,
    QDateTime,
    Qt,
    QTime,
    pyqtSignal,
)
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QCompleter,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR import api
from Telepilot_FR.core import exclusion, flight_details, links, map_files
from Telepilot_FR.core import flight as flight_log
from Telepilot_FR.core import library as library_kinds
from Telepilot_FR.core.annotators import DroneAnnotation
from Telepilot_FR.core.drone import rule_class
from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.item_store import ItemChangedError, ItemStoreError
from Telepilot_FR.core.library import Library
from Telepilot_FR.gui import layer_tree, map_layers, messages, style
from Telepilot_FR.gui.dialogs import ask_yes_no
from Telepilot_FR.gui.layer_loader import find_by_property, prepare_empty_project
from Telepilot_FR.gui.layer_styles import halo
from Telepilot_FR.gui.library_watcher import LibraryWatcher
from Telepilot_FR.gui.list_view import (
    BADGES_ROLE,
    PATH_ROLE,
    STATE_ERROR,
    STATE_ROLE,
    SUBTITLE_ROLE,
    setup_two_line_tree,
)
from Telepilot_FR.gui.map_notice import MapNotice
from Telepilot_FR.gui.mission_header import team_issues
from Telepilot_FR.gui.share import names_apart
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import QAction, qenum
from Telepilot_FR.toolbelt.log_handler import CRITICAL, WARNING, PlgLogger

(COL_FLIGHT, COL_DRONE, COL_PILOT, COL_DURATION, COL_CATEGORY, COL_LIBRARY) = range(6)

#: Custom property of the layer of the take-off points of the log.
LAYER_PROPERTY = "telepilote_fr_flight_log"


def _start_text(flight: Flight) -> str:
    moment = flight.moment
    return messages.time_text(moment) if moment else flight.start


# ----------------------------------------------------------------------
# Map
# ----------------------------------------------------------------------
TABLE = map_layers.Table(
    "flights",
    "Point",
    "&field=start:string(30)&field=drone:string(80)"
    "&field=pilot:string(80)&field=duration_min:integer&field=place:string(120)"
    "&field=category:string(10)&field=id:string(64)&field=library:string(80)",
)


class LogShown(NamedTuple):
    """What :func:`show_on_map` did."""

    layer: object
    foreign: bool = False  # left as it was: from libraries not available here
    pending_save: bool = False  # to go next to the project once saved


def find_layer(project=None):
    """The flight log layer of the plugin in the project, or None."""
    return find_by_property(project or QgsProject.instance(), LAYER_PROPERTY)


def _style(layer) -> None:
    layer.renderer().setSymbol(
        QgsMarkerSymbol.createSimple(
            {
                "name": "triangle",
                "color": "0,100,210,220",
                "outline_color": "255,255,255,230",
                "outline_width": "0.3",
                "size": "3.2",
            }
        )
    )
    settings = QgsPalLayerSettings()
    settings.fieldName = "start"
    text = QgsTextFormat()
    text.setSize(7.5)
    text.setColor(QColor(30, 30, 30))
    halo(text)
    settings.setFormat(text)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    layer.setLabelsEnabled(True)


def _prepare_project(project, records: list, canvas, bridge) -> bool:
    """A project in metres for its first layer, the flights."""
    if not records:
        return False
    place = records[0][0].asPoint()  # WGS 84
    crs_id = exclusion.metric_crs(place.x(), place.y())
    return prepare_empty_project(project, crs_id, canvas, bridge)


def _frame(canvas, project, records: list) -> None:
    """Show all the flights on ``canvas``."""
    rect = records[0][0].boundingBox()
    for geometry, _attributes in records[1:]:
        rect.combineExtentWith(geometry.boundingBox())
    rect = QgsCoordinateTransform(
        QgsCoordinateReferenceSystem("EPSG:4326"),
        canvas.mapSettings().destinationCrs(),
        project,
    ).transformBoundingBox(rect)
    rect.scale(1.3)
    rect.grow(250)  # a single place: some room around it
    canvas.setExtent(rect)
    canvas.refresh()


def show_on_map(
    flights,
    project=None,
    name: str = "",
    *,
    tokens: dict | None = None,
    own=(),
    create: bool = True,
    relocate: bool = False,
    force: bool = False,
    canvas=None,
    bridge=None,
) -> LogShown | None:
    """Put the take-off points of ``flights`` in the GeoPackage of the flight
    log and show it in its layer (made once, then updated: its style is never
    replaced).

    :param tokens: ``{flight id: token of its library}``; ``own``, ``relocate``
        and ``force``: see :func:`~Telepilot_FR.gui.map_layers.put`.
    :param create: add the layer to a project that has none (only when a
        flight has a point).
    :param canvas: map canvas, and ``bridge``
        (``iface.layerTreeCanvasBridge()``): a project with no layer yet is
        set to a CRS in metres and framed on the flights.
    :return: None when the project has no layer and gets none.
    :raises map_layers.MapFileError: when the file cannot be written.
    """
    project = project or QgsProject.instance()
    tokens = tokens or {}
    placed = [f for f in flights if f.lon is not None and f.lat is not None]
    layer = find_layer(project)
    if layer is None and (not create or not placed):
        return None
    current = map_layers.layer_file(layer)
    if layer is not None and layer.providerType() == "memory":
        # The temporary layer of an earlier version.
        name = name or layer.name()
        project.removeMapLayer(layer.id())
        layer = None
    records = [
        (
            QgsGeometry.fromPointXY(QgsPointXY(flight.lon, flight.lat)),
            {
                "start": _start_text(flight),
                "drone": flight.drone_name,
                "pilot": flight.pilot,
                "duration_min": flight.duration_min,
                "place": flight.place,
                "category": flight.category,
                "id": flight.id,
                "library": tokens.get(flight.id, ""),
            },
        )
        for flight in placed
    ]
    path, foreign = map_layers.put(
        project.fileName(),
        map_files.FLIGHTS_FILE,
        [TABLE],
        {TABLE.name: records},
        own=own,
        current=current,
        relocate=relocate,
        force=force,
    )
    if layer is None:
        empty = _prepare_project(project, records, canvas, bridge)
        layer = map_layers.new_layer(path, TABLE, name or "Flight log")
        layer.setCustomProperty(LAYER_PROPERTY, True)
        _style(layer)
        project.addMapLayer(layer, False)
        layer_tree.insert_layer(project, layer, layer_tree.FLIGHT_LOG)
        if empty and canvas is not None:
            _frame(canvas, project, records)
    elif not map_layers.point_to(layer, path, TABLE):
        _style(layer)
    map_layers.reload(layer)
    return LogShown(
        layer,
        foreign,
        map_files.save_needed(preferences.map_location(), project.fileName()),
    )


# ----------------------------------------------------------------------
# The form of a flight
# ----------------------------------------------------------------------
class FlightDialog(QDialog):
    """Create or edit a flight."""

    def __init__(
        self,
        flight: Flight,
        drones: list,
        libraries: list[tuple[str, Library]] | None = None,
        default_library: Library | None = None,
        parent=None,
        zones: list | None = None,
        pilots: list | None = None,
        details: dict | None = None,
    ):
        """
        :param drones: ``[(drone, library), ...]`` of the inventory.
        :param libraries: ``[(label, library), ...]`` for a new flight
            (None: editing, the flight stays in its library).
        :param zones: the flight zones offered, ``[zone, ...]``.
        :param pilots: the remote pilots of the team (core/pilot.py): their
            names are offered, and the certificate of the pilot and the
            papers of the drone are checked on the day of the flight.
        :param details: the plans that may have been flown, by plugin
            (core/flight_details.py ``of_mission``).
        """
        super().__init__(parent)
        self.flight = flight
        self._drones = drones
        self._zones = list(zones or [])
        self._pilots = list(pilots or [])
        self.setWindowTitle(self.tr("Flight"))
        self.start_edit = QDateTimeEdit()
        self.start_edit.setCalendarPopup(True)
        self.start_edit.setDisplayFormat(messages.date_format() + " HH:mm")
        # The time of the place of the flight, as recorded (its offset is
        # kept when read back, see apply).
        moment = flight.moment or datetime.now().astimezone()
        self.start_edit.setDateTime(
            QDateTime(
                QDate(moment.year, moment.month, moment.day),
                QTime(moment.hour, moment.minute),
            )
        )
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(0, 24 * 60)
        self.duration_spin.setSuffix(" min")
        self.duration_spin.setSpecialValueText(self.tr("unknown"))
        self.duration_spin.setValue(flight.duration_min or 0)
        self.drone_combo = QComboBox()
        self.drone_combo.addItem(self.tr("No drone"), "")
        names = names_apart([drone for drone, _library in drones])
        for drone, _library in drones:
            self.drone_combo.addItem(names[drone.id], drone.id)
        if flight.drone_id and self.drone_combo.findData(flight.drone_id) < 0:
            # A card deleted or in an unavailable library: its name kept.
            self.drone_combo.addItem(flight.drone_name or "?", flight.drone_id)
        self.drone_combo.setCurrentIndex(
            max(0, self.drone_combo.findData(flight.drone_id))
        )
        self.zone_combo = QComboBox()
        self.zone_combo.addItem(self.tr("No flight zone"), "")
        names = names_apart(self._zones)
        for zone in self._zones:
            self.zone_combo.addItem(names[zone.id], zone.id)
        if flight.zone_id and self.zone_combo.findData(flight.zone_id) < 0:
            # A zone deleted or in an unavailable library: its name kept.
            self.zone_combo.addItem(flight.zone_name or "?", flight.zone_id)
        self.zone_combo.setCurrentIndex(
            max(0, self.zone_combo.findData(flight.zone_id))
        )
        self.zone_combo.setToolTip(
            self.tr("The flight zone of the flight (Flight zones tab)")
        )
        self.pilot_edit = QLineEdit(flight.pilot)
        if self._pilots:
            completer = QCompleter([p.name for p in self._pilots], self.pilot_edit)
            completer.setCaseSensitivity(qenum(Qt, "CaseSensitivity.CaseInsensitive"))
            self.pilot_edit.setCompleter(completer)
        # The certificate of the pilot and the papers of the drone on the
        # day of the flight (indicative, never blocking).
        self.team_label = QLabel()
        self.team_label.setWordWrap(True)
        self.team_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        palette = self.team_label.palette()
        palette.setColor(style.palette_role("WindowText"), style.warning_color(self))
        self.team_label.setPalette(palette)
        self.place_edit = QLineEdit(flight.place)
        self.place_edit.setToolTip(self.tr("Commune or name of the site"))
        self.point_label = QLabel(
            f"{flight.lat:.5f}° N, {flight.lon:.5f}° E"
            if flight.lat is not None and flight.lon is not None
            else self.tr("not recorded")
        )
        self.category_combo = QComboBox()
        self.category_combo.addItem("", "")
        for code in flight_log.CATEGORIES:
            self.category_combo.addItem(messages.category_label(code), code)
        self.category_combo.setCurrentIndex(
            max(0, self.category_combo.findData(flight.category))
        )
        self.purpose_combo = QComboBox()
        self.purpose_combo.addItem("", "")
        for code in flight_log.PURPOSES:
            self.purpose_combo.addItem(purpose_label(code), code)
        self.purpose_combo.setCurrentIndex(
            max(0, self.purpose_combo.findData(flight.purpose))
        )
        self.batteries_spin = QSpinBox()
        self.batteries_spin.setRange(0, 99)
        self.batteries_spin.setSpecialValueText(self.tr("unknown"))
        self.batteries_spin.setValue(flight.batteries or 0)
        self.checks_label = QLabel(checks_text(flight))
        self.checks_label.setWordWrap(True)
        self.sheet_edit = QLineEdit(flight.sheet)
        self.sheet_button = style.tool_button("folder", self.tr("Choose the PDF sheet"))
        sheet_row = QHBoxLayout()
        sheet_row.addWidget(self.sheet_edit, 1)
        sheet_row.addWidget(self.sheet_button)
        self.notes_edit = QPlainTextEdit(flight.notes)
        self.notes_edit.setPlaceholderText(self.tr("Remarks, incidents…"))
        self.notes_edit.setMaximumHeight(90)
        #: The plan flown, one list per plugin that says something of it.
        self.plan_combos: dict[str, QComboBox] = {}
        # What each row keeps with the flight. Not in the rows themselves: Qt
        # would convert it.
        self._plans: dict[str, list] = {}
        offered = details or {}
        for key in dict.fromkeys([*flight.plugins, *offered]):
            self.plan_combos[key], self._plans[key] = self._plan_combo(
                flight.plugins.get(key), offered.get(key, [])
            )
        self.library_combo = QComboBox()
        for label, library in libraries or []:
            self.library_combo.addItem(label, library)
            if default_library is not None and library.key == default_library.key:
                self.library_combo.setCurrentIndex(self.library_combo.count() - 1)

        form = QFormLayout()
        form.addRow(self.tr("Start"), self.start_edit)
        form.addRow(self.tr("Duration"), self.duration_spin)
        form.addRow(self.tr("Drone"), self.drone_combo)
        form.addRow(self.tr("Pilot"), self.pilot_edit)
        form.addRow(self.tr("Flight zone"), self.zone_combo)
        form.addRow(self.tr("Place"), self.place_edit)
        form.addRow(self.tr("Take-off point"), self.point_label)
        form.addRow(self.tr("Category"), self.category_combo)
        form.addRow(self.tr("Purpose"), self.purpose_combo)
        form.addRow(self.tr("Batteries"), self.batteries_spin)
        for combo in self.plan_combos.values():
            form.addRow(self.tr("Plan flown"), combo)
        form.addRow(self.tr("Checks"), self.checks_label)
        form.addRow(self.tr("PDF sheet"), sheet_row)
        form.addRow(self.tr("Notes"), self.notes_edit)
        if libraries:
            form.addRow(self.tr("Library"), self.library_combo)
        buttons = QDialogButtonBox(
            qenum(QDialogButtonBox, "StandardButton.Ok")
            | qenum(QDialogButtonBox, "StandardButton.Cancel")
        )
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.team_label)
        layout.addWidget(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.sheet_button.clicked.connect(self._choose_sheet)
        self.pilot_edit.textChanged.connect(lambda *_: self.update_team())
        self.category_combo.currentIndexChanged.connect(lambda *_: self.update_team())
        self.start_edit.dateTimeChanged.connect(lambda *_: self.update_team())
        self.drone_combo.currentIndexChanged.connect(lambda *_: self._drone_changed())
        self.zone_combo.currentIndexChanged.connect(lambda *_: self._zone_changed())
        self.drone_combo.currentIndexChanged.connect(lambda *_: self.update_team())
        self.update_team()

    def _plan_combo(self, kept, offered) -> tuple[QComboBox, list]:
        """The plan kept with the flight, if any, then those offered, and what
        each row stands for."""
        combo, plans = QComboBox(), [None]
        combo.addItem(self.tr("Not said"))
        if kept is not None:
            combo.addItem(flight_details.text_of(kept) or "?")
            plans.append(kept)
            combo.setCurrentIndex(1)
        chosen = flight_details.proposed(offered)
        for detail in offered:
            combo.addItem(detail.text)
            plans.append(detail.to_dict())
            if kept is None and detail is chosen:
                combo.setCurrentIndex(combo.count() - 1)
        combo.setToolTip(
            self.tr("The plan of this flight, told by the plugin that made it")
        )
        return combo, plans

    def _choose_sheet(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, self.tr("PDF sheet"), self.sheet_edit.text(), self.tr("PDF (*.pdf)")
        )
        if path:
            self.sheet_edit.setText(path)

    def _drone_changed(self) -> None:
        """A drone chosen: its category proposed if none was set."""
        drone = self.drone()
        if drone is not None and not self.category_combo.currentData():
            code = flight_log.default_category(rule_class(drone))
            self.category_combo.setCurrentIndex(
                max(0, self.category_combo.findData(code))
            )

    def _zone_changed(self) -> None:
        """A zone chosen: its name as place, its category and its first
        take-off point when none was set."""
        zone = self.zone()
        if zone is None:
            return
        if not self.place_edit.text().strip():
            self.place_edit.setText(zone.name)
        if zone.category and not self.category_combo.currentData():
            self.category_combo.setCurrentIndex(
                max(0, self.category_combo.findData(zone.category))
            )

    def zone(self):
        zone_id = self.zone_combo.currentData()
        return next((z for z in self._zones if z.id == zone_id), None)

    def team_issues(self) -> list[str]:
        """What the certificate of the pilot and the papers of the drone
        lack on the day of the flight (core/deadline.py)."""
        day = self.start_edit.date()
        return team_issues(
            self.drone(),
            self.pilot_edit.text().strip(),
            self.category_combo.currentData() or "",
            date(day.year(), day.month(), day.day()),
            self._pilots,
        )

    def update_team(self) -> None:
        issues = self.team_issues()
        self.team_label.setText("\n".join("⚠ " + issue for issue in issues))
        self.team_label.setVisible(bool(issues))

    def drone(self):
        drone_id = self.drone_combo.currentData()
        return next((d for d, _lib in self._drones if d.id == drone_id), None)

    def library(self) -> Library | None:
        return self.library_combo.currentData()

    def apply(self) -> Flight:
        """Write the fields typed into the flight, and name it again."""
        flight = self.flight
        value = self.start_edit.dateTime()
        moment = datetime(
            value.date().year(),
            value.date().month(),
            value.date().day(),
            value.time().hour(),
            value.time().minute(),
        )
        # The offset of the flight as recorded, else the computer's.
        recorded = flight.moment
        if recorded is not None and recorded.tzinfo is not None:
            moment = moment.replace(tzinfo=recorded.tzinfo)
        else:
            moment = moment.astimezone()
        flight.start = moment.isoformat()
        flight.duration_min = self.duration_spin.value() or None
        drone_id = self.drone_combo.currentData() or ""
        if drone_id != flight.drone_id:
            drone = self.drone()
            flight.drone_id = drone_id
            flight.drone_name = drone.name if drone else ""
        zone_id = self.zone_combo.currentData() or ""
        if zone_id != flight.zone_id:
            zone = self.zone()
            flight.zone_id = zone_id
            flight.zone_name = zone.name if zone else ""
            if zone is not None and flight.lat is None:
                found = zone.takeoff()
                if found is not None:
                    flight.lon, flight.lat = (round(v, 6) for v in found)
        flight.pilot = self.pilot_edit.text().strip()
        flight.place = self.place_edit.text().strip()
        flight.category = self.category_combo.currentData() or ""
        flight.purpose = self.purpose_combo.currentData() or ""
        flight.batteries = self.batteries_spin.value() or None
        flight.sheet = self.sheet_edit.text().strip()
        flight.notes = self.notes_edit.toPlainText().strip()
        for key, combo in self.plan_combos.items():
            plan = self._plans[key][combo.currentIndex()]
            if plan is None:
                flight.plugins.pop(key, None)
            else:
                flight.plugins[key] = plan
        flight.rename_from_fields()
        return flight


def purpose_label(code: str) -> str:
    labels = {
        "leisure": QCoreApplication.translate("FlightDialog", "Leisure"),
        "photo": QCoreApplication.translate("FlightDialog", "Pictures"),
        "inspection": QCoreApplication.translate("FlightDialog", "Inspection"),
        "mapping": QCoreApplication.translate("FlightDialog", "Mapping"),
        "training": QCoreApplication.translate("FlightDialog", "Training"),
        "other": QCoreApplication.translate("FlightDialog", "Other"),
    }
    return labels.get(code, code)


def checks_text(flight: Flight) -> str:
    """The result of the checks made before the flight, in words."""
    if not flight.checks_status:
        return QCoreApplication.translate("FlightDialog", "No checks recorded")
    text = messages.status_text(flight.checks_status)
    if not flight.checks_date:
        return text
    return QCoreApplication.translate(
        "FlightDialog", "{} (worst result of the checks of {})"
    ).format(text, messages.local_time(flight.checks_date))


# ----------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------
class FlightLogPage(QWidget):
    """The flights of every library."""

    #: The flights changed (the totals of the inventory follow).
    flightsChanged = pyqtSignal()  # noqa: N815 - Qt signal naming
    #: Prepare this flight again (the Mission tab does).
    repeatRequested = pyqtSignal(object)  # noqa: N815 - Qt signal naming

    def __init__(
        self,
        parent=None,
        drones: Callable | None = None,
        edit: Callable | None = None,
        ask: Callable | None = None,
        project=None,
        zones: Callable | None = None,
        pilots: Callable | None = None,
        iface=None,
        canvas=None,
        bridge=None,
    ):
        """
        :param drones: returns ``[(drone, library), ...]`` (``api.drones``
            by default).
        :param zones: returns the flight zones offered in the form
            (``api.zones`` by default).
        :param pilots: returns the remote pilots checked in the form (the
            Pilots section of the Team tab gives its own).
        :param edit: ``edit(flight, libraries or None, library) ->
            (flight, library) or None``: the form (the tests give their
            own).
        :param ask: ``ask(title, text) -> bool`` (a Yes/No box by default).
        :param iface: ``QgisInterface`` (saving the project).
        :param canvas: map canvas, and ``bridge``
            (``iface.layerTreeCanvasBridge()``), for a layer going into an
            empty project (:func:`show_on_map`).
        """
        super().__init__(parent)
        self._iface = iface
        self._canvas, self._bridge = canvas, bridge
        self._drones = drones or api.drones
        self._details: dict = {}  # offered in the form of a flight being noted
        self._zones = zones or _zone_list
        self._pilots = pilots or _pilot_list
        self._edit = edit or self._run_dialog
        self._ask = ask or (lambda title, text: ask_yes_no(self, title, text))
        self._project = project
        self.libraries: list[Library] = []
        self._entries: dict[str, tuple] = {}
        self.totals: dict[str, flight_log.Totals] = {}
        self._relocate = False
        self._location = preferences.map_location()
        self._watcher = LibraryWatcher(library_kinds.FLIGHTS, self)
        self._watcher.changed.connect(lambda: self.refresh())
        self._build_ui()
        self.reload_libraries()
        self._connect_project()

    def _build_ui(self) -> None:
        self.new_button = QPushButton(self.tr("New flight…"))
        self.new_button.setToolTip(self.tr("Add a flight to the log"))
        self.drone_filter = QComboBox()
        self.drone_filter.setToolTip(self.tr("Flights of one drone"))
        self.pilot_filter = QComboBox()
        self.pilot_filter.setToolTip(self.tr("Flights of one pilot"))
        top = QHBoxLayout()
        top.addWidget(self.new_button)
        top.addWidget(self.drone_filter, 1)
        top.addWidget(self.pilot_filter, 1)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(
            [
                self.tr("Flight"),
                self.tr("Drone"),
                self.tr("Pilot"),
                self.tr("Duration"),
                self.tr("Category"),
                self.tr("Library"),
            ]
        )
        setup_two_line_tree(self.tree)
        self.empty_label = style.help_label(
            self.tr(
                "No flight yet. Add one with New flight…, or with Debrief "
                "after the checks of the Mission tab. In a team "
                "library, everyone sees the same log."
            )
        )

        self.edit_button = QPushButton(self.tr("Edit…"))
        self.edit_button.setSizePolicy(
            qenum(QSizePolicy, "Policy.Expanding"), qenum(QSizePolicy, "Policy.Fixed")
        )
        self.repeat_action = QAction(self.tr("Fly it again…"), self)
        self.repeat_action.setToolTip(
            self.tr(
                "Prepare the same flight for another day in the Mission tab: place, "
                "drone, pilot, and the FlyPath plan of its mission"
            )
        )
        self.duplicate_action = QAction(self.tr("Duplicate…"), self)
        self.delete_action = QAction(self.tr("Delete…"), self)
        self.export_action = QAction(self.tr("Export as CSV…"), self)
        self.map_action = QAction(self.tr("Show the flights on the map"), self)
        self.more_menu = QMenu(self)
        self.more_menu.setToolTipsVisible(True)
        for action in (
            self.repeat_action,
            None,
            self.duplicate_action,
            self.delete_action,
            None,
            self.export_action,
            self.map_action,
        ):
            if action is None:
                self.more_menu.addSeparator()
            else:
                self.more_menu.addAction(action)
        self.more_button = style.tool_button("more", self.tr("More actions"))
        self.more_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        self.more_button.setMenu(self.more_menu)
        actions = QHBoxLayout()
        actions.addWidget(self.edit_button, 1)
        actions.addWidget(self.more_button)
        self.summary_label = style.help_label("")
        self.libraries_label = style.help_label("")
        self.notice = MapNotice(self, self._iface, lambda: self.update_map(force=True))

        layout = QVBoxLayout(self)
        self.intro_label = style.intro_label(
            self.tr(
                "The flights made, with their drone, pilot and hours. Debrief, in the "
                "Mission tab, adds one."
            )
        )
        layout.addWidget(self.intro_label)
        layout.addLayout(top)
        layout.addWidget(self.tree, 1)
        layout.addWidget(self.empty_label)
        layout.addLayout(actions)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.notice)
        layout.addWidget(self.libraries_label)

        self.new_button.clicked.connect(lambda: self.new_flight())
        self.edit_button.clicked.connect(lambda: self.edit_selected())
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit_selected())
        self.tree.itemSelectionChanged.connect(lambda: self._update_buttons())
        self.repeat_action.triggered.connect(lambda *_: self.repeat_selected())
        self.duplicate_action.triggered.connect(lambda *_: self.duplicate_selected())
        self.delete_action.triggered.connect(lambda *_: self.delete_selected())
        self.export_action.triggered.connect(lambda *_: self.export_csv())
        self.map_action.triggered.connect(lambda *_: self.show_map())
        self.drone_filter.currentIndexChanged.connect(lambda *_: self._apply_filter())
        self.pilot_filter.currentIndexChanged.connect(lambda *_: self._apply_filter())

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------
    def reload_libraries(self) -> None:
        self.libraries = preferences.libraries()
        # A location just changed in the settings moves the file.
        location = preferences.map_location()
        self._relocate, self._location = location != self._location, location
        try:
            self.refresh()
        finally:
            self._relocate = False

    def library_label(self, library: Library) -> str:
        """Name shown for a library (the personal one is translated)."""
        return self.tr("Personal") if library.personal else library.name

    def flights(self, visible_only: bool = False) -> list[Flight]:
        """The readable flights (conflict copies excluded), newest first;
        only those shown by the filters when ``visible_only``."""
        found = []
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            if visible_only and item.isHidden():
                continue
            entry, _library = self._entries.get(
                item.data(COL_FLIGHT, PATH_ROLE), (None, None)
            )
            if entry is not None and entry.ok and not entry.is_conflict:
                found.append(entry.item)
        return sorted(found, key=lambda f: f.start, reverse=True)

    def refresh(self, select_path=None) -> None:
        """Read the flights of every available library."""
        if select_path is None:
            current = self._selected_entry()
            select_path = str(current.path) if current else None
        drone_choice = self.drone_filter.currentData()
        pilot_choice = self.pilot_filter.currentData()
        self.tree.clear()
        self._entries.clear()
        labels = []
        selected = None
        read = []
        for library in self.libraries:
            label = self.library_label(library)
            if not library.available():
                labels.append(self.tr("{} (unavailable)").format(label))
                continue
            labels.append(label)
            read += [
                (entry, library, label) for entry in library.flight_store().list_items()
            ]
        # Newest first (the ISO start sorts as the time does); unreadable
        # files last.
        read.sort(
            key=lambda found: found[0].item.start if found[0].ok else "", reverse=True
        )
        for entry, library, label in read:
            item = self._make_item(entry, library, label)
            self.tree.addTopLevelItem(item)
            self._entries[str(entry.path)] = (entry, library)
            if select_path is not None and Path(select_path) == entry.path:
                selected = item
        self.libraries_label.setText(self.tr("Libraries: {}").format(", ".join(labels)))
        flights = self.flights()
        self.totals = flight_log.totals_by_drone(flights)
        # Read once: the totals are asked once per drone of the inventory.
        self._cards = [drone for drone, _library in self._drones()]
        self._fill_filters(flights, drone_choice, pilot_choice)
        self.empty_label.setVisible(self.tree.topLevelItemCount() == 0)
        if selected is not None:
            self.tree.setCurrentItem(selected)
        self._apply_filter()
        self._watcher.watch(self.libraries)
        self.update_map()
        self.flightsChanged.emit()

    def _make_item(self, entry, library: Library, label: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem()
        item.setData(COL_FLIGHT, PATH_ROLE, str(entry.path))
        item.setText(COL_LIBRARY, label)
        item.setData(COL_FLIGHT, BADGES_ROLE, [] if library.personal else ["team"])
        if not entry.ok:
            item.setText(COL_FLIGHT, entry.path.name)
            item.setData(COL_FLIGHT, SUBTITLE_ROLE, self.tr("Unreadable file"))
            item.setData(COL_FLIGHT, STATE_ROLE, STATE_ERROR)
            item.setToolTip(COL_FLIGHT, style.tooltip(entry.error or ""))
            return item
        flight = entry.item
        item.setText(
            COL_FLIGHT,
            " – ".join(p for p in (_start_text(flight), flight.place) if p),
        )
        item.setText(COL_DRONE, flight.drone_name)
        item.setText(COL_PILOT, flight.pilot)
        item.setText(
            COL_DURATION,
            self.tr("{} min").format(flight.duration_min)
            if flight.duration_min
            else "",
        )
        item.setText(COL_CATEGORY, flight.category)
        subtitle = [
            flight.drone_name,
            flight.pilot,
            item.text(COL_DURATION),
            flight.category,
            messages.status_mark(flight.checks_status),
        ]
        if entry.is_conflict:
            subtitle = [self.tr("Synchronisation conflict: keep one of the files")]
        item.setData(COL_FLIGHT, SUBTITLE_ROLE, " · ".join(p for p in subtitle if p))
        tooltip = [flight.name, checks_text(flight)]
        if flight.plan_text():
            tooltip.append(self.tr("Plan flown: {}").format(flight.plan_text()))
        if flight.notes:
            tooltip.append(flight.notes)
        item.setToolTip(COL_FLIGHT, style.tooltip("\n".join(tooltip)))
        return item

    def _fill_filters(self, flights, drone_choice, pilot_choice) -> None:
        drones = sorted(
            {(f.drone_id, f.drone_name) for f in flights if f.drone_id},
            key=lambda pair: pair[1].casefold(),
        )
        pilots = sorted({f.pilot for f in flights if f.pilot}, key=str.casefold)
        for combo, everything, values, choice in (
            (self.drone_filter, self.tr("All drones"), drones, drone_choice),
            (
                self.pilot_filter,
                self.tr("All pilots"),
                [(p, p) for p in pilots],
                pilot_choice,
            ),
        ):
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(everything, None)
            for data, text in values:
                combo.addItem(text, data)
            combo.setCurrentIndex(max(0, combo.findData(choice)) if choice else 0)
            combo.blockSignals(False)

    def _apply_filter(self) -> None:
        drone_id = self.drone_filter.currentData()
        pilot = self.pilot_filter.currentData()
        shown = []
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            entry, _library = self._entries.get(
                item.data(COL_FLIGHT, PATH_ROLE), (None, None)
            )
            flight = entry.item if entry is not None and entry.ok else None
            hidden = flight is not None and (
                (drone_id and flight.drone_id != drone_id)
                or (pilot and flight.pilot != pilot)
            )
            item.setHidden(bool(hidden))
            if flight is not None and not hidden:
                shown.append(flight)
        self.summary_label.setText(
            self.tr("Shown: {}").format(
                messages.flights_text(flight_log.totals_of(shown))
            )
            if shown
            else ""
        )
        self._update_buttons()

    def _update_buttons(self) -> None:
        entry = self._selected_entry()
        editable = entry is not None and entry.ok
        self.edit_button.setEnabled(editable)
        self.repeat_action.setEnabled(editable)
        self.duplicate_action.setEnabled(editable)
        self.delete_action.setEnabled(entry is not None)
        has = bool(self.flights(visible_only=True))
        self.export_action.setEnabled(has)
        self.map_action.setEnabled(has)

    def _selected_entry(self):
        items = self.tree.selectedItems()
        if not items:
            return None
        found = self._entries.get(items[0].data(COL_FLIGHT, PATH_ROLE))
        return found[0] if found else None

    def _library_of(self, path) -> Library | None:
        found = self._entries.get(str(path))
        return found[1] if found else None

    def _available(self) -> list[Library]:
        return [lib for lib in self.libraries if lib.available()]

    # ------------------------------------------------------------------
    # Totals in the inventory
    # ------------------------------------------------------------------
    def annotation(self, drone) -> DroneAnnotation | None:
        """Flights and hours of a drone, for the inventory (annotators): those
        noted on this card and on its copies in the other libraries."""
        totals = flight_log.sum_totals(self.totals, links.ids_of(drone, self._cards))
        if not totals.flights:
            return None
        own = self.totals.get(drone.id, flight_log.Totals()).flights
        badge = messages.flights_text(totals)
        last = _start_text(Flight(name="", start=totals.last))
        return DroneAnnotation(
            badge=badge,
            lines=[self.tr("Flight log: {}; last flight {}.").format(badge, last)],
            delete_warning=messages.counted(
                self.tr(
                    "{} flight[|s] of the log refer[s|] to this drone: "
                    "[it keeps|they keep] its name."
                ),
                own,
            )
            if own
            else "",
        )

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------
    def _run_dialog(self, flight, libraries, library):
        dialog = FlightDialog(
            flight,
            self._drones(),
            [(self.library_label(lib), lib) for lib in libraries]
            if libraries
            else None,
            library,
            self,
            zones=self._zones(),
            pilots=self._pilots(),
            details=self._details,
        )
        if dialog.exec() != qenum(QDialog, "DialogCode.Accepted"):
            return None
        return dialog.apply(), dialog.library()

    def _default_library_for(self, flight: Flight) -> Library | None:
        """The library of the drone of the flight, or the default one."""
        drones = self._drones()
        found = links.find([drone for drone, _library in drones], flight.drone_id)
        for drone, library in drones:
            if drone is found:
                return library
        return preferences.default_library()

    def new_flight(self, flight: Flight | None = None):
        """Ask for a new flight (filled in from ``flight`` if given) and
        save it in the library chosen.

        :return: the path written, or None.
        """
        flight = flight or Flight.new(pilot=preferences.user_name())
        libraries = self._available()
        if not libraries:
            return None
        result = self._edit(flight, libraries, self._default_library_for(flight))
        if result is None:
            return None
        flight, library = result
        library = library or libraries[0]
        try:
            path = library.flight_store().add(flight)
        except (OSError, ItemStoreError) as exc:
            PlgLogger.log(
                self.tr("Could not save the flight: {}").format(exc),
                CRITICAL,
                push=True,
            )
            return None
        self.refresh(path)
        return path

    def new_from_report(
        self,
        report,
        aircraft=None,
        sheet: str = "",
        pilot: str = "",
        category: str = "",
        mission_id: str = "",
        details: dict | None = None,
    ):
        """A new flight filled in from checks ("Debrief"), with the
        pilot and the category of the mission, if chosen."""
        flight = flight_log.from_report(
            report, aircraft, sheet, pilot or preferences.user_name()
        )
        return self.new_from_mission(flight, category, mission_id, details)

    def new_from_mission(
        self,
        flight,
        category: str = "",
        mission_id: str = "",
        details: dict | None = None,
    ):
        """A new flight filled in from the mission open.

        :param details: the plans it may have flown (core/flight_details.py).
        """
        flight.pilot = flight.pilot or preferences.user_name()
        flight.category = category or flight.category
        flight.mission_id = mission_id
        self._details = details or {}
        try:
            return self.new_flight(flight)
        finally:
            self._details = {}

    def repeat_selected(self) -> bool:
        """Ask the Mission tab to prepare the flight selected again."""
        entry = self._selected_entry()
        if entry is None or not entry.ok:
            return False
        self.repeatRequested.emit(entry.item)
        return True

    def edit_selected(self):
        entry = self._selected_entry()
        if entry is None or not entry.ok:
            return None
        flight = entry.item.copy()
        result = self._edit(flight, None, None)
        if result is None:
            return None
        flight, _library = result
        flight.touch(preferences.user_name())
        store = self._library_of(entry.path).flight_store()
        try:
            path = store.save(flight)
        except ItemChangedError:
            if not self._ask(
                self.tr("Flight changed"),
                self.tr(
                    "This flight was changed by someone else since it was shown. "
                    "Overwrite their changes with yours?"
                ),
            ):
                self.refresh(entry.path)
                return None
            path = store.save(flight, force=True)
        except (OSError, ItemStoreError) as exc:
            PlgLogger.log(str(exc), CRITICAL, push=True)
            return None
        self.refresh(path)
        return path

    def duplicate_selected(self):
        """A new flight like the selected one (same drone, place, pilot),
        starting now."""
        entry = self._selected_entry()
        if entry is None or not entry.ok:
            return None
        flight = entry.item.as_new()
        flight.start = flight_log.local_now()
        flight.duration_min = None
        flight.checks_status = flight.checks_date = flight.sheet = ""
        flight.mission_id = ""
        flight.notes = ""
        flight.pilot = flight.pilot or preferences.user_name()
        flight.rename_from_fields()
        return self.new_flight(flight)

    def delete_selected(self) -> bool:
        entry = self._selected_entry()
        if entry is None:
            return False
        question = self.tr("Delete the flight '{}'? This cannot be undone.").format(
            entry.display_name
        )
        library = self._library_of(entry.path)
        if library is not None and not library.personal:
            question += "\n\n" + self.tr(
                "It is in a shared library: it will be deleted for everyone."
            )
        if not self._ask(self.tr("Delete flight"), question):
            return False
        try:
            library.flight_store().delete(entry.path)
        except OSError as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
        self.refresh()
        return True

    def export_csv(self, path: str | None = None):
        """Write the flights shown as CSV (asks where by default)."""
        flights = self.flights(visible_only=True)
        if not flights:
            return None
        if path is None:
            default = (
                Path.home() / f"Telepilote_FR_flights_{datetime.now():%Y-%m-%d}.csv"
            )
            path, _ = QFileDialog.getSaveFileName(
                self,
                self.tr("Export the flights"),
                str(default),
                self.tr("CSV (*.csv)"),
            )
            if not path:
                return None
        try:
            written = flight_log.write_csv(flights, Path(path))
        except OSError as exc:
            PlgLogger.log(str(exc), CRITICAL, push=True)
            return None
        PlgLogger.log(
            messages.counted(
                self.tr("{} flight[|s] exported: {}"), len(flights), written
            ),
            push=True,
        )
        return written

    def show_map(self):
        """The take-off points of the flights shown, in a layer."""
        flights = self.flights(visible_only=True)
        if not any(f.lon is not None and f.lat is not None for f in flights):
            PlgLogger.log(
                self.tr("None of the flights shown has a take-off point."),
                WARNING,
                push=True,
            )
            self.update_map()  # an existing layer follows the list
            return None
        return self.update_map(create=True)

    def update_map(self, create: bool = False, force: bool = False):
        """Write the flights shown in the layer of the log, if the project
        has it (or with ``create``); the layer, or None."""
        tokens = {
            entry.item.id: preferences.library_token(library)
            for entry, library in self._entries.values()
            if entry.ok and not entry.is_conflict
        }
        own = {
            preferences.library_token(library)
            for library in self.libraries
            if library.available()
        }
        try:
            shown = show_on_map(
                self.flights(visible_only=True),
                self._project,
                self.tr("Flight log"),
                tokens=tokens,
                own=own,
                create=create,
                relocate=self._relocate,
                force=force,
                canvas=self._canvas,
                bridge=self._bridge,
            )
        except RuntimeError:  # the project is being cleared
            return None
        except map_layers.MapFileError as exc:
            PlgLogger.log(
                self.tr("The layer of the flight log could not be written: {}").format(
                    exc
                ),
                WARNING,
                push=True,
            )
            return None
        if shown is None:
            self.notice.clear()
            return None
        self.notice.show_state(shown.foreign, shown.pending_save)
        return shown.layer

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------
    def project(self):
        return self._project or QgsProject.instance()

    def _connect_project(self) -> None:
        project = self.project()
        project.readProject.connect(self._project_opened)
        project.fileNameChanged.connect(self._project_moved)
        project.projectSaved.connect(self._project_moved)
        project.cleared.connect(self._project_cleared)

    def _project_opened(self, *_args) -> None:
        self.refresh()

    def _project_moved(self, *_args) -> None:
        self.update_map()

    def _project_cleared(self) -> None:
        self.notice.clear()

    def shutdown(self) -> None:
        """The plugin is unloaded: the project is no longer followed."""
        self._watcher.stop()
        for signal, slot in (
            ("readProject", self._project_opened),
            ("fileNameChanged", self._project_moved),
            ("projectSaved", self._project_moved),
            ("cleared", self._project_cleared),
        ):
            with contextlib.suppress(TypeError, RuntimeError):
                getattr(self.project(), signal).disconnect(slot)


def _pilot_list():
    """The remote pilots of every library."""
    return [pilot for pilot, _library in api.pilots()]


def _zone_list():
    """The flight zones of every library."""
    return [zone for zone, _library in api.zones()]
