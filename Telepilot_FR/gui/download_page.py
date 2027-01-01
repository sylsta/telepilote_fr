# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Data to keep* page of the Mission tab (Field section): data to keep and
to process.

Unlike the offline section, which takes map layers into the field, this one
gets source data of an area: the LiDAR HD elevation models and point
clouds, the RGE ALTI and the BD TOPO. (The UAS geographical zones of the
SIA are imported on the Layers tab.)

Layout (narrow panel)::

    Data to keep and process, for your own work.          (help text)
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

* the LiDAR HD models of the area outlined on the map (gui/area_picker.py)
  are downloaded tile by tile in the background (gui/lidar_download.py),
  after an estimate compared with the thresholds of the settings, then
  assembled into one virtual raster per product, added to the project
  if asked. The tiles not published yet are reported.

A download named as an earlier one, over ground that it shares, completes it
(core.lidar.download_to_complete): only the missing files are asked.
"""

from __future__ import annotations

import os
import re
from datetime import date
from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsCoordinateTransform,
    QgsCsException,
    QgsPointCloudLayer,
    QgsProject,
    QgsRasterLayer,
    QgsRectangle,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication, Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGridLayout,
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

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import lidar, terrain_models
from Telepilot_FR.gui import dialogs, layer_loader, layer_tree, messages, style
from Telepilot_FR.gui.area_picker import AreaPicker, PlaceName
from Telepilot_FR.gui.layer_styles import apply_labels, apply_style
from Telepilot_FR.gui.lidar_download import LidarDownloadTask, LidarResult
from Telepilot_FR.gui.list_view import PATH_ROLE, SUBTITLE_ROLE, setup_two_line_tree
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum
from Telepilot_FR.toolbelt.log_handler import (
    INFO,
    SUCCESS,
    WARNING,
    PlgLogger,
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


def _key(source: str) -> str:
    """A layer source to compare: its file written one way, then the rest."""
    path, separator, rest = source.partition("|")
    return os.path.normcase(os.path.normpath(path)) + separator + rest


class DownloadPage(QWidget):
    """Get source data of an area (elevation models, BD TOPO)."""

    def __init__(
        self, parent=None, project=None, canvas=None, task_manager=None, picker=None
    ):
        """
        :param parent: parent widget.
        :param project: the project where the models are added (the
            current one by default).
        :param canvas: the map canvas (area drawn, map view, outline).
        :param task_manager: where the download task runs (QGIS's task
            manager by default; False: not started, the tests run it).
        :param picker: the shared :class:`AreaPicker` of the Mission tab
            (it shows the area and its outline); None: the page makes and
            shows its own.
        """
        super().__init__(parent)
        self._project = project
        self._canvas = canvas
        self._tasks = task_manager
        self._own_picker = picker is None
        self._shared_picker = picker
        self._task = None  # the running LidarDownloadTask (kept alive here)
        self._asked_by = None  # another plugin waiting for it (on_done)
        self.last_plan: lidar.Plan | None = None
        #: The download that the next one completes, or None.
        self.completing: lidar.Download | None = None
        self._build_ui()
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
                "The map layers for the field are in Offline layers."
            )
        )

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
        self.picker = self._shared_picker or AreaPicker(
            canvas=self._canvas, project=self._project
        )
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(
            self.tr("LiDAR {}").format(date.today().isoformat())
        )
        self.place_name = PlaceName(self.name_edit, self.picker)
        self.product_checks: dict[str, QCheckBox] = {}
        # Two columns: a single row would widen the whole panel.
        products = QGridLayout()
        for index, product in enumerate(lidar.ALL_PRODUCTS):
            check = QCheckBox(product_title(product))
            check.setChecked(product == "mnt")
            self.product_checks[product] = check
            products.addWidget(check, index // 2, index % 2)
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
        # It quotes the name of a download: shown as typed, never as HTML.
        self.estimate_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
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
        if self._own_picker:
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
        layout.addWidget(lidar_box)
        layout.addWidget(list_box, 1)

        self.picker.changed.connect(self.refresh_estimate)
        self.name_edit.textChanged.connect(lambda *_: self.refresh_estimate())
        for check in self.product_checks.values():
            check.toggled.connect(lambda *_: self.refresh_estimate())
        self.download_lidar_button.clicked.connect(lambda: self.download_lidar())
        self.cancel_button.clicked.connect(lambda: self.cancel_download())
        self.add_button.clicked.connect(lambda: self.add_to_project())
        self.folder_button.clicked.connect(lambda: self.open_folder())
        self.delete_button.clicked.connect(lambda: self.delete_download())
        self.downloads_tree.itemSelectionChanged.connect(self._update_buttons)

    # ------------------------------------------------------------------
    # LiDAR HD: estimate and download
    # ------------------------------------------------------------------
    def products(self) -> list[str]:
        return [p for p, check in self.product_checks.items() if check.isChecked()]

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        if self._own_picker:  # a shared one is outlined by the Mission tab
            self.picker.set_outline_visible(True)
        self.refresh_estimate()

    def hideEvent(self, event):  # noqa: N802 - Qt override
        super().hideEvent(event)
        if self._own_picker:
            self.picker.set_outline_visible(False)

    def refresh_estimate(self, *_args) -> lidar.Plan | None:
        """Estimate the download of the area and show it."""
        self.last_plan = None
        self.completing = None
        box = self.picker.box_l93(0)
        running = self._task is not None
        if box is None:
            self.estimate_label.setText(self.tr("Choose the area on the map."))
            self.download_lidar_button.setEnabled(False)
            return None
        self.completing = lidar.download_to_complete(
            lidar.downloads(preferences.personal_root()), self.download_name(), box
        )
        estimate = lidar.plan(box, self.products(), self.completing)
        warn, limit = preferences.download_thresholds()
        status = estimate.status(warn, limit)
        if not estimate.products:
            text = self.tr("Tick at least one model.")
        elif status == lidar.PLAN_EMPTY:
            text = self.tr(
                "Everything ticked is already in the download “{}”: nothing to "
                "download."
            ).format(self.completing.name)
        else:
            if self.completing is None:
                text = messages.counted(
                    self.tr(
                        "{} tile[|s] of 1 km², {} file[|s], about {} at most (some "
                        "tiles may not be published yet)."
                    ),
                    estimate.tiles,
                    estimate.files,
                    megabytes(estimate.bytes),
                )
            else:
                text = messages.counted(
                    self.tr(
                        "Completes the download “{}”: {} file[|s] missing, about {} "
                        "at most."
                    ),
                    self.completing.name,
                    estimate.files,
                    megabytes(estimate.bytes),
                )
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
        box = self.picker.box_l93(0)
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
        return self._start(self.download_name(), box, estimate.products)

    def download_terrain(self, name: str, box_l93, on_done) -> bool:
        """Download the ground models of a Lambert-93 box for another plugin
        (``api.download_terrain``), without its layers added to the project.

        :param on_done: ``on_done(ok)`` once finished, cancelled or failed.
        :return: False if nothing was started: a download is running, or the
            box is over the limit of the settings.
        """
        if self._task is not None:
            return False
        estimate = lidar.plan(box_l93, terrain_models.DOWNLOADED)
        status = estimate.status(*preferences.download_thresholds())
        if status not in (lidar.PLAN_OK, lidar.PLAN_WARN):
            return False
        self._asked_by = on_done
        self._start(name, box_l93, estimate.products)
        return True

    def _start(self, name: str, box, products):
        # Another plugin (self._asked_by) always gets a download of its own.
        existing = None if self._asked_by else self.completing
        if existing is None:
            folder = lidar.new_download_folder(preferences.personal_root(), name)
        else:
            name, folder = existing.name, existing.folder
        task = LidarDownloadTask(
            name,
            folder,
            box,
            products,
            on_done=self._download_done,
            transform_context=self.project().transformContext(),
            existing=existing,
        )
        self._task = task
        # Bound method of this widget: delivered in the main thread.
        task.progressChanged.connect(self._show_progress)
        self._set_downloading(True)
        self.estimate_label.setText(self.tr("Downloading {}…").format(name))
        if self._tasks is not False:  # False: the caller runs the task (tests)
            (self._tasks or QgsApplication.taskManager()).addTask(task)
        return task

    def is_downloading(self) -> bool:
        return self._task is not None

    def _set_downloading(self, running: bool) -> None:
        self.download_lidar_button.setVisible(not running)
        self.progress_bar.setVisible(running)
        self.cancel_button.setVisible(running)
        self.cancel_button.setEnabled(running)
        self.progress_bar.setValue(0)
        for widget in (self.picker, self.name_edit, *self.product_checks.values()):
            widget.setEnabled(not running)
        self._update_buttons()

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
        task, self._task = self._task, None
        completed = task.existing if task is not None else None
        asked_by, self._asked_by = self._asked_by, None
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
        elif record is None and result.failed:
            PlgLogger.log(
                self.tr("Not downloaded: {} ({}).").format(*result.failed[0]),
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
            if completed is None:
                text = self.tr("LiDAR HD {} ready: {} files.").format(
                    record.name, count
                )
            else:
                text = messages.counted(
                    self.tr("Download {} completed: {} new file[|s]."),
                    record.name,
                    result.added,
                )
            PlgLogger.log(text, SUCCESS if result.added else WARNING, push=True)
            if record.missing:
                PlgLogger.log(
                    self.tr("{} tiles of the area are not published yet: {}.").format(
                        len(record.missing), ", ".join(record.missing[:10])
                    ),
                    WARNING,
                    push=True,
                )
            if result.failed:
                PlgLogger.log(
                    messages.counted(
                        self.tr(
                            "{} file[|s] not received (the reasons are in the messages "
                            "log): download again under the same name to complete it."
                        ),
                        len(result.failed),
                    ),
                    WARNING,
                    push=True,
                )
            if completed is not None:
                self._reload_layers(record)
            if asked_by is None:
                self.place_name.used()
                if self.add_check.isChecked():
                    # A completed one: the layers asked this time only.
                    self.add_to_project(record, task.products if completed else None)
        for name, reason in result.failed:
            PlgLogger.log(
                self.tr("Not downloaded: {} ({}).").format(name, reason), WARNING
            )
        self.refresh_downloads(record.folder if record else None)
        self.refresh_estimate()
        if asked_by is not None:
            try:
                asked_by(record is not None)
            except Exception as exc:  # noqa: BLE001 - another plugin's bug
                PlgLogger.log(f"{type(exc).__name__}: {exc}", WARNING)

    def shutdown(self) -> None:
        """The plugin is unloaded: cancel a running download and forget it,
        remove the outline and the drawing tool from the map."""
        if self._own_picker:  # a shared one: by the Mission tab
            self.picker.shutdown()
        self._asked_by = None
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
                messages.day_text(record.created),
                ", ".join(
                    product_title(p) for p in lidar.ALL_PRODUCTS if p in record.files
                ),
                messages.counted(self.tr("{} file[|s]"), count),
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
        folder = self.selected_folder()
        for button in (self.add_button, self.folder_button, self.delete_button):
            button.setEnabled(folder is not None)
        if self._task is not None and folder == str(self._task.folder):
            self.delete_button.setEnabled(False)  # being completed

    def _reload_layers(self, record: lidar.Download) -> None:
        """Point the layers of the project that read a download just completed
        to its new files (a completed raster or BD TOPO has a new name)."""
        # The files that replace earlier ones: their folder, the pattern of
        # the names of the earlier ones, the new one and its provider.
        replaced = [
            (record.folder, rf"{product}(-\d+)?\.vrt", record.path(vrt), "gdal")
            for product, vrt in record.vrts.items()
        ]
        for relative in record.files.get(lidar.BD_TOPO, [])[:1]:
            path = record.path(relative)
            replaced.append((path.parent, r"bdtopo(-\d+)?\.gpkg", path, "ogr"))
        for layer in list(self.project().mapLayers().values()):
            source, separator, rest = layer.source().partition("|")
            folder, name = os.path.split(source)
            for where, pattern, new, provider in replaced:
                if (
                    _key(folder) == _key(str(where))
                    and re.fullmatch(pattern, name)
                    and _key(source) != _key(str(new))
                ):
                    layer.setDataSource(
                        str(new) + separator + rest, layer.name(), provider
                    )
                    layer.triggerRepaint()
                    break

    def add_to_project(
        self, record: lidar.Download | None = None, products=None
    ) -> list:
        """Add the models of ``record`` (the selected download by default)
        to the project: one layer per product, its virtual raster, in the
        group of the models, and those of the BD TOPO with the data
        (gui/layer_tree.py). A layer already in the project is not added a
        second time. Every layer asked for is ticked, even one already there,
        and the map goes to them when it shows another place.

        :return: the layers added (not those already in the project).
        :param products: only these products (all of them by default).
        """
        record = record or self.selected_download()
        if record is None:
            return []
        if products is None:
            products = lidar.ALL_PRODUCTS
        project = self.project()
        present = {
            _key(layer.source()): layer for layer in project.mapLayers().values()
        }
        added = []
        already = []  # asked again: shown again
        # Point clouds: one layer per tile (COPC files are read directly).
        clouds = record.files.get(lidar.POINT_CLOUD, [])
        for relative in clouds if lidar.POINT_CLOUD in products else []:
            path = record.path(relative)
            if not path.is_file():
                continue
            if _key(str(path)) in present:
                already.append(present[_key(str(path))])
                continue
            name = f"{product_title(lidar.POINT_CLOUD)} – {path.stem.split('.')[0]}"
            layer = QgsPointCloudLayer(str(path), name, "copc")
            if not layer.isValid():
                continue
            project.addMapLayer(layer, False)
            self._add_model(project, layer)
            added.append(layer)
        # BD TOPO: one layer per table of the GeoPackage, styled as the
        # catalogue layer and in the group of its theme, in the order of the
        # catalogue (each one is put above those of the next ones).
        if lidar.BD_TOPO in products and record.files.get(lidar.BD_TOPO):
            gpkg = record.path(record.files[lidar.BD_TOPO][0])
            for layer_id in reversed(catalog.draw_order(lidar.BD_TOPO_IDS)):
                source = catalog.BY_ID[layer_id]
                uri = _key(f"{gpkg}|layername={layer_id}")
                if uri in present:
                    already.append(present[uri])
                    continue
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
                layer_tree.group(project, source.theme).insertLayer(0, layer)
                added.append(layer)
        for product in lidar.ALL_PRODUCTS:
            vrt = record.vrts.get(product) if product in products else None
            if not vrt or not record.path(vrt).is_file():
                continue
            if _key(str(record.path(vrt))) in present:
                already.append(present[_key(str(record.path(vrt)))])
                continue
            name = f"{product_title(product)} – {record.name}"
            layer = QgsRasterLayer(str(record.path(vrt)), name, "gdal")
            if not layer.isValid():
                continue
            project.addMapLayer(layer, False)
            self._add_model(project, layer)
            added.append(layer)
        if added:
            PlgLogger.log(
                self.tr("Added to the project: {}.").format(
                    ", ".join(layer.name() for layer in added)
                ),
                SUCCESS,
            )
        self._show_layers(project, added + already)
        return added

    @staticmethod
    def _add_model(project, layer) -> None:
        """In the group of the models, folded (their legends are long)."""
        node = layer_tree.group(project, layer_tree.MODELS).addLayer(layer)
        node.setExpanded(False)

    def _show_layers(self, project, layers) -> None:
        """Tick ``layers`` and their groups; go to them if the map shows none
        of their ground (an earlier download, the map moved since)."""
        root = project.layerTreeRoot()
        extent = QgsRectangle()
        extent.setMinimal()
        for layer in layers:
            node = root.findLayer(layer.id())
            if node is not None:
                node.setItemVisibilityCheckedParentRecursive(True)
            if self._canvas is None or layer.extent().isEmpty():
                continue
            transform = QgsCoordinateTransform(
                layer.crs(), self._canvas.mapSettings().destinationCrs(), project
            )
            try:
                extent.combineExtentWith(transform.transformBoundingBox(layer.extent()))
            except QgsCsException:
                continue
        if extent.isEmpty() or self._canvas.extent().intersects(extent):
            return
        extent.scale(1.1)
        self._canvas.setExtent(extent)
        self._canvas.refresh()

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
        self.refresh_estimate()
        return deleted
