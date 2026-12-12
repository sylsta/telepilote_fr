# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Download* page of the panel: data to keep and to process.

Unlike the Offline page, which takes map layers into the field, this page
gets source data: the UAS geographical zones of the SIA now, then elevation
and LiDAR HD data for an area (later patches).

Layout (narrow panel)::

    Data to keep and process, for your own work.          (help text)
    +- UAS geographical zones (SIA) -------------------+
    | UAS zones: cycle of 2026-11-26, valid until …     |
    | The SIA publishes them every 28 days (AIRAC) …    |
    | [Import the SIA dataset…]  [SIA download page]    |
    +---------------------------------------------------+

* the UAS geographical zones come from a file the user downloads from the
  SIA (its shop cannot be used by a program reliably): **Import the SIA
  dataset…** reads the ZIP file, converts it (core/sia.py) and, if the
  project already shows the zones, switches that layer to the new file.
  The line above the buttons tells which cycle is imported and whether it
  is still in force; the Layers page shows the same line, and is told of
  each import (``siaImported``).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from qgis.PyQt.QtCore import QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from telepilote_fr.core import sia
from telepilote_fr.gui import layer_loader, sia_files, style
from telepilote_fr.toolbelt.log_handler import CRITICAL, SUCCESS, WARNING, PlgLogger


class DownloadPage(QWidget):
    """Get source data: the UAS zones of the SIA (more to come)."""

    #: A UAS zones dataset was imported (the Layers page shows the cycle).
    siaImported = pyqtSignal()  # noqa: N815 - Qt signal naming

    def __init__(self, parent=None, project=None):
        """
        :param parent: parent widget.
        :param project: the project whose UAS zones layer follows a new
            import (the current one by default).
        """
        super().__init__(parent)
        self._project = project
        self._build_ui()
        self.refresh_sia_status()

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        intro = style.help_label(self.tr("Data to keep and process."))
        intro.setToolTip(
            self.tr(
                "Source data for your own work, kept in your personal library. "
                "The map layers for the field are on the Offline page."
            )
        )

        sia_box = QGroupBox(self.tr("UAS geographical zones (SIA)"))
        self.sia_label = style.help_label("")
        sia_help = style.help_label(
            self.tr(
                "The SIA publishes them every 28 days (AIRAC cycle): download "
                "the ZIP file from its page (free), then import it."
            )
        )
        self.import_button = QPushButton(self.tr("Import the SIA dataset…"))
        self.import_button.setToolTip(
            self.tr(
                "Read the ZIP file of the UAS geographical zones downloaded from "
                "the SIA"
            )
        )
        self.download_button = QPushButton(self.tr("SIA download page"))
        self.download_button.setToolTip(
            self.tr("Open the page of the SIA where the dataset is downloaded (free)")
        )
        buttons = QHBoxLayout()
        buttons.addWidget(self.import_button)
        buttons.addWidget(self.download_button)
        sia_layout = QVBoxLayout(sia_box)
        sia_layout.addWidget(self.sia_label)
        sia_layout.addWidget(sia_help)
        sia_layout.addLayout(buttons)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(sia_box)
        layout.addStretch(1)

        self.import_button.clicked.connect(lambda: self.import_sia())
        self.download_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(sia_files.SIA_DOWNLOAD_URL))
        )

    # ------------------------------------------------------------------
    # UAS zones of the SIA
    # ------------------------------------------------------------------
    def import_sia(self, path: str | None = None):
        """Import a UAS zones dataset (ZIP or JSON file of the SIA).

        :param path: file to import without asking (tests).
        :return: the path of the GeoJSON file written, or ``None``.
        """
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                self,
                self.tr("UAS geographical zones of the SIA"),
                str(Path.home()),
                self.tr("SIA dataset (*.zip *.json)"),
            )
            if not path:
                return None
        folder = sia_files.sia_folder()
        try:
            dataset = sia.read_dataset(Path(path))
            target, count, skipped = sia.write_geojson(dataset, folder)
        except (OSError, sia.SiaFormatError) as exc:
            PlgLogger.log(
                self.tr("Could not import {}: {}").format(Path(path).name, str(exc)),
                CRITICAL,
                push=True,
            )
            return None
        PlgLogger.log(
            self.tr(
                "UAS zones of the cycle starting {} imported: {} zones ({} volumes), "
                "valid until {}."
            ).format(
                dataset.effective.isoformat(),
                dataset.zone_count,
                count,
                dataset.last_day.isoformat(),
            ),
            SUCCESS,
            push=True,
        )
        if skipped:
            PlgLogger.log(
                self.tr("{} volumes without a readable geometry were skipped.").format(
                    skipped
                ),
                WARNING,
            )
        best = sia.best_file(folder)
        if best is not None and best[1] == target:
            layer_loader.replace_sia_source(self._project, target, dataset.effective)
        self.refresh_sia_status()
        self.siaImported.emit()
        return target

    def refresh_sia_status(self, today: date | None = None) -> str:
        """Show which UAS zones cycle is imported; return the status."""
        text, state = sia_files.status_text(today)
        self.sia_label.setText(text)
        return state
