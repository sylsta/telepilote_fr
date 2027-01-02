# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Télépilote FR page of the QGIS options dialog.

QGIS lets plugins add pages to *Settings > Options*: the plugin registers a
``QgsOptionsWidgetFactory`` (:class:`SettingsPageFactory`), and QGIS calls
its ``createWidget`` each time the options dialog opens. The page itself
(:class:`SettingsPage`) shows the current preferences and writes them back
in :meth:`SettingsPage.apply`, which QGIS calls when the user clicks *OK*.

Sections:

* **Libraries**: the personal library (fixed) and the team libraries
  (folders shared by the team, typically through Nextcloud), with the
  library where new items are saved by default. Team libraries can be
  added from the folders of the Nextcloud desktop client, and the status
  column tells how each one is shared (synchronised by Nextcloud, local
  only, virtual files, files not downloaded...), without any network
  access (see core/nextcloud.py);
* **User**: the name written as "modified by" in the files you save
  (the operating system login by default);
* **Panel**: what its tabs show when it is too narrow for their icons and
  names;
"""

from __future__ import annotations

from pathlib import Path

from qgis.gui import (
    QgsOptionsPageWidget,
    QgsOptionsWidgetFactory,
    QgsPasswordLineEdit,
    QgsScrollArea,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QBrush
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.__about__ import __title__, __uri_documentation__
from Telepilot_FR.core import arome, map_files
from Telepilot_FR.core.item import ItemFormatError
from Telepilot_FR.core.item_store import ItemChangedError
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.library_info import (
    create_info,
    discover_libraries,
    find_info,
    find_moved,
    identity_conflicts,
    info_path,
    load_info,
    save_info,
)
from Telepilot_FR.core.nextcloud import library_status, read_sync_folders
from Telepilot_FR.gui import layer_loader, messages, style
from Telepilot_FR.gui.dialogs import ask_yes_no, inform
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum
from Telepilot_FR.toolbelt.log_handler import WARNING, PlgLogger

#: Object name of the page; ``iface.showOptionsDialog(currentPage=...)``
#: uses it to open the options dialog directly on this page.
PAGE_OBJECT_NAME = f"mOptionsPage{__title__}"

#: Item data role holding the Library of a table row.
LIBRARY_ROLE = qenum(Qt, "ItemDataRole.UserRole")
#: Item data role of the status cell: True when it needs the user's
#: attention (shown with the warning icon and the palette's orange).
WARNING_ROLE = int(getattr(LIBRARY_ROLE, "value", LIBRARY_ROLE)) + 1

COL_NAME, COL_DESCRIPTION, COL_FOLDER, COL_STATUS = range(4)


class SettingsPage(QgsOptionsPageWidget):
    """Télépilote FR settings, inside the QGIS options dialog."""

    def __init__(self, parent=None, on_apply=None):
        """
        :param parent: parent widget (given by QGIS).
        :param on_apply: callable run after the settings are saved, so that
            the panel uses them at once.
        """
        super().__init__(parent)
        self.setObjectName(PAGE_OBJECT_NAME)
        self._on_apply = on_apply
        # Folders of the Nextcloud desktop client (read once, locally), and
        # the team libraries found in them (identity file present).
        self._sync_folders = read_sync_folders()
        self._found = discover_libraries([f.local_path for f in self._sync_folders])
        self._build_ui()
        self._load()

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        """Create the three groups of settings."""
        # --- Libraries -------------------------------------------------
        libraries_box = QGroupBox(self.tr("Libraries"))
        intro = style.WrappedHelpLabel(
            self.tr(
                "The missions, flight zones, drones, flights and pilots are stored "
                "in libraries. The personal library is in your QGIS profile. A team "
                "library is a folder shared by your team, for instance a Nextcloud "
                "folder: everyone who adds it here sees and edits the same data."
            )
        )

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            [
                self.tr("Name"),
                self.tr("Description"),
                self.tr("Folder"),
                self.tr("Status"),
            ]
        )
        self.table.verticalHeader().setVisible(False)
        # Long folder paths keep their beginning and their end (the part
        # that tells which folder it is); the full path is in the tooltip.
        self.table.setTextElideMode(qenum(Qt, "TextElideMode.ElideMiddle"))
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(
            qenum(QAbstractItemView, "SelectionBehavior.SelectRows")
        )
        self.table.setSelectionMode(
            qenum(QAbstractItemView, "SelectionMode.SingleSelection")
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(
            COL_NAME, qenum(QHeaderView, "ResizeMode.ResizeToContents")
        )
        header.setSectionResizeMode(
            COL_DESCRIPTION, qenum(QHeaderView, "ResizeMode.Interactive")
        )
        header.setSectionResizeMode(
            COL_FOLDER, qenum(QHeaderView, "ResizeMode.Stretch")
        )
        header.setSectionResizeMode(
            COL_STATUS, qenum(QHeaderView, "ResizeMode.ResizeToContents")
        )

        self.add_button = QPushButton(self.tr("Add a team library…"))
        self.add_nextcloud_button = QPushButton(self.tr("Add from Nextcloud…"))
        self.add_nextcloud_button.setToolTip(
            self.tr(
                "Choose the team folder among the folders synchronised by the "
                "Nextcloud desktop client"
            )
        )
        self.remove_button = QPushButton(self.tr("Remove"))
        self.remove_button.setToolTip(
            self.tr("Removes the library from the list; no file is deleted")
        )
        self.relocate_button = QPushButton(self.tr("Use the new folder"))
        self.relocate_button.setToolTip(
            self.tr(
                "The folder of this library moved: use the folder where it was "
                "found in your Nextcloud"
            )
        )
        buttons = QHBoxLayout()
        buttons.addWidget(self.add_nextcloud_button)
        buttons.addWidget(self.add_button)
        buttons.addWidget(self.remove_button)
        buttons.addWidget(self.relocate_button)
        buttons.addStretch()

        # Team libraries found in the Nextcloud folders but not added yet.
        self.found_label = QLabel(self.tr("Found in your Nextcloud folders:"))
        self.found_list = QListWidget()
        self.found_list.setMaximumHeight(90)
        self.add_found_button = QPushButton(self.tr("Add the selected library"))
        found_row = QHBoxLayout()
        found_row.addWidget(self.found_list, 1)
        found_row.addWidget(self.add_found_button)

        self.default_combo = QComboBox()
        default_form = QFormLayout()
        default_form.addRow(self.tr("Save new items in"), self.default_combo)

        libraries_layout = QVBoxLayout(libraries_box)
        libraries_layout.addWidget(intro)
        libraries_layout.addWidget(self.table)
        libraries_layout.addLayout(buttons)
        libraries_layout.addWidget(self.found_label)
        libraries_layout.addLayout(found_row)
        libraries_layout.addLayout(default_form)

        # --- User ------------------------------------------------------
        user_box = QGroupBox(self.tr("User"))
        self.user_edit = QLineEdit()
        self.user_edit.setPlaceholderText(preferences.system_user_name())
        # The explanation goes below the field, left-aligned and grey: in
        # a form row of its own it was indented and centred oddly.
        user_help = style.WrappedHelpLabel(
            self.tr(
                'Written as "modified by" in the files you save, so that '
                "your colleagues know who changed what. Leave empty to use "
                "your login name."
            )
        )
        user_form = QFormLayout()
        user_form.addRow(self.tr("Your name"), self.user_edit)
        user_layout = QVBoxLayout(user_box)
        user_layout.addLayout(user_form)
        user_layout.addWidget(user_help)

        # --- Panel -------------------------------------------------------
        # What its tabs show when their icons and names do not fit
        # (gui/panel_tabs.py).
        panel_box = QGroupBox(self.tr("Panel"))
        self.narrow_tabs_combo = QComboBox()
        for label, choice in (
            (self.tr("Icons and names, arrows to scroll"), preferences.NARROW_ALL),
            (self.tr("Names only"), preferences.NARROW_NAMES),
            (
                self.tr("Name of the open tab, icons of the others"),
                preferences.NARROW_CURRENT,
            ),
            (self.tr("Icons only"), preferences.NARROW_ICONS),
        ):
            self.narrow_tabs_combo.addItem(label, choice)
        panel_form = QFormLayout()
        panel_form.addRow(self.tr("Tabs of a narrow panel"), self.narrow_tabs_combo)
        panel_help = style.WrappedHelpLabel(
            self.tr(
                "When the panel is wide enough, each tab shows its icon and its "
                "name. A tab without its name says it when the mouse is over it."
            )
        )
        self.intros_check = QCheckBox(
            self.tr("Show the short texts at the top of the tabs")
        )
        intros_help = style.WrappedHelpLabel(
            self.tr(
                "They say what each tab and section is for. Those that warn are "
                "always shown."
            )
        )
        panel_layout = QVBoxLayout(panel_box)
        panel_layout.addLayout(panel_form)
        panel_layout.addWidget(panel_help)
        panel_layout.addWidget(self.intros_check)
        panel_layout.addWidget(intros_help)

        # --- Offline areas -------------------------------------------
        # Thresholds of the download of an offline area (Layers tab):
        # the estimate is compared with them before anything is fetched.
        offline_box = QGroupBox(self.tr("Offline areas"))
        self.offline_warn_spin = QSpinBox()
        self.offline_max_spin = QSpinBox()
        for spin in (self.offline_warn_spin, self.offline_max_spin):
            spin.setRange(10, 20_000)
            spin.setSingleStep(50)
            spin.setSuffix(" " + self.tr("MB"))
        offline_form = QFormLayout()
        offline_form.addRow(self.tr("Ask to confirm above"), self.offline_warn_spin)
        offline_form.addRow(self.tr("Refuse above"), self.offline_max_spin)
        offline_help = style.WrappedHelpLabel(
            self.tr(
                "Estimated volume of the layers downloaded for an area. The "
                "aerial photographs weigh the most: shrink the area rather "
                "than raising these limits."
            )
        )
        offline_layout = QVBoxLayout(offline_box)
        offline_layout.addLayout(offline_form)
        offline_layout.addWidget(offline_help)

        # --- Downloads -----------------------------------------------------
        # Thresholds of the Data section of the Mission tab (LiDAR HD tiles):
        # much heavier
        # than the offline areas, hence their own limits.
        download_box = QGroupBox(self.tr("Downloads"))
        self.download_warn_spin = QSpinBox()
        self.download_max_spin = QSpinBox()
        for spin in (self.download_warn_spin, self.download_max_spin):
            spin.setRange(10, 200_000)
            spin.setSingleStep(500)
            spin.setSuffix(" " + self.tr("MB"))
        download_form = QFormLayout()
        download_form.addRow(self.tr("Ask to confirm above"), self.download_warn_spin)
        download_form.addRow(self.tr("Refuse above"), self.download_max_spin)
        download_help = style.WrappedHelpLabel(
            self.tr(
                "Estimated volume of a download of data to keep (Mission tab). "
                "A LiDAR HD tile of 1 km² weighs about 16 MB per model."
            )
        )
        download_layout = QVBoxLayout(download_box)
        download_layout.addLayout(download_form)
        download_layout.addWidget(download_help)

        # --- Centipède RTK -----------------------------------------------
        # Range drawn around each base by the style of the layer "Centipède
        # RTK bases" (a rule computing the circles: a new value is drawn at
        # once, preferences.sync_rtk_range).
        rtk_box = QGroupBox(self.tr("Centipède RTK"))
        self.rtk_range_spin = QSpinBox()
        self.rtk_range_spin.setRange(5, 100)
        self.rtk_range_spin.setSingleStep(5)
        self.rtk_range_spin.setSuffix(" " + self.tr("km"))
        self.rtk_range_spin.setToolTip(
            self.tr(
                "Radius of the circle drawn around each base. 50 km is the "
                "range of the Centipède map; the RTK precision drops with the "
                "distance (about 1 cm per 10 km): 20 to 30 km is safer for "
                "centimetre work."
            )
        )
        self.range_scale_spin = QSpinBox()
        self.range_scale_spin.setRange(100_000, 20_000_000)
        self.range_scale_spin.setSingleStep(500_000)
        self.range_scale_spin.setPrefix("1:")
        self.range_scale_spin.setGroupSeparatorShown(True)
        self.range_scale_spin.setToolTip(
            self.tr(
                "The range circles are drawn from this scale. At 1:3,000,000 a "
                "circle of 50 km is about 3 cm across with France on screen; at "
                "smaller scales the circles overlap into a patch."
            )
        )
        rtk_form = QFormLayout(rtk_box)
        rtk_form.addRow(self.tr("Range of the bases"), self.rtk_range_spin)
        rtk_form.addRow(self.tr("Circles drawn from"), self.range_scale_spin)

        # --- Contour lines (objects) --------------------------------------
        # Scale from which the contour lines as objects are drawn: dense in
        # the mountains, they are only asked from that scale.
        contour_box = QGroupBox(self.tr("Contour lines (objects)"))
        self.contour_scale_spin = QSpinBox()
        self.contour_scale_spin.setRange(1_000, 500_000)
        self.contour_scale_spin.setSingleStep(5_000)
        self.contour_scale_spin.setPrefix("1:")
        self.contour_scale_spin.setGroupSeparatorShown(True)
        self.contour_scale_spin.setToolTip(
            self.tr(
                "The contour lines are drawn, and asked from the service, only "
                "from this scale. A smaller scale (larger number) shows them "
                "sooner, but they get slow to load and hard to read in the "
                "mountains."
            )
        )
        contour_form = QFormLayout(contour_box)
        contour_form.addRow(self.tr("Drawn from"), self.contour_scale_spin)

        # --- Map layers ---------------------------------------------------
        # Where the GeoPackages of the layers of the flight zones and of the
        # flight log are written (core/map_files.py).
        map_box = QGroupBox(self.tr("Layers of the zones and flight log"))
        self.map_location_combo = QComboBox()
        self.map_location_combo.addItem(
            self.tr("In the folder of the plugin"), map_files.PERSONAL
        )
        self.map_location_combo.addItem(
            self.tr("Next to the project"), map_files.PROJECT
        )
        map_form = QFormLayout()
        map_form.addRow(self.tr("Their files"), self.map_location_combo)
        map_help = style.WrappedHelpLabel(
            self.tr(
                "These layers are GeoPackage files, read-only, rewritten from "
                "the libraries. Next to the project, the project can be shared "
                "or taken to the field with them; until it is saved, they stay "
                "in the folder of the plugin (your QGIS profile)."
            )
        )
        map_layout = QVBoxLayout(map_box)
        map_layout.addLayout(map_form)
        map_layout.addWidget(map_help)

        weather_box = self._weather_box()

        # In a scroll area: the options dialog of QGIS is as high as its tallest
        # page, and did not fit on a screen 1080 pixels high. That of QGIS
        # does not change a number the mouse passes over while scrolling.
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.addWidget(libraries_box, 1)
        layout.addWidget(user_box)
        layout.addWidget(panel_box)
        layout.addWidget(map_box)
        layout.addWidget(offline_box)
        layout.addWidget(download_box)
        layout.addWidget(rtk_box)
        layout.addWidget(contour_box)
        layout.addWidget(weather_box)
        layout.addStretch()
        area = QgsScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(qenum(QFrame, "Shape.NoFrame"))
        area.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(area)

        self.add_button.clicked.connect(lambda: self.add_library())
        self.add_nextcloud_button.clicked.connect(self.add_from_nextcloud)
        self.remove_button.clicked.connect(self.remove_library)
        self.relocate_button.clicked.connect(self.relocate_library)
        self.add_found_button.clicked.connect(self.add_found_library)
        self.found_list.itemDoubleClicked.connect(lambda *_: self.add_found_library())
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.itemChanged.connect(lambda *_: self._refresh_default_combo())

    # ------------------------------------------------------------------
    # Weather
    # ------------------------------------------------------------------
    def _weather_box(self) -> QGroupBox:
        """The *Weather* group: the Weather section of the Mission tab, then one
        sub-group per service, each with its key and what it is for.

        The keys are kept encrypted in QGIS's authentication database
        (preferences.set_open_meteo_key, set_meteofrance_key).
        """
        box = QGroupBox(self.tr("Weather"))
        self.wind_check = QCheckBox(
            self.tr("Show the Weather section (forecast and maps)")
        )
        self.wind_limit_spin = QSpinBox()
        self.wind_limit_spin.setRange(0, 150)
        self.wind_limit_spin.setSingleStep(5)
        self.wind_limit_spin.setSuffix(" " + self.tr("km/h"))
        self.wind_limit_spin.setSpecialValueText(self.tr("none"))
        self.wind_limit_spin.setToolTip(
            self.tr(
                "Values above it are highlighted. Indicative: the limit is the "
                "one of the drone's manual."
            )
        )
        general = QFormLayout()
        general.addRow(self.wind_check)
        general.addRow(self.tr("Highlight the wind above"), self.wind_limit_spin)

        # Open-Meteo: the hourly table and its wind arrows. Its free service
        # is for non-commercial use only.
        self.wind_key_edit = QgsPasswordLineEdit()
        self.wind_key_edit.setToolTip(
            self.tr(
                "Open-Meteo API key, for a professional use (subscription). "
                "Kept encrypted in the QGIS authentication database."
            )
        )
        self.wind_forget_button = QPushButton(self.tr("Forget the key"))
        open_meteo = self._service_box(
            self.tr("Hourly forecast (Open-Meteo)"),
            self.wind_key_edit,
            self.wind_forget_button,
            self.tr(
                "Without a key, the free service: non-commercial use only. For "
                "a professional use, enter the key of an Open-Meteo "
                "subscription."
            ),
        )

        # Météo-France: the AROME maps (core/arome.py), with a free key.
        self.arome_key_edit = QgsPasswordLineEdit()
        self.arome_key_edit.setToolTip(
            self.tr(
                "Key of the Météo-France portal, subscribed to the AROME API. "
                "Kept encrypted in the QGIS authentication database."
            )
        )
        self.arome_forget_button = QPushButton(self.tr("Forget the key"))
        portal = f'<a href="{arome.PORTAL_URL}">portail-api.meteofrance.fr</a>'
        meteo_france = self._service_box(
            self.tr("AROME maps (Météo-France)"),
            self.arome_key_edit,
            self.arome_forget_button,
            self.tr(
                "Optional: a free key of {} (“AROME model” API), professional "
                "use included. It gives maps of the model: wind on every cell "
                "(about 1 km), temperature, precipitation and visibility."
            ).format(portal),
        )

        layout = QVBoxLayout(box)
        layout.addLayout(general)
        layout.addWidget(open_meteo)
        layout.addWidget(meteo_france)
        self.wind_forget_button.clicked.connect(lambda: self._forget_wind_key())
        self.arome_forget_button.clicked.connect(lambda: self._forget_arome_key())
        return box

    def _service_box(self, title: str, key_edit, forget_button, text: str):
        """The sub-group of one weather service: its API key, then the
        explanation (which may hold a link)."""
        box = QGroupBox(title)
        row = QHBoxLayout()
        row.addWidget(key_edit, 1)
        row.addWidget(forget_button)
        form = QFormLayout()
        form.addRow(self.tr("API key"), row)
        help_label = style.WrappedHelpLabel(text)
        help_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        help_label.setOpenExternalLinks(True)
        layout = QVBoxLayout(box)
        layout.addLayout(form)
        layout.addWidget(help_label)
        return box

    # ------------------------------------------------------------------
    # Libraries table
    # ------------------------------------------------------------------
    def _add_row(self, library: Library):
        """Append one library to the table.

        The table's signals are blocked while the row is filled: each
        setItem() emits itemChanged, whose slot reads the whole row, which
        is incomplete until the last cell is set.
        """
        blocked = self.table.blockSignals(True)
        try:
            self._fill_row(library)
        finally:
            self.table.blockSignals(blocked)
        self._update_columns()

    def _update_columns(self):
        """Show the Description column only when it can hold something.

        Only team libraries have a description; with the personal library
        alone, an empty column took a quarter of the table.
        """
        has_team = any(not library.personal for library in self._rows())
        self.table.setColumnHidden(COL_DESCRIPTION, not has_team)

    def _fill_row(self, library: Library):
        """Create the cells of a new row (signals blocked by the caller)."""
        row = self.table.rowCount()
        self.table.insertRow(row)
        name = QTableWidgetItem(
            self.tr("Personal") if library.personal else library.name
        )
        name.setData(LIBRARY_ROLE, library)
        description = QTableWidgetItem(library.description)
        if not library.personal:
            shared = self.tr(
                "Shared with the whole team: changing it here changes it for "
                "everyone using this library"
            )
            name.setToolTip(shared)
            description.setToolTip(shared)
        folder = QTableWidgetItem(str(library.root))
        folder.setToolTip(style.tooltip(str(library.root)))
        text, tooltip, warning = self._status(library)
        status = QTableWidgetItem(text)
        status.setToolTip(style.tooltip(tooltip))
        status.setData(WARNING_ROLE, bool(warning))
        if warning:
            # Icon and colour: the state is visible without the colour.
            icon = style.theme_icon("warning")
            if icon is not None:
                status.setIcon(icon)
            else:
                status.setText("⚠ " + text)
            status.setForeground(QBrush(style.warning_color(self.table)))
        flags = name.flags()
        read_only = flags & ~qenum(Qt, "ItemFlag.ItemIsEditable")
        # Only the name of a team library can be edited in place.
        if library.personal:
            name.setFlags(read_only)
            description.setFlags(read_only)
        folder.setFlags(read_only)
        status.setFlags(read_only)
        self.table.setItem(row, COL_NAME, name)
        self.table.setItem(row, COL_DESCRIPTION, description)
        self.table.setItem(row, COL_FOLDER, folder)
        self.table.setItem(row, COL_STATUS, status)

    def _status(self, library: Library) -> tuple[str, str, bool]:
        """Describe how a library is shared: (text, tooltip, is a warning).

        Uses the folders of the Nextcloud desktop client read when the page
        opened (see core/nextcloud.py); nothing is sent over the network.
        """
        if library.personal:
            return (
                self.tr("QGIS profile"),
                self.tr("Personal library, on this computer only"),
                False,
            )
        status = library_status(library.root, self._sync_folders)
        moved_to = self._moved_to(library)
        if moved_to is not None:
            return (
                self.tr("moved: found in {}").format(moved_to),
                self.tr(
                    "The folder of this library moved. Select it and click "
                    "Use the new folder."
                ),
                True,
            )
        if status.kind == "missing":
            return (
                self.tr("not found"),
                self.tr("The folder does not exist on this computer."),
                True,
            )
        if status.kind == "local":
            return (
                self.tr("local folder, not shared"),
                self.tr(
                    "This folder is not synchronised by the Nextcloud desktop "
                    "client: your colleagues will not see its content. "
                    "Choose a folder inside your Nextcloud folder "
                    "(Add from Nextcloud…), unless it is shared another way "
                    "(network drive...)."
                ),
                True,
            )
        if status.kind == "file_provider":
            text = self.tr("Nextcloud (macOS)")
        else:
            text = self.tr("Nextcloud ({})").format(
                status.folder.account or status.folder.local_path
            )
        problems = []
        if status.folder is not None and status.folder.paused:
            problems.append(self.tr("synchronisation paused"))
        if status.pending:
            problems.append(
                messages.counted(self.tr("{} file[|s] not downloaded"), status.pending)
            )
        elif status.needs_offline:
            problems.append(self.tr("virtual files"))
        conflicts = identity_conflicts(library.root)
        if conflicts:
            problems.append(self.tr("identity conflict"))
        if not problems:
            return text, self.tr("Synchronised by the Nextcloud desktop client."), False
        if conflicts and len(problems) == 1:
            return (
                "{} — {}".format(text, ", ".join(problems)),
                self.tr(
                    "Two versions of the library identity were saved at the "
                    "same time (Nextcloud conflict copy). The main file is "
                    "used; you can delete {} in the library folder."
                ).format(", ".join(p.name for p in conflicts)),
                True,
            )
        return (
            "{} — {}".format(text, ", ".join(problems)),
            self.tr(
                "Files of this library may be missing on this computer, for "
                "instance in the field without network. In the Nextcloud "
                "client, make this folder always available offline, and "
                "resume the synchronisation if it is paused."
            ),
            True,
        )

    def _rows(self) -> list[Library]:
        """Libraries of the table, with the names as edited."""
        libraries = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, COL_NAME)
            if item is None:
                continue  # row being created
            library = item.data(LIBRARY_ROLE)
            if not library.personal:
                name = item.text().strip() or Path(library.root).name
                cell = self.table.item(row, COL_DESCRIPTION)
                description = cell.text().strip() if cell is not None else ""
                library = Library(
                    name=name,
                    root=library.root,
                    id=library.id,
                    description=description,
                )
            libraries.append(library)
        return libraries

    def _refresh_default_combo(self, select_key=None):
        """Fill the default library combo from the table."""
        current = select_key or self.default_combo.currentData()
        self.default_combo.blockSignals(True)
        self.default_combo.clear()
        for library in self._rows():
            label = self.tr("Personal") if library.personal else library.name
            self.default_combo.addItem(label, library.key)
        index = self.default_combo.findData(current)
        self.default_combo.setCurrentIndex(max(index, 0))
        self.default_combo.blockSignals(False)

    def _update_buttons(self):
        """The personal library cannot be removed."""
        rows = self.table.selectionModel().selectedRows()
        library = (
            self.table.item(rows[0].row(), COL_NAME).data(LIBRARY_ROLE)
            if rows
            else None
        )
        self.remove_button.setEnabled(library is not None and not library.personal)
        self.relocate_button.setEnabled(
            library is not None and self._moved_to(library) is not None
        )

    def add_from_nextcloud(self):
        """Add a team library inside a folder synchronised by Nextcloud.

        The folders of the Nextcloud desktop client are read from its
        configuration file; the user picks one (if there are several), then
        chooses or creates the team folder inside it.
        """
        self._sync_folders = read_sync_folders()
        if not self._sync_folders:
            inform(
                self,
                self.tr("Team library"),
                self.tr(
                    "No folder synchronised by the Nextcloud desktop client was "
                    "found on this computer. Install and configure the client, "
                    "or use Add a team library… to choose the folder by hand."
                ),
            )
            return
        folder = self._sync_folders[0]
        if len(self._sync_folders) > 1:
            labels = [
                f"{f.local_path}  ({f.account})" if f.account else str(f.local_path)
                for f in self._sync_folders
            ]
            label, ok = QInputDialog.getItem(
                self,
                self.tr("Team library"),
                self.tr("Nextcloud folder:"),
                labels,
                0,
                False,
            )
            if not ok:
                return
            folder = self._sync_folders[labels.index(label)]
        chosen = QFileDialog.getExistingDirectory(
            self,
            self.tr("Choose or create the team folder inside your Nextcloud folder"),
            str(folder.local_path),
        )
        if chosen:
            self.add_library(folder=chosen)

    def add_library(self, folder: str | None = None, name: str | None = None):
        """Add a team library (asks for the folder and the name).

        :param folder: folder to add without asking (tests).
        :param name: name to give without asking (tests).
        """
        if folder is None:
            folder = QFileDialog.getExistingDirectory(
                self, self.tr("Folder of the team library"), str(Path.home())
            )
            if not folder:
                return
        library = Library(name="", root=Path(folder))
        if any(existing.key == library.key for existing in self._rows()):
            inform(
                self,
                self.tr("Team library"),
                self.tr("This folder is already in the list."),
            )
            return
        info = find_info(Path(folder))
        if info is not None:
            # An existing team library: its shared name and description are
            # used, so that everyone sees the same.
            self._add_row(
                Library(
                    name=info.name,
                    root=Path(folder),
                    id=info.id,
                    description=info.description,
                )
            )
            self._refresh_default_combo()
            self._refresh_found()
            return
        if name is None:
            name, ok = QInputDialog.getText(
                self,
                self.tr("Team library"),
                self.tr("Name of the library:"),
                qenum(QLineEdit, "EchoMode.Normal"),
                Path(folder).name,
            )
            if not ok:
                return
        # A new team library: its identity file is created when the settings
        # are applied (nothing is written if the dialog is cancelled).
        self._add_row(
            Library(name=name.strip() or Path(folder).name, root=Path(folder))
        )
        self._refresh_default_combo()
        self._refresh_found()

    def _moved_to(self, library: Library):
        """New folder of a team library whose folder is missing, if found."""
        if library.personal or Path(library.root).is_dir():
            return None
        moved = find_moved(library.id, getattr(self, "_found", []))
        return (
            moved if moved is not None and Path(moved) != Path(library.root) else None
        )

    def relocate_library(self):
        """Point the selected library at the folder where it was found."""
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        row = rows[0].row()
        library = self.table.item(row, COL_NAME).data(LIBRARY_ROLE)
        new_root = self._moved_to(library)
        if new_root is None:
            return
        self.table.removeRow(row)
        info = find_info(new_root)
        self._add_row(
            Library(
                name=info.name if info else library.name,
                root=Path(new_root),
                id=library.id,
                description=info.description if info else library.description,
            )
        )
        self._refresh_default_combo()
        self._update_buttons()

    def _refresh_found(self):
        """List the discovered libraries that are not in the table yet."""
        rows = self._rows()
        known_ids = {lib.id for lib in rows if lib.id}
        known_keys = {lib.key for lib in rows}
        self.found_list.clear()
        for found in self._found:
            library = Library(name=found.info.name, root=found.root)
            if found.info.id in known_ids or library.key in known_keys:
                continue
            text = self.tr("{} — created by {} — {}").format(
                found.info.name, found.info.created_by or "?", found.root
            )
            item = QListWidgetItem(text)
            item.setData(LIBRARY_ROLE, str(found.root))
            item.setToolTip(style.tooltip(found.info.description or found.info.name))
            self.found_list.addItem(item)
        visible = self.found_list.count() > 0
        self.found_label.setVisible(visible)
        self.found_list.setVisible(visible)
        self.add_found_button.setVisible(visible)

    def add_found_library(self):
        """Add the discovered library selected in the list."""
        item = self.found_list.currentItem()
        if item is not None:
            self.add_library(folder=item.data(LIBRARY_ROLE))

    def remove_library(self):
        """Remove the selected team library from the list (no file deleted)."""
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        row = rows[0].row()
        if self.table.item(row, COL_NAME).data(LIBRARY_ROLE).personal:
            return
        self.table.removeRow(row)
        self._update_columns()
        self._refresh_default_combo()
        self._refresh_found()

    def _write_identity(self, library: Library) -> Library:
        """Create or update the shared identity file of a team library.

        :return: the library with its identifier (and, if the user kept a
            colleague's version, that version's name and description).
        """
        root = Path(library.root)
        if not root.is_dir():
            return library  # unavailable: nothing to write now
        user = preferences.user_name()
        try:
            info = load_info(root) if info_path(root).exists() else None
            if info is None:
                info = create_info(root, library.name, library.description, user)
            elif (info.name, info.description) != (library.name, library.description):
                info.name, info.description = library.name, library.description
                info.touch(user)
                try:
                    save_info(root, info)
                except ItemChangedError as exc:
                    if self._ask_overwrite(library, exc):
                        save_info(root, info, force=True)
                    elif exc.current is not None:
                        info = exc.current
        except (OSError, ItemFormatError) as exc:
            PlgLogger.log(
                self.tr("Could not write the identity of library '{}': {}").format(
                    library.name, str(exc)
                ),
                WARNING,
                push=True,
            )
            return library
        return Library(
            name=info.name, root=root, id=info.id, description=info.description
        )

    def _ask_overwrite(self, library: Library, error: ItemChangedError) -> bool:
        """Ask before overwriting a colleague's change of the library."""
        who = error.current.modified_by if error.current else ""
        return ask_yes_no(
            self,
            self.tr("Library changed"),
            self.tr(
                "The library '{}' was renamed or described by {} since this "
                "page was opened. Replace their change with yours?"
            ).format(library.name, who or self.tr("someone else")),
        )

    # ------------------------------------------------------------------
    # Load / apply
    # ------------------------------------------------------------------
    def _load(self):
        """Show the current preferences."""
        self.table.setRowCount(0)
        for library in preferences.libraries():
            self._add_row(library)
        self._refresh_default_combo(preferences.default_library().key)
        custom = preferences.user_name()
        self.user_edit.setText(
            "" if custom == preferences.system_user_name() else custom
        )
        warn, limit = preferences.offline_thresholds()
        self.offline_warn_spin.setValue(warn // 2**20)
        self.offline_max_spin.setValue(limit // 2**20)
        warn, limit = preferences.download_thresholds()
        self.download_warn_spin.setValue(warn // 2**20)
        self.download_max_spin.setValue(limit // 2**20)
        self.intros_check.setChecked(preferences.show_intros())
        self.narrow_tabs_combo.setCurrentIndex(
            self.narrow_tabs_combo.findData(preferences.narrow_tabs())
        )
        self.map_location_combo.setCurrentIndex(
            self.map_location_combo.findData(preferences.map_location())
        )
        self.wind_check.setChecked(preferences.wind_enabled())
        self.wind_limit_spin.setValue(preferences.wind_limit_kmh())
        self.rtk_range_spin.setValue(preferences.rtk_range_km())
        self.contour_scale_spin.setValue(preferences.contour_min_scale())
        self.range_scale_spin.setValue(preferences.range_min_scale())
        self._show_wind_key()
        self._refresh_found()
        self._update_buttons()

    def _show_wind_key(self) -> None:
        """The key is never shown back: only whether one is saved."""
        self.wind_key_edit.clear()
        saved = preferences.has_open_meteo_key()
        self.wind_key_edit.setPlaceholderText(
            self.tr("Key saved (encrypted)")
            if saved
            else self.tr("No key: non-commercial use")
        )
        self.wind_forget_button.setEnabled(saved)
        self.arome_key_edit.clear()
        saved = preferences.has_meteofrance_key()
        self.arome_key_edit.setPlaceholderText(
            self.tr("Key saved (encrypted)")
            if saved
            else self.tr("No key: wind map only, from Open-Meteo")
        )
        self.arome_forget_button.setEnabled(saved)

    def _forget_wind_key(self) -> None:
        preferences.set_open_meteo_key("")
        self._show_wind_key()

    def _forget_arome_key(self) -> None:
        preferences.set_meteofrance_key("")
        self._show_wind_key()

    def apply(self):
        """Save the settings (called by QGIS when the user clicks OK).

        For each available team library, the shared identity file is
        created (new library) or updated (name or description changed),
        never overwriting a colleague's change without asking.
        """
        preferences.set_user_name(self.user_edit.text())
        preferences.set_offline_thresholds(
            self.offline_warn_spin.value(), self.offline_max_spin.value()
        )
        preferences.set_download_thresholds(
            self.download_warn_spin.value(), self.download_max_spin.value()
        )
        preferences.set_narrow_tabs(self.narrow_tabs_combo.currentData())
        preferences.set_show_intros(self.intros_check.isChecked())
        preferences.set_map_location(self.map_location_combo.currentData())
        preferences.set_wind_enabled(self.wind_check.isChecked())
        preferences.set_wind_limit_kmh(self.wind_limit_spin.value())
        if self.rtk_range_spin.value() != preferences.rtk_range_km():
            preferences.set_rtk_range_km(self.rtk_range_spin.value())
            layer_loader.repaint_range()
        scales_changed = False
        if self.contour_scale_spin.value() != preferences.contour_min_scale():
            preferences.set_contour_min_scale(self.contour_scale_spin.value())
            scales_changed = True
        if self.range_scale_spin.value() != preferences.range_min_scale():
            preferences.set_range_min_scale(self.range_scale_spin.value())
            scales_changed = True
        if scales_changed:
            layer_loader.apply_min_scales()
        # An empty field keeps the saved key (it is never shown back).
        key = self.wind_key_edit.text().strip()
        if key and not preferences.set_open_meteo_key(key):
            PlgLogger.log(
                self.tr(
                    "The Open-Meteo key could not be saved: set a master "
                    "password for the QGIS authentication database first."
                ),
                WARNING,
                push=True,
            )
        key = self.arome_key_edit.text().strip()
        if key and not preferences.set_meteofrance_key(key):
            PlgLogger.log(
                self.tr(
                    "The Météo-France key could not be saved: set a master "
                    "password for the QGIS authentication database first."
                ),
                WARNING,
                push=True,
            )
        libraries = [
            lib if lib.personal else self._write_identity(lib) for lib in self._rows()
        ]
        preferences.set_team_libraries([lib for lib in libraries if not lib.personal])
        key = self.default_combo.currentData()
        default = next((lib for lib in libraries if lib.key == key), None)
        preferences.set_default_library(default)
        if self._on_apply is not None:
            self._on_apply()


class SettingsPageFactory(QgsOptionsWidgetFactory):
    """Registers the Télépilote FR page in the QGIS options dialog."""

    def __init__(self, on_apply=None):
        """:param on_apply: passed to every page created (see SettingsPage)."""
        super().__init__()
        self._on_apply = on_apply
        self.setTitle(__title__)

    def icon(self):
        # Shown at list-item size in the options dialog: the small icon.
        return style.plugin_icon("plugin")

    def createWidget(self, parent):  # noqa: N802 - QGIS API
        return SettingsPage(parent, on_apply=self._on_apply)

    def title(self):
        return __title__

    def helpId(self):  # noqa: N802 - QGIS API
        return f"{__uri_documentation__.rstrip('/')}/settings/"
