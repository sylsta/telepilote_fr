# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Layers* page of the panel: the layers useful to prepare a flight.

Layout (narrow panel)::

    Layers useful to prepare a flight in France…        (help text)
    ⚠ For geo-awareness only: check the official sources.
    +--------------------------------------------+
    | ☑ Regulation                               |  themes, tick the
    |   ☑ UAS geographical zones (SIA)           |  layers to add;
    |   ☑ Drone restrictions (map)               |  hover a layer for
    |   ☐ Drone restrictions (objects)           |  its source and
    | ☐ Base maps                                |  licence
    |   …                                        |
    +--------------------------------------------+
    UAS zones: cycle of 2026-11-26, valid until 2026-12-23
    [Import the SIA dataset…]  [SIA download page]
    [☑☑] [☐☐] [☑↺]  [       Add to project       ]
    ▸ Offline                                   (gui/offline_box.py)

* the three icon buttons only change the ticks: every layer (**Select
  all**), none (**Select none**) or the default layers again (**Select
  the default layers**: those marked ``flight_prep`` in the catalogue, UAS
  zones, drone restriction map, ZICAD, Plan IGN, power lines, point
  structures; they head their theme on the page);
* **Add to project** adds the ticked layers to the *Télépilote FR* group
  of the project (gui/layer_loader.py); the ticks are remembered. The
  first time, the default layers are ticked;
* the UAS geographical zones come from a file the user downloads from the
  SIA (its shop cannot be used by a program reliably): **Import the SIA
  dataset…** reads the ZIP file, converts it (core/sia.py) and, if the
  project already shows the zones, switches that layer to the new file.
  The line above the buttons tells which cycle is imported and whether it
  is still in force.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QCoreApplication, Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from telepilote_fr.__about__ import __slug__
from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.core import sia
from telepilote_fr.gui import layer_loader, style
from telepilote_fr.gui.offline_box import OfflineBox
from telepilote_fr.toolbelt import preferences
from telepilote_fr.toolbelt.compat import qenum
from telepilote_fr.toolbelt.log_handler import (
    CRITICAL,
    INFO,
    SUCCESS,
    WARNING,
    PlgLogger,
)

#: Setting holding the ticked layers (comma-separated catalogue ids).
KEY_CHECKED = f"{__slug__}/layers/checked"

#: Page of the SIA shop where the UAS zones are downloaded.
SIA_DOWNLOAD_URL = (
    "https://www.sia.aviation-civile.gouv.fr/produits-numeriques-en-libre-"
    "disposition/donnees-zones-geographiques-uas.html"
)

#: Item data role holding the catalogue id of a layer row.
ID_ROLE = qenum(Qt, "ItemDataRole.UserRole")


def sia_folder() -> Path:
    """Folder of the imported UAS zones: ``<personal library>/sia``.

    Personal on purpose: the dataset changes every 28 days, and each user
    imports the cycle in force when preparing a flight.
    """
    return Path(preferences.personal_root()) / "sia"


class LayersPage(QWidget):
    """Choose layers of the catalogue and add them to the project."""

    def __init__(
        self,
        parent=None,
        project=None,
        factory=None,
        canvas=None,
        bridge=None,
        task_manager=None,
    ):
        """
        :param parent: parent widget.
        :param project: the project to add to (the current one by default).
        :param factory: layer factory passed to layer_loader.add_layers
            (the tests give their own, so that they never use the network).
        :param canvas: the map canvas, framed on metropolitan France (in
            Lambert-93) before layers are added to an empty project.
        :param bridge: QGIS's layer tree / canvas bridge
            (``iface.layerTreeCanvasBridge()``), whose own setup for the
            first layers is paused meanwhile (see layer_loader.add_layers).
        :param task_manager: task manager of the offline downloads (QGIS's
            by default; False in the tests, which run the task themselves).
        """
        super().__init__(parent)
        self._project = project
        self._factory = factory
        # Map canvas to frame on France when layers go into an empty
        # project (None: no framing, as in the tests without a canvas).
        self._canvas = canvas
        self._bridge = bridge
        self._task_manager = task_manager
        self._build_ui()
        self._load_checks()
        self.refresh_sia_status()

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        intro = style.help_label(
            self.tr(
                "Layers useful to prepare a flight in France. Tick them and "
                "click Add to project: they go into a Télépilote FR group. "
                "Hover a layer for its source and licence."
            )
        )
        warning = style.help_label(
            "⚠ "
            + self.tr(
                "For geo-awareness only: the official sources (AIP, NOTAM, "
                "orders) prevail, and the remote pilot remains responsible."
            )
        )

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(True)
        self._items: dict[str, QTreeWidgetItem] = {}
        tristate = qenum(Qt, "ItemFlag.ItemIsAutoTristate")
        checkable = qenum(Qt, "ItemFlag.ItemIsUserCheckable")
        unchecked = qenum(Qt, "CheckState.Unchecked")
        for _key, theme_title, sources in catalog.by_theme():
            theme = QTreeWidgetItem(
                [QCoreApplication.translate(catalog.CONTEXT, theme_title)]
            )
            theme.setFlags(theme.flags() | tristate | checkable)
            font = theme.font(0)
            font.setBold(True)
            theme.setFont(0, font)
            self.tree.addTopLevelItem(theme)
            for source in sources:
                item = QTreeWidgetItem([layer_loader.title_of(source)])
                item.setFlags(item.flags() | checkable)
                item.setCheckState(0, unchecked)
                item.setData(0, ID_ROLE, source.id)
                item.setToolTip(0, self._tooltip(source))
                theme.addChild(item)
                self._items[source.id] = item
            theme.setExpanded(True)

        self.sia_label = style.help_label("")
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
        sia_row = QHBoxLayout()
        sia_row.addWidget(self.import_button)
        sia_row.addWidget(self.download_button)

        # Three icon-only buttons (the plugin's own tick-box icons, see
        # gui/style.py), then the main button taking the rest of the row.
        self.select_all_button = self._icon_button("select_all", self.tr("Select all"))
        self.select_none_button = self._icon_button(
            "select_none", self.tr("Select none")
        )
        self.select_default_button = self._icon_button(
            "select_default", self.tr("Select the default layers")
        )
        self.add_button = QPushButton(self.tr("Add to project"))
        self.add_button.setDefault(True)
        buttons = QHBoxLayout()
        buttons.addWidget(self.select_all_button)
        buttons.addWidget(self.select_none_button)
        buttons.addWidget(self.select_default_button)
        buttons.addWidget(self.add_button, 1)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(warning)
        layout.addWidget(self.tree, 1)
        layout.addWidget(self.sia_label)
        layout.addLayout(sia_row)
        layout.addLayout(buttons)
        # Offline areas (gui/offline_box.py), folded by default.
        self.offline_box = OfflineBox(
            project=self._project, canvas=self._canvas, task_manager=self._task_manager
        )
        layout.addWidget(self.offline_box)

        self.add_button.clicked.connect(lambda: self.add_checked())
        self.select_all_button.clicked.connect(lambda: self.select_all())
        self.select_none_button.clicked.connect(lambda: self.select_none())
        self.select_default_button.clicked.connect(lambda: self.select_default())
        self.import_button.clicked.connect(lambda: self.import_sia())
        self.download_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(SIA_DOWNLOAD_URL))
        )
        self.tree.itemChanged.connect(lambda *_: self._save_checks())

    @staticmethod
    def _icon_button(role: str, text: str) -> QToolButton:
        """Icon-only tool button with the plugin icon ``role``; ``text`` is
        its tooltip and accessible name (read by screen readers, and shown
        if the icon is missing)."""
        button = QToolButton()
        button.setIcon(style.plugin_icon(role))
        button.setText(text)
        button.setToolTip(text)
        button.setAccessibleName(text)
        return button

    def _tooltip(self, source: catalog.LayerSource) -> str:
        """Description, producer and licence of a layer (plain text)."""
        lines = [
            QCoreApplication.translate(catalog.CONTEXT, source.description),
            self.tr("Source: {}").format(source.attribution),
            self.tr("Licence: {}").format(
                QCoreApplication.translate(catalog.CONTEXT, source.licence)
            ),
        ]
        if source.min_scale:
            # Thin space as thousands separator: "1:250 000".
            number = f"{source.min_scale:,}".replace(",", "\u202f")
            lines.append(self.tr("Drawn from 1:{}").format(number))
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Ticks
    # ------------------------------------------------------------------
    def checked_ids(self) -> list[str]:
        """Catalogue ids of the ticked layers, in catalogue order."""
        checked = qenum(Qt, "CheckState.Checked")
        return [
            layer_id
            for layer_id, item in self._items.items()
            if item.checkState(0) == checked
        ]

    def set_checked(self, ids) -> None:
        """Tick exactly the layers ``ids``."""
        wanted = set(ids)
        checked = qenum(Qt, "CheckState.Checked")
        unchecked = qenum(Qt, "CheckState.Unchecked")
        self.tree.blockSignals(True)
        for layer_id, item in self._items.items():
            item.setCheckState(0, checked if layer_id in wanted else unchecked)
        self.tree.blockSignals(False)
        self._save_checks()

    def _load_checks(self):
        settings = QgsSettings()
        # First use: the default layers (flight preparation set); afterwards, the user's
        # ticks, even none at all.
        if settings.contains(KEY_CHECKED):
            raw = settings.value(KEY_CHECKED, "", type=str)
            ids = raw.split(",") if raw else []
        else:
            ids = catalog.flight_prep_ids()
        self.set_checked([i for i in ids if i in catalog.BY_ID])

    def _save_checks(self):
        QgsSettings().setValue(KEY_CHECKED, ",".join(self.checked_ids()))

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def select_all(self) -> None:
        """Tick every layer of the catalogue (nothing is added yet)."""
        self.set_checked(list(self._items))

    def select_none(self) -> None:
        """Untick every layer (remembered: the page then starts empty)."""
        self.set_checked([])

    def select_default(self) -> None:
        """Tick the default layers again (the flight preparation set, the
        one ticked the first time), and only them."""
        self.set_checked(catalog.flight_prep_ids())

    def add_checked(self):
        """Add the ticked layers to the project and report.

        :return: the layer_loader.AddReport.
        """
        ids = self.checked_ids()
        if not ids:
            PlgLogger.log(self.tr("Tick at least one layer."), WARNING, push=True)
            return None
        QApplication.setOverrideCursor(qenum(Qt, "CursorShape.WaitCursor"))
        try:
            # An empty project is set to Lambert-93 and framed on France
            # before the layers are added (inside add_layers).
            report = layer_loader.add_layers(
                ids,
                self._project,
                sia_folder(),
                factory=self._factory,
                canvas=self._canvas,
                bridge=self._bridge,
            )
        finally:
            QApplication.restoreOverrideCursor()
        self._report(report)
        return report

    def _report(self, report):
        if report.added:
            PlgLogger.log(
                self.tr("Layers added: {}.").format(", ".join(report.added)),
                SUCCESS,
                push=True,
            )
        if report.present:
            PlgLogger.log(
                self.tr("Already in the project: {}.").format(
                    ", ".join(report.present)
                ),
                INFO,
            )
        for title, reason in report.failed:
            PlgLogger.log(
                self.tr("Could not add {}: {}").format(title, reason),
                WARNING,
                push=True,
            )
        if report.sia_missing:
            PlgLogger.log(
                self.tr(
                    "No UAS zones dataset imported yet: download it from the SIA "
                    "(free), then click Import the SIA dataset…"
                ),
                WARNING,
                push=True,
            )
        if report.sia_status == sia.OUTDATED:
            PlgLogger.log(self._outdated_message(), WARNING, push=True)

    def _outdated_message(self) -> str:
        return self.tr(
            "The imported UAS zones are outdated: download the dataset of the "
            "current cycle from the SIA and import it."
        )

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
        try:
            dataset = sia.read_dataset(Path(path))
            target, count, skipped = sia.write_geojson(dataset, sia_folder())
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
        best = sia.best_file(sia_folder())
        if best is not None and best[1] == target:
            layer_loader.replace_sia_source(self._project, target, dataset.effective)
        self.refresh_sia_status()
        return target

    def refresh_sia_status(self, today: date | None = None) -> str:
        """Show which UAS zones cycle is imported; return the status."""
        best = sia.best_file(sia_folder(), today)
        if best is None:
            self.sia_label.setText(self.tr("UAS zones of the SIA: none imported yet."))
            return ""
        effective, _path = best
        state = sia.status(effective, today)
        last_day = effective.toordinal() + sia.AIRAC_DAYS - 1
        last = date.fromordinal(last_day).isoformat()
        if state == sia.CURRENT:
            text = self.tr("UAS zones: cycle of {}, valid until {}.").format(
                effective.isoformat(), last
            )
        elif state == sia.FUTURE:
            text = self.tr("UAS zones: next cycle, in force from {}.").format(
                effective.isoformat()
            )
        else:
            text = "⚠ " + self.tr(
                "UAS zones: cycle of {} outdated since {}: import the current one."
            ).format(effective.isoformat(), last)
        self.sia_label.setText(text)
        return state
