# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The imported UAS zones of the SIA: where they are kept, which cycle.

Shared by the Download page, where the dataset is imported, and the
Layers page, which shows the cycle in force next to the layers.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from qgis.PyQt.QtCore import QCoreApplication

from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.core import sia
from telepilote_fr.toolbelt import preferences

#: Page of the SIA shop where the UAS zones are downloaded (free). The
#: shop cannot be used by a program reliably: the file is downloaded by
#: the user, then imported.
SIA_DOWNLOAD_URL = catalog.PAGE_SIA


def sia_folder() -> Path:
    """Folder of the imported UAS zones: ``<personal library>/sia``.

    Personal on purpose: the dataset changes every 28 days, and each user
    imports the cycle in force when preparing a flight.
    """
    return Path(preferences.personal_root()) / "sia"


def status_text(today: date | None = None) -> tuple[str, str]:
    """``(text, status)`` of the imported UAS zones: which cycle, and
    whether it is in force (``status`` is one of sia.CURRENT, sia.FUTURE,
    sia.OUTDATED, or "" when nothing was imported)."""
    best = sia.best_file(sia_folder(), today)
    if best is None:
        return (
            QCoreApplication.translate(
                "SiaFiles", "UAS zones of the SIA: none imported yet."
            ),
            "",
        )
    effective, _path = best
    state = sia.status(effective, today)
    last = date.fromordinal(effective.toordinal() + sia.AIRAC_DAYS - 1).isoformat()
    if state == sia.CURRENT:
        text = QCoreApplication.translate(
            "SiaFiles", "UAS zones: cycle of {}, valid until {}."
        ).format(effective.isoformat(), last)
    elif state == sia.FUTURE:
        text = QCoreApplication.translate(
            "SiaFiles", "UAS zones: next cycle, in force from {}."
        ).format(effective.isoformat())
    else:
        text = "⚠ " + QCoreApplication.translate(
            "SiaFiles",
            "UAS zones: cycle of {} outdated since {}: import the current one.",
        ).format(effective.isoformat(), last)
    return text, state
