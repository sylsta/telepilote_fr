# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Logging helper: one call writes to the log panel and, optionally, to the
message bar.

Every message goes to the *Télépilote FR* tab of the QGIS "Log Messages" panel,
which is what users should attach to a bug report. Messages that the user must
notice right away (success of a save, failure of a load...) are also *pushed*
to the message bar above the map canvas.
"""

# Annotations such as "int | None" are kept as strings: Python 3.9, bundled
# with QGIS on macOS, cannot evaluate them.
from __future__ import annotations

import html

from qgis.core import Qgis, QgsMessageLog

from Telepilot_FR.__about__ import __title__
from Telepilot_FR.toolbelt.compat import qenum

#: Our own simple level scale, mapped below onto ``Qgis.MessageLevel``.
INFO, WARNING, CRITICAL, SUCCESS = 0, 1, 2, 3

_LEVEL_NAMES = {
    INFO: "MessageLevel.Info",
    WARNING: "MessageLevel.Warning",
    CRITICAL: "MessageLevel.Critical",
    SUCCESS: "MessageLevel.Success",
}


def bar_text(message: str) -> str:
    """``message`` for the message bar of QGIS, which always reads HTML: a name
    typed by a colleague is shown as it is, and the lines are kept."""
    return html.escape(message, quote=False).replace("\n", "<br>")


class PlgLogger:
    """Static helpers to report messages to the user."""

    @staticmethod
    def qgis_level(log_level: int):
        """Translate our integer level into a ``Qgis.MessageLevel`` member.

        Resolved through :func:`qenum` so that it works with both the scoped
        (QGIS 4) and the unscoped (old QGIS 3) enum spelling.
        """
        return qenum(Qgis, _LEVEL_NAMES.get(log_level, _LEVEL_NAMES[INFO]))

    @staticmethod
    def log(
        message: str,
        log_level: int = INFO,
        push: bool = False,
        duration: int | None = None,
    ) -> None:
        """Write ``message`` to the log panel and optionally push it.

        :param message: text to display (already translated by the caller).
        :param log_level: one of :data:`INFO`, :data:`WARNING`,
            :data:`CRITICAL` or :data:`SUCCESS`.
        :param push: also show the message in the message bar.
        :param duration: seconds before the pushed message disappears. ``None``
            chooses a sensible default (longer for problems than for good
            news); ``0`` keeps it until the user closes it.
        """
        level = PlgLogger.qgis_level(log_level)
        # The success level does not exist in the log panel's vocabulary of
        # tabs but is accepted by logMessage; it is shown like "Info".
        QgsMessageLog.logMessage(message, __title__, level)

        if not push:
            return

        # Imported lazily: ``qgis.utils.iface`` is only set once QGIS has
        # finished loading, and is None in headless test runs.
        from qgis.utils import iface

        if iface is None:
            return
        if duration is None:
            duration = 10 if log_level in (WARNING, CRITICAL) else 5
        iface.messageBar().pushMessage(__title__, bar_text(message), level, duration)
