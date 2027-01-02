# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Layers* tab of the panel: the layers useful to prepare a flight.

Layout (narrow panel)::

    Layers useful to prepare a flight in France…        (help text)
    ⚠ For geo-awareness only: check the official sources.
    [ Filter…                                    ]
    +--------------------------------------------+
    | ☑ Regulation                               |  themes, tick the
    |   ☑ UAS geographical zones (SIA)         ⓘ |  layers to add;
    |   ☑ Drone restrictions (map)             ⓘ |  hover a layer for
    |   ☐ Drone restrictions (objects)         ⓘ |  its source and
    | ☐ Base maps                                |  licence, click ⓘ
    |   …                                        |  for its page
    +--------------------------------------------+
    UAS zones: cycle of 2026-11-26, valid until 2026-12-23  [Import…] [🌐]
    [☑☑] [☐☐] [☑↺]  [       Add to project       ]

* **Filter** shows the layers whose name, theme or description holds the
  words typed (case and accents ignored), the themes unfolded; the hidden
  layers keep their ticks, which the buttons and the themes then leave alone;
* the three icon buttons only change the ticks: every layer (**Select
  all**), none (**Select none**) or the default layers again (**Select
  the default layers**: those marked ``flight_prep`` in the catalogue, UAS
  zones, drone restriction map, ZICAD, Plan IGN, power lines, point
  structures; they head their theme on the page);
* **Add to project** adds the ticked layers to the *Télépilote FR* group
  of the project (gui/layer_loader.py); the ticks are remembered. The
  first time, the default layers are ticked;
* the info icon of a layer opens the page of its source (the same page as
  the icon added next to the layer in the QGIS layer tree, see
  gui/source_indicators.py);
* the UAS geographical zones come from a file the user downloads from the
  SIA (its shop cannot be used by a program reliably): the line above the
  buttons tells which cycle is imported and whether it is still in force,
  **Import…** reads the ZIP file (gui/sia_files.py: converted to GeoJSON,
  and the layer of the project switched to it), and the globe button
  opens the download page of the SIA.
"""

from __future__ import annotations

import unicodedata
from datetime import date
from pathlib import Path

from qgis.core import QgsApplication, QgsProject, QgsSettings
from qgis.PyQt.QtCore import QCoreApplication, Qt, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.__about__ import __slug__
from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import sia
from Telepilot_FR.core.exclusion import metric_crs
from Telepilot_FR.gui import (
    layer_loader,
    layer_tree,
    sia_files,
    source_indicators,
    style,
)
from Telepilot_FR.toolbelt.compat import qenum
from Telepilot_FR.toolbelt.log_handler import (
    INFO,
    SUCCESS,
    WARNING,
    PlgLogger,
)

#: Setting holding the ticked layers (comma-separated catalogue ids).
KEY_CHECKED = f"{__slug__}/layers/checked"

#: Item data role holding the catalogue id of a layer row.
ID_ROLE = qenum(Qt, "ItemDataRole.UserRole")

#: Column of the info icon (the layer names are in column 0).
INFO_COLUMN = 1

#: Kept here too: the imported UAS zones (gui/sia_files.py).
sia_folder = sia_files.sia_folder


def _plain(text: str) -> str:
    """``text`` without case nor accents, for the filter: "foret" finds
    "Forêt"."""
    split = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in split if not unicodedata.combining(c))


class LayersPage(QWidget):
    """Choose layers of the catalogue and add them to the project."""

    #: A UAS zones dataset was imported.
    siaImported = pyqtSignal()  # noqa: N815 - Qt signal naming

    def __init__(
        self,
        parent=None,
        project=None,
        factory=None,
        canvas=None,
        bridge=None,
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
        """
        super().__init__(parent)
        self._project = project
        self._factory = factory
        # Map canvas to frame on France when layers go into an empty
        # project (None: no framing, as in the tests without a canvas).
        self._canvas = canvas
        self._bridge = bridge
        self._build_ui()
        self._load_checks()
        self.refresh_sia_status()

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        # Short texts on the page, the details in tooltips: in the narrow
        # panel, the catalogue is what needs the room.
        intro = style.intro_label(self.tr("Tick the layers, then Add to project."))
        intro.setToolTip(
            self.tr(
                "Layers useful to prepare a flight in France. They go into the "
                "Télépilote FR groups of the project. Hover a layer for its "
                "source and licence; click its info icon for the page of the "
                "source."
            )
        )
        # The warning stays visible: it is a matter of safety.
        warning = style.IntroLabel(
            "⚠ " + self.tr("For geo-awareness only: the official sources prevail.")
        )
        warning.setToolTip(
            self.tr(
                "For geo-awareness only: the official sources (AIP, NOTAM, "
                "orders) prevail, and the remote pilot remains responsible."
            )
        )

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(self.tr("Filter…"))
        self.filter_edit.setClearButtonEnabled(True)
        #: The themes unfolded by the user, while the filter unfolds them all.
        self._unfolded: list[QTreeWidgetItem] | None = None

        self.tree = QTreeWidget()
        # Two columns: the layer, then its info icon (narrow).
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(True)
        self._items: dict[str, QTreeWidgetItem] = {}
        self._themes: list[tuple[QTreeWidgetItem, str]] = []
        tristate = qenum(Qt, "ItemFlag.ItemIsAutoTristate")
        checkable = qenum(Qt, "ItemFlag.ItemIsUserCheckable")
        unchecked = qenum(Qt, "CheckState.Unchecked")
        info_icon = QgsApplication.getThemeIcon(source_indicators.ICON)
        for key, theme_title, sources in catalog.by_theme():
            title = QCoreApplication.translate(catalog.CONTEXT, theme_title)
            theme = QTreeWidgetItem([title])
            theme.setIcon(0, style.layer_theme_icon(key))
            self._themes.append((theme, title))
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
                item.setToolTip(0, self.describe(source))
                if catalog.info_url(source):
                    item.setIcon(INFO_COLUMN, info_icon)
                    item.setToolTip(
                        INFO_COLUMN, source_indicators.source_tooltip(source)
                    )
                theme.addChild(item)
                self._items[source.id] = item
            # Folded: the themes hold on one screen, and each one tells how
            # many of its layers are ticked.
            theme.setExpanded(False)
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, qenum(QHeaderView, "ResizeMode.Stretch"))
        header.setSectionResizeMode(
            INFO_COLUMN, qenum(QHeaderView, "ResizeMode.ResizeToContents")
        )

        # The cycle of the UAS zones stays in sight here, and is imported
        # here: downloaded from the SIA by the user, then imported.
        self.sia_label = style.help_label("")
        self.sia_label.setToolTip(
            self.tr(
                "The SIA publishes the UAS geographical zones every 28 days "
                "(AIRAC cycle): download the ZIP file from its page (free), "
                "then import it."
            )
        )
        self.sia_import_button = QPushButton(self.tr("Import…"))
        self.sia_import_button.setToolTip(
            self.tr(
                "Read the ZIP file of the UAS geographical zones downloaded from "
                "the SIA"
            )
        )
        self.sia_page_button = style.tool_button(
            "web",
            self.tr("Open the page of the SIA where the dataset is downloaded (free)"),
        )
        sia_row = QHBoxLayout()
        sia_row.addWidget(self.sia_label, 1)
        sia_row.addWidget(self.sia_import_button)
        sia_row.addWidget(self.sia_page_button)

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
        self.tidy_button = QPushButton(self.tr("Tidy up"))
        self.tidy_button.setToolTip(
            self.tr(
                "Put the layers of Télépilote FR of this project back in order: the "
                "flight on top, then the data, and what covers the map at the "
                "bottom. Your own layers do not move."
            )
        )
        buttons.addWidget(self.tidy_button)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(warning)
        layout.addWidget(self.filter_edit)
        layout.addWidget(self.tree, 1)
        layout.addLayout(sia_row)
        layout.addLayout(buttons)

        self.add_button.clicked.connect(lambda: self.add_checked())
        self.tidy_button.clicked.connect(lambda: self.tidy())
        self.select_all_button.clicked.connect(lambda: self.select_all())
        self.select_none_button.clicked.connect(lambda: self.select_none())
        self.select_default_button.clicked.connect(lambda: self.select_default())
        self.sia_import_button.clicked.connect(lambda: self.import_sia())
        self.sia_page_button.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(sia_files.SIA_DOWNLOAD_URL))
        )
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.itemChanged.connect(lambda *_: self._save_checks())
        self.filter_edit.textChanged.connect(lambda text: self.apply_filter(text))

    def import_sia(self, path: str | None = None):
        """Import a UAS zones dataset (ZIP or JSON file of the SIA).

        :param path: file to import without asking (tests).
        :return: the GeoJSON file written, or ``None``.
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
        target = sia_files.import_dataset(Path(path), self._project)
        if target is not None:
            self.refresh_sia_status()
            self.siaImported.emit()
        return target

    def _on_item_clicked(self, item, column: int) -> None:
        """A click on the info icon opens the page of the source."""
        if column != INFO_COLUMN:
            return
        self.open_source_page(item.data(0, ID_ROLE))

    @staticmethod
    def open_source_page(layer_id) -> bool:
        """Open the page of the source of the layer ``layer_id``."""
        source = catalog.BY_ID.get(str(layer_id)) if layer_id else None
        url = catalog.info_url(source) if source else ""
        return bool(url) and source_indicators.open_url(url)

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

    def describe(self, source: catalog.LayerSource) -> str:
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

    def apply_filter(self, text: str) -> None:
        """Show the layers holding every word of ``text``."""
        words = _plain(text).split()
        if words and self._unfolded is None:
            self._unfolded = [t for t, _ in self._themes if t.isExpanded()]
        checkable = qenum(Qt, "ItemFlag.ItemIsUserCheckable")
        blocked = self.tree.blockSignals(True)
        for theme, title in self._themes:
            shown = 0
            for index in range(theme.childCount()):
                item = theme.child(index)
                source = catalog.BY_ID[item.data(0, ID_ROLE)]
                described = QCoreApplication.translate(
                    catalog.CONTEXT, source.description
                )
                held = _plain(f"{title} {item.text(0)} {described}")
                hidden = not all(word in held for word in words)
                item.setHidden(hidden)
                shown += not hidden
            theme.setHidden(not shown)
            # A click on the box of a theme ticks all its layers: not those
            # out of sight.
            whole = shown == theme.childCount()
            flags = theme.flags()
            theme.setFlags(flags | checkable if whole else flags & ~checkable)
            if words:
                theme.setExpanded(True)
            elif self._unfolded is not None:
                theme.setExpanded(theme in self._unfolded)
        self.tree.blockSignals(blocked)
        if not words:
            self._unfolded = None

    def _shown_ids(self) -> set[str]:
        """The layers the filter leaves in sight (all without a filter)."""
        return {key for key, item in self._items.items() if not item.isHidden()}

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
        self._show_counts()

    def _show_counts(self) -> None:
        """How many layers of each theme are ticked: ``Relief (2/5)``."""
        checked = qenum(Qt, "CheckState.Checked")
        blocked = self.tree.blockSignals(True)
        for theme, title in self._themes:
            total = theme.childCount()
            ticked = sum(theme.child(i).checkState(0) == checked for i in range(total))
            theme.setText(0, f"{title} ({ticked}/{total})")
        self.tree.blockSignals(blocked)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def select_all(self) -> None:
        """Tick every layer in sight (nothing is added yet)."""
        self.set_checked(self._shown_ids() | set(self.checked_ids()))

    def select_none(self) -> None:
        """Untick every layer in sight (remembered: without a filter, the page
        then starts empty)."""
        self.set_checked(set(self.checked_ids()) - self._shown_ids())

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
        return self.add(ids)

    def open_map(self, lon: float, lat: float) -> bool:
        """Before the map goes to a place: give a project without any layer
        the default base map (see catalog.default_base_map), or there would be
        nothing to see there, and no map at all on the home page of QGIS.

        A project with a layer is left as it is: its map is the user's.

        :return: True when the base map was added.
        """
        if (self._project or QgsProject.instance()).mapLayers():
            return False
        base_map = catalog.default_base_map(self.checked_ids())
        report = self.add([base_map], crs_id=metric_crs(lon, lat))
        if report.added and self._bridge is not None:
            # At once, not a moment later as the bridge does by itself: on the
            # home page of QGIS the map is hidden and tiny until it has a layer,
            # and the scale given next would be wrong once it has its real size.
            self._bridge.setCanvasLayers()
        return bool(report.added)

    def add(self, ids, crs_id: str = layer_loader.FRANCE_CRS):
        """Add these layers of the catalogue to the project and report,
        whatever is ticked here.

        :param crs_id: the CRS of an empty project (see add_layers).
        :return: the layer_loader.AddReport.
        """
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
                crs_id=crs_id,
            )
        finally:
            QApplication.restoreOverrideCursor()
        self._report(report)
        return report

    def tidy(self) -> bool:
        """Put the layers of the plugin back in order in the project."""
        moved = layer_tree.tidy(self._project or QgsProject.instance())
        PlgLogger.log(
            self.tr("The layers of Télépilote FR are back in order.")
            if moved
            else self.tr("The layers of Télépilote FR are already in order."),
            SUCCESS if moved else INFO,
            push=True,
        )
        return moved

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
                    "(free), then import it with Import… under the layers."
                ),
                WARNING,
                push=True,
            )
        if report.sia_status == sia.OUTDATED:
            PlgLogger.log(self._outdated_message(), WARNING, push=True)

    def _outdated_message(self) -> str:
        return self.tr(
            "The imported UAS zones are outdated: download the dataset of the "
            "current cycle from the SIA and import it with Import… under the "
            "layers."
        )

    def refresh_sia_status(self, today: date | None = None) -> str:
        """Show which UAS zones cycle is imported; return the status."""
        text, state = sia_files.status_text(today)
        self.sia_label.setText(text)
        return state
