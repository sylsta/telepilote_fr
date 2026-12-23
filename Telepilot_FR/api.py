# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Public interface of Télépilote FR, for other QGIS plugins.

Other plugins may rely on what this module offers, and only on it: the
other modules of Télépilote FR can change from one version to the next.
:data:`API_VERSION` grows when something is added; anything removed or
changed incompatibly would come with a new major version of the plugin.

What it offers
--------------
**Libraries**: :func:`libraries`, :func:`personal_library`,
:func:`default_library` and :func:`user_name` read the settings of the
user (*Settings > Options > Télépilote FR*). :func:`add_team_library`,
:func:`set_default_library` and :func:`set_user_name` change them, for a
plugin bringing settings of its own from an earlier version (they are
otherwise the user's to set, in the settings page). A plugin can keep its own
items in the same libraries, in a sub-folder of its own: it declares the
folder with :func:`register_item_folder` (see
:mod:`Telepilot_FR.core.library`).

**Drones**: :func:`drones` and :func:`find_drone` read the drone inventory
of every available library (:class:`~Telepilot_FR.core.drone.Drone`
objects; keep a drone's ``id`` to refer to it: names and files change).
A card copied to another library is a new card, which remembers the first
one: :func:`find_drone` and :func:`find_zone` also find the copies, and
:func:`link_ids` tells what may point at a card (see
:mod:`Telepilot_FR.core.links`). Since API version 9.
:func:`register_drone_annotator` lets a plugin show its own information
about each drone in the Drones list (see
:mod:`Telepilot_FR.core.annotators`).

**Flight log**: :func:`flights` reads the flights of every available
library (:class:`~Telepilot_FR.core.flight.Flight` objects, newest first;
a flight points at its drone by ``drone_id``). Since API version 2.
:func:`register_flight_details` lets a plugin say which plan was flown, when a
flight is noted. Since API version 9.

**Flight zones**: :func:`zones` and :func:`find_zone` read the flight
zones of every available library
(:class:`~Telepilot_FR.core.zone.FlightZone`: outline, take-off points,
height limit, procedures). Since API version 3.

**Remote pilots**: :func:`pilots` and :func:`find_pilot` read the pilots
of every available library (:class:`~Telepilot_FR.core.pilot.Pilot`: their
certificates with their ends of validity, see
:mod:`Telepilot_FR.core.deadline`). Since API version 5.

**Missions**: :func:`missions` and :func:`find_mission` read the missions of
every available library (:class:`~Telepilot_FR.core.mission.Mission`: place,
day, category, drone, pilot). Since API version 6.
:func:`register_mission_action` adds a button to the Mission tab (see
:mod:`Telepilot_FR.core.mission_actions`), :func:`current_mission` gives the
mission prepared there and :func:`save_mission_data` keeps what a plugin
needs in it. Since API version 7. A plugin can also keep files next to the
mission file (a DJI mission file), which follow it: see
:func:`save_mission_data` and ``MissionContext.file``. Since API version 10.

**Terrain**: :func:`terrain_model` tells which ground model downloaded
(LiDAR HD, RGE ALTI) covers a place, :func:`terrain_layer` gives it as a layer
of the project; :func:`terrain_download_size` and :func:`download_terrain` get
it when there is none. Since API version 8.

**Zone annotators**: :func:`register_zone_annotator` lists what a plugin keeps
for a flight zone under it, in the Flight zones tab. Since API version 9.

**Zone actions**: :func:`register_zone_action` adds an entry to the Use
menu of the Flight zones tab, called with the zone selected (see
:mod:`Telepilot_FR.core.zone_actions`); :func:`unregister_zone_action`
removes it. Since API version 4.

**Signals**: :func:`events` returns the object emitting
``librariesChanged`` (settings applied), ``dronesChanged`` (inventory
changed from the Drones list), and since API version 9 ``zonesChanged`` and
``flightsChanged``.

**Panel**: :func:`show_drones` shows the Drones list (optionally on one
drone), :func:`show_zone` and :func:`show_mission` (since API version 9) the
Flight zones and Mission tabs, :func:`open_settings` opens the settings page.
They do nothing when Télépilote FR is not loaded.

Example::

    from Telepilot_FR import api

    if api.API_VERSION >= 1:
        api.register_item_folder("presets")
        for library in api.libraries():
            if library.available():
                folder = library.folder("presets")
        api.events().librariesChanged.connect(reload_my_presets)

Use ``plugin_dependencies=Télépilote FR`` in the ``metadata.txt`` of the
calling plugin, so that the plugin manager installs Télépilote FR with it.
"""

from __future__ import annotations

from dataclasses import replace as _replace
from typing import Any

from Telepilot_FR.core import annotators as _annotators
from Telepilot_FR.core import flight_details as _flight_details
from Telepilot_FR.core import links as _links
from Telepilot_FR.core import mission_actions as _mission_actions
from Telepilot_FR.core import mission_files as _mission_files
from Telepilot_FR.core import zone_actions as _zone_actions
from Telepilot_FR.core.annotators import DroneAnnotation, ZoneAnnotation
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.flight import Flight
from Telepilot_FR.core.flight_details import FlightDetail
from Telepilot_FR.core.library import Library, register_item_folder
from Telepilot_FR.core.mission import Mission
from Telepilot_FR.core.mission_actions import MissionAction, MissionContext
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.core.terrain_models import TerrainModel
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.core.zone_actions import ZoneAction
from Telepilot_FR.toolbelt import preferences as _preferences
from Telepilot_FR.toolbelt.events import events

#: Version of this interface (1: libraries, drones, annotators, signals;
#: 2: flight log; 3: flight zones; 4: zone actions; 5: pilots; 6: missions;
#: 7: mission actions and data; 8: terrain models; 9: links kept by the copies
#: between libraries, annotators of the flight zones, plan flown; 10: files
#: kept with a mission).
API_VERSION = 10

__all__ = [
    "API_VERSION",
    "Drone",
    "DroneAnnotation",
    "Flight",
    "FlightDetail",
    "FlightZone",
    "Library",
    "Mission",
    "MissionAction",
    "MissionContext",
    "Pilot",
    "TerrainModel",
    "ZoneAction",
    "ZoneAnnotation",
    "default_library",
    "download_terrain",
    "drones",
    "add_team_library",
    "events",
    "find_drone",
    "find_zone",
    "flights",
    "libraries",
    "current_mission",
    "find_mission",
    "missions",
    "names_apart",
    "open_settings",
    "personal_library",
    "pilots",
    "find_pilot",
    "link_ids",
    "register_drone_annotator",
    "register_flight_details",
    "register_item_folder",
    "register_mission_action",
    "register_zone_action",
    "register_zone_annotator",
    "save_drone_data",
    "save_mission_data",
    "set_default_library",
    "set_user_name",
    "share_links",
    "show_drones",
    "show_mission",
    "show_zone",
    "terrain_download_size",
    "terrain_layer",
    "terrain_model",
    "unregister_drone_annotator",
    "unregister_flight_details",
    "unregister_mission_action",
    "unregister_zone_action",
    "unregister_zone_annotator",
    "user_name",
    "zones",
]

#: The running plugin (set by its initGui, cleared by its unload).
_plugin: Any = None


def _set_plugin(plugin: Any) -> None:
    """Called by the plugin itself; not for other plugins."""
    global _plugin
    _plugin = plugin


# ----------------------------------------------------------------------
# Libraries
# ----------------------------------------------------------------------
def libraries() -> list[Library]:
    """Every library of the user: the personal one first, then the team ones.

    A team library may be unavailable (disconnected drive, folder moved):
    check ``library.available()`` before reading or writing in it.
    """
    return _preferences.libraries()


def personal_library() -> Library:
    """The personal library, in the QGIS profile (always available)."""
    return _preferences.personal_library()


def default_library() -> Library:
    """The library where new items are saved by default (always available)."""
    return _preferences.default_library()


def user_name() -> str:
    """The name to write as "modified by" in the files the user saves."""
    return _preferences.user_name()


def add_team_library(root, name: str = "") -> Library:
    """Add a team library to the user's list (no change if already there).

    The folder's shared identity file, when there is one, gives the name;
    otherwise ``name`` (or the folder name) is used and stored in the
    settings only: the identity file is written when the user applies the
    settings page, as for a library added there.

    :param root: the library folder (it may not exist on this computer).
    :param name: name to use when the folder has no identity file.
    :return: the library as now listed.
    """
    from pathlib import Path

    candidate = Library(name=name or Path(root).name, root=Path(root))
    team = _preferences.team_libraries()
    for library in team:
        if library.key == candidate.key:
            return library
    _preferences.set_team_libraries([*team, candidate])
    added = next(
        lib for lib in _preferences.team_libraries() if lib.key == candidate.key
    )
    events().librariesChanged.emit()
    return added


def set_default_library(library: Library | None) -> None:
    """Choose the library where new items are saved (``None``: personal)."""
    _preferences.set_default_library(library)
    events().librariesChanged.emit()


def set_user_name(name: str) -> None:
    """Set the name written as "modified by" ("" for the login name)."""
    _preferences.set_user_name(name)
    events().librariesChanged.emit()


# ----------------------------------------------------------------------
# Drones
# ----------------------------------------------------------------------
def drones() -> list[tuple[Drone, Library]]:
    """Every readable drone of the available libraries, with its library.

    Unreadable files and Nextcloud conflict copies are left out. Each call
    reads the folders: call it once per refresh, not once per item.
    """
    result = []
    for library in libraries():
        if not library.available():
            continue
        for entry in library.drone_store().list_items():
            if entry.ok and not entry.is_conflict:
                result.append((entry.item, library))
    return result


def find_drone(drone_id: str) -> tuple[Drone, Library] | None:
    """The drone with this identifier, and its library, or ``None``.

    The same drone may have been copied to several libraries, each copy with
    an identifier of its own. Without the card of this identifier, a copy of
    it is given (since API version 9): keep looking for ``drone_id``, and do
    not compare it with the ``id`` of what you get, but with :func:`link_ids`.
    """
    return _find_pair(drones(), drone_id)


def _find_pair(pairs, item_id: str):
    """The ``(item, library)`` that ``item_id`` points at (core/links.py)."""
    found = _links.find([item for item, _library in pairs], item_id)
    return next((pair for pair in pairs if pair[0] is found), None)


def link_ids(item, items=()) -> frozenset[str]:
    """Every identifier by which a link may point at ``item``, a drone or a
    flight zone: its own, the one of the card it was copied from, and those
    of its copies among ``items`` (those of :func:`drones` or :func:`zones`,
    read once). Since API version 9."""
    return _links.ids_of(item, items)


def save_drone_data(plugin: str, drone_id: str, data) -> bool:
    """Keep ``data`` (JSON values; None removes it) with a drone, seen by the
    whole team when its card is in a team library: then in
    ``drone.plugins[plugin]``. Since API version 9.

    :return: True if it is written; False when the card is not there, cannot be
        written, or when Télépilote FR is not loaded.
    """
    page = getattr(_plugin, "drones_page", None)
    if page is None or not plugin:
        return False
    return page.save_data(drone_id, plugin, data)


def names_apart(cards) -> dict[str, str]:
    """``{identifier: name}`` of drones or flight zones, for a list to choose
    from: those of the same name are followed by their library. Since API
    version 9."""
    from Telepilot_FR.gui import share

    return share.names_apart(cards)


def share_links(library: Library, zone_id: str = "", drone_ids=(), ask=None) -> dict:
    """For an item saved in ``library`` that points at a flight zone and at
    drones: when it is a team library that does not hold them, offer to copy
    them there, as the missions do. Since API version 9.

    :param ask: ``ask(title, text) -> bool``, a Yes/No box by default.
    :return: ``{identifier: card}`` of the links to change in the item, which
        is yours to change: the cards of the library to point at instead.
    """
    from Telepilot_FR.gui import share
    from Telepilot_FR.gui.dialogs import ask_yes_no

    if ask is None:
        parent = getattr(_plugin, "dock", None)

        def ask(title, text):
            return ask_yes_no(parent, title, text)

    return share.share_links(library, ask, zone_id, drone_ids)


# ----------------------------------------------------------------------
# Flight log
# ----------------------------------------------------------------------
def flights() -> list[tuple[Flight, Library]]:
    """Every readable flight of the available libraries, with its library,
    newest first (core/flight.py)."""
    result = []
    for library in libraries():
        if not library.available():
            continue
        for entry in library.flight_store().list_items():
            if entry.ok and not entry.is_conflict:
                result.append((entry.item, library))
    result.sort(key=lambda pair: pair[0].start, reverse=True)
    return result


# ----------------------------------------------------------------------
# Flight zones
# ----------------------------------------------------------------------
def zones() -> list[tuple[FlightZone, Library]]:
    """Every readable flight zone of the available libraries, with its
    library, by name (core/zone.py)."""
    result = []
    for library in libraries():
        if not library.available():
            continue
        for entry in library.zone_store().list_items():
            if entry.ok and not entry.is_conflict:
                result.append((entry.item, library))
    result.sort(key=lambda pair: pair[0].name.casefold())
    return result


def find_zone(zone_id: str) -> tuple[FlightZone, Library] | None:
    """The flight zone with this identifier, or else a copy of it in another
    library, and its library, or ``None`` (see :func:`find_drone`)."""
    return _find_pair(zones(), zone_id)


# ----------------------------------------------------------------------
# Missions
# ----------------------------------------------------------------------
def missions() -> list[tuple[Mission, Library]]:
    """Every readable mission of the available libraries, with its library,
    the latest day first (core/mission.py: place, day, drone, pilot)."""
    result = []
    for library in libraries():
        if not library.available():
            continue
        for entry in library.mission_store().list_items():
            if entry.ok and not entry.is_conflict:
                result.append((entry.item, library))
    result.sort(key=lambda pair: pair[0].day, reverse=True)
    return result


def find_mission(mission_id: str) -> tuple[Mission, Library] | None:
    """The mission with this identifier, and its library, or ``None``."""
    return next(
        (
            (mission, library)
            for mission, library in missions()
            if mission.id == mission_id
        ),
        None,
    )


# ----------------------------------------------------------------------
# Remote pilots
# ----------------------------------------------------------------------
def pilots() -> list[tuple[Pilot, Library]]:
    """Every readable remote pilot of the available libraries, with its
    library, by name (core/pilot.py: certificates and their ends of
    validity)."""
    result = []
    for library in libraries():
        if not library.available():
            continue
        for entry in library.pilot_store().list_items():
            if entry.ok and not entry.is_conflict:
                result.append((entry.item, library))
    result.sort(key=lambda pair: pair[0].name.casefold())
    return result


def find_pilot(name: str) -> tuple[Pilot, Library] | None:
    """The pilot of this name (case and spaces ignored), and its library,
    or ``None``."""
    wanted = " ".join(name.split()).casefold()
    return next(
        (
            (pilot, library)
            for pilot, library in pilots()
            if " ".join(pilot.name.split()).casefold() == wanted
        ),
        None,
    )


def register_drone_annotator(key: str, annotator) -> None:
    """Show information of the calling plugin about each drone.

    :param key: usually the plugin folder name; registering again with the
        same key replaces the previous annotator.
    :param annotator: ``annotator(drone) -> DroneAnnotation | None``,
        called for each drone on every refresh of the Drones list (see
        :mod:`Telepilot_FR.core.annotators`).
    """
    _annotators.register(key, annotator)
    _refresh_drones_page()


def unregister_drone_annotator(key: str) -> None:
    """Remove the annotator of ``key`` (call it from the plugin's unload)."""
    _annotators.unregister(key)
    _refresh_drones_page()


def register_zone_annotator(key: str, annotator) -> None:
    """Show what the calling plugin keeps for a flight zone, under the zone
    selected in the Flight zones tab. Since API version 9.

    :param key: usually the plugin folder name; registering again with the
        same key replaces the previous annotator, and shows its new texts.
    :param annotator: ``annotator(zone, ids) -> ZoneAnnotation | None``;
        ``ids`` are every identifier your data may use for this zone
        (:func:`link_ids`). See :mod:`Telepilot_FR.core.annotators`.
    """
    _annotators.register_zone(key, annotator)
    _refresh_zones_page()


def unregister_zone_annotator(key: str) -> None:
    """Remove the annotator of ``key`` (call it from the plugin's unload)."""
    _annotators.unregister_zone(key)
    _refresh_zones_page()


def register_zone_action(
    key: str,
    label: str,
    callback,
    enabled=None,
    tooltip: str = "",
) -> ZoneAction:
    """Add an entry to the Use menu of the Flight zones tab.

    :param key: identifies the action, prefixed by the plugin folder name
        (``my_plugin.survey_area``); registering again with the same key
        replaces the previous action.
    :param label: text of the entry (plain text, already translated).
    :param callback: ``callback(zone)``, called with the
        :class:`~Telepilot_FR.core.zone.FlightZone` selected.
    :param enabled: ``enabled(zone) -> bool``, whether the entry applies to
        the zone selected (None: always).
    :param tooltip: help shown over the entry.
    """
    return _zone_actions.register(key, label, callback, enabled, tooltip)


def unregister_zone_action(key: str) -> None:
    """Remove the action of ``key`` (call it from the plugin's unload)."""
    _zone_actions.unregister(key)


def register_flight_details(key: str, details) -> None:
    """Offer the plans of the calling plugin when a flight is noted
    (*Debrief*). Since API version 9.

    :param key: the plugin, as in :func:`save_mission_data`; what is chosen is
        in ``flight.plugins[key]`` (``text``, ``data``).
    :param details: ``details(mission) -> [FlightDetail]``, called with the
        :class:`MissionContext` of the mission noted (see
        :mod:`Telepilot_FR.core.flight_details`).
    """
    _flight_details.register(key, details)


def unregister_flight_details(key: str) -> None:
    """Remove the function of ``key`` (call it from the plugin's unload)."""
    _flight_details.unregister(key)


def register_mission_action(
    key: str,
    label: str,
    callback,
    enabled=None,
    tooltip: str = "",
    note=None,
) -> MissionAction:
    """Add an action to the mission prepared in the Mission tab.

    The actions whose keys start with the same plugin name share one button:
    the first registered is the button, the others are in its menu.

    :param key: ``my_plugin.prepare``; registering again with the same key
        replaces the previous action.
    :param label: its text (already translated).
    :param callback: ``callback(context)``, called with a
        :class:`~Telepilot_FR.core.mission_actions.MissionContext`.
    :param enabled: ``enabled(context) -> bool`` (None: always). Called after
        each change of the tab: it must be fast.
    :param tooltip: help shown over it.
    :param note: ``note(context) -> str``, a short text beside the button.
    """
    action = _mission_actions.register(key, label, callback, enabled, tooltip, note)
    _refresh_mission_actions()
    return action


def unregister_mission_action(key: str) -> None:
    """Remove the action of ``key`` (call it from the plugin's unload)."""
    _mission_actions.unregister(key)
    _refresh_mission_actions()


def current_mission(plugin: str = "") -> MissionContext | None:
    """The mission prepared in the Mission tab, saved or not (None when
    Télépilote FR is not loaded), with the data kept by ``plugin``."""
    page = getattr(_plugin, "zone_page", None)
    if page is None:
        return None
    context = page.mission_context()
    return _replace(context, data=context.all_data.get(plugin))


def save_mission_data(plugin: str, data, files: dict | None = None) -> bool:
    """Keep ``data`` (JSON values; None removes it) in the mission of the
    Mission tab, with its choices. A mission not saved yet asks its name
    (offered: the one typed in FlyPath, if any); a
    mission changed by a colleague asks before overwriting.

    :param plugin: the name the keys of the plugin's actions start with.
    :param files: files to keep next to the mission file, by their name after
        it: ``{"_nadir.kmz": "/tmp/x/mission.kmz", "_old.kmz": None}`` (None
        removes it). A name starts with ``_``, in lower case, with an
        extension other than ``.json``. They are copied once the mission is
        written, and read back with ``MissionContext.file``. They follow the
        mission: renamed, copied and deleted with it; a copy of the mission for
        another day takes them. Since API version 10.
    :return: True if the mission was written (a file that could not be
        copied is reported to the user).
    :raises ValueError: a name that cannot be used.
    """
    page = getattr(_plugin, "zone_page", None)
    if page is None or not plugin or "." in plugin:
        return False
    wrong = [name for name in files or {} if not _mission_files.is_plugin_name(name)]
    if wrong:
        raise ValueError(f"Invalid names of mission files: {wrong}")
    saved = page.missions.save_data(plugin, data, files)
    _refresh_mission_actions()
    return saved


# ----------------------------------------------------------------------
# Terrain models
# ----------------------------------------------------------------------
def terrain_model(points) -> TerrainModel | None:
    """The finest **ground** model downloaded (MNT LiDAR HD, RGE ALTI) that
    covers a place: its name, product and file, or None.

    :param points: ``(lon, lat)`` WGS 84 points: an outline, a line, a point.
    """
    from Telepilot_FR.gui import terrain_layers

    return terrain_layers.model_of(points)


def terrain_layer(points):
    """The raster layer of :func:`terrain_model` in the current project,
    added (not shown) if it is not there; None if no model covers the
    place."""
    from Telepilot_FR.gui import terrain_layers

    return terrain_layers.layer_of(points)


def terrain_download_size(points) -> int | None:
    """Bytes to download, at most, for a ground model of a place and 500 m
    around it. None when it cannot be asked: outside metropolitan France, over
    the limit of the settings, a download already running, or Télépilote FR
    not loaded."""
    from Telepilot_FR.core import lidar, terrain_models
    from Telepilot_FR.gui import terrain_layers

    page = getattr(getattr(_plugin, "zone_page", None), "data", None)
    box = terrain_layers.place_box(points, terrain_models.DOWNLOAD_MARGIN_M)
    if page is None or page.is_downloading() or box is None:
        return None
    estimate = lidar.plan(box, terrain_models.DOWNLOADED)
    _warn, limit = _preferences.download_thresholds()
    return estimate.bytes if estimate.bytes <= limit else None


def download_terrain(points, name: str, on_done) -> bool:
    """Download the ground model of a place in the background, as the Data
    section of the Mission tab does (it is listed there, and can be cancelled
    there). Ask the user first: :func:`terrain_download_size`.

    :param name: name of the download.
    :param on_done: ``on_done(ok)``, in the main thread; then ask
        :func:`terrain_layer` (None if the service lacks tiles).
    :return: False if nothing was started.
    """
    from Telepilot_FR.core import terrain_models
    from Telepilot_FR.gui import terrain_layers

    page = getattr(getattr(_plugin, "zone_page", None), "data", None)
    box = terrain_layers.place_box(points, terrain_models.DOWNLOAD_MARGIN_M)
    if page is None or box is None:
        return False
    return page.download_terrain(name, box, on_done)


# ----------------------------------------------------------------------
# Panel
# ----------------------------------------------------------------------
def show_drones(drone_id: str | None = None) -> None:
    """Show the Drones list of the panel, on ``drone_id`` when given."""
    if _plugin is not None:
        _plugin.show_drones(drone_id)


def show_mission(section: str = "") -> None:
    """Show the Mission tab, on one of its sections when given: ``"checks"``,
    ``"field"``, ``"profile"`` or ``"weather"``. Since API version 9."""
    if _plugin is not None:
        _plugin.show_mission(section)


def show_zone(zone_id: str, exclusion: bool = False) -> bool:
    """Show the Flight zones tab on this zone (or its copy); with
    ``exclusion``, also open its third-party exclusion. Since API version 9.

    :return: False if the zone is not there.
    """
    return _plugin is not None and _plugin.show_zone(zone_id, exclusion)


def open_settings() -> None:
    """Open the settings page (libraries, user name)."""
    if _plugin is not None:
        _plugin.open_settings()


def _refresh_drones_page() -> None:
    """Show the annotations of a plugin registered after the page was built."""
    page = getattr(_plugin, "drones_page", None)
    if page is not None:
        page.refresh_annotations()


def _refresh_zones_page() -> None:
    """The same for the flight zones."""
    page = getattr(_plugin, "zones_page", None)
    if page is not None:
        page.show_annotations()


def _refresh_mission_actions() -> None:
    """Show the actions of a plugin registered after the page was built."""
    page = getattr(_plugin, "zone_page", None)
    if page is not None:
        page.actions_row.refresh()
