# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Persistent plugin preferences, stored with ``QgsSettings``.

``QgsSettings`` writes into the active QGIS profile (``QGIS/QGIS3.ini``), so
preferences follow the profile, like the personal library itself. They are
edited in the plugin settings page (*Settings > Options > Télépilote FR*,
see :mod:`Telepilot_FR.gui.settings_page`).

Why the personal library is *not* inside the plugin folder
----------------------------------------------------------
The QGIS plugin manager deletes and recreates the plugin folder on every
update. Anything stored there would be lost each time the user upgrades
Télépilote FR. The personal library is therefore inside the QGIS *profile*::

    <profile>/telepilote_fr/            personal library
    <profile>/telepilote_fr/drones/     its drones

Team libraries are folders chosen by the user, typically synchronised by
Nextcloud; their list is stored here as JSON.
"""

from __future__ import annotations

import getpass
import json
import uuid
from pathlib import Path

from qgis.core import QgsApplication, QgsSettings

from Telepilot_FR.__about__ import __slug__
from Telepilot_FR.core import map_files
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.library_info import find_info

# QgsSettings keys (all under the "telepilote_fr/" group).
KEY_TEAM_LIBRARIES = f"{__slug__}/team_libraries"
KEY_DEFAULT_LIBRARY = f"{__slug__}/default_library"
KEY_USER_NAME = f"{__slug__}/user_name"
KEY_ANNOUNCED = f"{__slug__}/announced_libraries"
KEY_FIRST_STEPS = f"{__slug__}/first_steps_seen"
KEY_OFFLINE_WARN_MB = f"{__slug__}/offline/warn_mb"
KEY_OFFLINE_MAX_MB = f"{__slug__}/offline/max_mb"
KEY_DOWNLOAD_WARN_MB = f"{__slug__}/downloads/warn_mb"
KEY_DOWNLOAD_MAX_MB = f"{__slug__}/downloads/max_mb"
KEY_WIND_ENABLED = f"{__slug__}/wind/enabled"
KEY_WIND_LIMIT = f"{__slug__}/wind/limit_kmh"
KEY_RTK_RANGE = f"{__slug__}/layers/rtk_range_km"
KEY_CONTOUR_MIN_SCALE = f"{__slug__}/layers/contour_min_scale"
KEY_RANGE_MIN_SCALE = f"{__slug__}/layers/rtk_range_min_scale"
KEY_WIND_HAS_KEY = f"{__slug__}/wind/has_key"
KEY_AROME_HAS_KEY = f"{__slug__}/wind/has_meteofrance_key"
KEY_MISSION = f"{__slug__}/mission"
KEY_MISSION_FOLDED = f"{__slug__}/mission/folded"
KEY_WEATHER_MAP = f"{__slug__}/weather/map"
KEY_INTROS = f"{__slug__}/panel/intros"
KEY_HIDDEN_ZONES = "telepilote_fr/zones/hidden"
KEY_NARROW_TABS = f"{__slug__}/panel/tabs"
KEY_MAP_LOCATION = f"{__slug__}/map/location"
KEY_MAP_PERSONAL_ID = f"{__slug__}/map/personal_id"
#: Key of the Open-Meteo API key in QGIS's authentication database
#: (encrypted with the master password), never in the plain settings.
AUTH_OPEN_METEO_KEY = f"{__slug__}/open_meteo_key"
AUTH_METEOFRANCE_KEY = f"{__slug__}/meteofrance_key"

#: What the tabs of the panel show when it is too narrow for their icons and
#: names (gui/panel_tabs.py): both all the same, with arrows to scroll, the
#: names, the icons, or the icons with the name of the open tab.
NARROW_ALL = "all"
NARROW_NAMES = "names"
NARROW_CURRENT = "current"
NARROW_ICONS = "icons"
NARROW_CHOICES = (NARROW_ALL, NARROW_NAMES, NARROW_CURRENT, NARROW_ICONS)


# ----------------------------------------------------------------------
# Libraries
# ----------------------------------------------------------------------
def personal_root() -> Path:
    """Return ``<QGIS profile>/telepilote_fr``.

    ``qgisSettingsDirPath()`` is the root of the active profile, so each
    profile gets its own personal library, like every other QGIS setting.
    """
    return Path(QgsApplication.qgisSettingsDirPath()) / __slug__


def personal_library() -> Library:
    """The personal library (always present, cannot be removed)."""
    return Library(name="", root=personal_root(), personal=True)


def team_libraries() -> list[Library]:
    """Team libraries declared in the settings, in the user's order.

    Stored as a JSON list of ``{"name": ..., "path": ...}``; a damaged value
    (edited by hand in the .ini file) gives an empty list rather than an
    error at QGIS start-up.
    """
    raw = QgsSettings().value(KEY_TEAM_LIBRARIES, "", type=str)
    try:
        items = json.loads(raw) if raw else []
    except ValueError:
        return []
    libraries = []
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and item.get("path"):
            root = Path(item["path"])
            name = str(item.get("name") or root.name)
            library_id = str(item.get("id") or "")
            description = ""
            # The shared identity file wins: the whole team sees the same
            # name. The name stored here is only a fallback, used while the
            # folder is unavailable.
            info = find_info(root)
            if info is not None:
                name, library_id, description = info.name, info.id, info.description
            libraries.append(
                Library(name=name, root=root, id=library_id, description=description)
            )
    return libraries


def set_team_libraries(libraries: list[Library]) -> None:
    """Store the list of team libraries."""
    data = [
        {"name": lib.name, "path": str(lib.root), "id": lib.id} for lib in libraries
    ]
    QgsSettings().setValue(KEY_TEAM_LIBRARIES, json.dumps(data, ensure_ascii=False))


def libraries() -> list[Library]:
    """Every library: the personal one first, then the team libraries."""
    return [personal_library(), *team_libraries()]


def default_library() -> Library:
    """Library where new items (drones...) are saved by default.

    Falls back to the personal library when the remembered one no longer
    exists in the list or is unavailable (disconnected drive...).
    """
    key = QgsSettings().value(KEY_DEFAULT_LIBRARY, "", type=str)
    for library in libraries():
        if library.key == key and library.available():
            return library
    return personal_library()


def set_default_library(library: Library | None) -> None:
    """Remember the default library (``None``: the personal one)."""
    settings = QgsSettings()
    if library is None or library.personal:
        settings.remove(KEY_DEFAULT_LIBRARY)
    else:
        settings.setValue(KEY_DEFAULT_LIBRARY, library.key)


# ----------------------------------------------------------------------
# Panel
# ----------------------------------------------------------------------
def narrow_tabs() -> str:
    """What the tabs show in a narrow panel: one of :data:`NARROW_CHOICES`,
    the first by default."""
    value = QgsSettings().value(KEY_NARROW_TABS, NARROW_ALL, type=str)
    return value if value in NARROW_CHOICES else NARROW_ALL


def set_narrow_tabs(choice: str) -> None:
    QgsSettings().setValue(KEY_NARROW_TABS, choice)


def show_intros() -> bool:
    """The short texts at the top of the tabs and of their sections are shown."""
    return QgsSettings().value(KEY_INTROS, True, type=bool)


def set_show_intros(shown: bool) -> None:
    QgsSettings().setValue(KEY_INTROS, bool(shown))


# ----------------------------------------------------------------------
# Files of the map layers (flight zones, flight log)
# ----------------------------------------------------------------------
def map_location() -> str:
    """Where the GeoPackages of the map layers are written
    (:data:`~Telepilot_FR.core.map_files.PERSONAL`, the default, or
    :data:`~Telepilot_FR.core.map_files.PROJECT`)."""
    value = QgsSettings().value(KEY_MAP_LOCATION, map_files.PERSONAL, type=str)
    return value if value in map_files.LOCATIONS else map_files.PERSONAL


def set_map_location(location: str) -> None:
    QgsSettings().setValue(KEY_MAP_LOCATION, location)


def hidden_zones() -> set[str]:
    """Identifiers of the flight zones unticked in the Flight zones tab: not
    shown on the map of this user (the others are, new ones included)."""
    raw = QgsSettings().value(KEY_HIDDEN_ZONES, "", type=str)
    return {item for item in raw.split(",") if item}


def set_hidden_zones(ids) -> None:
    QgsSettings().setValue(KEY_HIDDEN_ZONES, ",".join(sorted(ids)))


def library_token(library: Library) -> str:
    """What the files of the map layers record of the library an object comes
    from (core/map_files.py). The personal library is told apart by an
    identifier made once for this QGIS profile."""
    settings = QgsSettings()
    personal_id = settings.value(KEY_MAP_PERSONAL_ID, "", type=str)
    if library.personal and not personal_id:
        personal_id = uuid.uuid4().hex[:12]
        settings.setValue(KEY_MAP_PERSONAL_ID, personal_id)
    return map_files.library_token(
        library.id, library.name, library.personal, personal_id
    )


# ----------------------------------------------------------------------
# User
# ----------------------------------------------------------------------
def system_user_name() -> str:
    """The login name of the operating system ("" if unknown)."""
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001 - getpass may raise various errors
        return ""


def user_name() -> str:
    """Name written as "modified by" in the files saved by this user.

    Defaults to the operating system login name; the user can choose
    another one (a full name is more readable for colleagues).
    """
    custom = QgsSettings().value(KEY_USER_NAME, "", type=str).strip()
    return custom or system_user_name()


def set_user_name(name: str) -> None:
    """Remember the user name ("" goes back to the system login)."""
    settings = QgsSettings()
    name = name.strip()
    if not name or name == system_user_name():
        settings.remove(KEY_USER_NAME)
    else:
        settings.setValue(KEY_USER_NAME, name)


def mission_team() -> tuple[str, str, str]:
    """Drone (its identifier), pilot (their name) and category chosen last in
    the Mission tab, "" when none."""
    settings = QgsSettings()
    return tuple(
        settings.value(f"{KEY_MISSION}/{name}", "", type=str)
        for name in ("drone", "pilot", "category")
    )


def set_mission_team(drone_id: str, pilot: str, category: str) -> None:
    """Remember them (``category``: "" when it follows the drone)."""
    settings = QgsSettings()
    for name, value in (
        ("drone", drone_id),
        ("pilot", pilot),
        ("category", category),
    ):
        settings.setValue(f"{KEY_MISSION}/{name}", value)


def mission_folded() -> bool:
    """The choices of a mission saved are folded (Mission tab)."""
    return QgsSettings().value(KEY_MISSION_FOLDED, False, type=bool)


def set_mission_folded(folded: bool) -> None:
    QgsSettings().setValue(KEY_MISSION_FOLDED, bool(folded))


def weather_map() -> str:
    """The map chosen last in the Weather section (gui/wind_page.py), "" if
    none was."""
    return QgsSettings().value(KEY_WEATHER_MAP, "", type=str)


def set_weather_map(kind: str) -> None:
    QgsSettings().setValue(KEY_WEATHER_MAP, kind)


# ----------------------------------------------------------------------
# Discovery announcements
# ----------------------------------------------------------------------
def announced_libraries() -> set[str]:
    """Identifiers of the discovered libraries already announced at start-up.

    A library found in the Nextcloud folders is announced once; after that
    it stays listed in the settings page, without nagging the user.
    """
    raw = QgsSettings().value(KEY_ANNOUNCED, "", type=str)
    return {item for item in raw.split(",") if item}


def first_steps_seen() -> bool:
    """Whether the First steps window has nothing more to say by itself."""
    return QgsSettings().value(KEY_FIRST_STEPS, False, type=bool)


def set_first_steps_seen() -> None:
    QgsSettings().setValue(KEY_FIRST_STEPS, True)


def mark_announced(ids) -> None:
    """Remember that these discovered libraries were announced."""
    QgsSettings().setValue(
        KEY_ANNOUNCED, ",".join(sorted(announced_libraries() | set(ids)))
    )


# ----------------------------------------------------------------------
# Offline areas
# ----------------------------------------------------------------------
def offline_thresholds() -> tuple[int, int]:
    """``(warn, limit)`` in bytes for the download of an offline area.

    Above ``warn`` the user confirms, above ``limit`` the download is
    refused (defaults: core.offline.WARN_BYTES and MAX_BYTES, 250 MiB and
    1 GiB). Stored in MiB; the limit is never below the warning.
    """
    from Telepilot_FR.core import offline  # light, pure Python

    settings = QgsSettings()
    warn = settings.value(KEY_OFFLINE_WARN_MB, offline.WARN_BYTES // 2**20, type=int)
    limit = settings.value(KEY_OFFLINE_MAX_MB, offline.MAX_BYTES // 2**20, type=int)
    warn = max(1, warn)
    return warn * 2**20, max(warn, limit) * 2**20


def set_offline_thresholds(warn_mb: int, limit_mb: int) -> None:
    """Remember the thresholds, in MiB."""
    settings = QgsSettings()
    settings.setValue(KEY_OFFLINE_WARN_MB, int(warn_mb))
    settings.setValue(KEY_OFFLINE_MAX_MB, max(int(warn_mb), int(limit_mb)))


def download_thresholds() -> tuple[int, int]:
    """``(warn, limit)`` in bytes for a download of the Data section
    (LiDAR HD tiles): above ``warn`` the user confirms, above ``limit`` it
    is refused (defaults: core.lidar.WARN_BYTES and MAX_BYTES, 1 and
    5 GiB). Stored in MiB; the limit is never below the warning."""
    from Telepilot_FR.core import lidar  # light, pure Python

    settings = QgsSettings()
    warn = settings.value(KEY_DOWNLOAD_WARN_MB, lidar.WARN_BYTES // 2**20, type=int)
    limit = settings.value(KEY_DOWNLOAD_MAX_MB, lidar.MAX_BYTES // 2**20, type=int)
    warn = max(1, warn)
    return warn * 2**20, max(warn, limit) * 2**20


def set_download_thresholds(warn_mb: int, limit_mb: int) -> None:
    """Remember the thresholds of the Data section, in MiB."""
    settings = QgsSettings()
    settings.setValue(KEY_DOWNLOAD_WARN_MB, int(warn_mb))
    settings.setValue(KEY_DOWNLOAD_MAX_MB, max(int(warn_mb), int(limit_mb)))


# ----------------------------------------------------------------------
# Wind (Open-Meteo)
# ----------------------------------------------------------------------
def wind_enabled() -> bool:
    """The Weather section asks for forecasts and maps (on by default)."""
    return QgsSettings().value(KEY_WIND_ENABLED, True, type=bool)


def set_wind_enabled(enabled: bool) -> None:
    QgsSettings().setValue(KEY_WIND_ENABLED, bool(enabled))


def wind_limit_kmh() -> int:
    """Indicative wind limit, km/h (0: none); see core.wind."""
    from Telepilot_FR.core import wind  # light, pure Python

    value = QgsSettings().value(KEY_WIND_LIMIT, wind.DEFAULT_LIMIT_KMH, type=int)
    return max(0, value)


def set_wind_limit_kmh(limit: int) -> None:
    QgsSettings().setValue(KEY_WIND_LIMIT, max(0, int(limit)))


def rtk_range_km() -> int:
    """Range drawn around the Centipède bases, km (style of the bases)."""
    from Telepilot_FR.core import layer_catalog as catalog

    value = QgsSettings().value(KEY_RTK_RANGE, catalog.DEFAULT_RTK_RANGE_KM, type=int)
    return value if value > 0 else catalog.DEFAULT_RTK_RANGE_KM


def set_rtk_range_km(km: int) -> None:
    """Save the range and publish it at once (:func:`sync_rtk_range`)."""
    QgsSettings().setValue(KEY_RTK_RANGE, max(1, int(km)))
    sync_rtk_range()


def sync_rtk_range() -> None:
    """Copy the range into the QGIS global variable read by the style of
    the range layer: the circles follow at their next drawing, without
    touching the layer (layer_loader.repaint_range redraws them at once).
    Called at start and when the settings are saved.
    """
    from qgis.core import QgsExpressionContextUtils

    from Telepilot_FR.core import layer_catalog as catalog

    QgsExpressionContextUtils.setGlobalVariable(
        catalog.RTK_RANGE_VARIABLE, rtk_range_km()
    )


def contour_min_scale() -> int:
    """Scale denominator from which the contour lines (objects) are drawn."""
    from Telepilot_FR.core import layer_catalog as catalog

    value = QgsSettings().value(
        KEY_CONTOUR_MIN_SCALE, catalog.DEFAULT_CONTOUR_MIN_SCALE, type=int
    )
    return value if value > 0 else catalog.DEFAULT_CONTOUR_MIN_SCALE


def set_contour_min_scale(scale: int) -> None:
    QgsSettings().setValue(KEY_CONTOUR_MIN_SCALE, max(1, int(scale)))


def range_min_scale() -> int:
    """Scale denominator from which the range circles of the Centipède
    bases are drawn."""
    from Telepilot_FR.core import layer_catalog as catalog

    value = QgsSettings().value(
        KEY_RANGE_MIN_SCALE, catalog.DEFAULT_RANGE_MIN_SCALE, type=int
    )
    return value if value > 0 else catalog.DEFAULT_RANGE_MIN_SCALE


def set_range_min_scale(scale: int) -> None:
    QgsSettings().setValue(KEY_RANGE_MIN_SCALE, max(1, int(scale)))


def has_open_meteo_key() -> bool:
    """An Open-Meteo API key was saved (known without decrypting it, so
    that users without a key are never asked for the master password)."""
    return QgsSettings().value(KEY_WIND_HAS_KEY, False, type=bool)


def open_meteo_key() -> str:
    """The Open-Meteo API key (commercial use), "" if none.

    Read from QGIS's authentication database: QGIS may ask for its master
    password the first time in the session.
    """
    if not has_open_meteo_key():
        return ""
    manager = QgsApplication.authManager()
    value = manager.authSetting(AUTH_OPEN_METEO_KEY, "", True)
    return str(value or "")


def set_open_meteo_key(key: str) -> bool:
    """Save the Open-Meteo API key encrypted, or forget it (empty key).

    :return: False if QGIS could not store it (no master password set).
    """
    manager = QgsApplication.authManager()
    key = key.strip()
    if not key:
        manager.removeAuthSetting(AUTH_OPEN_METEO_KEY)
        QgsSettings().setValue(KEY_WIND_HAS_KEY, False)
        return True
    stored = bool(manager.storeAuthSetting(AUTH_OPEN_METEO_KEY, key, True))
    QgsSettings().setValue(KEY_WIND_HAS_KEY, stored)
    return stored


def has_meteofrance_key() -> bool:
    """A key of the Météo-France portal was saved (known without decrypting
    it)."""
    return QgsSettings().value(KEY_AROME_HAS_KEY, False, type=bool)


def meteofrance_key() -> str:
    """The key of the Météo-France portal (AROME wind map), "" if none.

    Read from QGIS's authentication database, like the Open-Meteo key.
    """
    if not has_meteofrance_key():
        return ""
    value = QgsApplication.authManager().authSetting(AUTH_METEOFRANCE_KEY, "", True)
    return str(value or "")


def set_meteofrance_key(key: str) -> bool:
    """Save the Météo-France key encrypted, or forget it (empty key).

    :return: False if QGIS could not store it (no master password set).
    """
    manager = QgsApplication.authManager()
    key = key.strip()
    if not key:
        manager.removeAuthSetting(AUTH_METEOFRANCE_KEY)
        QgsSettings().setValue(KEY_AROME_HAS_KEY, False)
        return True
    stored = bool(manager.storeAuthSetting(AUTH_METEOFRANCE_KEY, key, True))
    QgsSettings().setValue(KEY_AROME_HAS_KEY, stored)
    return stored
