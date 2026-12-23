# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What Télépilote FR reads from the FlyPath mission planner, if present.

Télépilote FR works without FlyPath. When FlyPath is loaded, the drone
dialog offers FlyPath's list of drone models, so that the model of a card
is written exactly as FlyPath names it (handy for anything linking a
FlyPath mission to a drone of the inventory). The profile of a mission
(Mission tab) also reads the flight altitude set in FlyPath (:func:`altitude`),
and the Mission tab shows the name typed there (:func:`mission_name`).
Nothing else is read from the panel, and nothing of FlyPath is ever
changed.

FlyPath keeps its main panel in the ``panel`` attribute of its plugin
object, and the list of drone models in that panel's ``droneModelCombo``
(a ``QComboBox``). Both are FlyPath internals: every access is guarded,
and anything unexpected simply gives "no FlyPath models".

Pure Python apart from the lazy import of ``qgis.utils``; unit tested with
a fake ``utils`` module.
"""

from __future__ import annotations

from typing import Any

#: Usual folder names of FlyPath in the plugins folder, tried first.
PREFERRED_KEYS = ("FlyPath", "flypath")


def _model_combo(plugins: dict[str, Any]) -> Any | None:
    """FlyPath's combo box of drone models among loaded plugins, if any."""
    keys = [k for k in PREFERRED_KEYS if k in plugins]
    keys += [k for k in plugins if k not in keys]
    for key in keys:
        panel = getattr(plugins.get(key), "panel", None)
        combo = getattr(panel, "droneModelCombo", None)
        if combo is not None and callable(getattr(combo, "itemText", None)):
            return combo
    return None


def drone_models(utils: Any = None) -> tuple[list[str], str]:
    """FlyPath's drone models, and the one currently selected in FlyPath.

    :param utils: the ``qgis.utils`` module (a fake one in the tests).
    :return: ``([], "")`` when FlyPath is not loaded, or organised in an
        unexpected way.
    """
    if utils is None:
        from qgis import utils  # lazy: keeps the module importable in tests
    plugins = getattr(utils, "plugins", None) or {}
    try:
        combo = _model_combo(dict(plugins))
        if combo is None:
            return [], ""
        models = [str(combo.itemText(i)) for i in range(combo.count())]
        return [m for m in models if m.strip()], str(combo.currentText())
    except (AttributeError, RuntimeError, TypeError):
        # RuntimeError: FlyPath was unloaded and its widgets destroyed.
        return [], ""


def _panel(plugins: dict[str, Any]) -> Any | None:
    """FlyPath's main panel among loaded plugins (the one with a combo box
    of drone models), if any."""
    combo = _model_combo(plugins)
    if combo is None:
        return None
    keys = [k for k in PREFERRED_KEYS if k in plugins]
    keys += [k for k in plugins if k not in keys]
    for key in keys:
        panel = getattr(plugins.get(key), "panel", None)
        if getattr(panel, "droneModelCombo", None) is combo:
            return panel
    return None


def name_field(utils: Any = None) -> Any | None:
    """FlyPath's *Mission Name* field (its ``missionNameEdit``, a
    ``QLineEdit``), to follow what is typed there; None when FlyPath is not
    loaded, or has no such field."""
    if utils is None:
        from qgis import utils  # lazy: keeps the module importable in tests
    plugins = getattr(utils, "plugins", None) or {}
    try:
        field = getattr(_panel(dict(plugins)), "missionNameEdit", None)
    except (AttributeError, RuntimeError, TypeError):
        return None
    return field if callable(getattr(field, "text", None)) else None


def mission_name(utils: Any = None) -> str:
    """The name of the mission in FlyPath, "" when it has none (FlyPath
    writes its own default name in the files it exports)."""
    try:
        return str(name_field(utils).text()).strip()
    except (AttributeError, RuntimeError, TypeError):
        # None, or a widget destroyed with FlyPath.
        return ""


def preview_heights(flight: int, utils: Any = None) -> list[float] | None:
    """The heights above the take-off point of each point of the flight
    ``flight`` (0, 1…) of the mission shown, with terrain follow, or None.

    For the drones for which FlyPath draws only the take-off point of each
    flight (DJI Enterprise in System mode): the panel then keeps the only
    copy of the other heights.
    """
    if utils is None:
        from qgis import utils  # lazy: keeps the module importable in tests
    plugins = getattr(utils, "plugins", None) or {}
    try:
        panel = _panel(dict(plugins))
        return [float(h) for h in panel._preview_heights[flight]] or None
    except (AttributeError, IndexError, KeyError, RuntimeError, TypeError, ValueError):
        return None


def altitude(utils: Any = None) -> float | None:
    """The flight altitude set in FlyPath (its ``altitudeSpin``: metres
    above the take-off point), or None when FlyPath is not loaded.

    FlyPath writes the height of each waypoint in its waypoint layer only
    with terrain follow; otherwise all the waypoints fly at this altitude.
    """
    if utils is None:
        from qgis import utils  # lazy: keeps the module importable in tests
    plugins = getattr(utils, "plugins", None) or {}
    try:
        spin = getattr(_panel(dict(plugins)), "altitudeSpin", None)
        if spin is None:
            return None
        return float(spin.value())
    except (AttributeError, RuntimeError, TypeError, ValueError):
        return None
