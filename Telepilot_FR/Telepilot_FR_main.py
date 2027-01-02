# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Plugin class: the "Télépilote FR" panel, menu entries and toolbar button.

Where the panel goes
--------------------
Télépilote FR has its own panel (it works without FlyPath). When the
FlyPath mission planner is installed, the panel is placed **the first time**
as a tab next to FlyPath's panel, with ``QMainWindow.tabifyDockWidget``:
both are then side by side, and Télépilote FR never touches FlyPath's own
widgets. Without FlyPath, the panel goes to the right dock area.

Afterwards the user may move, detach or close the panel: QGIS saves the
window layout (by the panels' object names) and restores it at the next
start, so the automatic placement is done only once (a setting remembers
it), and never fights the user's own layout.

QGIS loads plugins in an unspecified order: FlyPath's panel may not exist
yet when our ``initGui`` runs. The placement is therefore attempted at
``initGui`` and again when QGIS emits ``initializationCompleted`` (every
plugin loaded).

Settings and team libraries
---------------------------
The plugin settings (libraries, user name) are a page of the QGIS options
dialog (*Settings > Options > Télépilote FR*), also opened from the
plugin menu. A few seconds after QGIS has started, the folders
synchronised by the Nextcloud desktop client are searched for team
libraries the user does not use yet (shared by a colleague) or whose
folder moved; a message in the message bar then offers to open the
settings. Nothing is changed without the user.
"""

from __future__ import annotations

import contextlib

from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtCore import (
    QCoreApplication,
    QLocale,
    Qt,
    QTimer,
    QTranslator,
    QUrl,
)
from qgis.PyQt.QtGui import QDesktopServices, QIcon
from qgis.PyQt.QtWidgets import (
    QApplication,
    QDockWidget,
    QMenu,
    QPushButton,
    QToolButton,
)

from Telepilot_FR import api
from Telepilot_FR.__about__ import (
    DIR_PLUGIN_ROOT,
    __slug__,
    __title__,
    __uri_documentation__,
)
from Telepilot_FR.core import annotators, flight_details, links, zone_actions
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.first_steps import Setup
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.library_info import discover_libraries, find_moved
from Telepilot_FR.core.nextcloud import pending_files, read_sync_folders
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.gui import style
from Telepilot_FR.gui.about_page import AboutDialog
from Telepilot_FR.gui.dock import TelepiloteDock
from Telepilot_FR.gui.drones_page import DronesPage
from Telepilot_FR.gui.drones_tab import DronesTab
from Telepilot_FR.gui.first_steps import FirstStepsDialog
from Telepilot_FR.gui.flights_page import FlightLogPage
from Telepilot_FR.gui.layers_page import LayersPage
from Telepilot_FR.gui.main_menu import MainMenu
from Telepilot_FR.gui.map_menu import MapMenu
from Telepilot_FR.gui.settings_page import PAGE_OBJECT_NAME, SettingsPageFactory
from Telepilot_FR.gui.source_indicators import SourceIndicators
from Telepilot_FR.gui.todo_list import TodoList
from Telepilot_FR.gui.zone_page import ZonePage
from Telepilot_FR.gui.zones_page import ZonesPage
from Telepilot_FR.toolbelt import preferences, shared_toolbar
from Telepilot_FR.toolbelt.compat import QAction, qenum
from Telepilot_FR.toolbelt.events import events
from Telepilot_FR.toolbelt.log_handler import INFO, WARNING, PlgLogger, bar_text

#: Icon of the toolbar button, the menu and the panel (16-24 px drawing);
#: the plugin manager shows the larger icon.svg (metadata.txt).
ICON_PATH = DIR_PLUGIN_ROOT / "resources" / "images" / "icon-small.svg"

#: Object name of FlyPath's panel (set by FlyPath in its initGui).
FLYPATH_DOCK = "FlyPathDock"

#: Setting remembering that the panel was placed once (see module docstring).
KEY_DOCK_PLACED = f"{__slug__}/dock_placed"

#: Delay before looking for team libraries in the Nextcloud folders, after
#: QGIS has started (milliseconds): reading folders must never slow down
#: the start of QGIS.
ANNOUNCE_DELAY_MS = 5000
#: The same when the plugin is installed or enabled while QGIS runs.
ENABLED_DELAY_MS = 500
#: Another window is open (the plugin manager, after an installation): the
#: First steps wait for its end, looked at with this period.
RETRY_DELAY_MS = 1000


class TelepiloteFrPlugin:
    """The object QGIS creates through ``classFactory``."""

    def __init__(self, iface):
        """:param iface: the ``QgisInterface`` given by QGIS."""
        self.iface = iface
        self.dock: TelepiloteDock | None = None
        self.drones_page: DronesPage | None = None
        self.drones_tab: DronesTab | None = None
        self.zones_page: ZonesPage | None = None
        # Annotators already reported as failing (reported once each).
        self._failed_annotators: set[str] = set()
        self._failed_zone_actions: set[tuple[str, str]] = set()
        self._actions: list = []
        self.main_menu: MainMenu | None = None
        self.map_menu: MapMenu | None = None
        self._translator = None
        self.settings_factory = None
        # Set by unload(): a delayed call (QTimer) must then do nothing.
        self._unloaded = False
        # QGIS has started: the First steps may open (_offer_first_steps).
        self._started = False
        self.first_steps: FirstStepsDialog | None = None
        self._found: list = []  # team libraries found and not added
        self._install_translator()

    @staticmethod
    def tr(text: str) -> str:
        """Translate ``text`` (the class is not a QObject, so no self.tr)."""
        return QCoreApplication.translate("TelepiloteFrPlugin", text)

    @staticmethod
    def _language() -> str:
        """Two-letter code of the language chosen in the QGIS options.

        The QGIS setting can differ from the system locale; when it is not
        set (QGIS follows the system), the system locale is used.
        """
        locale = QgsSettings().value("locale/userLocale", "", type=str)
        return (locale or QLocale().name())[:2]

    def _install_translator(self):
        """Load ``resources/i18n/telepilote_fr_<lang>.qm`` if it exists.

        The interface is written in English; the French translation is used
        when QGIS is in French. Other languages fall back to English.
        """
        language = self._language()
        qm_file = DIR_PLUGIN_ROOT / "resources" / "i18n" / f"{__slug__}_{language}.qm"
        if not qm_file.exists():
            return
        translator = QTranslator()
        if translator.load(str(qm_file)):
            QCoreApplication.installTranslator(translator)
            self._translator = translator  # keep a reference (Qt does not)

    def documentation_url(self) -> str:
        """Documentation in the language of QGIS (French or English)."""
        if self._language() == "fr":
            return __uri_documentation__.rstrip("/") + "/fr/"
        return __uri_documentation__

    # ------------------------------------------------------------------
    # QGIS plugin API
    # ------------------------------------------------------------------
    def initGui(self):  # noqa: N802 - QGIS plugin API
        """Create the panel, the menu entries and the toolbar button."""
        icon = QIcon(str(ICON_PATH))
        main_window = self.iface.mainWindow()
        # The range of the Centipède bases, read by the style of the range
        # layer through a global variable.
        preferences.sync_rtk_range()

        self.dock = TelepiloteDock(main_window)
        self.dock.setWindowIcon(icon)
        # Pages in the order of a flight preparation: the layers of the map,
        # the take-off point (checks, wind), the area of the mission (offline,
        # data), then the drones.
        self.layers_page = LayersPage(
            canvas=self.iface.mapCanvas(),
            bridge=self.iface.layerTreeCanvasBridge(),
        )
        self.dock.add_page(
            self.layers_page,
            self.tr("Layers"),
            style.tab_icon("layers"),
            self.tr("Layers useful to prepare a flight"),
        )
        # The flight zones: the sites where the team flies (libraries).
        self.zones_page = ZonesPage(
            canvas=self.iface.mapCanvas(),
            iface=self.iface,
            bridge=self.iface.layerTreeCanvasBridge(),
        )
        self.dock.add_page(
            self.zones_page,
            self.tr("Flight zones"),
            style.tab_icon("zones"),
            self.tr("The sites where the team flies: outline, take-off points"),
        )
        # The place of the mission, an area or a take-off point: what the data
        # say there, its weather, its layers for the field, its data.
        self.zone_page = ZonePage(
            canvas=self.iface.mapCanvas(), settings_opener=self.open_settings
        )
        self.dock.add_page(
            self.zone_page,
            self.tr("Mission"),
            style.tab_icon("mission"),
            self.tr(
                "A flight to prepare: place, day, drone and pilot; checks, weather, "
                "profile, layers and data for the field"
            ),
        )
        # Info icons next to the catalogue layers in the QGIS layer tree.
        self.source_indicators = SourceIndicators(self.iface.layerTreeView())
        # The drones: the inventory, the flight log and the pilots.
        self.drones_page = DronesPage(settings_opener=self.open_settings)
        self.drones_tab = DronesTab(
            inventory=self.drones_page,
            log=FlightLogPage(
                iface=self.iface,
                canvas=self.iface.mapCanvas(),
                bridge=self.iface.layerTreeCanvasBridge(),
            ),
        )
        self.dock.add_page(
            self.drones_tab,
            self.tr("Team"),
            style.tab_icon("team"),
            self.tr("The drones, the flight log and the remote pilots of the team"),
        )
        # "Debrief" of the checks: the flight log, on a new flight
        # filled in from them.
        self.zone_page.checks.logFlightRequested.connect(self._log_flight)
        # Checks of a flight zone: kept as its last checks.
        self.zone_page.checks.zoneChecked.connect(self.zones_page.record_checks)
        # What crosses its third-party exclusion, searched by "Check everything".
        self.zone_page.crossingFound.connect(self.zones_page.record_crossing)
        # The UAS zones imported from the checks that miss them, or from the
        # Layers tab: read again in the checks shown.
        self.zone_page.checks.siaImportRequested.connect(
            lambda: self.layers_page.import_sia()
        )
        self.layers_page.siaImported.connect(self.zone_page.checks.refresh_sia)
        # The flight zones offered as places of the mission, and "Use" of the
        # Flight zones tab.
        self.zones_page.zonesChanged.connect(self._zones_changed)
        self.zone_page.proceduresRequested.connect(self.show_procedures)
        self.zone_page.exclusionRequested.connect(self._show_exclusion)
        self._mission_zone = ""
        self.zone_page.picker.changed.connect(lambda: self._show_mission_zone())
        self.zones_page.pointRequested.connect(self._use_zone_point)
        self.zones_page.areaRequested.connect(self._use_zone_area)
        self.zones_page.soleZoneTicked.connect(self._follow_zone)
        self._zones_changed()
        # "<New drone>" and "<New pilot>" of the mission: the forms of the Team
        # tab, the mission staying in view.
        self.zone_page.header.newDroneRequested.connect(self._new_drone)
        self.zone_page.header.newPilotRequested.connect(self._new_pilot)
        # "Mission" or "Missions", after those saved.
        self.zone_page.missions.missionsListed.connect(self._update_mission_title)
        # The missions of a flight zone, listed under it.
        self.zones_page.set_missions(self.zone_page.missions.of_zone)
        self.zone_page.missions.missionsListed.connect(self.zones_page.show_missions)
        self.zones_page.missionRequested.connect(self._open_mission)
        # A place searched while the project is empty: a base map to see it.
        self.zones_page.placeFound.connect(self.layers_page.open_map)
        self.zone_page.picker.points.placeFound.connect(self.layers_page.open_map)
        self._update_mission_title()
        # The pages follow the settings page; other plugins connect to the
        # same signal through Telepilot_FR.api.
        events().librariesChanged.connect(self.drones_tab.reload_libraries)
        events().librariesChanged.connect(self.zones_page.reload_libraries)
        events().cardsCopied.connect(self._cards_copied)
        # Keys and limit of the weather, set in the settings.
        events().librariesChanged.connect(self.zone_page.wind.refresh_state)
        events().librariesChanged.connect(self.zone_page.missions.reload_libraries)
        # "Fly it again" of the flight log: the Mission tab, filled in.
        self.drones_tab.log.repeatRequested.connect(self._repeat_flight)
        # A flight noted changes the totals of the zones, and what is flown.
        self.drones_tab.log.flightsChanged.connect(self.zone_page.missions.refresh)
        self.drones_tab.log.flightsChanged.connect(self.zones_page.flights_changed)
        # Told to the other plugins, changes of the colleagues included.
        self.drones_tab.log.flightsChanged.connect(events().flightsChanged)
        self.zones_page.zonesChanged.connect(events().zonesChanged)
        # What is still to register before a first flight.
        reminder = self.zone_page.reminder
        reminder.stepsRequested.connect(self.show_first_steps)
        reminder.settingsRequested.connect(self.open_settings)
        reminder.droneRequested.connect(self._new_drone)
        reminder.pilotRequested.connect(self._new_pilot)
        self.drones_page.dronesChanged.connect(self._setup_changed)
        self.drones_tab.pilots.pilotsChanged.connect(self._setup_changed)
        self._setup_changed()
        annotators.set_error_handler(self._annotator_failed)
        zone_actions.set_error_handler(self._zone_action_failed)
        api._set_plugin(self)
        # One zone only left ticked last time: the two tabs agree from the
        # start, as after a tick.
        self.zones_page.announce_sole()

        # Ticked while the panel is *seen*, not only open: behind the tab of
        # another panel (FlyPath's), a click brings it to the front. The own
        # action of a dock (toggleViewAction) would close it.
        self.action_show = QAction(icon, __title__, self.dock)
        self.action_show.setToolTip(
            self.tr(
                "Show the Télépilote FR panel in front, or hide it if it already is "
                "(arrow: the missions)"
            )
        )
        self.dock.setToggleVisibilityAction(self.action_show)

        self.action_settings = QAction(
            QgsApplication.getThemeIcon("console/iconSettingsConsole.svg"),
            self.tr("Settings…"),
            main_window,
        )
        self.action_settings.triggered.connect(self.open_settings)

        self.action_help = QAction(
            QgsApplication.getThemeIcon("mActionHelpContents.svg"),
            self.tr("Help"),
            main_window,
        )
        self.action_help.triggered.connect(self.open_documentation)

        self.action_first_steps = QAction(
            QgsApplication.getThemeIcon("mActionToggleEditing.svg"),
            self.tr("First steps…"),
            main_window,
        )
        self.action_first_steps.triggered.connect(self.show_first_steps)

        self.action_about = QAction(
            QgsApplication.getThemeIcon("mActionHelpAbout.svg"),
            self.tr("About Télépilote FR…"),
            main_window,
        )
        self.action_about.triggered.connect(self.show_about)

        # Help, About and Settings are not pages: two small buttons at the
        # end of the tab bar keep them at hand without taking a tab.
        self.help_button = style.tool_button("help", self.tr("Help and about"))
        help_menu = QMenu(self.help_button)
        help_menu.addAction(self.action_help)
        help_menu.addAction(self.action_first_steps)
        help_menu.addAction(self.action_about)
        self.help_button.setMenu(help_menu)
        self.help_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        self.settings_button = style.tool_button("settings", self.tr("Settings…"))
        self.settings_button.clicked.connect(self.open_settings)

        # What prepares a flight, between two lines (gui/main_menu.py).
        self.main_menu = MainMenu(self.iface, self.dock, self)
        # What is left to do, from every tab: its button says how much.
        self.todo = TodoList(self.dock, self, main_window)
        self.main_menu.todo.triggered.connect(lambda *_: self.todo.show())
        self.dock.set_corner_buttons(
            [self.todo.button, self.help_button, self.settings_button]
        )
        # Right click on the map and on a layer.
        self.map_menu = MapMenu(self.iface, self.dock, self, icon)
        self._actions = [
            self.action_show,
            *(entry or self._separator() for entry in self.main_menu.entries),
            self._separator(),
            self.action_settings,
            self.action_help,
            self.action_first_steps,
            self.action_about,
        ]
        for action in self._actions:
            self.iface.addPluginToMenu(__title__, action)
        self._set_plugin_menu_icon(icon)
        # The "Drones" toolbar, shared with FlyPath Plus.
        toolbar = shared_toolbar.add_action(
            self.iface, self.action_show, shared_toolbar.RANK_TELEPILOTE
        )
        # Click on the button: the panel; click on its arrow: the missions.
        button = toolbar.widgetForAction(self.action_show)
        if isinstance(button, QToolButton):
            button.setMenu(self.main_menu.button_menu)
            button.setPopupMode(
                qenum(QToolButton, "ToolButtonPopupMode.MenuButtonPopup")
            )

        # Settings page in Settings > Options > Télépilote FR.
        self.settings_factory = SettingsPageFactory(on_apply=self._settings_applied)
        self.iface.registerOptionsWidgetFactory(self.settings_factory)

        self._place_dock()
        self.iface.initializationCompleted.connect(self._on_initialization_completed)
        # The panel shown for the first time, maybe long after the start.
        self.dock.visibilityChanged.connect(
            lambda visible: self._offer_first_steps() if visible else None
        )
        if main_window.isVisible():
            # Installed or enabled while QGIS runs: the signal above, sent at
            # the end of the start of QGIS, will not come.
            QTimer.singleShot(ENABLED_DELAY_MS, self._on_started)

    def unload(self):
        """Remove everything ``initGui`` added (called on disable/reload)."""
        self._unloaded = True
        if self.map_menu is not None:
            self.map_menu.shutdown()
            self.map_menu = None
        if getattr(self, "todo", None) is not None:
            self.todo.shutdown()
            self.todo = None
        if self.first_steps is not None:
            self.first_steps.close()
            self.first_steps.deleteLater()
            self.first_steps = None
        api._set_plugin(None)
        annotators.set_error_handler(None)
        zone_actions.set_error_handler(None)
        with contextlib.suppress(TypeError, RuntimeError):
            events().cardsCopied.disconnect(self._cards_copied)
        if getattr(self, "zones_page", None) is not None:
            with contextlib.suppress(TypeError, RuntimeError):
                events().librariesChanged.disconnect(self.zones_page.reload_libraries)
            self.zones_page.shutdown()
            self.zones_page = None
        if getattr(self, "drones_tab", None) is not None:
            # TypeError/RuntimeError: already disconnected, or page destroyed.
            with contextlib.suppress(TypeError, RuntimeError):
                events().librariesChanged.disconnect(self.drones_tab.reload_libraries)
            self.drones_tab.shutdown()
            self.drones_tab = None
        self.drones_page = None
        if getattr(self, "source_indicators", None) is not None:
            self.source_indicators.unload()
            self.source_indicators = None
        if getattr(self, "zone_page", None) is not None:
            # Outline, marker and map tools off the map; downloads and checks
            # still running are cancelled: their end would call a page about
            # to be destroyed.
            with contextlib.suppress(TypeError, RuntimeError):
                events().librariesChanged.disconnect(self.zone_page.wind.refresh_state)
            with contextlib.suppress(TypeError, RuntimeError):
                events().librariesChanged.disconnect(
                    self.zone_page.missions.reload_libraries
                )
            self.zone_page.shutdown()
            self.zone_page = None
        if self.settings_factory is not None:
            self.iface.unregisterOptionsWidgetFactory(self.settings_factory)
            self.settings_factory = None
        # TypeError/RuntimeError: the slot was already disconnected.
        with contextlib.suppress(TypeError, RuntimeError):
            self.iface.initializationCompleted.disconnect(
                self._on_initialization_completed
            )
        for action in self._actions:
            self.iface.removePluginMenu(__title__, action)
            if action.isSeparator():
                action.deleteLater()
        shared_toolbar.remove_action(self.iface, self.action_show)
        self._actions = []
        if self.main_menu is not None:
            self.main_menu.shutdown()
            self.main_menu = None
        if self.dock is not None:
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None
        if self._translator is not None:
            QCoreApplication.removeTranslator(self._translator)
            self._translator = None

    # ------------------------------------------------------------------
    # Panel placement
    # ------------------------------------------------------------------
    def _on_initialization_completed(self):
        """Every plugin is loaded: FlyPath's panel exists if it ever will."""
        self._place_dock()
        # The search for team libraries reads folders: it is delayed a few
        # seconds so that it never slows down the start of QGIS.
        QTimer.singleShot(ANNOUNCE_DELAY_MS, self._on_started)

    def _on_started(self) -> None:
        """QGIS is up: what may be said to the user is said."""
        if self._unloaded or self._started:
            return  # disabled before the timer fired, or already said
        self._started = True
        self._offer_first_steps()
        self._announce_libraries()

    def _flypath_dock(self) -> QDockWidget | None:
        """FlyPath's panel, if FlyPath is loaded."""
        return self.iface.mainWindow().findChild(QDockWidget, FLYPATH_DOCK)

    def _place_dock(self) -> None:
        """Put the panel next to FlyPath's the first time (module docstring).

        The panel is added to the main window once (right area); then, as
        long as it was never placed next to FlyPath, it is tabified with
        FlyPath's panel as soon as that one exists. The tab of FlyPath stays
        in front: our panel is one click away, it does not take its place.
        """
        main_window = self.iface.mainWindow()
        right = qenum(Qt, "DockWidgetArea.RightDockWidgetArea")
        if main_window.dockWidgetArea(self.dock) == qenum(
            Qt, "DockWidgetArea.NoDockWidgetArea"
        ):
            self.iface.addDockWidget(right, self.dock)
        settings = QgsSettings()
        if settings.value(KEY_DOCK_PLACED, False, type=bool):
            return
        flypath = self._flypath_dock()
        if flypath is None:
            return
        main_window.tabifyDockWidget(flypath, self.dock)
        flypath.raise_()
        settings.setValue(KEY_DOCK_PLACED, True)

    # ------------------------------------------------------------------
    # First steps (core/first_steps.py)
    # ------------------------------------------------------------------
    def _setup(self) -> Setup:
        """What the libraries hold, as read by the Team tab."""
        reached = {lib.key for lib in self.drones_page._available_libraries()}
        return Setup(
            drones=tuple(drone.name for drone, _library in self.drones_page.drones()),
            pilots=tuple(pilot.name for pilot in self.drones_tab.pilots.pilots()),
            unread=tuple(
                library.name
                for library in self.drones_page.libraries
                if not library.personal
                and (
                    library.key not in reached
                    or pending_files(library.drones_dir)
                    or pending_files(library.pilots_dir)
                )
            ),
        )

    def _setup_changed(self) -> None:
        """A drone, a pilot or a library more or less."""
        if self._unloaded or self.drones_page is None:
            return
        setup = self._setup()
        self.zone_page.reminder.show_setup(setup)
        if self.first_steps is not None and self.first_steps.isVisible():
            self._fill_first_steps(setup)

    def _offer_first_steps(self) -> bool:
        """Open the First steps by themselves, once, for who starts from
        nothing and has the panel in front of them; True when it is done."""
        if self._unloaded or not self._started or preferences.first_steps_seen():
            return False
        setup = self._setup()
        if setup.settles():
            preferences.set_first_steps_seen()
            return False
        if not setup.opens_window(seen=False) or not self.dock.isUserVisible():
            return False
        if QApplication.activeModalWidget() is not None:
            QTimer.singleShot(RETRY_DELAY_MS, self._offer_first_steps)
            return False
        self.show_first_steps()
        return True

    def show_first_steps(self) -> None:
        """Open the window, or bring it back to the front."""
        if self.first_steps is None:
            window = self.first_steps = FirstStepsDialog(self.iface.mainWindow())
            window.addLibraryRequested.connect(self._add_found_library)
            window.settingsRequested.connect(self.open_settings)
            window.pilotRequested.connect(self._new_pilot)
            window.droneRequested.connect(self._new_drone)
            window.missionRequested.connect(lambda: self.dock.show_page(self.zone_page))
        preferences.set_first_steps_seen()
        self._found, _moved = self._look_for_libraries()
        self._fill_first_steps(self._setup())
        self.first_steps.show()
        self.first_steps.raise_()
        self.first_steps.activateWindow()

    def _fill_first_steps(self, setup: Setup) -> None:
        teams = [lib for lib in self.drones_page.libraries if not lib.personal]
        keys = {library.key for library in teams}
        self._found = [
            f for f in self._found if Library(f.info.name, f.root).key not in keys
        ]
        self.first_steps.show_setup(setup, [lib.name for lib in teams], self._found)

    def _add_found_library(self, found) -> None:
        """The library of the team found in the Nextcloud folders."""
        library = Library(
            name=found.info.name,
            root=found.root,
            id=found.info.id,
            description=found.info.description,
        )
        teams = preferences.team_libraries()
        if library.key not in {lib.key for lib in teams}:
            preferences.set_team_libraries([*teams, library])
        preferences.mark_announced([found.info.id])
        self._settings_applied()  # the lists are read again, then this window

    # ------------------------------------------------------------------
    # Team libraries
    # ------------------------------------------------------------------
    @staticmethod
    def _look_for_libraries() -> tuple[list, list]:
        """``(new, moved)``: the team libraries of the Nextcloud folders that
        are not in the settings, and those of the settings whose folder is
        missing but was found elsewhere."""
        try:
            found = discover_libraries([f.local_path for f in read_sync_folders()])
        except OSError:
            return [], []
        team = preferences.team_libraries()
        known_ids = {lib.id for lib in team if lib.id}
        known_keys = {lib.key for lib in team}
        new = [
            f
            for f in found
            if f.info.id not in known_ids
            and str(f.root.expanduser().resolve()) not in known_keys
        ]
        moved = [
            lib
            for lib in team
            if not lib.available() and find_moved(lib.id, found) is not None
        ]
        return new, moved

    def _announce_libraries(self):
        """Tell the user about team libraries found in the Nextcloud folders.

        Two cases deserve a message at start-up:

        * a team library (folder with a shared identity file) that is not in
          the settings yet: typically a colleague shared it. Announced once
          per library; it then stays listed in the settings page;
        * a team library whose folder is missing but was found elsewhere
          (moved Nextcloud folder): announced at each start-up until fixed.

        Nothing is added or changed automatically: the message offers to
        open the settings page, where the user decides.
        """
        if self._unloaded:
            return  # the plugin was disabled before the timer fired
        new, moved = self._look_for_libraries()
        if self.first_steps is not None and self.first_steps.isVisible():
            # The First steps say it, with the button to add it.
            preferences.mark_announced(f.info.id for f in new)
            new = []
        announced = preferences.announced_libraries()
        new = [f for f in new if f.info.id not in announced]
        if not new and not moved:
            return

        parts = []
        if new:
            parts.append(
                self.tr("Team library found in your Nextcloud: {}.").format(
                    ", ".join(f.info.name for f in new)
                )
            )
            preferences.mark_announced(f.info.id for f in new)
        if moved:
            parts.append(
                self.tr("The folder of library {} moved.").format(
                    ", ".join(lib.name for lib in moved)
                )
            )
        message = self.iface.messageBar().createMessage(
            __title__, bar_text(" ".join(parts))
        )
        button = QPushButton(self.tr("Open the settings"))
        button.clicked.connect(self.open_settings)
        message.layout().addWidget(button)
        self.iface.messageBar().pushWidget(message, PlgLogger.qgis_level(INFO), 0)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def open_settings(self):
        """Open the QGIS options dialog on the Télépilote FR page."""
        self.iface.showOptionsDialog(
            self.iface.mainWindow(), currentPage=PAGE_OBJECT_NAME
        )

    def _settings_applied(self):
        """The settings page was applied: tell every listener.

        The pages of the panel, and other plugins using the libraries
        through ``Telepilot_FR.api``, reload them on this signal.
        """
        if self.dock is not None:
            self.dock.tabs.apply_preferences()
            style.apply_intros(self.dock)
            # Folded, the Mission tab hides its own anyway.
            self.zone_page.set_folded(self.zone_page.is_folded())
        events().librariesChanged.emit()

    def show_drones(self, drone_id: str | None = None) -> None:
        """Show the Drones list, selecting ``drone_id`` when given."""
        if self.dock is None or self.drones_page is None:
            return
        self.dock.show_page(self.drones_tab)
        self.drones_tab.show_inventory()
        if drone_id:
            self.drones_page.refresh()
            self.drones_page.show_drone(drone_id)

    def _zones_changed(self) -> None:
        """Give the flight zones to the place of the Mission tab."""
        if getattr(self, "zones_page", None) is None:
            return
        if getattr(self, "zone_page", None) is not None:
            self.zone_page.picker.set_zones(self.zones_page.zones())
            self.zone_page.show_procedures()

    def _use_zone_point(self, zone) -> None:
        """The take-off point of a flight zone at the Mission tab."""
        if self.zone_page.picker.set_takeoff(zone):
            self.dock.show_page(self.zone_page)

    def _use_zone_area(self, zone) -> None:
        """The polygon of a flight zone at the Mission tab."""
        if self.zone_page.picker.set_zone(zone):
            self.dock.show_page(self.zone_page)

    def _follow_zone(self, zone) -> None:
        """The only zone ticked in the Flight zones tab becomes the place of
        the mission being prepared, without leaving the tab. A saved mission
        is left as it is: ticking a zone to look at it must not change it."""
        status = self.zones_page.status_label
        kept = self.tr('A mission is open: its place is not changed ("Use" does it).')
        if status.text() == kept:
            status.setText("")
        picker = self.zone_page.picker
        current = picker.zone()
        if current is not None and current.id == zone.id:
            return  # what was changed by hand since is kept
        if self.zone_page.missions.current is not None:
            status.setText(kept)
        elif zone.has_outline:
            picker.set_zone(zone)
        elif zone.takeoff() is not None:
            picker.set_takeoff(zone)

    def _cards_copied(self, copies) -> None:
        """Flight zones and drones were copied to the library of a mission, or
        of an item of another plugin (gui/share.py): the lists show them."""
        kinds = {type(card) for card, _copy in copies}
        if FlightZone in kinds:
            self.zones_page.cards_copied(
                {c.id: copy.id for c, copy in copies if isinstance(c, FlightZone)}
            )
        if Drone in kinds:
            self.drones_page.cards_copied()

    def _show_mission_zone(self) -> None:
        """A flight zone newly chosen for the mission is drawn, even if it was
        unticked in the Flight zones tab."""
        zone = self.zone_page.picker.zone()
        zone_id = zone.id if zone else ""
        if zone_id and zone_id != self._mission_zone:
            self.zones_page.show_zone(zone_id)
        self._mission_zone = zone_id

    def show_procedures(self, zone) -> None:
        """The procedures of the flight zone of the mission, in its tab."""
        if zone is not None and self.zones_page.select_zone(zone.id):
            self.dock.show_page(self.zones_page)
            self.zones_page.edit_procedures()

    def _show_exclusion(self, zone) -> None:
        """The third-party exclusion of the flight zone of the mission."""
        if zone is not None:
            self.show_zone(zone.id, exclusion=True)

    def show_zone(self, zone_id: str, exclusion: bool = False) -> bool:
        """The Flight zones tab on a zone, or a copy of it (api)."""
        if self.dock is None or getattr(self, "zones_page", None) is None:
            return False
        zone = links.find(self.zones_page.zones(), zone_id)
        if zone is None or not self.zones_page.select_zone(zone.id):
            return False
        self.dock.show_page(self.zones_page)
        if exclusion:
            self.zones_page.edit_exclusion()
        return True

    def show_mission(self, section: str = "") -> None:
        """The Mission tab, on one of its sections (api)."""
        if self.dock is None or getattr(self, "zone_page", None) is None:
            return
        self.dock.show_page(self.zone_page)
        self.zone_page.show_section(section)

    def _open_mission(self, mission_id: str) -> None:
        """A mission listed under a flight zone, at the Mission tab."""
        if self.zone_page.missions.open_by_id(mission_id):
            self.dock.show_page(self.zone_page)

    def _log_flight(self, report, aircraft, sheet: str) -> None:
        """Show the flight log, on a new flight filled in from checks, or from
        the mission open."""
        if self.dock is None or getattr(self, "drones_tab", None) is None:
            return
        header, missions = self.zone_page.header, self.zone_page.missions
        if report is None and missions.current is None:
            return
        # The plans of other plugins, of this mission (FlyPath Plus).
        details = flight_details.of_mission(self.zone_page.mission_context())
        self.dock.show_page(self.drones_tab)
        self.drones_tab.show_log()
        if report is None:
            self.drones_tab.log.new_from_mission(
                self.zone_page.debrief(),
                header.category(),
                missions.mission_id(),
                details,
            )
            return
        self.drones_tab.log.new_from_report(
            report,
            aircraft,
            sheet,
            header.pilot_name(),
            header.category(),
            missions.mission_id(),
            details,
        )

    def _repeat_flight(self, flight) -> None:
        """Show the Mission tab on the same flight, for another day."""
        missing = self.zone_page.repeat_flight(flight)
        if missing is None:
            return
        self.dock.show_page(self.zone_page)
        for line in missing:
            PlgLogger.log(line, WARNING, push=True)

    def _new_drone(self) -> None:
        """The form of a new drone, then chosen for the mission."""
        drone = self.drones_page.new_drone()
        if drone is not None:
            self.zone_page.header.choose_drone(drone.id)

    def _new_pilot(self) -> None:
        """The form of a new pilot, then chosen for the mission."""
        pilots = self.drones_tab.pilots
        path = pilots.new_pilot()
        pilot = next((p for p in pilots.pilots() if p.path == path), None)
        if path is not None and pilot is not None:
            self.zone_page.header.choose_pilot(pilot.name)

    def _update_mission_title(self) -> None:
        """Plural when the libraries hold several missions."""
        several = self.zone_page.missions.count() > 1
        self.dock.set_page_title(
            self.zone_page,
            self.tr("Missions") if several else self.tr("Mission"),
        )

    def _annotator_failed(self, key: str, error: Exception) -> None:
        """Report, once per plugin, an annotator raising an exception."""
        if key in self._failed_annotators:
            return
        self._failed_annotators.add(key)
        PlgLogger.log(
            self.tr("The drone information of {} could not be shown: {}").format(
                key, str(error)
            ),
            WARNING,
        )

    def _zone_action_failed(self, key: str, error: Exception) -> None:
        """Report an action of another plugin raising an exception (once
        per action and message: its test runs at each opening of the
        menu)."""
        if (key, str(error)) in self._failed_zone_actions:
            return
        self._failed_zone_actions.add((key, str(error)))
        PlgLogger.log(
            self.tr("The action {} of another plugin failed: {}").format(
                key, str(error)
            ),
            WARNING,
            push=True,
        )

    def show_about(self):
        """Show the About window (purpose, limits, sources of the data)."""
        dialog = AboutDialog(self.documentation_url(), self.iface.mainWindow())
        dialog.exec()
        dialog.deleteLater()

    def open_documentation(self):
        """Open the documentation in the web browser."""
        QDesktopServices.openUrl(QUrl(self.documentation_url()))

    def _separator(self) -> QAction:
        """A line of the plugin menu."""
        line = QAction(self.iface.mainWindow())
        line.setSeparator(True)
        return line

    def _set_plugin_menu_icon(self, icon: QIcon) -> None:
        """Show the plugin icon in front of its submenu of the Plugins menu.

        ``iface.addPluginToMenu`` creates the submenu without icon and does
        not return it: it is found among the actions of the Plugins menu by
        its title (QGIS may add an "&" accelerator). If QGIS organises its
        menu differently one day, the submenu simply stays without icon.
        """
        plugin_menu = self.iface.pluginMenu()
        if plugin_menu is None:
            return
        for action in plugin_menu.actions():
            if (
                action.menu() is not None
                and action.text().replace("&", "") == __title__
            ):
                action.setIcon(icon)
                return
