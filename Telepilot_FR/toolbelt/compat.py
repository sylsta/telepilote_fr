# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Small helpers to run the same code on QGIS 3 (Qt5) and QGIS 4 (Qt6).

Two Qt5 -> Qt6 differences bite plugin authors most often:

1. **Scoped enums.** PyQt6 only accepts the fully qualified form
   (``Qt.ItemDataRole.UserRole``), whereas very old PyQt5 builds only knew the
   short form (``Qt.UserRole``). PyQt5 5.15, shipped with every QGIS >= 3.34,
   accepts both, so the scoped form is normally enough; :func:`qenum` still
   falls back to the short form so that an unusual build never breaks the
   plugin. Always try the Qt6 form first, as the project conventions say.

2. **Classes that moved between modules.** ``QAction`` lives in ``QtWidgets``
   in Qt5 but in ``QtGui`` in Qt6. :data:`QAction` below is imported from
   wherever it is available.

Everything goes through ``qgis.PyQt`` (never ``PyQt5`` / ``PyQt6`` directly):
that shim already maps to the right binding for the running QGIS.
"""

from typing import Any

try:
    # Qt6 / QGIS 4: QAction belongs to QtGui.
    from qgis.PyQt.QtGui import QAction
except ImportError:  # pragma: no cover - depends on the running QGIS
    # Qt5 / QGIS 3: QAction belongs to QtWidgets.
    from qgis.PyQt.QtWidgets import QAction

__all__ = ["QAction", "qenum"]


def qenum(owner: Any, dotted_name: str) -> Any:
    """Return an enum member, trying the Qt6 scoped form first.

    Example::

        qenum(Qt, "ItemDataRole.UserRole")
        # -> Qt.ItemDataRole.UserRole (Qt6 and PyQt5 5.15)
        # -> Qt.UserRole               (fallback for old PyQt5 builds)

    :param owner: the class owning the enum (``Qt``, ``QMessageBox``...).
    :param dotted_name: ``"EnumName.Member"``. A name without a dot is looked
        up directly on ``owner``.
    :return: the enum member.
    :raises AttributeError: if neither form exists.
    """
    current = owner
    try:
        # Walk "ItemDataRole" then "UserRole" (the Qt6-compatible path).
        for part in dotted_name.split("."):
            current = getattr(current, part)
        return current
    except AttributeError:
        # Qt5 fallback: unscoped member directly on the owner class.
        return getattr(owner, dotted_name.split(".")[-1])
