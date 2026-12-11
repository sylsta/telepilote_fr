# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Offline* section of the Layers page.

Layout (narrow panel, collapsible, folded by default)::

    ▸ Offline
      Download the online layers of the project for an area…  (help)
      Area     [Map view            ▾]     map view or FlyPath mission
      Name     [Zone 2026-12-11      ]
      ☐ Aerial photographs up to zoom 18 (heavy)
      ≈ 5 600 tiles, 140 MB, about 10 min                     (estimate)
      [              Prepare the area              ]
      ─────────────────────────────────────────────
      Prepared [Montpellier – 2026-12-11 ▾]
      [Use offline]  [Back online]
      Project offline: Montpellier (prepared 2026-12-11)       (state)

* the estimate is computed again when the map view, the area choice, the
  zoom option or the layers of the project change; the layers taken
  offline are the catalogue layers *of the project* (not the ticks of the
  page): add them first;
* **Prepare the area** compares the estimate with the thresholds of the
  settings (confirm above, refuse above) and starts a background task
  (gui/offline.py), visible in the QGIS task bar; the list of prepared
  areas is refreshed when it ends;
* **Use offline** points the layers of the project to the chosen area,
  **Back online** to their services again (gui/offline.py).
"""

from __future__ import annotations

from datetime import date

from qgis.core import QgsApplication, QgsProject
from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.core import offline
from telepilote_fr.gui import dialogs, layer_loader, style
from telepilote_fr.gui import offline as offline_gui
from telepilote_fr.toolbelt import preferences
from telepilote_fr.toolbelt.compat import qenum
from telepilote_fr.toolbelt.log_handler import INFO, SUCCESS, WARNING, PlgLogger

#: Choices of the extent.
EXTENT_MAP, EXTENT_FLYPATH = "map", "flypath"


def _megabytes(size: int) -> str:
    """``"140 MB"`` (decimal megabytes, as file managers show them; "Mo"
    in French), with a narrow no-break space as thousands separator."""
    number = f"{max(1, round(size / 1_000_000)):,}".replace(",", "\u202f")
    return QCoreApplication.translate("OfflineBox", "{} MB").format(number)


class OfflineBox(QgsCollapsibleGroupBox):
    """Prepare offline areas and switch the project to them."""

    def __init__(self, parent=None, project=None, canvas=None, task_manager=None):
        """
        :param project: the project (the current one by default).
        :param canvas: the map canvas (its view is the default extent).
        :param task_manager: where the download task runs (QGIS's task
            manager by default; False: not started, the tests run it).
        """
        super().__init__(parent)
        self.setTitle(self.tr("Offline"))
        self.setCollapsed(True)
        # Remember nothing between sessions: always folded at start.
        self.setSaveCollapsedState(False)
        self._project = project
        self._canvas = canvas
        self._tasks = task_manager
        self._task = None  # the running DownloadTask (kept alive here)
        self.last_plan: offline.AreaPlan | None = None
        self._build_ui()
        self.refresh_areas()
        self.refresh_estimate()
        # Bound methods of this widget (not lambdas): Qt drops these
        # connections by itself when the widget is destroyed, whereas a
        # lambda would keep calling a deleted widget.
        if canvas is not None:
            canvas.extentsChanged.connect(self.refresh_estimate)
        self.project().layersAdded.connect(self.refresh_estimate)
        self.project().layersRemoved.connect(self.refresh_estimate)

    def project(self):
        return self._project or QgsProject.instance()

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        intro = style.help_label(
            self.tr(
                "Download the online layers of the project for an area, to use "
                "them in the field without network."
            )
        )
        self.extent_combo = QComboBox()
        self.extent_combo.addItem(self.tr("Map view"), EXTENT_MAP)
        self.extent_combo.addItem(self.tr("FlyPath mission"), EXTENT_FLYPATH)
        self.extent_combo.setToolTip(
            self.tr(
                "Extent to prepare, plus a margin of {} m around it. FlyPath "
                "mission: the layers of the mission shown by FlyPath."
            ).format(offline.DEFAULT_MARGIN_M)
        )
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(
            self.tr("Area {}").format(date.today().isoformat())
        )
        self.photo_check = QCheckBox(self.tr("Aerial photographs up to zoom 18"))
        self.photo_check.setToolTip(
            self.tr(
                "Zoom 18 (about 0.6 m per pixel) is used anyway for areas of up "
                "to {} km a side; beyond, zoom 17 unless this is ticked. Each "
                "zoom level multiplies the volume by four."
            ).format(offline.PHOTO_Z18_MAX_SIDE_M // 1000)
        )
        self.estimate_label = style.help_label("")
        self.prepare_button = QPushButton(self.tr("Prepare the area"))

        form = QFormLayout()
        form.addRow(self.tr("Area"), self.extent_combo)
        form.addRow(self.tr("Name"), self.name_edit)

        line = QFrame()
        line.setFrameShape(qenum(QFrame, "Shape.HLine"))
        line.setFrameShadow(qenum(QFrame, "Shadow.Sunken"))

        self.areas_combo = QComboBox()
        self.use_button = QPushButton(self.tr("Use offline"))
        self.use_button.setToolTip(
            self.tr("Point the layers of the project to the files of this area")
        )
        self.online_button = QPushButton(self.tr("Back online"))
        self.online_button.setToolTip(
            self.tr("Point the layers of the project to their services again")
        )
        self.state_label = style.help_label("")
        areas_form = QFormLayout()
        areas_form.addRow(self.tr("Prepared"), self.areas_combo)
        switch_row = QHBoxLayout()
        switch_row.addWidget(self.use_button)
        switch_row.addWidget(self.online_button)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(form)
        layout.addWidget(self.photo_check)
        layout.addWidget(self.estimate_label)
        layout.addWidget(self.prepare_button)
        layout.addWidget(line)
        layout.addLayout(areas_form)
        layout.addLayout(switch_row)
        layout.addWidget(self.state_label)

        self.extent_combo.currentIndexChanged.connect(
            lambda *_: self.refresh_estimate()
        )
        self.photo_check.toggled.connect(lambda *_: self.refresh_estimate())
        self.prepare_button.clicked.connect(lambda: self.prepare())
        self.use_button.clicked.connect(lambda: self.use_offline())
        self.online_button.clicked.connect(lambda: self.back_online())
        self.areas_combo.currentIndexChanged.connect(lambda *_: self._update_state())

    # ------------------------------------------------------------------
    # Estimate
    # ------------------------------------------------------------------
    def area_box(self) -> offline.Box | None:
        """Chosen extent, margin included (None if there is none)."""
        if self.extent_combo.currentData() == EXTENT_FLYPATH:
            box = offline_gui.flypath_box(self.project())
        else:
            box = offline_gui.canvas_box(self._canvas, self.project())
        return box.buffered(offline.DEFAULT_MARGIN_M) if box else None

    def layer_ids(self) -> list[str]:
        """Catalogue layers of the project, in catalogue order."""
        present = layer_loader.layer_ids_in(self.project())
        return [s.id for s in catalog.CATALOG if s.id in present]

    def refresh_estimate(self, *_args) -> offline.AreaPlan | None:
        """Plan the area and show the estimate (or why there is none)."""
        self.last_plan = None
        box = self.area_box()
        ids = self.layer_ids()
        if box is None:
            text = (
                self.tr("FlyPath shows no mission in the project.")
                if self.extent_combo.currentData() == EXTENT_FLYPATH
                else self.tr("No map view.")
            )
        elif not ids:
            text = self.tr("Add layers to the project first: they are the ones taken.")
        else:
            self.last_plan = offline.plan(ids, box, self.photo_check.isChecked())
            width, height = box.ground_size()
            minutes = max(1, round(self.last_plan.seconds / 60))
            text = self.tr(
                "{w:.1f} × {h:.1f} km, {n} layers: ≈ {tiles} tiles, {size}, "
                "about {minutes} min."
            ).format(
                w=width / 1000,
                h=height / 1000,
                n=len(self.last_plan.layers),
                tiles=f"{self.last_plan.tiles:,}".replace(",", " "),
                size=_megabytes(self.last_plan.bytes),
                minutes=minutes,
            )
            warn, limit = preferences.offline_thresholds()
            status = self.last_plan.status(warn, limit)
            if status == offline.PLAN_TOO_BIG:
                text += " " + self.tr("Too large: zoom in or choose a smaller area.")
            elif status == offline.PLAN_WARN:
                text += " " + self.tr("Large download.")
        self.estimate_label.setText(text)
        busy = self._task is not None
        self.prepare_button.setEnabled(self.last_plan is not None and not busy)
        return self.last_plan

    # ------------------------------------------------------------------
    # Prepare
    # ------------------------------------------------------------------
    def area_name(self) -> str:
        return self.name_edit.text().strip() or self.name_edit.placeholderText()

    def prepare(self, confirm=None):
        """Check the estimate and start the download task.

        :param confirm: ``confirm(text) -> bool`` asked above the warning
            threshold (a Yes/No box by default; the tests give their own).
        :return: the task, or None if nothing was started.
        """
        area_plan = self.refresh_estimate()
        if area_plan is None or self._task is not None:
            return None
        warn, limit = preferences.offline_thresholds()
        status = area_plan.status(warn, limit)
        if status == offline.PLAN_TOO_BIG:
            dialogs.inform(
                self,
                self.tr("Offline area"),
                self.tr(
                    "About {} to download, above the limit of {} set in the "
                    "settings. Zoom in, choose a smaller area, or untick the "
                    "aerial photographs at zoom 18."
                ).format(_megabytes(area_plan.bytes), _megabytes(limit)),
            )
            return None
        if status == offline.PLAN_WARN:
            text = self.tr("About {} to download (about {} min). Continue?").format(
                _megabytes(area_plan.bytes), max(1, area_plan.seconds // 60)
            )
            ask = confirm or (
                lambda t: dialogs.ask_yes_no(self, self.tr("Offline area"), t)
            )
            if not ask(text):
                return None
        name = self.area_name()
        folder = offline.new_area_folder(preferences.personal_root(), name)
        task = offline_gui.DownloadTask(
            name,
            folder,
            area_plan,
            on_done=self._download_done,
            transform_context=self.project().transformContext(),
        )
        self._task = task
        self.prepare_button.setEnabled(False)
        self.estimate_label.setText(
            self.tr("Downloading {}… (progress in the task bar)").format(name)
        )
        if self._tasks is not False:  # False: the caller runs the task (tests)
            (self._tasks or QgsApplication.taskManager()).addTask(task)
        return task

    def _download_done(self, result: offline_gui.DownloadResult):
        self._task = None
        if result.cancelled:
            PlgLogger.log(self.tr("Offline area cancelled."), INFO, push=True)
        elif result.area is None or not result.area.layers:
            PlgLogger.log(
                self.tr("Nothing could be downloaded for the offline area."),
                WARNING,
                push=True,
            )
        else:
            PlgLogger.log(
                self.tr("Offline area {} ready: {} layers.").format(
                    result.area.name, len(result.area.layers)
                ),
                SUCCESS,
                push=True,
            )
        for layer_id, reason in result.failed:
            source = catalog.BY_ID[layer_id]
            PlgLogger.log(
                self.tr("Not downloaded: {} ({}).").format(
                    layer_loader.title_of(source), reason
                ),
                WARNING,
                push=True,
            )
        self.refresh_areas(result.area.folder if result.area else None)
        self.refresh_estimate()

    # ------------------------------------------------------------------
    # Areas and switch
    # ------------------------------------------------------------------
    def refresh_areas(self, select=None):
        """List the prepared areas, newest first."""
        self.areas_combo.blockSignals(True)
        self.areas_combo.clear()
        for area in offline.areas(preferences.personal_root()):
            label = f"{area.name} – {area.created[:10]}"
            self.areas_combo.addItem(label, str(area.folder))
        if select is not None:
            index = self.areas_combo.findData(str(select))
            if index >= 0:
                self.areas_combo.setCurrentIndex(index)
        self.areas_combo.blockSignals(False)
        self._update_state()

    def selected_area(self) -> offline.Area | None:
        folder = self.areas_combo.currentData()
        return offline.read_area(folder) if folder else None

    def _update_state(self):
        area = offline_gui.current_area(self.project())
        self.use_button.setEnabled(self.areas_combo.count() > 0)
        self.online_button.setEnabled(area is not None)
        if area is None:
            self.state_label.setText(self.tr("The project uses the online services."))
            return
        text = self.tr("Project offline: {} (prepared {}).").format(
            area.name, area.created[:10]
        )
        if area.is_stale():
            text += " ⚠ " + self.tr(
                "Prepared {} days ago: the regulatory layers may have changed."
            ).format(area.age_days())
        self.state_label.setText(text)

    def use_offline(self):
        """Switch the project to the selected area."""
        area = self.selected_area()
        if area is None:
            return None
        report = offline_gui.go_offline(self.project(), area)
        if report.switched:
            PlgLogger.log(
                self.tr("Layers offline ({}): {}.").format(
                    area.name, ", ".join(report.switched)
                ),
                SUCCESS,
                push=True,
            )
        if report.missing:
            PlgLogger.log(
                self.tr("Not in this area, still online: {}.").format(
                    ", ".join(report.missing)
                ),
                WARNING,
                push=True,
            )
        if area.is_stale():
            PlgLogger.log(
                self.tr(
                    "This area was prepared {} days ago: the regulatory layers "
                    "may have changed since."
                ).format(area.age_days()),
                WARNING,
                push=True,
            )
        self._update_state()
        return report

    def back_online(self):
        """Switch the project back to the services."""
        report = offline_gui.go_online(self.project())
        if report.switched:
            PlgLogger.log(
                self.tr("Layers online again: {}.").format(", ".join(report.switched)),
                SUCCESS,
                push=True,
            )
        self._update_state()
        return report
