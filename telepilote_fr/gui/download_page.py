# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Download* page of the panel: data to keep and to process.

Unlike the Offline page, which takes map layers into the field, this page
gets source data: the UAS geographical zones of the SIA, and the LiDAR HD
elevation models of an area (the point clouds and the RGE ALTI will follow).

Layout (narrow panel)::

    Data to keep and process, for your own work.          (help text)
    +- UAS geographical zones (SIA) -------------------+
    | UAS zones: cycle of 2026-11-26, valid until …     |
    | The SIA publishes them every 28 days (AIRAC) …    |
    | [Import the SIA dataset…]  [SIA download page]    |
    +---------------------------------------------------+
    +- Elevation models (IGN) -------------------------+
    | Area  [Drawn rectangle ▾] [Draw]                  |
    | Name  [Area 2026-12-12          ]                 |
    | ☑ Terrain (MNT) ☐ Surface (MNS) ☐ Height (MNH)    |
    | ☐ RGE ALTI 1 m  ☐ RGE ALTI 5 m                    |
    | 12 tiles of 1 km², about 190 MB at most.          |
    | ☑ Add to the project when done                    |
    | [               Download                ]         |
    +---------------------------------------------------+
    +- Downloads ---------------------------------------+
    | Pic Saint-Loup                                    |
    |   2026-12-12 · MNT, MNS · 12 tiles · 380 MB       |
    | [Add to project] [Open folder] [Delete]           |
    +---------------------------------------------------+

* the UAS geographical zones come from a file the user downloads from the
  SIA (its shop cannot be used by a program reliably): **Import the SIA
  dataset…** reads the ZIP file, converts it (core/sia.py) and, if the
  project already shows the zones, switches that layer to the new file.
  The line above the buttons tells which cycle is imported and whether it
  is still in force; the Layers page shows the same line, and is told of
  each import (``siaImported``);
* the LiDAR HD models of the area outlined on the map (gui/area_picker.py)
  are downloaded tile by tile in the background (gui/lidar_download.py),
  after an estimate compared with the thresholds of the settings, then
  assembled into one virtual raster per product, added to the project
  if asked. The tiles not published yet are reported.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsPointCloudLayer,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.core import lidar, sia
from telepilote_fr.gui import dialogs, layer_loader, sia_files, style
from telepilote_fr.gui.area_picker import AreaPicker
from telepilote_fr.gui.layer_styles import apply_labels, apply_style
from telepilote_fr.gui.lidar_download import LidarDownloadTask, LidarResult
from telepilote_fr.gui.list_view import PATH_ROLE, SUBTITLE_ROLE, setup_two_line_tree
from telepilote_fr.toolbelt import preferences
from telepilote_fr.toolbelt.log_handler import (
    CRITICAL,
    INFO,
    SUCCESS,
    WARNING,
    PlgLogger,
)


def downloads_group() -> str:
    """Group of the layer tree where downloaded models are added."""
    return QCoreApplication.translate(
        "DownloadPage", "Télépilote FR – elevation models"
    )


def product_title(product: str) -> str:
    """Name of a LiDAR HD product on the page and in the layer tree."""
    return {
        "mnt": QCoreApplication.translate("DownloadPage", "Terrain (MNT)"),
        "mns": QCoreApplication.translate("DownloadPage", "Surface (MNS)"),
        "mnh": QCoreApplication.translate("DownloadPage", "Height (MNH)"),
        lidar.POINT_CLOUD: QCoreApplication.translate(
            "DownloadPage", "Point cloud (LAZ)"
        ),
        lidar.RGE_ALTI: QCoreApplication.translate("DownloadPage", "RGE ALTI 1 m"),
        lidar.RGE_ALTI_5M: QCoreApplication.translate("DownloadPage", "RGE ALTI 5 m"),
        lidar.BD_TOPO: QCoreApplication.translate("DownloadPage", "BD TOPO"),
    }.get(product, product)


def megabytes(size: int) -> str:
    """``"190 MB"`` (decimal megabytes; "Mo" in French)."""
    number = f"{max(1, round(size / 1_000_000)):,}".replace(",", "\u202f")
    return QCoreApplication.translate("DownloadPage", "{} MB").format(number)


class DownloadPage(QWidget):
    """Get source data: the UAS zones of the SIA (more to come)."""

    #: A UAS zones dataset was imported (the Layers page shows the cycle).
    siaImported = pyqtSignal()  # noqa: N815 - Qt signal naming

    def __init__(self, parent=None, project=None, canvas=None, task_manager=None):
        """
        :param parent: parent widget.
        :param project: the project whose UAS zones layer follows a new
            import, and where the models are added (the current one by
            default).
        :param canvas: the map canvas (area drawn, map view, outline).
        :param task_manager: where the download task runs (QGIS's task
            manager by default; False: not started, the tests run it).
        """
        super().__init__(parent)
        self._project = project
        self._canvas = canvas
        self._tasks = task_manager
        self._task = None  # the running LidarDownloadTask (kept alive here)
        self.last_plan: lidar.Plan | None = None
        self._build_ui()
        self.refresh_sia_status()
        self.refresh_estimate()
        self.refresh_downloads()

    def project(self):
        return self._project or QgsProject.instance()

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

        # --- LiDAR HD ------------------------------------------------------
        lidar_box = QGroupBox(self.tr("Elevation models (IGN)"))
        lidar_box.setToolTip(
            self.tr(
                "Models of the LiDAR HD programme at 0.5 m, in tiles of 1 km² "
                "(Lambert-93): terrain (ground only), surface (with buildings "
                "and trees), height (surface minus terrain). Published "
                "progressively: some areas have no tiles yet. The RGE ALTI is "
                "the terrain model at 1 m covering all of France, no longer "
                "updated since 2024: for the areas without LiDAR HD."
            )
        )
        self.picker = AreaPicker(canvas=self._canvas, project=self._project)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(
            self.tr("LiDAR {}").format(date.today().isoformat())
        )
        self.product_checks: dict[str, QCheckBox] = {}
        # Two rows: the LiDAR HD models, then the RGE ALTI.
        products = QVBoxLayout()
        lidar_row = QHBoxLayout()
        alti_row = QHBoxLayout()
        products.addLayout(lidar_row)
        products.addLayout(alti_row)
        for product in lidar.ALL_PRODUCTS:
            check = QCheckBox(product_title(product))
            check.setChecked(product == "mnt")
            self.product_checks[product] = check
            if product in lidar.PRODUCTS:
                lidar_row.addWidget(check)
            else:
                alti_row.addWidget(check)
        alti_row.addStretch(1)
        self.product_checks[lidar.POINT_CLOUD].setToolTip(
            self.tr(
                "The classified LiDAR HD point cloud (COPC LAZ): 500 MB to 2 GB "
                "per km², counted 1 GB in the estimate. For small areas."
            )
        )
        self.product_checks[lidar.RGE_ALTI].setToolTip(
            self.tr(
                "Terrain model at 1 m of the whole of France, about 4 MB per km²; "
                "no longer updated since 2024"
            )
        )
        self.product_checks[lidar.BD_TOPO].setToolTip(
            self.tr(
                "The BD TOPO layers of the catalogue for the area (buildings, "
                "power lines, structures, aerodromes and runways, residential "
                "and activity areas), in one GeoPackage, added with their styles"
            )
        )
        self.product_checks[lidar.RGE_ALTI_5M].setToolTip(
            self.tr(
                "The RGE ALTI resampled at 5 m by the service, about 0.16 MB per "
                "km²: for large areas"
            )
        )
        self.add_check = QCheckBox(self.tr("Add to the project when done"))
        self.add_check.setChecked(True)
        self.estimate_label = style.help_label("")
        self.download_lidar_button = QPushButton(self.tr("Download"))
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.cancel_button = QPushButton(self.tr("Cancel the download"))
        self.cancel_button.setToolTip(
            self.tr("Stop the download: the files already downloaded are removed")
        )
        progress_row = QHBoxLayout()
        progress_row.addWidget(self.progress_bar, 1)
        progress_row.addWidget(self.cancel_button)
        self.progress_bar.setVisible(False)
        self.cancel_button.setVisible(False)
        form = QFormLayout()
        form.addRow(self.tr("Area"), self.picker)
        form.addRow(self.tr("Name"), self.name_edit)
        lidar_layout = QVBoxLayout(lidar_box)
        lidar_layout.addLayout(form)
        lidar_layout.addLayout(products)
        lidar_layout.addWidget(self.estimate_label)
        lidar_layout.addWidget(self.add_check)
        lidar_layout.addWidget(self.download_lidar_button)
        lidar_layout.addLayout(progress_row)

        # --- Downloads -----------------------------------------------------
        list_box = QGroupBox(self.tr("Downloads"))
        self.downloads_tree = QTreeWidget()
        self.downloads_tree.setColumnCount(1)
        setup_two_line_tree(self.downloads_tree)
        self.empty_label = style.help_label(self.tr("Nothing downloaded yet."))
        self.add_button = QPushButton(self.tr("Add to project"))
        self.add_button.setToolTip(self.tr("Add the models of this download"))
        self.folder_button = QPushButton(self.tr("Open folder"))
        self.folder_button.setToolTip(self.tr("Show the files of this download"))
        self.delete_button = QPushButton(self.tr("Delete"))
        self.delete_button.setToolTip(self.tr("Delete the files of this download"))
        list_buttons = QHBoxLayout()
        list_buttons.addWidget(self.add_button)
        list_buttons.addWidget(self.folder_button)
        list_buttons.addWidget(self.delete_button)
        list_layout = QVBoxLayout(list_box)
        list_layout.addWidget(self.empty_label)
        list_layout.addWidget(self.downloads_tree, 1)
        list_layout.addLayout(list_buttons)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(sia_box)
        layout.addWidget(lidar_box)
        layout.addWidget(list_box, 1)

        self.picker.changed.connect(self.refresh_estimate)
        for check in self.product_checks.values():
            check.toggled.connect(lambda *_: self.refresh_estimate())
        self.download_lidar_button.clicked.connect(lambda: self.download_lidar())
        self.cancel_button.clicked.connect(lambda: self.cancel_download())
        self.add_button.clicked.connect(lambda: self.add_to_project())
        self.folder_button.clicked.connect(lambda: self.open_folder())
        self.delete_button.clicked.connect(lambda: self.delete_download())
        self.downloads_tree.itemSelectionChanged.connect(self._update_buttons)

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

    # ------------------------------------------------------------------
    # LiDAR HD: estimate and download
    # ------------------------------------------------------------------
    def products(self) -> list[str]:
        return [p for p, check in self.product_checks.items() if check.isChecked()]

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self.picker.set_outline_visible(True)
        self.refresh_estimate()

    def hideEvent(self, event):  # noqa: N802 - Qt override
        super().hideEvent(event)
        self.picker.set_outline_visible(False)

    def refresh_estimate(self, *_args) -> lidar.Plan | None:
        """Estimate the download of the area and show it."""
        self.last_plan = None
        box = self.picker.box_l93()
        running = self._task is not None
        if box is None:
            self.estimate_label.setText(self.tr("Choose the area on the map."))
            self.download_lidar_button.setEnabled(False)
            return None
        estimate = lidar.plan(box, self.products())
        warn, limit = preferences.download_thresholds()
        status = estimate.status(warn, limit)
        if status == lidar.PLAN_EMPTY:
            text = self.tr("Tick at least one model.")
        else:
            text = self.tr(
                "{} tiles of 1 km², {} files, about {} at most (some tiles may "
                "not be published yet)."
            ).format(estimate.tiles, estimate.files, megabytes(estimate.bytes))
            if status == lidar.PLAN_TOO_BIG:
                text = (
                    "⚠ "
                    + text
                    + " "
                    + self.tr(
                        "Above the limit of {} set in the settings: choose a "
                        "smaller area or fewer models."
                    ).format(megabytes(limit))
                )
        self.estimate_label.setText(text)
        self.download_lidar_button.setEnabled(
            not running and status in (lidar.PLAN_OK, lidar.PLAN_WARN)
        )
        self.last_plan = estimate
        return estimate

    def download_name(self) -> str:
        return self.name_edit.text().strip() or self.name_edit.placeholderText()

    def download_lidar(self, confirm=None):
        """Check the estimate and start the download task.

        :param confirm: ``confirm(text) -> bool`` asked above the warning
            threshold (a Yes/No box by default; the tests give their own).
        :return: the task, or None if nothing was started.
        """
        if self._task is not None:
            return None
        estimate = self.refresh_estimate()
        box = self.picker.box_l93()
        if estimate is None or box is None:
            return None
        warn, limit = preferences.download_thresholds()
        status = estimate.status(warn, limit)
        if status not in (lidar.PLAN_OK, lidar.PLAN_WARN):
            return None
        if status == lidar.PLAN_WARN:
            text = self.tr("About {} to download at most. Continue?").format(
                megabytes(estimate.bytes)
            )
            ask = confirm or (
                lambda t: dialogs.ask_yes_no(self, self.tr("LiDAR HD"), t)
            )
            if not ask(text):
                return None
        name = self.download_name()
        folder = lidar.new_download_folder(preferences.personal_root(), name)
        task = LidarDownloadTask(
            name,
            folder,
            box,
            estimate.products,
            on_done=self._download_done,
            transform_context=self.project().transformContext(),
        )
        self._task = task
        # Bound method of this widget: delivered in the main thread.
        task.progressChanged.connect(self._show_progress)
        self._set_downloading(True)
        self.estimate_label.setText(self.tr("Downloading {}…").format(name))
        if self._tasks is not False:  # False: the caller runs the task (tests)
            (self._tasks or QgsApplication.taskManager()).addTask(task)
        return task

    def _set_downloading(self, running: bool) -> None:
        self.download_lidar_button.setVisible(not running)
        self.progress_bar.setVisible(running)
        self.cancel_button.setVisible(running)
        self.cancel_button.setEnabled(running)
        self.progress_bar.setValue(0)
        for widget in (self.picker, self.name_edit, *self.product_checks.values()):
            widget.setEnabled(not running)

    def _show_progress(self, value: float) -> None:
        self.progress_bar.setValue(int(value))

    def cancel_download(self) -> None:
        """Stop the running download (its files are removed when it ends)."""
        if self._task is None:
            return
        self.cancel_button.setEnabled(False)
        self.estimate_label.setText(self.tr("Cancelling the download…"))
        self._task.cancel()

    def _download_done(self, result: LidarResult) -> None:
        self._task = None
        self._set_downloading(False)
        record = result.download
        if result.cancelled:
            PlgLogger.log(self.tr("LiDAR HD download cancelled."), INFO, push=True)
        elif result.index_failed:
            PlgLogger.log(
                self.tr("The LiDAR HD tile index could not be read: try again later."),
                WARNING,
                push=True,
            )
        elif record is None:
            PlgLogger.log(
                self.tr(
                    "No LiDAR HD tile downloaded: the area may not be published yet."
                ),
                WARNING,
                push=True,
            )
        else:
            count = sum(len(files) for files in record.files.values())
            PlgLogger.log(
                self.tr("LiDAR HD {} ready: {} files.").format(record.name, count),
                SUCCESS,
                push=True,
            )
            if record.missing:
                PlgLogger.log(
                    self.tr("{} tiles of the area are not published yet: {}.").format(
                        len(record.missing), ", ".join(record.missing[:10])
                    ),
                    WARNING,
                    push=True,
                )
            if self.add_check.isChecked():
                self.add_to_project(record)
        for name, reason in result.failed:
            PlgLogger.log(
                self.tr("Not downloaded: {} ({}).").format(name, reason), WARNING
            )
        self.refresh_downloads(record.folder if record else None)
        self.refresh_estimate()

    def shutdown(self) -> None:
        """The plugin is unloaded: cancel a running download and forget it,
        remove the outline and the drawing tool from the map."""
        self.picker.shutdown()
        task, self._task = self._task, None
        if task is not None:
            task._on_done = None
            task.cancel()

    # ------------------------------------------------------------------
    # Downloads
    # ------------------------------------------------------------------
    def refresh_downloads(self, select=None) -> None:
        """List the downloads (newest first)."""
        current = select or self.selected_folder()
        self.downloads_tree.clear()
        for record in lidar.downloads(preferences.personal_root()):
            count = sum(len(files) for files in record.files.values())
            details = [
                record.created[:10],
                ", ".join(
                    product_title(p) for p in lidar.ALL_PRODUCTS if p in record.files
                ),
                self.tr("{} files").format(count),
                megabytes(lidar.download_size(record)),
            ]
            item = QTreeWidgetItem([record.name])
            item.setData(0, PATH_ROLE, str(record.folder))
            item.setData(0, SUBTITLE_ROLE, " · ".join(details))
            if record.missing:
                item.setToolTip(
                    0,
                    self.tr("Tiles not published yet: {}").format(
                        ", ".join(record.missing)
                    ),
                )
            self.downloads_tree.addTopLevelItem(item)
            if current and str(record.folder) == str(current):
                self.downloads_tree.setCurrentItem(item)
        if (
            self.downloads_tree.currentItem() is None
            and self.downloads_tree.topLevelItemCount()
        ):
            self.downloads_tree.setCurrentItem(self.downloads_tree.topLevelItem(0))
        empty = self.downloads_tree.topLevelItemCount() == 0
        self.empty_label.setVisible(empty)
        self.downloads_tree.setVisible(not empty)
        self._update_buttons()

    def selected_folder(self) -> str | None:
        item = self.downloads_tree.currentItem()
        return item.data(0, PATH_ROLE) if item is not None else None

    def selected_download(self) -> lidar.Download | None:
        folder = self.selected_folder()
        return lidar.read_download(Path(folder)) if folder else None

    def _update_buttons(self) -> None:
        selected = self.selected_folder() is not None
        for button in (self.add_button, self.folder_button, self.delete_button):
            button.setEnabled(selected)

    def add_to_project(self, record: lidar.Download | None = None) -> list:
        """Add the models of ``record`` (the selected download by default)
        to the project: one layer per product, its virtual raster, in a
        group of the layer tree."""
        record = record or self.selected_download()
        if record is None:
            return []
        project = self.project()
        root = project.layerTreeRoot()
        name = downloads_group()
        group = root.findGroup(name) or root.insertGroup(0, name)
        added = []
        # Point clouds: one layer per tile (COPC files are read directly).
        for relative in record.files.get(lidar.POINT_CLOUD, []):
            path = record.path(relative)
            if not path.is_file():
                continue
            name = f"{product_title(lidar.POINT_CLOUD)} – {path.stem.split('.')[0]}"
            layer = QgsPointCloudLayer(str(path), name, "copc")
            if not layer.isValid():
                continue
            project.addMapLayer(layer, False)
            group.addLayer(layer)
            added.append(layer)
        # BD TOPO: one layer per table of the GeoPackage, styled as the
        # catalogue layer, in the order of the catalogue.
        if record.files.get(lidar.BD_TOPO):
            gpkg = record.path(lidar.BD_TOPO_FILE)
            for layer_id in lidar.BD_TOPO_IDS:
                source = catalog.BY_ID[layer_id]
                layer = QgsVectorLayer(
                    f"{gpkg}|layername={layer_id}",
                    f"{layer_loader.title_of(source)} – {record.name}",
                    "ogr",
                )
                if not layer.isValid():
                    continue
                apply_style(layer, source.vector_style)
                if source.label_field:
                    apply_labels(layer, source.label_field, source.vector_style)
                project.addMapLayer(layer, False)
                group.addLayer(layer)
                added.append(layer)
        for product in lidar.ALL_PRODUCTS:
            vrt = record.vrts.get(product)
            if not vrt or not record.path(vrt).is_file():
                continue
            name = f"{product_title(product)} – {record.name}"
            layer = QgsRasterLayer(str(record.path(vrt)), name, "gdal")
            if not layer.isValid():
                continue
            project.addMapLayer(layer, False)
            group.addLayer(layer)
            added.append(layer)
        if added:
            PlgLogger.log(
                self.tr("Added to the project: {}.").format(
                    ", ".join(layer.name() for layer in added)
                ),
                SUCCESS,
            )
        return added

    def open_folder(self) -> None:
        folder = self.selected_folder()
        if folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def delete_download(self, confirm=None) -> bool:
        """Delete the selected download, after confirmation."""
        record = self.selected_download()
        if record is None:
            return False
        text = self.tr("Delete the download {} and its files ({})?").format(
            record.name, megabytes(lidar.download_size(record))
        )
        ask = confirm or (lambda t: dialogs.ask_yes_no(self, self.tr("LiDAR HD"), t))
        if not ask(text):
            return False
        deleted = lidar.delete_download(preferences.personal_root(), record)
        if not deleted:
            PlgLogger.log(
                self.tr("Could not delete the download {}.").format(record.name),
                WARNING,
                push=True,
            )
        self.refresh_downloads()
        return deleted
