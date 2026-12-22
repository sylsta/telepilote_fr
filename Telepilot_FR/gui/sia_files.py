# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The imported UAS zones of the SIA: import, where they are kept, which
cycle.

The dataset is imported from the Layers tab (next to the cycle in force)
and read by the layer of the UAS zones and by the checks.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from qgis.PyQt.QtCore import QCoreApplication

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import sia
from Telepilot_FR.gui import layer_loader, messages
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.log_handler import CRITICAL, SUCCESS, WARNING, PlgLogger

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
    last = messages.day_text(
        date.fromordinal(effective.toordinal() + sia.AIRAC_DAYS - 1)
    )
    first = messages.day_text(effective)
    if state == sia.CURRENT:
        text = QCoreApplication.translate(
            "SiaFiles", "UAS zones: cycle of {}, valid until {}."
        ).format(first, last)
    elif state == sia.FUTURE:
        text = QCoreApplication.translate(
            "SiaFiles", "UAS zones: next cycle, in force from {}."
        ).format(first)
    else:
        text = "⚠ " + QCoreApplication.translate(
            "SiaFiles",
            "UAS zones: cycle of {} outdated since {}: import the current one.",
        ).format(first, last)
    return text, state


def import_dataset(path: Path, project=None) -> Path | None:
    """Import a UAS zones dataset (ZIP or JSON file of the SIA).

    The dataset is converted to GeoJSON in :func:`sia_folder`; if it is the
    cycle to use today and the project already shows the UAS zones, that
    layer is switched to the new file. The result is reported in the
    message bar.

    :param project: the project whose UAS zones layer follows the import
        (the current one by default).
    :return: the GeoJSON file written, or ``None`` if the file could not
        be read.
    """
    path = Path(path)
    folder = sia_folder()
    try:
        dataset = sia.read_dataset(path)
        target, count, skipped = sia.write_geojson(dataset, folder)
    except (OSError, sia.SiaFormatError) as exc:
        PlgLogger.log(
            QCoreApplication.translate("SiaFiles", "Could not import {}: {}").format(
                path.name, str(exc)
            ),
            CRITICAL,
            push=True,
        )
        return None
    PlgLogger.log(
        QCoreApplication.translate(
            "SiaFiles",
            "UAS zones of the cycle starting {} imported: {} zones ({} volumes), "
            "valid until {}.",
        ).format(
            messages.day_text(dataset.effective),
            dataset.zone_count,
            count,
            messages.day_text(dataset.last_day),
        ),
        SUCCESS,
        push=True,
    )
    if skipped:
        PlgLogger.log(
            QCoreApplication.translate(
                "SiaFiles", "{} volumes without a readable geometry were skipped."
            ).format(skipped),
            WARNING,
        )
    best = sia.best_file(folder)
    if best is not None and best[1] == target:
        layer_loader.replace_sia_source(project, target, dataset.effective)
    return target
