# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Drones* section of the Team tab: the team's drone inventory.

Layout (for a narrow panel, often tabified next to FlyPath's)::

    [New drone…] [filter…………………………………]
    +--------------------------------------+
    | Lab M3E                           ⇄  |  two-line list: name, then
    |   DJI Mavic 3E · C2 · UAS-FR-123456  |  model · class · registration
    +--------------------------------------+
    | details of the selected drone, its   |
    | reminders and what other plugins say |
    +--------------------------------------+
    [         Edit…          ] [⚠ Resolve…] [⋯]
    Libraries: Personal, Team          [▤][⚙]

The "⋯" menu (and a right click on a row) holds duplicate, copy to
another library, import, export and delete.

A card describes a real aircraft (see :mod:`Telepilot_FR.core.drone`) so
that the team shares the list of its drones with their registrations.
Drones live in the ``drones`` sub-folder of the libraries and get the
protections of shared folders: author of each change, no silent overwrite
of a colleague's change, Nextcloud conflict copies resolved by the user.

Other plugins may add their own information to each drone (a badge on the
row, paragraphs in the details, a warning before deletion) through
:func:`Telepilot_FR.api.register_drone_annotator`.
"""

from __future__ import annotations

import html
from datetime import date
from pathlib import Path

from qgis.PyQt.QtCore import Qt, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTextBrowser,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import annotators, flypath
from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core import drone as drone_rules
from Telepilot_FR.core.drone import Drone, public_dict
from Telepilot_FR.core.item import ItemFormatError, slugify
from Telepilot_FR.core.item_store import (
    ItemChangedError,
    ItemEntry,
    ItemStoreError,
    file_hash,
)
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.nextcloud import pending_files
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.dialogs import ask_yes_no, plain_box
from Telepilot_FR.gui.drone_dialog import DroneDialog
from Telepilot_FR.gui.list_view import (
    BADGES_ROLE,
    PATH_ROLE,
    STATE_CONFLICT,
    STATE_ERROR,
    STATE_ROLE,
    SUBTITLE_ROLE,
    EmptyState,
    row_height,
    setup_two_line_tree,
)
from Telepilot_FR.gui.messages import local_time
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import QAction, qenum
from Telepilot_FR.toolbelt.events import events
from Telepilot_FR.toolbelt.log_handler import CRITICAL, SUCCESS, WARNING, PlgLogger

(
    COL_NAME,
    COL_MODEL,
    COL_CLASS,
    COL_SERIAL,
    COL_REGISTRATION,
    COL_LIBRARY,
    COL_MODIFIED,
    COL_AUTHOR,
) = range(8)

#: Largest share of the page height given to the list (the details below
#: keep the rest), when the list is sized to its rows.
MAX_LIST_SHARE = 0.55


class DronesPage(QWidget):
    """List and edit the drones of every library."""

    #: Emitted after any change of the inventory made from this page.
    dronesChanged = pyqtSignal()  # noqa: N815 - Qt signal naming
    #: The list was read again, whoever changed the libraries.
    listed = pyqtSignal()

    def __init__(self, parent=None, settings_opener=None, models_provider=None):
        """
        :param parent: parent widget.
        :param settings_opener: callable opening the settings page.
        :param models_provider: callable returning ``(models, current)``,
            FlyPath's drone models and the one selected in FlyPath
            (defaults to :func:`Telepilot_FR.core.flypath.drone_models`;
            the tests give their own).
        """
        super().__init__(parent)
        self._settings_opener = settings_opener
        self._models_provider = models_provider or flypath.drone_models
        self.libraries: list[Library] = []
        self._available: list[Library] = []
        self._entries: dict[str, tuple[ItemEntry, Library]] = {}
        self._reported_pending: set = set()
        # True once the user dragged the splitter (see _fit_splitter).
        self._splitter_moved = False
        self._build_ui()
        self.reload_libraries()

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        """Create the widgets and connect their signals.

        Designed for a narrow panel: a two-line list, one main text
        button, the other actions in a "⋯" menu and on right click, and an
        explanation when the list is empty.
        """
        self.new_button = QPushButton(self.tr("New drone…"))
        self.new_button.setToolTip(self.tr("Add a drone to the inventory"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(self.tr("Filter…"))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setToolTip(
            self.tr(
                "Search the names, models, classes, serial numbers, "
                "registrations and notes"
            )
        )
        top = QHBoxLayout()
        top.addWidget(self.new_button)
        top.addWidget(self.filter_edit, 1)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(
            [
                self.tr("Name"),
                self.tr("Model"),
                self.tr("Class"),
                self.tr("Serial number"),
                self.tr("AlphaTango registration"),
                self.tr("Library"),
                self.tr("Modified"),
                self.tr("Modified by"),
            ]
        )
        setup_two_line_tree(self.tree)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(COL_NAME, qenum(Qt, "SortOrder.AscendingOrder"))

        self.details = QTextBrowser()
        self.splitter = QSplitter(qenum(Qt, "Orientation.Vertical"))
        self.splitter.addWidget(self.tree)
        self.splitter.addWidget(self.details)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 1)

        self.empty_state = EmptyState(
            self.tr("No drone yet"),
            self.tr(
                "Describe your team's drones here: model, class, mass, serial "
                "number, operator number, AlphaTango registration and "
                "electronic signalling device. In a team library, everyone "
                "sees the same list."
            ),
            self.tr("Add a drone…"),
        )
        self.stack = QStackedWidget()
        self.stack.addWidget(self.splitter)
        self.stack.addWidget(self.empty_state)

        self.edit_button = QPushButton(self.tr("Edit…"))
        self.edit_button.setToolTip(self.tr("Edit the selected drone"))
        self.edit_button.setSizePolicy(
            qenum(QSizePolicy, "Policy.Expanding"), qenum(QSizePolicy, "Policy.Fixed")
        )
        self.resolve_button = style.tool_button(
            "resolve",
            self.tr("Resolve the conflict: choose which version to keep"),
            text=self.tr("Resolve…"),
        )
        self.duplicate_action = QAction(self.tr("Duplicate…"), self)
        self.copy_action = QAction(self.tr("Copy to another library…"), self)
        self.import_action = QAction(self.tr("Import…"), self)
        self.export_action = QAction(self.tr("Export…"), self)
        self.delete_action = QAction(self.tr("Delete…"), self)
        for action, icon in (
            (self.duplicate_action, "duplicate"),
            (self.import_action, "import"),
            (self.export_action, "export"),
            (self.delete_action, "delete"),
        ):
            if style.theme_icon(icon) is not None:
                action.setIcon(style.theme_icon(icon))
        self.more_menu = QMenu(self)
        for action in (
            self.duplicate_action,
            self.copy_action,
            None,
            self.import_action,
            self.export_action,
            None,
            self.delete_action,
        ):
            if action is None:
                self.more_menu.addSeparator()
            else:
                self.more_menu.addAction(action)
        self.more_button = style.tool_button("more", self.tr("More actions"))
        self.more_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        self.more_button.setMenu(self.more_menu)
        actions_row = QHBoxLayout()
        actions_row.addWidget(self.edit_button, 1)
        actions_row.addWidget(self.resolve_button)
        actions_row.addWidget(self.more_button)

        self.libraries_label = style.help_label("")
        self.open_folder_button = style.tool_button(
            "folder", self.tr("Open the folder of the selected drone's library")
        )
        self.settings_button = style.tool_button(
            "settings", self.tr("Settings: libraries and user name")
        )
        self.settings_button.setVisible(self._settings_opener is not None)
        folder_row = QHBoxLayout()
        folder_row.addWidget(self.libraries_label, 1)
        folder_row.addWidget(self.open_folder_button)
        folder_row.addWidget(self.settings_button)

        layout = QVBoxLayout(self)
        self.intro_label = style.intro_label(
            self.tr(
                "The cards of the drones: class, numbers, insurance, upkeep. The "
                "checks use them."
            )
        )
        layout.addWidget(self.intro_label)
        layout.addLayout(top)
        layout.addWidget(self.stack, 1)
        layout.addLayout(actions_row)
        layout.addLayout(folder_row)

        self.new_button.clicked.connect(self.new_drone)
        self.empty_state.button.clicked.connect(self.new_drone)
        self.filter_edit.textChanged.connect(self._apply_filter)
        self.tree.itemSelectionChanged.connect(self._on_selection_changed)
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit_selected())
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        self.splitter.splitterMoved.connect(self._on_splitter_moved)
        self.edit_button.clicked.connect(self.edit_selected)
        self.resolve_button.clicked.connect(self.resolve_selected_conflict)
        self.duplicate_action.triggered.connect(lambda *_: self.duplicate_selected())
        self.copy_action.triggered.connect(lambda *_: self.copy_selected())
        self.delete_action.triggered.connect(lambda *_: self.delete_selected())
        self.import_action.triggered.connect(lambda *_: self.import_files())
        self.export_action.triggered.connect(lambda *_: self.export_selected())
        self.open_folder_button.clicked.connect(self.open_folder)
        self.settings_button.clicked.connect(lambda: self._settings_opener())

    def showEvent(self, event):  # noqa: N802 - Qt override
        """Re-read the folders each time the page is shown.

        Changes made by colleagues arrive through Nextcloud without any
        notification: showing the page is the moment to look for them.
        """
        super().showEvent(event)
        self.refresh(self._selected_path())

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        """Keep the list sized to its content when the dock is resized."""
        super().resizeEvent(event)
        self._fit_splitter()

    def _on_splitter_moved(self, *_):
        """The user sized the list: stop sizing it automatically."""
        self._splitter_moved = True

    def _fit_splitter(self):
        """Give the list the height of its rows (at least three).

        A list taking half of a tall panel with two drones in it wastes the
        space of the details; a long list is limited to
        :data:`MAX_LIST_SHARE` of the height. Once the user has dragged the
        splitter, their choice is kept.
        """
        total = self.splitter.height()
        if self._splitter_moved or total < 100:
            return
        rows = sum(
            1
            for index in range(self.tree.topLevelItemCount())
            if not self.tree.topLevelItem(index).isHidden()
        )
        wanted = max(rows, 3) * row_height(self.tree) + 2 * self.tree.frameWidth() + 2
        wanted = min(wanted, int(total * MAX_LIST_SHARE))
        self.splitter.setSizes([wanted, max(total - wanted, 1)])

    def _show_context_menu(self, position):
        """Right click on a row: every action on this drone."""
        item = self.tree.itemAt(position)
        if item is None:
            return
        self.tree.setCurrentItem(item)
        self.context_menu().exec(self.tree.viewport().mapToGlobal(position))

    def context_menu(self) -> QMenu:
        """Menu of every action on the selected drone."""
        menu = QMenu(self)
        for text, button in (
            (self.tr("Edit…"), self.edit_button),
            (self.tr("Resolve the conflict…"), self.resolve_button),
        ):
            if button.isHidden():
                continue
            action = menu.addAction(text)
            action.setEnabled(button.isEnabled())
            action.triggered.connect(lambda _checked=False, b=button: b.click())
        menu.addSeparator()
        for action in self.more_menu.actions():
            menu.addAction(action)
        return menu

    # ------------------------------------------------------------------
    # Libraries and list
    # ------------------------------------------------------------------
    def reload_libraries(self):
        """Read the list of libraries from the settings and refresh."""
        self.libraries = preferences.libraries()
        self.refresh(self._selected_path())

    def save_data(self, drone_id: str, key: str, value) -> bool:
        """Keep ``value`` (JSON; None removes it) for another plugin with this
        drone; False if the card was not found or not written."""
        found = next(
            (
                (entry, library)
                for entry, library in self._entries.values()
                if entry.ok and not entry.is_conflict and entry.item.id == drone_id
            ),
            None,
        )
        if found is None:
            return False
        entry, library = found
        store = library.drone_store()
        try:
            # As it is now: a colleague may have saved it since the list.
            drone = store.load(entry.path)
            if drone.plugins.get(key) == value:
                return True
            if value is None:
                drone.plugins.pop(key, None)
            else:
                drone.plugins[key] = value
            drone.touch(preferences.user_name())
            store.save(drone)
        except (OSError, ItemStoreError, ItemFormatError) as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
            return False
        self._changed(self._selected_path())
        return True

    def cards_copied(self) -> None:
        """Drones were copied to a team library by another page."""
        self._changed(self._selected_path())

    def library_label(self, library: Library) -> str:
        """Name shown for a library (the personal one is translated)."""
        return self.tr("Personal") if library.personal else library.name

    def _available_libraries(self) -> list[Library]:
        """Reachable libraries, computed once per refresh.

        ``Library.available`` reads the disk; a disconnected network drive
        can make it slow, so it is not called once per action.
        """
        return list(self._available)

    def _library_of(self, path) -> Library | None:
        found = self._entries.get(str(path))
        if found is not None:
            return found[1]
        for library in self.libraries:
            if Path(path).parent == library.drones_dir:
                return library
        return None

    def _store_of(self, path):
        library = self._library_of(path) or preferences.personal_library()
        return library.drone_store()

    def drones(self) -> list[tuple[Drone, Library]]:
        """Every readable drone (conflict copies excluded), with its library."""
        return [
            (entry.item, library)
            for entry, library in self._entries.values()
            if entry.ok and not entry.is_conflict
        ]

    def refresh(self, select_path=None):
        """Reload the list from every library."""
        labels = []
        self.tree.setSortingEnabled(False)
        self.tree.clear()
        self._entries.clear()
        selected_item = None
        self._available = [lib for lib in self.libraries if lib.available()]
        available_keys = {lib.key for lib in self._available}
        for library in self.libraries:
            label = self.library_label(library)
            if library.key not in available_keys:
                labels.append(self.tr("{} (unavailable)").format(label))
                continue
            pending = len(pending_files(library.drones_dir))
            if pending:
                # Nextcloud virtual files: present on the server, not here.
                labels.append(messages.pending_label(label, pending))
                if (library.key, pending) not in self._reported_pending:
                    self._reported_pending.add((library.key, pending))
                    PlgLogger.log(
                        messages.pending_message(label, pending), WARNING, push=True
                    )
            else:
                labels.append(label)
            for entry in library.drone_store().list_items():
                item = self._make_item(entry, library, label)
                self.tree.addTopLevelItem(item)
                self._entries[str(entry.path)] = (entry, library)
                if select_path is not None and Path(select_path) == entry.path:
                    selected_item = item
        self.tree.setSortingEnabled(True)
        self.libraries_label.setText(self.tr("Libraries: {}").format(", ".join(labels)))
        empty = self.tree.topLevelItemCount() == 0
        self.stack.setCurrentWidget(self.empty_state if empty else self.splitter)
        self.filter_edit.setEnabled(not empty)
        if selected_item is not None:
            self.tree.setCurrentItem(selected_item)
        self._apply_filter(self.filter_edit.text())
        self._on_selection_changed()
        self.listed.emit()

    def _make_item(
        self, entry: ItemEntry, library: Library, library_label: str
    ) -> QTreeWidgetItem:
        """Build the row of one drone (or of an unreadable file)."""
        item = QTreeWidgetItem()
        item.setData(COL_NAME, PATH_ROLE, str(entry.path))
        item.setText(COL_LIBRARY, library_label)
        item.setData(COL_NAME, BADGES_ROLE, [] if library.personal else ["team"])
        if not entry.ok:
            item.setText(COL_NAME, entry.path.name)
            item.setText(COL_MODEL, self.tr("unreadable"))
            item.setData(COL_NAME, SUBTITLE_ROLE, self.tr("Unreadable file"))
            item.setData(COL_NAME, STATE_ROLE, STATE_ERROR)
            item.setToolTip(COL_NAME, style.tooltip(entry.error or ""))
            return item
        drone = entry.item
        item.setText(COL_NAME, drone.name)
        item.setText(COL_MODEL, drone.full_model)
        item.setText(COL_CLASS, messages.class_label(drone.class_mark))
        item.setText(COL_SERIAL, drone.serial)
        item.setText(COL_REGISTRATION, drone.registration)
        item.setText(COL_MODIFIED, local_time(drone.modified))
        item.setText(COL_AUTHOR, drone.modified_by)
        tooltip = [
            drone.notes or drone.name,
            self.tr("Library: {}").format(library_label),
            self.tr("Modified on {} by {}").format(
                local_time(drone.modified), drone.modified_by or "?"
            ),
        ]
        if entry.is_conflict:
            item.setText(COL_MODEL, self.tr("conflict"))
            item.setData(COL_NAME, STATE_ROLE, STATE_CONFLICT)
            item.setData(
                COL_NAME, SUBTITLE_ROLE, self.tr("Synchronisation conflict: resolve it")
            )
        else:
            badges = [a.badge for a in annotators.annotations(drone) if a.badge]
            # A paper out of date, or soon (core/deadline.py).
            state = deadlines.worst_state(drone.deadlines, date.today())
            if state == deadlines.EXPIRED:
                badges.insert(0, "✕ " + self.tr("paper out of date"))
            elif state == deadlines.SOON:
                badges.insert(0, "⚠ " + self.tr("paper to renew"))
            item.setData(
                COL_NAME,
                SUBTITLE_ROLE,
                " · ".join(
                    part
                    for part in (
                        drone.full_model,
                        messages.class_label(drone.class_mark),
                        drone.registration or drone.serial,
                        *badges,
                    )
                    if part
                ),
            )
            if drone_rules.reminders(drone):
                tooltip.append(self.tr("Some information needs checking"))
        item.setToolTip(COL_NAME, style.tooltip("\n".join(tooltip)))
        return item

    def _apply_filter(self, text: str):
        needle = text.strip().casefold()
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            found = self._entries.get(item.data(COL_NAME, PATH_ROLE))
            haystack = " ".join(item.text(c) for c in range(self.tree.columnCount()))
            if found is not None and found[0].ok:
                drone = found[0].item
                haystack += " ".join(
                    ("", drone.notes, drone.operator_number, drone.signalling_id)
                )
            item.setHidden(bool(needle) and needle not in haystack.casefold())
        self._fit_splitter()

    def _selected_path(self):
        items = self.tree.selectedItems()
        return Path(items[0].data(COL_NAME, PATH_ROLE)) if items else None

    def _selected_entry(self) -> ItemEntry | None:
        path = self._selected_path()
        found = self._entries.get(str(path)) if path else None
        return found[0] if found else None

    def _on_selection_changed(self):
        entry = self._selected_entry()
        ok = entry is not None and entry.ok
        conflict = ok and entry.is_conflict
        self.edit_button.setEnabled(ok and not conflict)
        self.duplicate_action.setEnabled(ok)
        self.copy_action.setEnabled(ok and len(self._available_libraries()) > 1)
        self.export_action.setEnabled(ok)
        self.delete_action.setEnabled(entry is not None)
        self.resolve_button.setVisible(bool(conflict))
        self.details.setHtml(self._details_html(entry))

    def refresh_annotations(self):
        """Redraw with the current annotators (one was added or removed)."""
        self.refresh(self._selected_path())

    def _details_html(self, entry) -> str:
        """The details pane: fields, reminders, other plugins' lines."""
        esc = html.escape
        if entry is None:
            return "<p><i>{}</i></p>".format(
                esc(self.tr("Select a drone, or add one with New drone…"))
            )
        if not entry.ok:
            return "<p><b>{}</b></p><p>{}</p>".format(
                esc(self.tr("This file cannot be read:")), esc(entry.error or "")
            )
        drone = entry.item
        parts = [f"<h3>{esc(drone.name)}</h3>"]
        if entry.is_conflict:
            parts.append(
                '<p style="color:{};"><b>⚠ {}</b></p>'.format(
                    style.css(style.warning_color(self.details)),
                    esc(
                        self.tr(
                            "Conflict copy of {} created by the synchronisation "
                            "of the folder: two versions were saved at the same "
                            "time. Use Resolve… to keep one, the other "
                            "or both."
                        ).format(entry.conflict_of.name)
                    ),
                )
            )
        signalling = messages.signalling_label(drone.signalling)
        if drone.signalling_id:
            signalling = " – ".join(p for p in (signalling, drone.signalling_id) if p)
        rows = [
            (self.tr("Model"), drone.full_model),
            (self.tr("Class"), messages.class_label(drone.class_mark)),
            (self.tr("Take-off mass"), messages.mass_text(drone.mass_g)),
            (self.tr("Serial number"), drone.serial),
            (self.tr("Operator number"), drone.operator_number),
            (self.tr("AlphaTango registration"), drone.registration),
            (self.tr("Signalling device"), signalling),
        ]
        parts.append(
            '<table cellspacing="0" cellpadding="2">{}</table>'.format(
                "".join(
                    f"<tr><td>{esc(label)}</td><td><b>{esc(value or '–')}</b></td></tr>"
                    for label, value in rows
                )
            )
        )
        if drone.deadlines:
            today = date.today()
            parts.append(
                "<p>{}</p>".format(
                    "<br>".join(
                        esc(messages.deadline_line(d, today)) for d in drone.deadlines
                    )
                )
            )
        codes = drone_rules.reminders(drone)
        if codes:
            parts.append(
                '<p style="color:{};">{}</p>'.format(
                    style.css(style.warning_color(self.details)),
                    "<br>".join(
                        "⚠ " + esc(messages.reminder_text(code)) for code in codes
                    ),
                )
            )
            muted = style.css(style.muted_color(self.details))
            notice = esc(messages.reminders_notice())
            parts.append(f'<p style="color:{muted};"><small>{notice}</small></p>')
        if drone.notes:
            parts.append("<p>{}</p>".format(esc(drone.notes).replace("\n", "<br>")))
        if not entry.is_conflict:
            for annotation in annotators.annotations(drone):
                parts.extend(f"<p>{esc(line)}</p>" for line in annotation.lines)
        library = self._library_of(entry.path)
        parts.append(
            '<p style="color:{};"><small>{}</small></p>'.format(
                style.css(style.muted_color(self.details)),
                esc(
                    self.tr("Modified {} by {} · library {}").format(
                        messages.relative_time(drone.modified),
                        drone.modified_by or "?",
                        self.library_label(library) if library else "?",
                    )
                ),
            )
        )
        return "".join(parts)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _ask(self, title: str, text: str) -> bool:
        # Plain text: names typed by colleagues are never read as HTML.
        return ask_yes_no(self, title, text)

    def _choose_library(self, title, exclude=None):
        candidates = [
            lib
            for lib in self._available_libraries()
            if exclude is None or lib.key != exclude.key
        ]
        if len(candidates) <= 1:
            return candidates[0] if candidates else None
        labels = [self.library_label(lib) for lib in candidates]
        default = preferences.default_library().key
        current = next((i for i, lib in enumerate(candidates) if lib.key == default), 0)
        label, ok = QInputDialog.getItem(
            self, title, self.tr("Library:"), labels, current, False
        )
        return candidates[labels.index(label)] if ok else None

    def _write(self, drone, action):
        """Run a store write, asking before overwriting a colleague's change."""
        try:
            return action(False)
        except ItemChangedError as exc:
            if exc.current is None:
                question = self.tr(
                    "'{}' was deleted from the library since you opened it. "
                    "Save it again?"
                ).format(drone.name)
            else:
                question = self.tr(
                    "'{}' was changed by {} on {} since you opened it. "
                    "Overwrite their changes with yours?"
                ).format(
                    drone.name,
                    exc.current.modified_by or self.tr("someone else"),
                    local_time(exc.current.modified),
                )
            if not self._ask(self.tr("Drone changed"), question):
                self.refresh(drone.path)
                return None
            try:
                return action(True)
            except (OSError, ItemStoreError) as exc2:
                error = exc2
        except (OSError, ItemStoreError) as exc:
            error = exc
        PlgLogger.log(
            self.tr("Could not save drone '{}': {}").format(drone.name, str(error)),
            CRITICAL,
            push=True,
        )
        return None

    def _changed(self, path=None):
        """Refresh the list and tell the listeners (other plugins included)."""
        self.refresh(path)
        self.dronesChanged.emit()
        events().dronesChanged.emit()

    def _flypath_models(self) -> tuple[list[str], str]:
        """FlyPath's drone models and the one selected in FlyPath.

        Empty when FlyPath is not loaded: the model is then typed freely.
        """
        try:
            models, current = self._models_provider()
        except Exception:  # noqa: BLE001 - never block the dialog
            return [], ""
        return list(models), current

    def _dialog_lists(self) -> dict:
        """Lists offered by the drone dialog: models and operator numbers.

        The operator numbers already used are sorted by use, the most used
        first: the dialog proposes it for a new drone.
        """
        flypath_models, _ = self._flypath_models()
        known = self.drones()
        counts: dict[str, int] = {}
        for drone, _library in known:
            if drone.operator_number:
                counts[drone.operator_number] = counts.get(drone.operator_number, 0) + 1
        return {
            "models": flypath_models + [drone.model for drone, _ in known],
            "flypath_models": bool(flypath_models),
            "operator_numbers": sorted(counts, key=lambda n: (-counts[n], n)),
        }

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def new_drone(self):
        """Create a drone card, in the chosen library.

        :return: the drone, or None when the form was cancelled.
        """
        libraries = self._available_libraries()
        _, current_model = self._flypath_models()
        dialog = DroneDialog(
            **self._dialog_lists(),
            default_model=current_model,
            existing_names={lib.key: lib.drone_store().names() for lib in libraries},
            libraries=[(lib.key, self.library_label(lib)) for lib in libraries],
            default_library=preferences.default_library().key,
            parent=self,
        )
        if not dialog.exec():
            return None
        library = next(
            (lib for lib in libraries if lib.key == dialog.library_key()),
            preferences.personal_library(),
        )
        drone = Drone(name="")
        drone.set_values(dialog.values())
        drone.modified_by = preferences.user_name()
        store = library.drone_store()
        path = self._write(drone, lambda force: store.save(drone))
        if path is None:
            return None
        PlgLogger.log(
            self.tr("Drone '{}' added to library {}.").format(
                drone.name, self.library_label(library)
            ),
            SUCCESS,
            push=True,
        )
        self._changed(path)
        return drone

    def edit_selected(self):
        """Edit the selected drone card."""
        entry = self._selected_entry()
        if entry is None or not entry.ok or entry.is_conflict:
            return
        store = self._store_of(entry.path)
        try:
            drone = store.load(entry.path)
        except (OSError, ItemFormatError) as exc:
            PlgLogger.log(str(exc), CRITICAL, push=True)
            return
        library = self._library_of(entry.path)
        dialog = DroneDialog(
            drone=drone,
            **self._dialog_lists(),
            existing_names={library.key: store.names()} if library else {},
            libraries=[(library.key, self.library_label(library))] if library else [],
            default_library=library.key if library else None,
            parent=self,
        )
        if not dialog.exec():
            return
        values = dialog.values()
        new_name = values.pop("name")
        drone.set_values(values)
        drone.touch(preferences.user_name())
        if new_name != drone.name:
            path = self._write(
                drone, lambda force: store.rename(drone, new_name, force=force)
            )
        else:
            path = self._write(drone, lambda force: store.save(drone, force=force))
        if path is not None:
            self._changed(path)

    def duplicate_selected(self):
        """New card for another drone of the same model, in the same library.

        The serial number, registration and signalling identifier are left
        empty (see DroneStore.duplicate): they belong to one aircraft.
        """
        entry = self._selected_entry()
        if entry is None or not entry.ok:
            return
        store = self._store_of(entry.path)
        new_name, ok = QInputDialog.getText(
            self,
            self.tr("Duplicate drone"),
            self.tr("Name of the copy:"),
            qenum(QLineEdit, "EchoMode.Normal"),
            store.unique_name(entry.item.name),
        )
        if not ok or not new_name.strip():
            return
        try:
            path = store.duplicate(
                entry.path, new_name.strip(), modified_by=preferences.user_name()
            )
        except (OSError, ItemStoreError, ItemFormatError) as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
            return
        self._changed(path)

    def copy_selected(self):
        """Copy the selected drone into another library (same aircraft:
        every field is kept)."""
        entry = self._selected_entry()
        if entry is None or not entry.ok:
            return
        target = self._choose_library(
            self.tr("Copy to library"), exclude=self._library_of(entry.path)
        )
        if target is None:
            return
        try:
            path = target.drone_store().add_copy(
                self._store_of(entry.path).load(entry.path),
                modified_by=preferences.user_name(),
                linked=True,
            )
        except (OSError, ItemStoreError, ItemFormatError) as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
            return
        self._changed(path)

    def delete_selected(self):
        """Delete the selected drone card after confirmation."""
        entry = self._selected_entry()
        if entry is None:
            return
        question = self.tr("Delete '{}'? This cannot be undone.").format(
            entry.display_name
        )
        library = self._library_of(entry.path)
        if library is not None and not library.personal and not entry.is_conflict:
            question += "\n\n" + self.tr(
                "It is in the shared library {}: it will be deleted for "
                "everyone who uses this library."
            ).format(self.library_label(library))
        if entry.ok and not entry.is_conflict:
            for annotation in annotators.annotations(entry.item):
                if annotation.delete_warning:
                    question += "\n\n" + annotation.delete_warning
        if entry.ok and file_hash(entry.path) != entry.item.source_hash:
            # Changed (or deleted) since the list was read: typically a
            # colleague's save arriving through Nextcloud.
            question += "\n\n" + self.tr(
                "Warning: it was changed since the list was displayed, "
                "probably by a colleague."
            )
        if not self._ask(self.tr("Delete drone"), question):
            return
        try:
            self._store_of(entry.path).delete(entry.path)
        except OSError as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
        self._changed()

    def import_files(self):
        """Copy drone files into a library."""
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            self.tr("Import drones"),
            str(Path.home()),
            self.tr("Télépilote FR drones (*.json)"),
        )
        if not paths:
            return
        library = self._choose_library(self.tr("Import into library"))
        if library is None:
            return
        last = None
        for name in paths:
            try:
                last = library.drone_store().import_file(
                    Path(name), modified_by=preferences.user_name()
                )
            except (OSError, ItemFormatError, ItemStoreError) as exc:
                PlgLogger.log(
                    self.tr("Could not import {}: {}").format(name, str(exc)),
                    WARNING,
                    push=True,
                )
        if last is not None:
            self._changed(last)

    def export_selected(self):
        """Save a copy of the selected drone card, optionally without the
        numbers identifying the aircraft and its operator."""
        entry = self._selected_entry()
        if entry is None or not entry.ok:
            return
        include_sensitive = self._ask(
            self.tr("Export drone"),
            self.tr(
                "Include the serial number, the operator number, the AlphaTango "
                "registration and the signalling identifier?\n\n"
                "Answer No to share the card outside your team."
            ),
        )
        name, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Export drone"),
            str(Path.home() / f"{slugify(entry.item.name, fallback='drone')}.json"),
            self.tr("Télépilote FR drones (*.json)"),
        )
        if not name:
            return
        try:
            out = self._store_of(entry.path).export_file(
                entry.path,
                Path(name),
                transform=None if include_sensitive else public_dict,
            )
        except (OSError, ItemFormatError) as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
            return
        PlgLogger.log(
            self.tr("Drone exported to {}").format(str(out)), SUCCESS, push=True
        )

    def resolve_selected_conflict(self):
        """Settle a conflict copy of a drone card."""
        entry = self._selected_entry()
        if entry is None or not entry.ok or not entry.is_conflict:
            return
        store = self._store_of(entry.path)
        try:
            original = store.load(entry.conflict_of)
        except (OSError, ItemFormatError) as exc:
            PlgLogger.log(str(exc), CRITICAL, push=True)
            return
        copy = entry.item
        lines = [
            f"• {label}: {before or '–'} → {after or '–'}"
            for label, before, after in self._differences(original, copy)
        ]
        text = self.tr(
            "Two versions of '{}' were saved at the same time.\n"
            "Original: modified on {} by {}.\n"
            "This version: modified on {} by {}."
        ).format(
            original.name,
            local_time(original.modified),
            original.modified_by or "?",
            local_time(copy.modified),
            copy.modified_by or "?",
        )
        if lines:
            text += "\n\n" + self.tr("Differences (original → this version):")
            text += "\n" + "\n".join(lines)
        box = plain_box(self, self.tr("Resolve conflict"), text)
        accept = qenum(QMessageBox, "ButtonRole.AcceptRole")
        keep_original = box.addButton(self.tr("Keep the original"), accept)
        keep_copy = box.addButton(self.tr("Keep this version"), accept)
        keep_both = box.addButton(self.tr("Keep both"), accept)
        box.addButton(qenum(QMessageBox, "StandardButton.Cancel"))
        box.exec()
        choice = {
            keep_original: "original",
            keep_copy: "copy",
            keep_both: "both",
        }.get(box.clickedButton())
        if choice is None:
            return
        try:
            path = store.resolve_conflict(entry.path, choice)
        except (OSError, ItemFormatError, ItemStoreError) as exc:
            PlgLogger.log(str(exc), CRITICAL, push=True)
            return
        self._changed(path)

    def _differences(self, first: Drone, second: Drone) -> list[tuple[str, str, str]]:
        """``[(label, first value, second value), ...]`` of differing fields."""
        fields = [
            (self.tr("Name"), lambda d: d.name),
            (self.tr("Manufacturer"), lambda d: d.manufacturer),
            (self.tr("Model"), lambda d: d.model),
            (self.tr("Class"), lambda d: messages.class_label(d.class_mark)),
            (self.tr("Take-off mass"), lambda d: messages.mass_text(d.mass_g)),
            (self.tr("Serial number"), lambda d: d.serial),
            (self.tr("Operator number"), lambda d: d.operator_number),
            (self.tr("AlphaTango registration"), lambda d: d.registration),
            (
                self.tr("Signalling device"),
                lambda d: messages.signalling_label(d.signalling),
            ),
            (self.tr("Device identifier"), lambda d: d.signalling_id),
            (self.tr("Notes"), lambda d: d.notes),
        ]
        return [
            (label, value(first), value(second))
            for label, value in fields
            if value(first) != value(second)
        ]

    def show_drone(self, drone_id: str) -> bool:
        """Select the drone with this identifier; False if it is not listed."""
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            found = self._entries.get(item.data(COL_NAME, PATH_ROLE))
            if found is not None and found[0].ok and found[0].item.id == drone_id:
                self.filter_edit.clear()
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item)
                return True
        return False

    def open_folder(self):
        """Open the drones folder of the selected drone's library."""
        path = self._selected_path()
        library = (self._library_of(path) if path else None) or (
            preferences.default_library()
        )
        folder = library.drones_dir
        if library.personal or library.available():
            folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
