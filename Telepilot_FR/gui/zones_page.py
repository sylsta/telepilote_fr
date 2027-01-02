# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Flight zones* tab: the sites where the team flies (core/zone.py).

Layout (narrow panel)::

    [New zone ▾] [Filter…            ]   Draw on the map, From the FlyPath
    ┌──────────────────────────────────┐  mission, From the object selected,
    │ ⇄ Vignes du Pic Saint-Loup       │  From a layer…
    │   12.4 ha · 2 take-offs · 120 m  │  two-line list, every library
    └──────────────────────────────────┘
    details of the zone selected (outline, take-offs, last checks, flights,
    days planned and procedures with their deadlines)
    Outline   [Edit] [Clear]                 QGIS's vertex tool
    Take-off  [list] [+ Add] [− Remove]      a click on the map
    [Edit…] [Procedures…] [Use ▾] [Zoom] [⋯] Use: Mission tab

* the zones of every available library, by name, filtered;
* a new zone is drawn on the map (gui/zone_map.py :class:`PolygonTool`),
  taken from the FlyPath mission shown (its survey area and take-off
  areas), from the object selected in the active layer, or from an object
  chosen in a layer (gui/layer_feature_dialog.py), then named and written
  in the library chosen;
* the outline is edited with QGIS's vertex tool on a temporary layer
  (:class:`~Telepilot_FR.gui.zone_map.OutlineEditor`), saved by
  *Finish*, left as it was by *Cancel*;
* the outlines and take-off points of all the zones are shown in the
  group *Flight zones* of the project, the zone selected with a thick
  outline. Its layers read a GeoPackage rewritten by the plugin
  (core/map_files.py says where), also when a project having them is opened
  or saved elsewhere and when a colleague changes a zone in a team library
  (gui/library_watcher.py); *Export the zones…* (⋯ menu) writes the zones
  listed in a GeoPackage, GeoJSON or KML file;
* the number of flights and hours of each zone come from the flight log.

Each zone has a box: ticked, it is drawn on the map, which frames the ticked
ones; the choice is the user's (preferences), not the library's.

*Use* gives the zone to the Mission tab as its place: its first take-off
point or its polygon, through ``pointRequested`` and ``areaRequested``,
or to the actions registered by other plugins (core/zone_actions.py);
the checks made there come back through :meth:`ZonesPage.record_checks`,
with the procedures they found that are requests to someone
(core/zone_plan.py ``TRACKED``): they are added to the zone, to do.
*Procedures…* (gui/zone_procedures.py) gives the days planned for the next
flights and where each procedure stands; by when to ask it follows from
the first day (core/zone_plan.py). The list marks a zone with a procedure
late (✕) or due within 14 days (⚠).

The line *Third-party exclusion*, under the description, and its button
*Set…* or *Edit…* (gui/exclusion_dialog.py) keep in the zone
the perimeter free of uninvolved persons for a category, a drone and a
height (core/exclusion.py); its rings are drawn around the outline in the
layer *Third-party exclusion* of the group (gui/zone_map.py).
"""

from __future__ import annotations

import contextlib
import html
from collections.abc import Callable
from datetime import date
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsProject,
    QgsRectangle,
)
from qgis.gui import QgsMapToolEmitPoint
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR import api
from Telepilot_FR.core import annotators, geocoding, links, zone_actions, zone_plan
from Telepilot_FR.core import flight as flight_log
from Telepilot_FR.core import library as library_kinds
from Telepilot_FR.core import zone as zones
from Telepilot_FR.core.item import now_iso
from Telepilot_FR.core.item_store import ItemChangedError, ItemStoreError
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.zone import FlightZone, Takeoff
from Telepilot_FR.gui import map_layers, messages, place_dialog, style, zone_map
from Telepilot_FR.gui.dialogs import ask_yes_no
from Telepilot_FR.gui.exclusion_dialog import REMOVE, ExclusionDialog
from Telepilot_FR.gui.layer_feature_dialog import LayerFeatureDialog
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
from Telepilot_FR.gui.zone_procedures import ZoneProceduresDialog
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import QAction, qenum
from Telepilot_FR.toolbelt.log_handler import CRITICAL, WARNING, PlgLogger

COL_ZONE, COL_LIBRARY = 0, 1


# ----------------------------------------------------------------------
# The form of a zone
# ----------------------------------------------------------------------
class ZoneDialog(QDialog):
    """Name, description, planned category, height limit and notes of a
    zone, and its library for a new one."""

    def __init__(self, zone: FlightZone, libraries=None, default=None, parent=None):
        super().__init__(parent)
        self.zone = zone
        self.setWindowTitle(self.tr("Flight zone"))
        self.name_edit = QLineEdit(zone.name)
        self.description_edit = QLineEdit(zone.description)
        self.description_edit.setPlaceholderText(
            self.tr("Field, structure inspected, training ground…")
        )
        self.category_combo = QComboBox()
        self.category_combo.addItem("", "")
        for code in flight_log.CATEGORIES:
            self.category_combo.addItem(messages.category_label(code), code)
        self.category_combo.setCurrentIndex(
            max(0, self.category_combo.findData(zone.category))
        )
        self.height_spin = QDoubleSpinBox()
        self.height_spin.setRange(0, 500)
        self.height_spin.setDecimals(0)
        self.height_spin.setSuffix(" m")
        self.height_spin.setSpecialValueText(self.tr("none"))
        self.height_spin.setValue(zone.max_height_m or 0)
        self.height_spin.setToolTip(
            self.tr(
                "Height limit of the zone above the ground (120 m in the open "
                "category, less near an aerodrome or in some UAS zones)"
            )
        )
        self.notes_edit = QPlainTextEdit(zone.notes)
        self.notes_edit.setMaximumHeight(90)
        self.library_combo = QComboBox()
        for label, library in libraries or []:
            self.library_combo.addItem(label, library)
            if default is not None and library.key == default.key:
                self.library_combo.setCurrentIndex(self.library_combo.count() - 1)
        form = QFormLayout()
        form.addRow(self.tr("Name"), self.name_edit)
        form.addRow(self.tr("Description"), self.description_edit)
        form.addRow(self.tr("Category"), self.category_combo)
        form.addRow(self.tr("Height limit"), self.height_spin)
        form.addRow(self.tr("Notes"), self.notes_edit)
        if libraries:
            form.addRow(self.tr("Library"), self.library_combo)
        self.buttons = QDialogButtonBox(
            qenum(QDialogButtonBox, "StandardButton.Ok")
            | qenum(QDialogButtonBox, "StandardButton.Cancel")
        )
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.name_edit.textChanged.connect(lambda *_: self._update_ok())
        self._update_ok()

    def _update_ok(self) -> None:
        self.buttons.button(qenum(QDialogButtonBox, "StandardButton.Ok")).setEnabled(
            bool(self.name_edit.text().strip())
        )

    def apply(self) -> FlightZone:
        zone = self.zone
        zone.name = self.name_edit.text().strip()
        zone.description = self.description_edit.text().strip()
        zone.category = self.category_combo.currentData() or ""
        zone.max_height_m = self.height_spin.value() or None
        zone.notes = self.notes_edit.toPlainText().strip()
        return zone

    def library(self) -> Library | None:
        return self.library_combo.currentData()


# ----------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------
class ZonesPage(QWidget):
    """The flight zones of every library."""

    #: The zones changed (written, deleted, read again).
    zonesChanged = pyqtSignal()  # noqa: N815 - Qt signal naming
    #: Use the take-off point of the zone at the Mission tab.
    pointRequested = pyqtSignal(object)  # noqa: N815
    #: Use the zone at the Mission tab (its polygon).
    areaRequested = pyqtSignal(object)  # noqa: N815
    #: The user left one box, and one only, ticked: the Mission tab follows.
    soleZoneTicked = pyqtSignal(object)  # noqa: N815
    #: The map is about to go to a place searched: (longitude, latitude).
    placeFound = pyqtSignal(float, float)  # noqa: N815
    #: Open this mission (its identifier) in the Mission tab.
    missionRequested = pyqtSignal(str)  # noqa: N815

    def __init__(
        self,
        parent=None,
        canvas=None,
        iface=None,
        project=None,
        edit: Callable | None = None,
        ask: Callable | None = None,
        ask_text: Callable | None = None,
        choose: Callable | None = None,
        flights: Callable | None = None,
        pick_feature: Callable | None = None,
        edit_procedures: Callable | None = None,
        today: Callable | None = None,
        edit_exclusion: Callable | None = None,
        bridge=None,
        ask_export: Callable | None = None,
    ):
        """
        :param edit: ``edit(zone, libraries or None, library) -> (zone,
            library) or None``: the form (the tests give their own).
        :param edit_procedures: ``edit_procedures(zone) -> zone or None``:
            the procedures of a zone (gui/zone_procedures.py by default).
        :param today: returns the day the deadlines are seen from
            (``date.today`` by default; the tests give a fixed day).
        :param edit_exclusion: ``edit_exclusion(zone) -> Plan, "remove" or
            None``: the perimeter of a zone (gui/exclusion_dialog.py by
            default).
        :param ask: ``ask(title, text) -> bool``.
        :param ask_text: ``ask_text(title, label, default) -> str or None``.
        :param choose: ``choose(title, labels) -> index or None``.
        :param flights: returns the flights of the log (``api.flights``).
        :param pick_feature: ``pick_feature(layers) -> (layer, feature id,
            name) or None``: the object chosen for New zone > From a layer
            (gui/layer_feature_dialog.py by default).
        :param ask_export: ``ask_export(default) -> path or None``: the file
            of *Export the zones…*.
        """
        super().__init__(parent)
        self._canvas = canvas
        self._iface = iface
        self._bridge = bridge
        self._project = project
        self._edit = edit or self._run_dialog
        self._ask = ask or (lambda title, text: ask_yes_no(self, title, text))
        self._ask_text = ask_text or self._input_text
        self._choose = choose or self._input_choice
        self._flights = flights or _flight_log
        self._pick_feature = pick_feature or self._run_layer_dialog
        self._edit_procedures = edit_procedures or self._run_procedures_dialog
        self._today = today or date.today
        self._edit_exclusion = edit_exclusion or self._run_exclusion_dialog
        self._ask_export = ask_export or self._run_export_dialog
        # The layers of the zones are added to a project by the actions of
        # the tab, only updated after an event (QGIS starting, settings
        # applied, project opened or saved, file changed by a colleague).
        self._add_layers = True
        self._relocate = False
        self._location = preferences.map_location()
        self._watcher = LibraryWatcher(library_kinds.ZONES, self)
        self._watcher.changed.connect(self._library_changed)
        self.libraries: list[Library] = []
        self._entries: dict[str, tuple] = {}
        self._totals: dict[str, flight_log.Totals] = {}
        self._draw_tool: zone_map.PolygonTool | None = None
        self._drawn_name = ""  # proposed for the zone being drawn
        self._point_tool: QgsMapToolEmitPoint | None = None
        self._previous_tool = None
        self._editor: zone_map.OutlineEditor | None = None
        self._editing_path: str = ""
        self._build_ui()
        self.reload_libraries()
        self._connect_project()

    def project(self):
        return self._project or QgsProject.instance()

    # ------------------------------------------------------------------
    # Interface
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.new_button = QToolButton()
        self.new_button.setText(self.tr("New zone"))
        self.new_button.setToolButtonStyle(
            qenum(Qt, "ToolButtonStyle.ToolButtonTextOnly")
        )
        self.new_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        self.draw_action = QAction(self.tr("Draw on the map"), self)
        self.flypath_action = QAction(self.tr("From the FlyPath mission"), self)
        self.selection_action = QAction(self.tr("From the object selected"), self)
        self.layer_action = QAction(self.tr("From a layer…"), self)
        self.layer_action.setToolTip(
            self.tr(
                "Choose a layer of the project and one of its objects (a parcel, "
                "a forest, a protected area…): its polygon becomes the outline"
            )
        )
        self.draw_action.setToolTip(
            self.tr(
                "Click the vertices, double click to finish; right click removes "
                "the last vertex, Escape gives up"
            )
        )
        self.place_action = QAction(self.tr("At an address or a place…"), self)
        self.place_action.setToolTip(
            self.tr(
                "Search an address, a place name or coordinates: the map goes "
                "there, then draw the outline"
            )
        )
        menu = QMenu(self)
        for action in (
            self.draw_action,
            self.place_action,
            self.flypath_action,
            self.selection_action,
            self.layer_action,
        ):
            menu.addAction(action)
        self.new_button.setMenu(menu)
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(self.tr("Filter…"))
        self.filter_edit.setClearButtonEnabled(True)
        top = QHBoxLayout()
        top.addWidget(self.new_button)
        top.addWidget(self.filter_edit, 1)
        self.all_check = QCheckBox(self.tr("Show all on the map"))
        self.all_check.setToolTip(
            self.tr(
                "Tick or untick the zones listed: the map frames those ticked. "
                "Each zone has its own box."
            )
        )
        self.all_check.setTristate(True)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([self.tr("Zone"), self.tr("Library")])
        setup_two_line_tree(self.tree)
        self.empty_label = style.help_label(
            self.tr(
                "No flight zone yet: the sites where your team flies, kept in the "
                "libraries. Create one with New zone: drawn on the map, from the "
                "FlyPath mission, or from an object selected (a parcel, a "
                "forest…)."
            )
        )
        self.details_label = QLabel()
        self.details_label.setWordWrap(True)
        self.details_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.description_label = QLabel()
        self.description_label.setWordWrap(True)
        self.description_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))

        self.edit_outline_button = QPushButton(self.tr("Edit the outline"))
        self.edit_outline_button.setToolTip(
            self.tr(
                "The outline in a temporary layer, with QGIS's vertex tool "
                "(move, add, delete vertices; snapping, undo)"
            )
        )
        self.finish_outline_button = QPushButton(self.tr("Finish"))
        self.cancel_outline_button = QPushButton(self.tr("Cancel"))
        self.clear_outline_button = QPushButton(self.tr("Clear"))
        self.clear_outline_button.setToolTip(
            self.tr("Remove the outline: the zone is its take-off points")
        )
        outline_row = QHBoxLayout()
        for widget in (
            self.edit_outline_button,
            self.finish_outline_button,
            self.cancel_outline_button,
            self.clear_outline_button,
        ):
            outline_row.addWidget(widget)
        self.takeoff_list = QListWidget()
        self.takeoff_list.setMaximumHeight(80)
        self.add_takeoff_button = QPushButton(self.tr("Add…"))
        self.add_takeoff_button.setToolTip(
            self.tr("Click the take-off point on the map, then name it")
        )
        self.remove_takeoff_button = QPushButton(self.tr("Remove"))
        takeoff_buttons = QVBoxLayout()
        takeoff_buttons.addWidget(self.add_takeoff_button)
        takeoff_buttons.addWidget(self.remove_takeoff_button)
        takeoff_buttons.addStretch(1)
        takeoff_row = QHBoxLayout()
        takeoff_row.addWidget(self.takeoff_list, 1)
        takeoff_row.addLayout(takeoff_buttons)
        geometry_form = QFormLayout()
        geometry_form.addRow(self.tr("Outline"), outline_row)
        geometry_form.addRow(self.tr("Take-off"), takeoff_row)

        # Not "Edit…" alone: the outline and the exclusion are edited too, each
        # with its own button just above.
        self.edit_button = QPushButton(self.tr("Edit the form…"))
        self.edit_button.setSizePolicy(
            qenum(QSizePolicy, "Policy.Expanding"), qenum(QSizePolicy, "Policy.Fixed")
        )
        self.use_button = QToolButton()
        self.use_button.setText(self.tr("Use"))
        self.use_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        self.use_point_action = QAction(self.tr("Take-off point (Mission tab)"), self)
        self.use_area_action = QAction(self.tr("Area (Mission tab)"), self)
        # Filled each time it opens (_fill_use_menu): the actions of other
        # plugins (core/zone_actions.py) follow the two of the plugin.
        self.use_menu = QMenu(self)
        self.use_button.setMenu(self.use_menu)
        self.use_button.setToolTip(
            self.tr("Check the zone, see its wind, take it offline, download its data")
        )
        self.procedures_button = QPushButton(self.tr("Procedures…"))
        self.procedures_button.setToolTip(
            self.tr(
                "Days planned for the next flights, and the procedures of the zone "
                "with by when to ask them"
            )
        )
        self.zoom_button = QPushButton(self.tr("Zoom"))
        self.zoom_button.setToolTip(self.tr("Zoom the map to the zone"))
        self.exclusion_button = QPushButton(self.tr("Exclusion…"))
        self.exclusion_button.setToolTip(
            self.tr(
                "The perimeter kept free of uninvolved persons around the zone, "
                "for a category, a drone and a height"
            )
        )
        # The missions prepared for the zone (given by set_missions).
        self._missions_of: Callable | None = None
        self.missions_label = QLabel()
        self.missions_label.setWordWrap(True)
        self.missions_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.missions_label.hide()
        self.missions_label.linkActivated.connect(self.missionRequested.emit)
        # What other plugins keep for the zone (core/annotators.py).
        self._annotation_calls: list[tuple[str, Callable]] = []
        self.annotations_label = QLabel()
        self.annotations_label.setWordWrap(True)
        self.annotations_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.annotations_label.hide()
        self.annotations_label.linkActivated.connect(self._annotation_clicked)
        # The third-party exclusion has its own line under the description:
        # it is checked before flying, and a missing one must be seen.
        self.exclusion_label = QLabel()
        self.exclusion_label.setWordWrap(True)
        self.exclusion_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        # The procedures too: those still open must be seen, not read among the
        # size and the flights of the zone.
        self.procedures_label = QLabel()
        self.procedures_label.setWordWrap(True)
        self.procedures_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.exclusion_row = QWidget()
        row = QHBoxLayout(self.exclusion_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.exclusion_label, 1)
        row.addWidget(self.exclusion_button)
        self.duplicate_action = QAction(self.tr("Duplicate…"), self)
        self.copy_action = QAction(self.tr("Copy to another library…"), self)
        self.delete_action = QAction(self.tr("Delete…"), self)
        self.export_action = QAction(self.tr("Export the zones…"), self)
        self.export_action.setToolTip(
            self.tr(
                "The zones listed, with their take-off points and third-party "
                "exclusion, in a GeoPackage, GeoJSON or KML file"
            )
        )
        more = QMenu(self)
        for action in (self.duplicate_action, self.copy_action, self.delete_action):
            more.addAction(action)
        more.addSeparator()
        more.addAction(self.export_action)
        more.setToolTipsVisible(True)
        self.more_button = style.tool_button("more", self.tr("More actions"))
        self.more_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        self.more_button.setMenu(more)
        actions = QHBoxLayout()
        actions.addWidget(self.edit_button, 1)
        actions.addWidget(self.procedures_button)
        actions.addWidget(self.use_button)
        actions.addWidget(self.zoom_button)
        actions.addWidget(self.more_button)
        self.status_label = style.help_label("")
        self.notice = MapNotice(self, self._iface, lambda: self.show_on_map(force=True))
        self.libraries_label = style.help_label("")

        layout = QVBoxLayout(self)
        self.intro_label = style.intro_label(
            self.tr(
                "The sites where your team flies: draw them, follow their procedures, "
                "use them for a mission."
            )
        )
        layout.addWidget(self.intro_label)
        layout.addLayout(top)
        layout.addWidget(self.all_check)
        layout.addWidget(self.tree, 1)
        layout.addWidget(self.empty_label)
        layout.addWidget(self.description_label)
        layout.addWidget(self.procedures_label)
        layout.addWidget(self.exclusion_row)
        layout.addWidget(self.details_label)
        layout.addWidget(self.missions_label)
        layout.addWidget(self.annotations_label)
        layout.addLayout(geometry_form)
        layout.addLayout(actions)
        layout.addWidget(self.status_label)
        layout.addWidget(self.notice)
        layout.addWidget(self.libraries_label)

        self.draw_action.triggered.connect(lambda *_: self.start_drawing())
        self.place_action.triggered.connect(lambda *_: self.draw_at_place())
        self.flypath_action.triggered.connect(lambda *_: self.new_from_flypath())
        self.selection_action.triggered.connect(lambda *_: self.new_from_selection())
        self.layer_action.triggered.connect(lambda *_: self.new_from_layer())
        self.filter_edit.textChanged.connect(lambda *_: self._apply_filter())
        self.tree.itemChanged.connect(lambda item, _column: self._ticked(item))
        self.all_check.clicked.connect(lambda *_: self._tick_all())
        self.tree.itemSelectionChanged.connect(lambda: self._selection_changed())
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit_selected())
        self.edit_outline_button.clicked.connect(lambda: self.edit_outline())
        self.finish_outline_button.clicked.connect(lambda: self.finish_outline())
        self.cancel_outline_button.clicked.connect(lambda: self.cancel_outline())
        self.clear_outline_button.clicked.connect(lambda: self.clear_outline())
        self.add_takeoff_button.clicked.connect(lambda: self.start_takeoff())
        self.remove_takeoff_button.clicked.connect(lambda: self.remove_takeoff())
        self.edit_button.clicked.connect(lambda: self.edit_selected())
        self.procedures_button.clicked.connect(lambda: self.edit_procedures())
        self.zoom_button.clicked.connect(lambda: self.zoom_to_selected())
        self.use_point_action.triggered.connect(lambda *_: self.use_as_point())
        self.use_area_action.triggered.connect(lambda *_: self.use_as_area())
        self.use_menu.aboutToShow.connect(lambda: self._fill_use_menu())
        self.exclusion_button.clicked.connect(lambda *_: self.edit_exclusion())
        self.duplicate_action.triggered.connect(lambda *_: self.duplicate_selected())
        self.copy_action.triggered.connect(lambda *_: self.copy_selected())
        self.delete_action.triggered.connect(lambda *_: self.delete_selected())
        self.export_action.triggered.connect(lambda *_: self.export_zones())

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------
    def reload_libraries(self) -> None:
        """At start and when the settings are applied: the layers already in
        the project are updated, none is added."""
        self.libraries = preferences.libraries()
        # A location just changed in the settings moves the files.
        location = preferences.map_location()
        self._relocate, self._location = location != self._location, location
        try:
            self._without_adding(self.refresh)
        finally:
            self._relocate = False

    def cards_copied(self, copies: dict[str, str]) -> None:
        """Zones were copied to a team library: each copy is drawn in place of
        its zone, not over it.

        :param copies: ``{identifier of the zone: identifier of its copy}``.
        """
        hidden = preferences.hidden_zones()
        for zone_id, copy_id in copies.items():
            if zone_id in hidden:
                hidden |= {copy_id}
            else:
                hidden |= {zone_id}
        preferences.set_hidden_zones(hidden)
        self._without_adding(self.refresh)

    def library_label(self, library: Library) -> str:
        return self.tr("Personal") if library.personal else library.name

    def zones(self) -> list[FlightZone]:
        """The readable zones (conflict copies excluded), by name."""
        found = [
            entry.item
            for entry, _library in self._entries.values()
            if entry.ok and not entry.is_conflict
        ]
        return sorted(found, key=lambda z: z.name.casefold())

    def refresh(self, select_path=None) -> None:
        """Read the zones of every available library."""
        if select_path is None:
            selected = self._selected()
            select_path = str(selected[2].path) if selected else None
        self.tree.clear()
        self._entries.clear()
        labels, read = [], []
        for library in self.libraries:
            label = self.library_label(library)
            if not library.available():
                labels.append(self.tr("{} (unavailable)").format(label))
                continue
            labels.append(label)
            read += [(e, library, label) for e in library.zone_store().list_items()]
        read.sort(key=lambda found: found[0].display_name.casefold())
        try:
            self._totals = flight_log.totals_by_zone(self._flights())
        except Exception:  # noqa: BLE001 - the totals are a bonus
            self._totals = {}
        selected_item = None
        for entry, library, label in read:
            item = self._make_item(entry, library, label)
            self.tree.addTopLevelItem(item)
            self._entries[str(entry.path)] = (entry, library)
            if select_path is not None and Path(select_path) == entry.path:
                selected_item = item
        self.libraries_label.setText(self.tr("Libraries: {}").format(", ".join(labels)))
        self.empty_label.setVisible(not read)
        if selected_item is not None:
            self.tree.setCurrentItem(selected_item)
        self._apply_filter()
        self._selection_changed()
        self._watcher.watch(self.libraries)
        self.zonesChanged.emit()

    def _make_item(self, entry, library, label) -> QTreeWidgetItem:
        item = QTreeWidgetItem()
        item.setData(COL_ZONE, PATH_ROLE, str(entry.path))
        item.setText(COL_LIBRARY, label)
        item.setData(COL_ZONE, BADGES_ROLE, [] if library.personal else ["team"])
        if not entry.ok:
            item.setText(COL_ZONE, entry.path.name)
            item.setData(COL_ZONE, SUBTITLE_ROLE, self.tr("Unreadable file"))
            item.setData(COL_ZONE, STATE_ROLE, STATE_ERROR)
            item.setToolTip(COL_ZONE, style.tooltip(entry.error or ""))
            return item
        zone = entry.item
        item.setText(COL_ZONE, zone.name)
        if not entry.is_conflict:
            item.setCheckState(
                COL_ZONE, _check_state(zone.id not in preferences.hidden_zones())
            )
        if entry.is_conflict:
            subtitle = self.tr("Synchronisation conflict: keep one of the files")
        else:
            subtitle = self.summary(zone)
        item.setData(COL_ZONE, SUBTITLE_ROLE, subtitle)
        item.setToolTip(COL_ZONE, style.tooltip(zone.description or zone.name))
        return item

    def summary(self, zone: FlightZone) -> str:
        """``12.4 ha · 2 take-offs · 120 m · A3 · ⚠``."""
        parts = []
        area = zone.area_ha()
        if area is not None:
            parts.append(self.tr("{:.1f} ha").format(messages.number(area)))
        elif zone.takeoffs:
            parts.append(self.tr("Point only"))
        else:
            parts.append(self.tr("No geometry"))
        if zone.takeoffs:
            parts.append(
                messages.counted(self.tr("{} take-off[|s]"), len(zone.takeoffs))
            )
        if zone.max_height_m:
            parts.append(self.tr("{:.0f} m").format(zone.max_height_m))
        if zone.category:
            parts.append(zone.category)
        mark = messages.status_mark(zone.last_checks.get("status", ""))
        if mark:
            parts.append(mark)
        worst = zone_plan.worst(zone_plan.steps(zone, self._today()))
        if worst in (zone_plan.LATE, zone_plan.ENDS):
            parts.append("✕ " + self.tr("procedure"))
        elif worst == zone_plan.DUE:
            parts.append("⚠ " + self.tr("procedure"))
        return " · ".join(parts)

    def details(self, zone: FlightZone) -> str:
        """The details shown under the procedures and the third-party exclusion:
        the zone itself on one line, then what happens there."""
        area, perimeter = zone.area_ha(), zone.perimeter_m()
        shape = [
            self.tr("{:.1f} ha, {:.2f} km around").format(
                messages.number(area), messages.number(perimeter / 1000)
            )
            if area is not None
            else self.tr("No outline"),
            self.tr("{:.0f} m at most").format(zone.max_height_m)
            if zone.max_height_m
            else self.tr("no height limit"),
        ]
        if zone.category:
            shape.append(messages.category_label(zone.category))
        lines = [" · ".join(shape)]
        first, last = zone_plan.planned_days(zone)
        if first is not None:
            lines.append(
                self.tr("Flights planned on {}").format(messages.day_text(first))
                if last == first
                else self.tr("Flights planned from {} to {}").format(
                    messages.day_text(first), messages.day_text(last)
                )
            )
        checks = zone.last_checks
        if checks.get("status"):
            lines.append(
                self.tr("Last checks: {} on {}").format(
                    messages.status_text(checks["status"]),
                    messages.day_text(checks.get("date")),
                )
            )
        totals = flight_log.sum_totals(self._totals, self.ids_of(zone))
        if totals.flights:
            lines.append(
                self.tr("Flight log: {}").format(messages.flights_text(totals))
            )
        if zone.notes:
            lines.append(zone.notes)
        return "\n".join(lines)

    def procedures_text(self, zone: FlightZone) -> str:
        """The procedures still open, one a line under their title, those that
        cannot wait in the warning colour; those finished are only counted. HTML,
        "" for a zone without any."""
        today = self._today()
        steps = zone_plan.steps(zone, today)
        open_steps = [step for step in steps if step.state != zone_plan.DONE]
        finished = len(steps) - len(open_steps)
        done = self.tr("✓ finished: {}").format(finished)
        if not open_steps:
            return (
                html.escape(messages.labelled(self.tr("Procedures"), done))
                if steps
                else ""
            )
        lines = [f"<b>{html.escape(self.tr('Procedures still open:'))}</b>"]
        colour = style.css(style.warning_color(self))
        for step in open_steps:
            line = html.escape(messages.plan_line(step, today))
            if step.state in (zone_plan.LATE, zone_plan.ENDS, zone_plan.DUE):
                line = f'<span style="color: {colour};">{line}</span>'
            lines.append(line)
        if finished:
            lines.append(html.escape(done))
        return "<br>".join(lines)

    def exclusion_text(self, zone: FlightZone) -> tuple[str, bool]:
        """The line of the third-party exclusion, and whether something was
        found crossing it."""
        if not zone.has_outline:
            text = self.tr("Third-party exclusion: draw the outline first")
            return text, False
        if zone.exclusion is None:
            return self.tr("Third-party exclusion: not set"), False
        text = self.tr("Third-party exclusion: {}").format(
            messages.exclusion_summary(zone.exclusion)
        )
        found = zone.exclusion.crossing
        if found is None:
            return text + "\n" + self.tr("What crosses it: not searched yet"), False
        crossed = not found.empty
        line = self.tr("Crossing it: {}").format(messages.crossing_summary(found))
        return text + "\n" + ("⚠ " if crossed else "") + line, crossed

    #: Missions, or entries of another plugin, listed under a zone; the others
    #: are counted.
    LINKS_SHOWN = 5

    def ids_of(self, zone: FlightZone) -> frozenset:
        """What may point at ``zone``: its identifier and those of its copies
        in the other libraries (core/links.py)."""
        return links.ids_of(zone, self.zones())

    def set_missions(self, missions_of: Callable) -> None:
        """``missions_of(zone_ids) -> [Mission]`` (Mission tab)."""
        self._missions_of = missions_of
        self.show_missions()

    def show_missions(self) -> None:
        """The missions of the zone selected, each a link that opens it."""
        zone = self.selected_zone()
        found = []
        if zone is not None and self._missions_of is not None:
            found = self._missions_of(self.ids_of(zone))
        title = self.tr("Missions: {}").format(len(found))
        lines = self._links_html(title, [(m.id, m.name) for m in found])
        self.missions_label.setText("<br>".join(lines))
        self.missions_label.setVisible(bool(lines))

    def _links_html(self, title: str, entries) -> list[str]:
        """A title and ``(target, text)`` entries as links, one a line; the
        first ones only. Nothing without entry."""
        if not entries:
            return []
        lines = [html.escape(title)]
        lines += [
            f'<a href="{html.escape(target)}">{html.escape(text)}</a>'
            for target, text in entries[: self.LINKS_SHOWN]
        ]
        rest = len(entries) - self.LINKS_SHOWN
        if rest > 0:
            lines.append(html.escape(self.tr("(and {} more)").format(rest)))
        return lines

    def show_annotations(self) -> None:
        """What other plugins keep for the zone selected, each entry a link
        that opens it."""
        zone = self.selected_zone()
        lines, self._annotation_calls = [], []
        if zone is not None:
            for found in annotators.zone_annotations(zone, self.ids_of(zone)):
                first = len(self._annotation_calls)
                self._annotation_calls += [
                    (found.title, call) for _label, call in found.entries
                ]
                lines += self._links_html(
                    self.tr("{}: {}").format(found.title, len(found.entries)),
                    [
                        (str(first + index), label)
                        for index, (label, _call) in enumerate(found.entries)
                    ],
                )
        self.annotations_label.setText("<br>".join(lines))
        self.annotations_label.setVisible(bool(lines))

    def _annotation_clicked(self, target: str) -> None:
        index = int(target)
        if index >= len(self._annotation_calls):
            return
        title, call = self._annotation_calls[index]
        try:
            call()
        except Exception as exc:  # noqa: BLE001 - another plugin's bug
            zone_actions.failed(title, exc)

    def _used_by(self, zone: FlightZone) -> list[str]:
        """What points at ``zone``, told before it is deleted."""
        ids = self.ids_of(zone)
        lines = []
        missions = self._missions_of(ids) if self._missions_of is not None else []
        if missions:
            lines.append(
                messages.counted(
                    self.tr(
                        "{} mission[|s] [is|are] prepared there: [it keeps|they keep] "
                        "its place, without "
                        "its take-off points and procedures."
                    ),
                    len(missions),
                )
            )
        flights = self._totals.get(zone.id, flight_log.Totals()).flights
        if flights:
            lines.append(
                messages.counted(
                    self.tr(
                        "{} flight[|s] of the log refer[s|] to this zone: "
                        "[it keeps|they keep] its name."
                    ),
                    flights,
                )
            )
        for found in annotators.zone_annotations(zone, ids):
            if found.delete_warning:
                lines.append(found.delete_warning)
        return lines

    def _show_details(self, zone: FlightZone | None) -> None:
        """Under the list: description, third-party exclusion, the rest."""
        description = zone.description if zone else ""
        self.description_label.setText(description)
        self.description_label.setVisible(bool(description))
        self.details_label.setText(self.details(zone) if zone else "")
        self.exclusion_row.setVisible(zone is not None)
        procedures = self.procedures_text(zone) if zone else ""
        self.procedures_label.setText(procedures)
        self.procedures_label.setVisible(bool(procedures))
        self.show_missions()
        self.show_annotations()
        if zone is None:
            return
        text, crossed = self.exclusion_text(zone)
        self.exclusion_label.setText(text)
        colour = style.css(style.warning_color(self)) if crossed else ""
        self.exclusion_label.setStyleSheet(f"color: {colour};" if colour else "")

    def _apply_filter(self) -> None:
        text = self.filter_edit.text().strip().casefold()
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            entry, _library = self._entries.get(
                item.data(COL_ZONE, PATH_ROLE), (None, None)
            )
            haystack = item.text(COL_ZONE)
            if entry is not None and entry.ok:
                haystack += " " + entry.item.description + " " + entry.item.notes
            item.setHidden(bool(text) and text not in haystack.casefold())
        self._update_all_check()

    # The zones shown on the map -------------------------------------------
    def _items(self) -> list:
        """``[(item, zone)]`` of the rows that have a box."""
        found = []
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            entry, _library = self._entries.get(
                item.data(COL_ZONE, PATH_ROLE), (None, None)
            )
            if entry is not None and entry.ok and not entry.is_conflict:
                found.append((item, entry.item))
        return found

    def _set_shown(self, zones: dict) -> None:
        """``{zone id: shown}``: remembered, ticked and drawn."""
        hidden = preferences.hidden_zones()
        changed = hidden.difference(i for i, shown in zones.items() if shown)
        changed.update(i for i, shown in zones.items() if not shown)
        if changed == hidden:
            return
        preferences.set_hidden_zones(changed)
        self.tree.blockSignals(True)
        for item, zone in self._items():
            item.setCheckState(COL_ZONE, _check_state(zone.id not in changed))
        self.tree.blockSignals(False)
        self._update_all_check()
        self.show_on_map()

    def show_zone(self, zone_id: str) -> None:
        """Tick a zone asked for elsewhere (the one of the mission)."""
        self._set_shown({zone_id: True})

    def _ticked(self, item) -> None:
        zone = next((zone for other, zone in self._items() if other is item), None)
        if zone is None:
            return
        shown = item.checkState(COL_ZONE) == _check_state(True)
        if shown != (zone.id not in preferences.hidden_zones()):
            self._set_shown({zone.id: shown})
            self._frame_ticked()
            self.announce_sole()

    def _tick_all(self) -> None:
        """Every zone listed ticked, or none if they all were."""
        listed = [zone for item, zone in self._items() if not item.isHidden()]
        hidden = preferences.hidden_zones()
        shown = any(zone.id in hidden for zone in listed)
        self._set_shown({zone.id: shown for zone in listed})
        self._update_all_check()
        self._frame_ticked()
        self.announce_sole()

    def announce_sole(self) -> None:
        """Tell the only ticked zone, listed or not: after a tick of the
        user, and once when the plugin starts (never when the list is only
        read again)."""
        hidden = preferences.hidden_zones()
        ticked = [zone for _item, zone in self._items() if zone.id not in hidden]
        if len(ticked) == 1:
            self.soleZoneTicked.emit(ticked[0])

    def _update_all_check(self) -> None:
        hidden = preferences.hidden_zones()
        states = {
            zone.id not in hidden for item, zone in self._items() if not item.isHidden()
        }
        self.all_check.setEnabled(bool(states))
        self.all_check.setCheckState(
            qenum(Qt, "CheckState.PartiallyChecked")
            if len(states) == 2
            else _check_state(states == {True})
        )

    def _frame_ticked(self) -> bool:
        """Move the map to the ticked zones; nowhere if there is none."""
        hidden = preferences.hidden_zones()
        return self._frame([z for _i, z in self._items() if z.id not in hidden])

    def _selected(self):
        """``(zone or None, library, entry)`` of the row selected, or None."""
        items = self.tree.selectedItems()
        if not items:
            return None
        found = self._entries.get(items[0].data(COL_ZONE, PATH_ROLE))
        if found is None:
            return None
        entry, library = found
        return (entry.item if entry.ok else None), library, entry

    def selected_zone(self) -> FlightZone | None:
        selected = self._selected()
        return selected[0] if selected else None

    def select_zone(self, zone_id: str) -> bool:
        """Select a zone in the list (the filter is removed if it hides
        it)."""
        path = next(
            (
                entry.path
                for entry, _library in self._entries.values()
                if entry.ok and not entry.is_conflict and entry.item.id == zone_id
            ),
            None,
        )
        if path is None:
            return False
        self.filter_edit.clear()
        self.refresh(path)
        zone = self.selected_zone()
        if zone is None or zone.id != zone_id:
            return False
        self.show_zone(zone_id)
        return True

    def _selection_changed(self) -> None:
        selected = self._selected()
        zone = selected[0] if selected else None
        self._show_details(zone)
        self.takeoff_list.clear()
        for takeoff in zone.takeoffs if zone else []:
            item = QListWidgetItem(
                f"{takeoff.name or self.tr('Take-off')} "
                f"({takeoff.lat:.5f} N, {takeoff.lon:.5f} E)"
            )
            self.takeoff_list.addItem(item)
        self._update_buttons()
        self.show_on_map()

    def _update_buttons(self) -> None:
        zone = self.selected_zone()
        editing = self._editor is not None
        has = zone is not None and not editing
        self.edit_outline_button.setVisible(not editing)
        self.clear_outline_button.setVisible(not editing)
        self.finish_outline_button.setVisible(editing)
        self.cancel_outline_button.setVisible(editing)
        self.edit_outline_button.setEnabled(has and zone.has_outline)
        self.clear_outline_button.setEnabled(has and zone.has_outline)
        self.add_takeoff_button.setEnabled(has and self._canvas is not None)
        self.remove_takeoff_button.setEnabled(has and bool(zone.takeoffs))
        for widget in (
            self.edit_button,
            self.procedures_button,
            self.use_button,
            self.zoom_button,
            self.duplicate_action,
            self.copy_action,
            self.delete_action,
        ):
            widget.setEnabled(has)
        # The menu also holds the export, which needs no selection.
        exportable = not editing and bool(self.zones())
        self.more_button.setEnabled(has or exportable)
        self.export_action.setEnabled(exportable)
        self.use_point_action.setEnabled(has and zone.takeoff() is not None)
        self.use_area_action.setEnabled(has and zone.has_outline)
        self.exclusion_button.setEnabled(has and zone.has_outline)
        self.new_button.setEnabled(not editing)
        self.draw_action.setEnabled(self._canvas is not None)
        self.place_action.setEnabled(self._canvas is not None)

    def _tokens(self) -> dict:
        """``{zone id: token of its library}`` of the readable zones."""
        return {
            entry.item.id: preferences.library_token(library)
            for entry, library in self._entries.values()
            if entry.ok and not entry.is_conflict
        }

    def show_on_map(self, force: bool = False) -> None:
        """The zones in the layers of the project, and in their file.

        :param force: rewrite a file left as it was because it holds zones of
            libraries not available here.
        """
        zone = self.selected_zone()
        own = {
            preferences.library_token(library)
            for library in self.libraries
            if library.available()
        }
        empty = not self.project().mapLayers()
        try:
            shown = zone_map.show_zones(
                self.zones(),
                zone.id if zone else "",
                self.project(),
                tokens=self._tokens(),
                own=own,
                create=self._add_layers,
                relocate=self._relocate,
                force=force,
                hidden=preferences.hidden_zones(),
                canvas=self._canvas,
                bridge=self._bridge,
            )
        except RuntimeError:  # the project is being cleared
            return
        except map_layers.MapFileError as exc:
            PlgLogger.log(
                self.tr(
                    "The layers of the flight zones could not be written: {}"
                ).format(exc),
                WARNING,
                push=True,
            )
            return
        if shown is None:
            self.notice.clear()
        else:
            self.notice.show_state(shown.foreign, shown.pending_save)
            if empty:  # first layers of the project: the zone on the map
                self._frame_selected()

    # Events -------------------------------------------------------------
    def _connect_project(self) -> None:
        project = self.project()
        project.readProject.connect(self._project_opened)
        # Emitted before a project is written under a new name: its layers
        # are moved first, so that the file saved points to them.
        project.fileNameChanged.connect(self._project_moved)
        project.projectSaved.connect(self._project_moved)
        project.cleared.connect(self._project_cleared)

    def _disconnect_project(self) -> None:
        for signal, slot in (
            ("readProject", self._project_opened),
            ("fileNameChanged", self._project_moved),
            ("projectSaved", self._project_moved),
            ("cleared", self._project_cleared),
        ):
            with contextlib.suppress(TypeError, RuntimeError):
                getattr(self.project(), signal).disconnect(slot)

    def _without_adding(self, call) -> None:
        """Run ``call`` without adding layers to a project that has none."""
        previous, self._add_layers = self._add_layers, False
        try:
            call()
        finally:
            self._add_layers = previous

    def _project_opened(self, *_args) -> None:
        self._without_adding(self.refresh)

    def _project_moved(self, *_args) -> None:
        self._without_adding(self.show_on_map)

    def _project_cleared(self) -> None:
        self.notice.clear()

    def flights_changed(self) -> None:
        """The flight log changed: the totals of the zones are read again."""
        self._without_adding(self.refresh)

    def _library_changed(self) -> None:
        """A zone file changed in a library (a colleague)."""
        if self._editor is None:  # else read when the editing ends
            self._without_adding(self.refresh)

    # Export ---------------------------------------------------------------
    def listed_zones(self) -> list[FlightZone]:
        """The readable zones the filter leaves in the list, in its order."""
        found = []
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            entry, _library = self._entries.get(
                item.data(COL_ZONE, PATH_ROLE), (None, None)
            )
            if (
                not item.isHidden()
                and entry is not None
                and entry.ok
                and not entry.is_conflict
            ):
                found.append(entry.item)
        return found

    def export_zones(self, path: str | None = None):
        """Write the zones listed in a file; the path, or None."""
        found = self.listed_zones()
        if not found:
            return None
        path = path or self._ask_export(str(Path.home() / "zones"))
        if not path:
            return None
        names = {
            entry.item.id: self.library_label(library)
            for entry, library in self._entries.values()
            if entry.ok
        }
        try:
            zone_map.export_zones(found, Path(path), names, self.project())
        except OSError as exc:
            PlgLogger.log(str(exc), CRITICAL, push=True)
            return None
        PlgLogger.log(
            messages.counted(self.tr("{} zone[|s] exported: {}"), len(found), path),
            push=True,
        )
        return Path(path)

    def _run_export_dialog(self, default: str):
        path, chosen = QFileDialog.getSaveFileName(
            self,
            self.tr("Export the zones"),
            default,
            "GeoPackage (*.gpkg);;GeoJSON (*.geojson);;KML (*.kml)",
        )
        if not path:
            return None
        if Path(path).suffix.lower() not in (".gpkg", ".geojson", ".kml"):
            # The extension of the filter chosen: "GeoJSON (*.geojson)".
            path += chosen[chosen.rindex("*") + 1 : -1] if "*" in chosen else ".gpkg"
        return path

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------
    def _available(self) -> list[Library]:
        return [lib for lib in self.libraries if lib.available()]

    def _run_dialog(self, zone, libraries, library):
        dialog = ZoneDialog(
            zone,
            [(self.library_label(lib), lib) for lib in libraries]
            if libraries
            else None,
            library,
            self,
        )
        if dialog.exec() != qenum(QDialog, "DialogCode.Accepted"):
            return None
        return dialog.apply(), dialog.library()

    def _input_text(self, title: str, label: str, default: str = ""):
        text, ok = QInputDialog.getText(self, title, label, text=default)
        return text.strip() if ok else None

    def _input_choice(self, title: str, labels: list[str]):
        if not labels:
            return None
        text, ok = QInputDialog.getItem(self, title, title, labels, 0, False)
        return labels.index(text) if ok and text in labels else None

    def _save(self, zone: FlightZone, library: Library, new: bool = False):
        """Write a zone; a change made meanwhile by someone else is
        overwritten only if the user agrees.

        :return: the path written, or None.
        """
        store = library.zone_store()
        try:
            if new:
                zone.name = store.unique_name(zone.name)
            else:
                zone.touch(preferences.user_name())
            return store.save(zone)
        except ItemChangedError:
            if not self._ask(
                self.tr("Zone changed"),
                self.tr(
                    "This zone was changed by someone else since it was shown. "
                    "Overwrite their changes with yours?"
                ),
            ):
                self.refresh()
                return None
            try:
                return store.save(zone, force=True)
            except (OSError, ItemStoreError) as exc:
                self._not_saved(exc)
                return None
        except (OSError, ItemStoreError) as exc:
            self._not_saved(exc)
            return None

    def _not_saved(self, exc: Exception) -> None:
        PlgLogger.log(
            self.tr("Could not save the zone: {}").format(exc), CRITICAL, push=True
        )

    def create(self, outline, takeoffs, origin: str, name: str = ""):
        """A new zone of this geometry, named in the form, written in the
        library chosen.

        :param name: the name proposed in the form ("New zone" if empty).
        :return: the path written, or None.
        """
        libraries = self._available()
        if not libraries:
            return None
        zone = FlightZone(
            name=name or self.tr("New zone"),
            outline=list(outline),
            takeoffs=list(takeoffs),
            origin=origin,
        )
        result = self._edit(zone, libraries, preferences.default_library())
        if result is None:
            return None
        zone, library = result
        path = self._save(zone, library or libraries[0], new=True)
        if path is not None:
            self.refresh(path)
        return path

    def start_drawing(self, name: str = "") -> None:
        """Draw the outline of a new zone on the map.

        :param name: the name proposed for it.
        """
        if self._canvas is None:
            return
        self._drawn_name = name
        if self._draw_tool is None:
            self._draw_tool = zone_map.PolygonTool(self._canvas)
            self._draw_tool.finished.connect(self._drawn)
            self._draw_tool.cancelled.connect(self._tool_done)
        self._use_tool(self._draw_tool)
        self.status_label.setText(
            self.tr(
                "Click the vertices of the zone, double click to finish (right "
                "click: last vertex removed, Escape: give up)."
            )
        )

    def draw_at_place(self, place=None) -> bool:
        """Go to a place (searched if not given), then draw the outline."""
        if place is None:
            chosen = place_dialog.ask_place((place_dialog.ZONE,), self.window())
            if chosen is None:
                return False
            place = chosen[1]
        self.placeFound.emit(place.lon, place.lat)
        place_dialog.centre_map(self._canvas, place)
        self.start_drawing("" if place.kind == geocoding.COORDINATES else place.name)
        return True

    def _use_tool(self, tool) -> None:
        current = self._canvas.mapTool()
        if current is not tool:
            self._previous_tool = current
        self._canvas.setMapTool(tool)

    def _tool_done(self) -> None:
        self.status_label.setText("")
        if self._canvas is None:
            return
        if self._previous_tool is not None:
            self._canvas.setMapTool(self._previous_tool)
        else:
            self._canvas.unsetMapTool(self._canvas.mapTool())

    def _drawn(self, vertices) -> None:
        self._tool_done()
        self.create(vertices, [], zones.ORIGIN_DRAWN, name=self._drawn_name)

    def new_from_flypath(self):
        found = zone_map.flypath_zone(self.project())
        if found is None:
            PlgLogger.log(
                self.tr(
                    "FlyPath shows no survey area nor take-off area: plan the "
                    "mission in FlyPath first."
                ),
                WARNING,
                push=True,
            )
            return None
        outline, takeoffs = found
        return self.create(outline, takeoffs, zones.ORIGIN_FLYPATH)

    def new_from_selection(self, layer=None):
        if layer is None and self._iface is not None:
            layer = self._iface.activeLayer()
        found = zone_map.selected_shape(layer, self.project())
        if found is None:
            PlgLogger.log(
                self.tr(
                    "Select a polygon or a point in the active layer first (a "
                    "parcel, a forest, a take-off point…)."
                ),
                WARNING,
                push=True,
            )
            return None
        outline, takeoffs = found
        return self.create(outline, takeoffs, zones.ORIGIN_LAYER)

    def new_from_layer(self):
        """A new zone from an object chosen in a layer of the project: its
        polygon as outline, or its point as take-off point, its name
        proposed."""
        layers = zone_map.zone_layers(self.project())
        if not layers:
            PlgLogger.log(
                self.tr(
                    "No layer of polygons or points in the project: add the layer "
                    "of your parcels, forests or sites first."
                ),
                WARNING,
                push=True,
            )
            return None
        chosen = self._pick_feature(layers)
        if chosen is None:
            return None
        layer, fid, label = chosen
        feature = layer.getFeature(fid)
        found = zone_map.feature_shape(layer, feature, self.project())
        if found is None:
            PlgLogger.log(
                self.tr("The object '{}' has no polygon nor point.").format(label),
                WARNING,
                push=True,
            )
            return None
        outline, takeoffs = found
        return self.create(outline, takeoffs, zones.ORIGIN_LAYER, name=label)

    def _run_layer_dialog(self, layers):
        active = self._iface.activeLayer() if self._iface is not None else None
        dialog = LayerFeatureDialog(layers, active, self)
        if dialog.exec() != qenum(QDialog, "DialogCode.Accepted"):
            return None
        fid = dialog.feature_id()
        return None if fid is None else (dialog.layer(), fid, dialog.label())

    def edit_selected(self):
        selected = self._selected()
        if selected is None or selected[0] is None or self._editor is not None:
            return None
        zone, library, _entry = selected
        result = self._edit(zone.copy(), None, None)
        if result is None:
            return None
        path = self._save(result[0], library)
        if path is not None:
            self.refresh(path)
        return path

    def _run_procedures_dialog(self, zone: FlightZone):
        dialog = ZoneProceduresDialog(zone, self._today(), self)
        if dialog.exec() != qenum(QDialog, "DialogCode.Accepted"):
            return None
        return dialog.apply()

    def edit_procedures(self):
        """The days planned and the procedures of the zone selected.

        :return: the path written, or None.
        """
        selected = self._selected()
        if selected is None or selected[0] is None or self._editor is not None:
            return None
        zone, library, _entry = selected
        result = self._edit_procedures(zone.copy())
        if result is None:
            return None
        path = self._save(result, library)
        if path is not None:
            self.refresh(path)
        return path

    def _run_exclusion_dialog(self, zone: FlightZone):
        drones = [drone for drone, _library in api.drones()]
        dialog = ExclusionDialog(zone, drones, self)
        if dialog.exec() != qenum(QDialog, "DialogCode.Accepted"):
            return None
        return REMOVE if dialog.removed else dialog.plan()

    def edit_exclusion(self):
        """The perimeter free of uninvolved persons of the zone selected.

        :return: the path written, or None.
        """
        selected = self._selected()
        if selected is None or selected[0] is None or self._editor is not None:
            return None
        zone, library, _entry = selected
        if not zone.has_outline:
            return None
        result = self._edit_exclusion(zone.copy())
        if result is None:
            return None
        zone = zone.copy()
        if result == REMOVE:
            zone.clear_exclusion()
        else:
            zone.exclusion = result
        path = self._save(zone, library)
        if path is not None:
            self.refresh(path)
        return path

    # Outline ---------------------------------------------------------------
    def edit_outline(self) -> bool:
        selected = self._selected()
        if selected is None or selected[0] is None or not selected[0].has_outline:
            return False
        self._editor = zone_map.OutlineEditor(selected[0], self.project(), self._iface)
        self._editing_path = str(selected[2].path)
        self.tree.setEnabled(False)
        self._update_buttons()
        self.status_label.setText(
            self.tr(
                "Move, add or delete the vertices with QGIS's vertex tool, then "
                "click Finish (or Cancel)."
            )
        )
        return True

    def finish_outline(self):
        if self._editor is None:
            return None
        lost = self._editor.is_lost
        outline = self._editor.finish()
        self._editor = None
        self.tree.setEnabled(True)
        self.status_label.setText(
            self.tr(
                "The temporary layer of the outline is no longer in the project: "
                "the zone is not changed."
            )
            if lost
            else ""
        )
        entry, library = self._entries.get(self._editing_path, (None, None))
        if entry is None or not entry.ok or len(set(outline)) < 3:
            self._update_buttons()
            return None
        zone = entry.item.copy()
        zone.redraw(outline)
        path = self._save(zone, library)
        self.refresh(path)
        return path

    def cancel_outline(self) -> None:
        if self._editor is not None:
            self._editor.cancel()
        self._editor = None
        self.tree.setEnabled(True)
        self.status_label.setText("")
        self._update_buttons()

    def clear_outline(self):
        selected = self._selected()
        if selected is None or selected[0] is None:
            return None
        zone, library, _entry = selected
        if not self._ask(
            self.tr("Clear the outline"),
            self.tr(
                "Remove the outline of '{}'? The zone keeps its take-off points."
            ).format(zone.name),
        ):
            return None
        zone = zone.copy()
        zone.redraw([])
        path = self._save(zone, library)
        self.refresh(path)
        return path

    # Take-off points -----------------------------------------------------
    def start_takeoff(self) -> None:
        """Click the take-off point on the map, then name it."""
        if self._canvas is None or self.selected_zone() is None:
            return
        if self._point_tool is None:
            self._point_tool = QgsMapToolEmitPoint(self._canvas)
            self._point_tool.canvasClicked.connect(self._takeoff_clicked)
        self._use_tool(self._point_tool)
        self.status_label.setText(self.tr("Click the take-off point on the map."))

    def _takeoff_clicked(self, point, _button=None) -> None:
        self._tool_done()
        crs = self._canvas.mapSettings().destinationCrs()
        transform = QgsCoordinateTransform(
            crs, QgsCoordinateReferenceSystem("EPSG:4326"), self.project()
        )
        wgs = transform.transform(point)
        self.add_takeoff(round(wgs.x(), 7), round(wgs.y(), 7))

    def add_takeoff(self, lon: float, lat: float, name: str | None = None):
        selected = self._selected()
        if selected is None or selected[0] is None:
            return None
        zone, library, _entry = selected
        if name is None:
            name = self._ask_text(
                self.tr("Take-off point"),
                self.tr("Name of the take-off point:"),
                self.tr("Take-off {}").format(len(zone.takeoffs) + 1),
            )
            if name is None:
                return None
        zone = zone.copy()
        zone.takeoffs.append(Takeoff(lon, lat, name))
        path = self._save(zone, library)
        self.refresh(path)
        return path

    def remove_takeoff(self):
        selected = self._selected()
        row = self.takeoff_list.currentRow()
        if selected is None or selected[0] is None or row < 0:
            return None
        zone, library, _entry = selected
        zone = zone.copy()
        del zone.takeoffs[row]
        path = self._save(zone, library)
        self.refresh(path)
        return path

    # Others ---------------------------------------------------------------
    def zoom_to_selected(self) -> bool:
        if self.selected_zone() is None or self._canvas is None:
            return False
        # Asked for by the user: the layers come back if they were removed, or
        # are added when the zone was selected before the project was opened.
        self.show_zone(self.selected_zone().id)
        self.show_on_map()
        return self._frame_selected()

    def _frame_selected(self) -> bool:
        """Move the map to the selected zone, its perimeter included."""
        zone = self.selected_zone()
        return self._frame([zone] if zone else [])

    def _frame(self, zones) -> bool:
        """Move the map to ``zones``, their perimeters included."""
        if self._canvas is None:
            return False
        crs = self._canvas.mapSettings().destinationCrs()
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:4326"), crs, self.project()
        )
        total = None
        for zone in zones:
            bounds = zone.bounds()
            if bounds is None:
                continue
            rect = transform.transformBoundingBox(QgsRectangle(*bounds))
            if rect.width() == 0 or rect.height() == 0:
                rect.grow(250 if rect.width() > 1 else 0.003)  # a point: some room
            if zone.exclusion is not None and not crs.isGeographic():
                rect.grow(zone.exclusion.total_m())
            if total is None:
                total = rect
            else:
                total.combineExtentWith(rect)
        if total is None:
            return False
        total.scale(1.3)
        self._canvas.setExtent(total)
        self._canvas.refresh()
        return True

    def duplicate_selected(self):
        selected = self._selected()
        if selected is None or selected[0] is None:
            return None
        zone, library, _entry = selected
        clone = zone.as_new()
        clone.name = self.tr("{} (copy)").format(zone.name)
        clone.procedures = []
        clone.last_checks = {}
        clone.planned_from = clone.planned_to = ""
        result = self._edit(clone, self._available(), library)
        if result is None:
            return None
        path = self._save(result[0], result[1] or library, new=True)
        self.refresh(path)
        return path

    def copy_selected(self):
        selected = self._selected()
        if selected is None or selected[0] is None:
            return None
        zone, library, _entry = selected
        targets = [lib for lib in self._available() if lib.key != library.key]
        index = self._choose(
            self.tr("Copy to another library"),
            [self.library_label(lib) for lib in targets],
        )
        if index is None:
            return None
        clone = links.library_copy(zone)
        path = self._save(clone, targets[index], new=True)
        self.refresh(path)
        return path

    def delete_selected(self) -> bool:
        selected = self._selected()
        if selected is None:
            return False
        zone, library, entry = selected
        question = self.tr("Delete the zone '{}'? This cannot be undone.").format(
            entry.display_name
        )
        if zone is not None and not entry.is_conflict:
            question += "".join("\n\n" + line for line in self._used_by(zone))
        if not library.personal:
            question += "\n\n" + self.tr(
                "It is in a shared library: it will be deleted for everyone."
            )
        if not self._ask(self.tr("Delete zone"), question):
            return False
        try:
            library.zone_store().delete(entry.path)
        except OSError as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
        self.refresh()
        return True

    # Use at the other tabs ---------------------------------------------
    def _fill_use_menu(self) -> None:
        """The two actions of the plugin, then those registered by other
        plugins (FlyPath Plus: the outline as FlyPath's survey area), each
        enabled for the zone selected."""
        self.use_menu.clear()
        self.use_menu.addAction(self.use_point_action)
        self.use_menu.addAction(self.use_area_action)
        registered = zone_actions.actions()
        if registered:
            self.use_menu.addSeparator()
        zone = self.selected_zone()
        for action in registered:
            entry = self.use_menu.addAction(action.label)
            entry.setToolTip(action.tooltip)
            entry.setEnabled(zone is not None and zone_actions.is_enabled(action, zone))
            entry.triggered.connect(lambda *_, a=action: self.run_action(a))
        self.use_menu.setToolTipsVisible(True)

    def run_action(self, action) -> bool:
        """Run an action of another plugin on the zone selected."""
        zone = self.selected_zone()
        if zone is None:
            return False
        return zone_actions.run(action, zone)

    def use_as_point(self) -> bool:
        zone = self.selected_zone()
        if zone is None or zone.takeoff() is None:
            return False
        self.pointRequested.emit(zone)
        return True

    def use_as_area(self) -> bool:
        zone = self.selected_zone()
        if zone is None or not zone.has_outline:
            return False
        self.areaRequested.emit(zone)
        return True

    def record_checks(self, zone_id: str, status: str, kind: str = "point", found=None):
        """Keep the result of checks made on a zone (Mission tab)
        as its last checks, and add the procedures they found that the
        zone does not have yet (to do).

        :param kind: ``point`` (its take-off point) or ``area`` (its
            polygon).
        :param found: ``(code, label)`` of the procedures of the checks
            kept in a zone (core/zone_plan.py ``found_procedures``).
        :return: the path written, or None (zone not found or not saved).
        """
        for entry, library in self._entries.values():
            if entry.ok and not entry.is_conflict and entry.item.id == zone_id:
                zone = entry.item.copy()
                zone.last_checks = {"status": status, "date": now_iso(), "kind": kind}
                zone_plan.add_found(zone, found or ())
                path = self._save(zone, library)
                if path is not None:
                    self.refresh()
                return path
        return None

    def record_crossing(self, zone_id: str, searched, crossing):
        """Keep what crosses the third-party exclusion of a zone, searched from
        the Mission tab.

        :param searched: the exclusion it was searched for
            (core/exclusion.py ``Plan``): nothing is kept if it changed since.
        :return: the path written, or None.
        """
        for entry, library in self._entries.values():
            if not entry.ok or entry.is_conflict or entry.item.id != zone_id:
                continue
            zone = entry.item.copy()
            plan = zone.exclusion
            if plan is None or plan.outer_edges() != searched.outer_edges():
                return None
            plan.crossing = crossing
            path = self._save(zone, library)
            if path is not None:
                self.refresh()
            return path
        return None

    def shutdown(self) -> None:
        """The plugin is unloaded: tools left, outline editing cancelled."""
        self._disconnect_project()
        self._watcher.stop()
        if self._editor is not None:
            with contextlib.suppress(RuntimeError):
                self._editor.cancel()
            self._editor = None
        for tool in (self._draw_tool, self._point_tool):
            if tool is None or self._canvas is None:
                continue
            try:
                if self._canvas.mapTool() is tool:
                    self._canvas.unsetMapTool(tool)
            except RuntimeError:
                pass
        if self._draw_tool is not None:
            with contextlib.suppress(RuntimeError):
                self._draw_tool.remove_band()


def _check_state(checked: bool):
    return qenum(Qt, "CheckState.Checked" if checked else "CheckState.Unchecked")


def _flight_log():
    """The flights of every library."""
    return [flight for flight, _library in api.flights()]
