# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Offline layers* page of the Mission tab (Field section): prepare areas,
switch the project.

Layout (narrow panel)::

    ┌ Project ──────────────────────────────────────┐
    │ Project offline: Montpellier (prepared 11/12)  │  state, always
    │ [               Back online                ]   │  visible
    └────────────────────────────────────────────────┘
    ┌ Prepare an area ──────────────────────────────┐
    │ The layers of the project are taken: add them  │
    │ from the Layers tab first.                     │
    │ Area  [Drawn rectangle   ▾] [Draw]            │  drawn, map view
    │ Name  [Area 2026-12-11      ]                  │  or FlyPath mission
    │ ☐ Aerial photographs up to zoom 18            │
    │ 7.0 × 7.0 km, 6 layers: ≈ 5 600 tiles, 140 MB  │  estimate
    │ [            Prepare the area              ]   │
    │ while downloading, instead of the button:      │
    │ [████████░░░░░░░░ 45 %]  [Cancel the download] │
    └────────────────────────────────────────────────┘
    ┌ Prepared areas ───────────────────────────────┐
    │ Montpellier                                    │  two-line list,
    │   2026-12-11 · 6 layers · 143 MB · in use      │  newest first
    │ ⚠ Causses                                      │
    │   2026-11-02 · 4 layers · 60 MB · 39 days old  │
    │ [Use offline] [Delete] [Open folder]           │
    └────────────────────────────────────────────────┘

* the area, margin included, is outlined on the map while the page is
  shown, so that what is downloaded is seen; the estimate (detailed per
  layer in its tooltip) is computed again when the map view, the area,
  the zoom option, the layers of the project or their visibility change;
  the layers taken offline are the *visible* catalogue layers of the
  project (not the ticks of the Layers tab);
* **Prepare the area** compares the estimate with the thresholds of the
  settings (confirm above, refuse above) and starts a background task
  (gui/offline.py); while it runs, a progress bar and **Cancel the
  download** replace the button (the task can also be cancelled from the
  QGIS task bar), and a cancelled download leaves nothing behind; the
  list is refreshed when it ends;
* **Use offline** points the layers of the project to the selected area,
  **Back online** to their services again (gui/offline.py); **Delete**
  removes an area that the project does not use (after confirmation),
  **Open folder** shows its files.
"""

from __future__ import annotations

from datetime import date

from qgis.core import (
    QgsApplication,
    QgsProject,
    QgsRectangle,
)
from qgis.PyQt.QtCore import QCoreApplication, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QCheckBox,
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

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import offline
from Telepilot_FR.gui import area_picker, dialogs, layer_loader, messages, style
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui.area_picker import AreaPicker, PlaceName
from Telepilot_FR.gui.list_view import (
    PATH_ROLE,
    STATE_CONFLICT,
    STATE_ROLE,
    SUBTITLE_ROLE,
    setup_two_line_tree,
)
from Telepilot_FR.gui.mission_status import ALERT, DONE, TODO, State
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.log_handler import INFO, SUCCESS, WARNING, PlgLogger

#: Choices of the extent (gui/area_picker.py).
EXTENT_MAP, EXTENT_DRAWN, EXTENT_FLYPATH = (
    area_picker.EXTENT_MAP,
    area_picker.EXTENT_DRAWN,
    area_picker.EXTENT_FLYPATH,
)


#: Share of the tiles under which the holes of a map are said on screen.
HOLES_SHARE = 0.95


def _megabytes(size: int) -> str:
    """``"140 MB"`` (decimal megabytes, as file managers show them; "Mo"
    in French), with a narrow no-break space as thousands separator."""
    number = f"{max(1, round(size / 1_000_000)):,}".replace(",", " ")
    return QCoreApplication.translate("OfflinePage", "{} MB").format(number)


class OfflinePage(QWidget):
    """Prepare offline areas and switch the project to them."""

    #: The areas prepared changed, or the one in use.
    areasChanged = pyqtSignal()  # noqa: N815 - Qt signal naming

    def __init__(
        self, parent=None, project=None, canvas=None, task_manager=None, picker=None
    ):
        """
        :param project: the project (the current one by default).
        :param canvas: the map canvas (its view is the default extent).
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
        self._task = None  # the running DownloadTask (kept alive here)
        self.last_plan: offline.AreaPlan | None = None
        self._build_ui()
        self.refresh_areas()
        self.refresh_estimate()
        # Bound methods of this widget (not lambdas): Qt drops these
        # connections by itself when the widget is destroyed, whereas a
        # lambda would keep calling a deleted widget.
        # The area: another choice, a new rectangle, the map moved.
        self.picker.changed.connect(self.refresh_estimate)
        # The layers taken are the visible ones of the layer tree: follow
        # the tree itself. (Not the project's layersAdded: it is emitted
        # before the new layer is put in the tree, so the layer would not
        # be found visible yet.)
        root = self.project().layerTreeRoot()
        root.addedChildren.connect(self.refresh_estimate)
        root.removedChildren.connect(self.refresh_estimate)
        # A layer ticked or unticked in the layer tree: taken or not.
        root.visibilityChanged.connect(self.refresh_estimate)
        # Another project opened: its own state (online or offline).
        QgsProject.instance().readProject.connect(self._project_changed)
        QgsProject.instance().cleared.connect(self._project_changed)

    def _project_changed(self, *_args):
        """A project was opened or closed: its state and its layers."""
        self.refresh_areas()
        self.refresh_estimate()

    def project(self):
        return self._project or QgsProject.instance()

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        # --- State of the project -------------------------------------
        state_box = QGroupBox(self.tr("Project"))
        self.state_label = style.help_label("")
        self.online_button = QPushButton(self.tr("Back online"))
        self.online_button.setToolTip(
            self.tr("Point the layers of the project to their services again")
        )
        # One row: the state, and the button beside it (it is only enabled
        # when the project is offline).
        state_layout = QHBoxLayout(state_box)
        state_layout.addWidget(self.state_label, 1)
        state_layout.addWidget(self.online_button)

        # --- Prepare ---------------------------------------------------
        prepare_box = QGroupBox(self.tr("Prepare an area"))
        intro = style.help_label(
            self.tr(
                "The visible layers of the project, for the area outlined on the map."
            )
        )
        intro.setToolTip(
            self.tr(
                "Download the online layers of the project for an area, to use "
                "them in the field without network. The visible layers of the "
                "project are taken: add them from the Layers tab, untick in the "
                "layer tree those you do not need. The area is outlined on the "
                "map while this tab is shown."
            )
        )
        # The area (drawn rectangle, map view, FlyPath mission), outlined
        # with its margin while the page is shown (gui/area_picker.py).
        self.picker = self._shared_picker or AreaPicker(
            canvas=self._canvas,
            project=self._project,
            margin_m=offline.DEFAULT_MARGIN_M,
            tooltip=self.tr(
                "Extent to prepare, plus a margin of {} m around it. Drawn "
                "rectangle: drag it on the map (Draw). Map view: the whole map "
                "window, often much larger than the flight area. FlyPath "
                "mission: the layers of the mission shown by FlyPath."
            ).format(offline.DEFAULT_MARGIN_M),
        )
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(
            self.tr("Area {}").format(date.today().isoformat())
        )
        self.place_name = PlaceName(self.name_edit, self.picker)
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
        # Shown instead of the button while a download runs.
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
        prepare_layout = QVBoxLayout(prepare_box)
        prepare_layout.addWidget(intro)
        prepare_layout.addLayout(form)
        prepare_layout.addWidget(self.photo_check)
        prepare_layout.addWidget(self.estimate_label)
        prepare_layout.addWidget(self.prepare_button)
        prepare_layout.addLayout(progress_row)

        # --- Prepared areas -------------------------------------------
        areas_box = QGroupBox(self.tr("Prepared areas"))
        self.areas_tree = QTreeWidget()
        self.areas_tree.setColumnCount(1)
        setup_two_line_tree(self.areas_tree)
        self.empty_label = style.help_label(self.tr("No area prepared yet."))
        self.use_button = QPushButton(self.tr("Use offline"))
        self.use_button.setToolTip(
            self.tr("Point the layers of the project to the files of this area")
        )
        self.delete_button = QPushButton(self.tr("Delete"))
        self.delete_button.setToolTip(self.tr("Delete the files of this area"))
        self.folder_button = QPushButton(self.tr("Open folder"))
        self.folder_button.setToolTip(self.tr("Show the files of this area"))
        buttons = QHBoxLayout()
        buttons.addWidget(self.use_button)
        buttons.addWidget(self.delete_button)
        buttons.addWidget(self.folder_button)
        areas_layout = QVBoxLayout(areas_box)
        areas_layout.addWidget(self.empty_label)
        areas_layout.addWidget(self.areas_tree, 1)
        areas_layout.addLayout(buttons)

        layout = QVBoxLayout(self)
        layout.addWidget(state_box)
        layout.addWidget(prepare_box)
        layout.addWidget(areas_box, 1)

        self.photo_check.toggled.connect(lambda *_: self.refresh_estimate())
        self.prepare_button.clicked.connect(lambda: self.prepare())
        self.cancel_button.clicked.connect(lambda: self.cancel_download())
        self.online_button.clicked.connect(lambda: self.back_online())
        self.use_button.clicked.connect(lambda: self.use_offline())
        self.delete_button.clicked.connect(lambda: self.delete_area())
        self.folder_button.clicked.connect(lambda: self.open_folder())
        self.areas_tree.itemSelectionChanged.connect(self._update_buttons)
        self.areas_tree.itemDoubleClicked.connect(lambda *_: self.use_offline())

    # ------------------------------------------------------------------
    # Estimate
    # ------------------------------------------------------------------
    # -- The area (gui/area_picker.py) ------------------------------------
    @property
    def extent_combo(self):
        return self.picker.combo

    @property
    def draw_button(self):
        return self.picker.draw_button

    @property
    def rubber_band(self):
        return self.picker.rubber_band

    def area_box(self) -> offline.Box | None:
        """Chosen extent, margin included (None if there is none)."""
        return self.picker.area_box(offline.DEFAULT_MARGIN_M)

    def set_drawn_extent(self, rect: QgsRectangle, crs) -> None:
        """Use ``rect`` (in ``crs``) as the drawn area."""
        self.picker.set_drawn_extent(rect, crs)

    def start_drawing(self) -> None:
        """Let the user drag the rectangle of the area on the map."""
        self.picker.start_drawing()

    def layer_ids(self) -> list[str]:
        """Visible catalogue layers of the project, in catalogue order.

        Only the layers ticked in the layer tree (with their groups): a
        layer kept in the project but hidden is not taken offline.
        """
        root = self.project().layerTreeRoot()
        present = layer_loader.layer_ids_in(self.project())
        visible = set()
        for layer_id, layer in present.items():
            node = root.findLayer(layer.id())
            if node is not None and node.isVisible():
                visible.add(layer_id)
        return [s.id for s in catalog.CATALOG if s.id in visible]

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        if self._own_picker:  # a shared one is outlined by the Mission tab
            self.picker.set_outline_visible(True)
        self.refresh_estimate()

    def hideEvent(self, event):  # noqa: N802 - Qt override
        super().hideEvent(event)
        if self._own_picker:
            self.picker.set_outline_visible(False)

    def refresh_estimate(self, *_args) -> offline.AreaPlan | None:
        """Plan the area and show the estimate (or why there is none)."""
        self.last_plan = None
        box = self.area_box()
        ids = self.layer_ids()
        details = ""
        choice = self.extent_combo.currentData()
        if box is None:
            if choice == EXTENT_FLYPATH:
                text = self.tr("FlyPath shows no mission in the project.")
            elif choice == EXTENT_DRAWN:
                text = self.tr("Draw the area on the map (Draw).")
            else:
                text = self.tr("No map view.")
        elif not ids:
            text = self.tr(
                "No visible layer of the catalogue in the project: add or tick "
                "the layers to take."
            )
        else:
            self.last_plan = offline.plan(ids, box, self.photo_check.isChecked())
            width, height = box.ground_size()
            minutes = max(1, round(self.last_plan.seconds / 60))
            text = self.tr(
                "{w:.1f} × {h:.1f} km, {n} layers: ≈ {tiles} tiles, {size}, "
                "about {minutes} min."
            ).format(
                w=messages.number(width / 1000),
                h=messages.number(height / 1000),
                n=len(self.last_plan.layers),
                tiles=f"{self.last_plan.tiles:,}".replace(",", " "),
                size=_megabytes(self.last_plan.bytes),
                minutes=minutes,
            )
            details = self._details(self.last_plan)
            warn, limit = preferences.offline_thresholds()
            status = self.last_plan.status(warn, limit)
            if status == offline.PLAN_TOO_BIG:
                text += " " + self.tr("Too large: zoom in or choose a smaller area.")
            elif status == offline.PLAN_WARN:
                text += " " + self.tr("Large download.")
            # OpenStreetMap, the default base map, is never taken offline:
            # without another base map, the field would have none.
            base_taken = any(
                catalog.BY_ID[lp.id].theme == "base" for lp in self.last_plan.layers
            )
            if "osm" in self.last_plan.excluded and not base_taken:
                text += " " + self.tr(
                    "No base map offline: OpenStreetMap stays online, tick the "
                    "Plan IGN to take one."
                )
        if self._task is None:
            self.estimate_label.setText(text)
            self.estimate_label.setToolTip(details)
        self.prepare_button.setEnabled(
            self.last_plan is not None and self._task is None
        )
        return self.last_plan

    def _details(self, area_plan: offline.AreaPlan) -> str:
        """One line per layer, heaviest first (tooltip of the estimate)."""
        lines = []
        for layer_plan in sorted(area_plan.layers, key=lambda lp: -lp.bytes):
            title = layer_loader.title_of(catalog.BY_ID[layer_plan.id])
            if layer_plan.zooms:
                lines.append(
                    self.tr("{}: {} tiles (zoom {} to {}), {}").format(
                        title,
                        f"{layer_plan.tiles:,}".replace(",", "\u202f"),
                        layer_plan.zooms[0],
                        layer_plan.zooms[-1],
                        _megabytes(layer_plan.bytes),
                    )
                )
            else:
                lines.append(
                    self.tr("{}: objects of the area, about {}").format(
                        title, _megabytes(layer_plan.bytes)
                    )
                )
        for layer_id in area_plan.excluded:
            lines.append(
                self.tr("{}: not taken offline (stays online)").format(
                    layer_loader.title_of(catalog.BY_ID[layer_id])
                )
            )
        return "\n".join(lines)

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
        if self._task is not None:
            return None
        area_plan = self.refresh_estimate()
        if area_plan is None:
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
        # Bound method of this widget: the progress, emitted by the task's
        # thread, is delivered in the main thread.
        task.progressChanged.connect(self._show_progress)
        self._set_downloading(True)
        self.estimate_label.setText(self.tr("Downloading {}…").format(name))
        if self._tasks is not False:  # False: the caller runs the task (tests)
            (self._tasks or QgsApplication.taskManager()).addTask(task)
        return task

    def _set_downloading(self, running: bool) -> None:
        """Progress bar and Cancel while downloading, the button otherwise."""
        self.prepare_button.setVisible(not running)
        self.progress_bar.setVisible(running)
        self.cancel_button.setVisible(running)
        self.cancel_button.setEnabled(running)
        self.progress_bar.setValue(0)
        for widget in (self.picker, self.name_edit, self.photo_check):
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

    def shutdown(self) -> None:
        """The plugin is unloaded: cancel a running download, and forget it
        (its end must not reach this page any more); remove the outline and
        the drawing tool from the map (a shared picker: by the Zone
        page)."""
        if self._own_picker:
            self.picker.shutdown()
        task, self._task = self._task, None
        if task is not None:
            task._on_done = None
            task.cancel()

    def _download_done(self, result: offline_gui.DownloadResult):
        self._task = None
        self._set_downloading(False)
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
            self.place_name.used()
        for layer_id, reason in result.failed:
            PlgLogger.log(
                self.tr("Not downloaded: {} ({}).").format(
                    layer_loader.title_of(catalog.BY_ID[layer_id]), reason
                ),
                WARNING,
                push=True,
            )
        for layer_id, stored, asked in result.incomplete:
            # The sea or the edge of the data give no tile either: only a
            # large share of holes is put in front of the user.
            PlgLogger.log(
                self.tr("{}: {} tiles of {} received, the map has holes.").format(
                    layer_loader.title_of(catalog.BY_ID[layer_id]), stored, asked
                ),
                WARNING,
                push=stored < HOLES_SHARE * asked,
            )
        self.refresh_areas(result.area.folder if result.area else None)
        self.refresh_estimate()

    # ------------------------------------------------------------------
    # Prepared areas
    # ------------------------------------------------------------------
    def refresh_areas(self, select=None):
        """List the prepared areas (newest first) and show the state.

        :param select: folder of the area to select (by default the one
            selected before).
        """
        in_use = offline_gui.current_area(self.project())
        in_use_folder = str(in_use.folder) if in_use else None
        current = select or self.selected_folder()
        self.areas_tree.clear()
        for area in offline.areas(preferences.personal_root()):
            details = [
                messages.day_text(area.created),
                messages.counted(self.tr("{} layer[|s]"), len(area.layers)),
                _megabytes(offline.area_size(area)),
            ]
            if str(area.folder) == in_use_folder:
                details.append(self.tr("in use"))
            item = QTreeWidgetItem([area.name])
            item.setData(0, PATH_ROLE, str(area.folder))
            if area.is_stale():
                details.append(self.tr("{} days old").format(area.age_days()))
                item.setData(0, STATE_ROLE, STATE_CONFLICT)  # warning colour
                item.setToolTip(
                    0,
                    self.tr(
                        "Prepared {} days ago: the regulatory layers may have "
                        "changed. Prepare it again before an important flight."
                    ).format(area.age_days()),
                )
            item.setData(0, SUBTITLE_ROLE, " · ".join(details))
            self.areas_tree.addTopLevelItem(item)
            if current and str(area.folder) == str(current):
                item.setSelected(True)
                self.areas_tree.setCurrentItem(item)
        if (
            self.areas_tree.currentItem() is None
            and self.areas_tree.topLevelItemCount()
        ):
            self.areas_tree.setCurrentItem(self.areas_tree.topLevelItem(0))
        empty = self.areas_tree.topLevelItemCount() == 0
        self.empty_label.setVisible(empty)
        self.areas_tree.setVisible(not empty)
        self._update_state(in_use)
        self._update_buttons()
        self.areasChanged.emit()

    def flight_state(self) -> State:
        """Whether the place can be worked at without network, in a few words."""
        in_use = offline_gui.current_area(self.project())
        box = self.picker.box()
        ready = [
            area
            for area in offline.areas(preferences.personal_root())
            if box is not None and area.box is not None and area.box.holds(box)
        ]
        if not ready:
            return State(
                TODO,
                self.tr("not prepared"),
                self.tr(
                    "No layers kept on this computer for the place: prepare them "
                    "if there is no network there."
                ),
            )
        used = in_use is not None and in_use.folder in [a.folder for a in ready]
        area = in_use if used else ready[0]  # the newest first
        day = messages.day_text(area.created)
        tip = self.tr("Prepared area: {} ({})").format(area.name, day)
        if area.is_stale():
            return State(ALERT, self.tr("to prepare again"), tip)
        return State(DONE, self.tr("in use") if used else day, tip)

    def selected_folder(self) -> str | None:
        item = self.areas_tree.currentItem()
        return item.data(0, PATH_ROLE) if item is not None else None

    def selected_area(self) -> offline.Area | None:
        folder = self.selected_folder()
        return offline.read_area(folder) if folder else None

    def _update_state(self, area=None):
        """The state of the project, at the top of the page."""
        area = area or offline_gui.current_area(self.project())
        self.online_button.setEnabled(area is not None)
        if area is None:
            self.state_label.setText(self.tr("The project uses the online services."))
            return
        text = self.tr("Project offline: {} (prepared {}).").format(
            area.name, messages.day_text(area.created)
        )
        if area.is_stale():
            text += " ⚠ " + self.tr(
                "Prepared {} days ago: the regulatory layers may have changed."
            ).format(area.age_days())
        self.state_label.setText(text)

    def _update_buttons(self):
        selected = self.selected_folder()
        in_use = offline_gui.current_area(self.project())
        used = in_use is not None and str(in_use.folder) == str(selected)
        self.use_button.setEnabled(selected is not None)
        self.folder_button.setEnabled(selected is not None)
        # The area in use cannot be deleted: go back online first.
        self.delete_button.setEnabled(selected is not None and not used)
        self.delete_button.setToolTip(
            self.tr("Go back online first: the project uses this area")
            if used
            else self.tr("Delete the files of this area")
        )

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
        self.refresh_areas(area.folder)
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
        self.refresh_areas()
        return report

    def delete_area(self, confirm=None) -> bool:
        """Delete the selected area, after confirmation.

        :param confirm: ``confirm(text) -> bool`` (a Yes/No box by default).
        """
        area = self.selected_area()
        if area is None or not self.delete_button.isEnabled():
            return False
        text = self.tr("Delete the area {} and its files ({})?").format(
            area.name, _megabytes(offline.area_size(area))
        )
        ask = confirm or (
            lambda t: dialogs.ask_yes_no(self, self.tr("Offline area"), t)
        )
        if not ask(text):
            return False
        deleted = offline.delete_area(preferences.personal_root(), area)
        if not deleted:
            PlgLogger.log(
                self.tr("Could not delete the area {}.").format(area.name),
                WARNING,
                push=True,
            )
        self.refresh_areas()
        return deleted

    def open_folder(self) -> None:
        """Show the files of the selected area in the file manager."""
        folder = self.selected_folder()
        if folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
