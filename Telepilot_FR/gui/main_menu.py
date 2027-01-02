# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The entries of *Plugins > Télépilote FR* that prepare a flight.

Only what is often needed, and makes sense without choosing anything in the
panel first. What depends on the mission open (PDF sheet, debrief…) stays in
the panel: it would be greyed out here most of the time. ::

    Layers                ▸  the catalogue by theme (gui/layers_menu.py)
    ─────────────
    New mission
    Open a mission        ▸  To come / To debrief / All missions…
    New flight zone       ▸  Draw on the map / From a layer… / …
    Record a flight…
    To do…                   what is left to do (gui/todo_list.py)
    ─────────────
    Go to a place…           an address, a place name, coordinates

The missions are also behind the arrow of the toolbar button. The entries do
nothing themselves: they show the page concerned, then call what its own
buttons call, with the same questions.

They are given to QGIS as actions of its window, so that
*Settings > Keyboard Shortcuts* lists them: no shortcut is set, the user
chooses. The entries, missions included, are found by the search of QGIS
(Ctrl+K) among its actions: with a dot and a space first, ". vineyards".
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QObject
from qgis.PyQt.QtWidgets import QMenu

from Telepilot_FR.gui import messages, place_dialog, style
from Telepilot_FR.gui.layers_menu import LayersMenu
from Telepilot_FR.toolbelt.compat import QAction

#: Missions of a menu, by kind: the others are in "All missions…".
MAX_MISSIONS = 10


class MissionsMenu(QMenu):
    """The missions to come and those to debrief, the nearest first.

    Filled again each time it opens, from the list the Mission tab already
    holds: no folder is read, a menu must not wait for a network drive.
    """

    def __init__(self, missions, open_mission, show_all, new=None, parent=None):
        """
        :param missions: the ``MissionBar`` of the Mission tab.
        :param open_mission: called with the id of the mission chosen.
        :param show_all: called for "All missions…".
        :param new: called for "New mission"; without it, no such entry.
        """
        super().__init__(parent)
        self._missions = missions
        self._open = open_mission
        self._show_all = show_all
        self._new = new
        self.setToolTipsVisible(True)
        self.aboutToShow.connect(self.rebuild)
        self.rebuild()  # an empty menu may not open at all (macOS)

    def rebuild(self) -> None:
        self.clear()
        if self._new is not None:
            entry = self._add(self.tr("New mission"), self._new)
            entry.setIcon(style.theme_icon("new_mission") or entry.icon())
        coming, past = self._missions.by_kind()
        self._add_missions(self.tr("To come"), coming)
        self._add_missions(self.tr("To debrief"), past)
        if not coming and not past:
            self._add(self.tr("No mission to come"), None).setEnabled(False)
        self.addSeparator()
        self._add(self.tr("All missions…"), self._show_all)

    def _add_missions(self, title: str, missions) -> None:
        if not missions:
            return
        self.addSection(title)
        for mission in missions[:MAX_MISSIONS]:
            text = mission.name
            if mission.day:
                text = f"{messages.day_text(mission.day)} – {text}"
            entry = self._add(style.menu_text(text), lambda i=mission.id: self._open(i))
            entry.setToolTip(style.tooltip(self._missions.tip(mission)))
            current = self._missions.mission_id()
            if current and mission.id == current:
                entry.setCheckable(True)
                entry.setChecked(True)

    def _add(self, text: str, callback) -> QAction:
        """An entry calling ``callback()``: QMenu.addAction(text, slot) is not
        the same in Qt 5 and Qt 6."""
        entry = self.addAction(text)
        if callback is not None:
            entry.triggered.connect(lambda *_: callback())
        return entry


class MainMenu(QObject):
    """Makes the entries; :attr:`entries` in their order, None for a line."""

    def __init__(self, iface, dock, pages):
        """
        :param pages: object holding ``zone_page`` (Mission tab),
            ``zones_page``, ``drones_tab`` and ``layers_page``.
        """
        window = iface.mainWindow()
        super().__init__(window)
        self._iface = iface
        self._dock = dock
        self._pages = pages
        missions = pages.zone_page.missions

        self.new_mission = self._action(
            "new_mission", self.tr("New mission"), self.start_mission
        )
        self.missions_menu = MissionsMenu(
            missions, self.open_mission, self.all_missions, parent=window
        )
        self.missions_menu.setTitle(self.tr("Open a mission"))
        self._set_icon(self.missions_menu, "open_mission")
        #: The same, for the arrow of the toolbar button.
        self.button_menu = MissionsMenu(
            missions,
            self.open_mission,
            self.all_missions,
            new=self.start_mission,
            parent=window,
        )

        zones = pages.zones_page
        self.zone_menu = QMenu(self.tr("New flight zone"), window)
        self.zone_menu.setToolTipsVisible(True)
        self._set_icon(self.zone_menu, "new_zone")
        self.zone_entries = []
        for name, source in (
            ("DrawZone", zones.draw_action),
            ("ZoneFromLayer", zones.layer_action),
            ("ZoneFromSelection", zones.selection_action),
            ("ZoneFromFlyPath", zones.flypath_action),
        ):
            entry = QAction(source.text(), window)
            entry.setObjectName(f"TelepiloteFr{name}")
            entry.setToolTip(source.toolTip())
            entry.triggered.connect(lambda *_, a=source: self.new_zone(a))
            self.zone_menu.addAction(entry)
            self.zone_entries.append(entry)

        self.record_flight = self._action(
            "record_flight", self.tr("Record a flight…"), self.new_flight
        )
        # Connected by the plugin: the list needs every page.
        self.todo = self._action("todo", self.tr("To do…"), lambda: None)
        self.go_to = self._action("go_to", self.tr("Go to a place…"), self.find_place)
        self.import_sia = self._action(
            "import", self.tr("Import the UAS zones of the SIA…"), self.import_zones
        )
        self.tidy = self._action(
            "tidy", self.tr("Tidy up the layers"), pages.layers_page.tidy
        )
        self.layers_menu = LayersMenu(
            iface, pages.layers_page, [self.import_sia, self.tidy], parent=window
        )
        self._set_icon(self.layers_menu, "layers")
        self.entries = [
            self.layers_menu.menuAction(),
            None,
            self.new_mission,
            self.missions_menu.menuAction(),
            self.zone_menu.menuAction(),
            self.record_flight,
            self.todo,
            None,
            self.go_to,
        ]
        #: Those the user may give a keyboard shortcut to.
        self.shortcuts = [
            self.new_mission,
            *self.zone_entries,
            self.record_flight,
            self.todo,
            self.go_to,
            self.import_sia,
            self.tidy,
        ]
        for action in self.shortcuts:
            iface.registerMainWindowAction(action, "")

    def _action(self, key: str, text: str, callback) -> QAction:
        action = QAction(text, self._iface.mainWindow())
        # The shortcut chosen by the user is kept under this name.
        action.setObjectName("TelepiloteFr" + key.title().replace("_", ""))
        icon = (
            style.plugin_icon(key)
            if key in style.PLUGIN_ICONS
            else style.theme_icon(key)
        )
        if icon is not None:
            action.setIcon(icon)
        action.triggered.connect(lambda *_: callback())
        return action

    @staticmethod
    def _set_icon(menu: QMenu, key: str) -> None:
        icon = style.theme_icon(key)
        if icon is not None:
            menu.setIcon(icon)

    def shutdown(self) -> None:
        """Give everything back: no shortcut nor menu calls a page removed."""
        self.layers_menu.shutdown()
        for action in self.shortcuts:
            self._iface.unregisterMainWindowAction(action)
            action.deleteLater()
        for menu in (self.missions_menu, self.button_menu, self.zone_menu):
            menu.deleteLater()
        self.deleteLater()

    # ------------------------------------------------------------------
    # What the entries do
    # ------------------------------------------------------------------
    def start_mission(self) -> None:
        if self._pages.zone_page.missions.start_new():
            self._dock.show_page(self._pages.zone_page)

    def open_mission(self, mission_id: str) -> None:
        if self._pages.zone_page.missions.open_by_id(mission_id):
            self._dock.show_page(self._pages.zone_page)

    def all_missions(self) -> None:
        self._dock.show_page(self._pages.zone_page)
        self._pages.zone_page.missions.show_all()

    def new_zone(self, source: QAction) -> None:
        """The tab first: it says what to do while drawing."""
        zones = self._pages.zones_page
        self._dock.show_page(zones)
        if zones.new_button.isEnabled():  # not while an outline is edited
            source.trigger()

    def find_place(self) -> bool:
        """An address, a place or coordinates: the map goes there, and a
        mission or a flight zone is prepared if asked."""
        place_actions = [place_dialog.CENTRE, place_dialog.MISSION]
        if self._pages.zones_page.new_button.isEnabled():  # no outline edited
            place_actions.append(place_dialog.ZONE)
        chosen = place_dialog.ask_place(place_actions, self._iface.mainWindow())
        if chosen is None:
            return False
        action, place = chosen
        if action == place_dialog.ZONE:
            self._dock.show_page(self._pages.zones_page)
            return self._pages.zones_page.draw_at_place(place)

        def open_map():
            self._pages.layers_page.open_map(place.lon, place.lat)

        if action != place_dialog.MISSION:
            open_map()
        elif not self._pages.map_menu.prepare_at(place.lon, place.lat, open_map):
            return False  # the mission open is kept, and the map with it
        place_dialog.centre_map(self._iface.mapCanvas(), place)
        return True

    def new_flight(self) -> None:
        self._dock.show_page(self._pages.drones_tab)
        self._pages.drones_tab.show_log()
        self._pages.drones_tab.log.new_flight()

    def import_zones(self) -> None:
        self._dock.show_page(self._pages.layers_page)
        self._pages.layers_page.import_sia()
