# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The missions saved, at the top of the Mission tab.

Layout (narrow panel)::

    Mission [2026-12-23 – Vignes – Mavic 3E ▾] [Save] [⋯]
    Checked on 2026-12-20: ⚠. Check again before the flight.

* the list holds *New mission* (nothing saved: the tab works as well without
  saving), then the missions to come and not flown yet, the nearest first,
  then those of the last week without a flight in the log, *to debrief*; the
  others are in **All missions…** (:class:`MissionsDialog`), with a filter;
* **Save** writes the choices of the tab (place, day, category, drone,
  pilot) in the mission open, or asks the name and the library of a new one;
  it is greyed when nothing changed. Opening another mission with changes not
  saved, or a copy not saved yet, asks what to do with them;
* ⋯: name and notes, duplicate for another day, copy to another library,
  the PDF sheet kept with the mission, delete, all missions;
* the missions are files of the libraries (core/mission.py): a colleague's
  save is seen (gui/library_watcher.py), never overwritten without asking.

The bar does not know the fields: the page gives ``read`` (the choices, as a
:class:`Choices`) and ``apply`` (put a mission in the tab).
"""

from __future__ import annotations

import contextlib
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from qgis.PyQt.QtCore import QCoreApplication, Qt, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR import api
from Telepilot_FR.core import flypath, mission_files
from Telepilot_FR.core import library as library_kinds
from Telepilot_FR.core import mission as missions
from Telepilot_FR.core.item import now_iso
from Telepilot_FR.core.item_store import ItemChangedError, ItemStoreError, file_hash
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.mission import Mission, Place
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.dialogs import ask_yes_no
from Telepilot_FR.gui.library_watcher import LibraryWatcher
from Telepilot_FR.gui.share import share_links
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import QAction, qenum
from Telepilot_FR.toolbelt.log_handler import CRITICAL, WARNING, PlgLogger

#: Data of the entries of the list that are not missions.
NEW, ALL = "", "all"

(
    COL_DAY,
    COL_NAME,
    COL_PLACE,
    COL_DRONE,
    COL_PILOT,
    COL_CHECKS,
    COL_FLIGHTS,
    COL_LIBRARY,
) = range(8)


@dataclass(frozen=True)
class Choices:
    """The choices of the Mission tab that a mission keeps."""

    day: str
    category: str = ""
    drone_id: str = ""
    drone_name: str = ""
    pilot: str = ""
    place: Place | None = None

    def key(self) -> tuple:
        """What is compared to know if something changed. The origin of the
        place is apart from the place itself: renaming a FlyPath mission is a
        change to save, but its checks stay those of the same place."""
        place = self.place
        return (
            self.day,
            self.category,
            self.drone_id,
            self.pilot,
            place.key() if place is not None else None,
            (place.source, place.name) if place is not None else None,
        )


def library_label(library: Library) -> str:
    if library.personal:
        return QCoreApplication.translate("MissionBar", "Personal library")
    return library.name


def _links_of(mission: Mission, drones: bool = False) -> tuple:
    """The identifiers of the flight zone and of the drone of a mission; the
    drone in a list if ``drones``."""
    zone_id = mission.place.zone_id if mission.place is not None else ""
    return zone_id, ([mission.drone_id] if drones else mission.drone_id)


def short_place(place: Place | None) -> str:
    """The place in a column of that name: a flight zone by its name alone."""
    if place is None:
        return ""
    return (place.kind == missions.ZONE and place.zone_name) or place_text(place)


def place_text(place: Place | None) -> str:
    """The place of a mission, in words."""
    if place is None:
        return QCoreApplication.translate("MissionBar", "none")
    if place.kind == missions.ZONE:
        return QCoreApplication.translate("MissionBar", "flight zone “{}”").format(
            place.zone_name
        )
    if place.kind == missions.POINT:
        text = QCoreApplication.translate("MissionBar", "point {}, {}").format(
            f"{place.lat:.5f}", f"{place.lon:.5f}"
        )
        return f"{text} ({place.zone_name})" if place.zone_name else text
    if place.kind == missions.LINE:
        return QCoreApplication.translate("MissionBar", "line of {} vertices").format(
            len(place.line)
        )
    if place.source == missions.FROM_FLYPATH:
        if place.name:
            return QCoreApplication.translate(
                "MissionBar", "FlyPath mission “{}”"
            ).format(place.name)
        return QCoreApplication.translate(
            "MissionBar", "FlyPath mission without a name"
        )
    if place.source == missions.FROM_MAP:
        return QCoreApplication.translate("MissionBar", "map view")
    return QCoreApplication.translate("MissionBar", "drawn rectangle")


def mission_summary(mission: Mission) -> str:
    """What a mission keeps of the tab, one line per choice."""
    none = "—"
    return "\n".join(
        (
            QCoreApplication.translate("MissionBar", "Place: {}").format(
                place_text(mission.place)
            ),
            QCoreApplication.translate("MissionBar", "Day: {}").format(
                messages.day_text(mission.day) or none
            ),
            QCoreApplication.translate("MissionBar", "Category: {}").format(
                mission.category or none
            ),
            QCoreApplication.translate("MissionBar", "Drone: {}").format(
                mission.drone_name or none
            ),
            QCoreApplication.translate("MissionBar", "Pilot: {}").format(
                mission.pilot or none
            ),
        )
    )


def _flypath_name() -> str:
    """The name of the mission in FlyPath, "" when it has none or one made by
    Télépilote FR (it starts with a day, which may be out of date)."""
    name = flypath.mission_name()
    return "" if re.match(r"\d{4}-\d{2}-\d{2}( –|$)", name) else name


class MissionDialog(QDialog):
    """Name, notes and library (new mission) of a mission, with what it
    keeps of the tab."""

    def __init__(self, mission: Mission, libraries=(), default=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Mission"))
        self.setMinimumWidth(480)
        self.name_edit = QLineEdit(mission.name)
        self.notes_edit = QPlainTextEdit(mission.notes)
        self.library_combo = QComboBox()
        for library in libraries:
            self.library_combo.addItem(library_label(library), library)
            if default is not None and library.key == default.key:
                self.library_combo.setCurrentIndex(self.library_combo.count() - 1)
        form = QFormLayout()
        form.addRow(self.tr("Name"), self.name_edit)
        if libraries:
            form.addRow(self.tr("Library"), self.library_combo)
        form.addRow(self.tr("Notes"), self.notes_edit)
        # What is kept, to see before saving (a place missing above all).
        self.summary_label = style.plain_label()
        self.summary_label.setWordWrap(True)
        self.summary_label.setText(mission_summary(mission))
        form.addRow(self.tr("Kept"), self.summary_label)
        self.buttons = QDialogButtonBox(
            qenum(QDialogButtonBox, "StandardButton.Ok")
            | qenum(QDialogButtonBox, "StandardButton.Cancel")
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.buttons)
        self.name_edit.textChanged.connect(lambda *_: self._update_ok())
        self._update_ok()

    def _update_ok(self) -> None:
        button = self.buttons.button(qenum(QDialogButtonBox, "StandardButton.Ok"))
        button.setEnabled(bool(self.name_edit.text().strip()))

    def values(self) -> tuple[str, str, Library | None]:
        return (
            self.name_edit.text().strip(),
            self.notes_edit.toPlainText().strip(),
            self.library_combo.currentData(),
        )


class MissionsDialog(QDialog):
    """Every mission of the libraries: to come, past, flown."""

    COMING, PAST, DEBRIEF, EVERY = "coming", "past", "debrief", "every"

    def __init__(self, entries, flown, today: date, delete, parent=None):
        """
        :param entries: ``[(ItemEntry, Library), ...]``.
        :param flown: number of flights by identifier of mission.
        :param delete: ``delete(entry, library) -> bool`` (asks first).
        """
        super().__init__(parent)
        self.setWindowTitle(self.tr("All missions"))
        self.resize(900, 420)
        self._entries = list(entries)
        self._flown = flown
        self._today = today
        self._delete = delete
        #: The path of the mission to open, once accepted.
        self.chosen = None
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            self.tr("Filter: name, place, drone, pilot…")
        )
        self.search_edit.setClearButtonEnabled(True)
        self.period_combo = QComboBox()
        self.period_combo.addItem(self.tr("All"), self.EVERY)
        self.period_combo.addItem(self.tr("To come"), self.COMING)
        self.period_combo.addItem(self.tr("Past"), self.PAST)
        self.period_combo.addItem(self.tr("Past, no flight logged"), self.DEBRIEF)
        row = QHBoxLayout()
        row.addWidget(self.search_edit, 1)
        row.addWidget(self.period_combo)
        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setHeaderLabels(
            [
                self.tr("Day"),
                self.tr("Mission"),
                self.tr("Place"),
                self.tr("Drone"),
                self.tr("Pilot"),
                self.tr("Checks"),
                self.tr("Flights"),
                self.tr("Library"),
            ]
        )
        header = self.tree.header()
        header.setSectionResizeMode(qenum(QHeaderView, "ResizeMode.ResizeToContents"))
        header.setSectionResizeMode(COL_NAME, qenum(QHeaderView, "ResizeMode.Stretch"))
        header.setStretchLastSection(False)
        self.open_button = QPushButton(self.tr("Open"))
        self.delete_button = QPushButton(self.tr("Delete…"))
        self.close_button = QPushButton(self.tr("Close"))
        buttons = QHBoxLayout()
        buttons.addWidget(self.open_button)
        buttons.addWidget(self.delete_button)
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addWidget(self.tree, 1)
        layout.addLayout(buttons)
        self.search_edit.textChanged.connect(lambda *_: self.apply_filter())
        self.period_combo.currentIndexChanged.connect(lambda *_: self.apply_filter())
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        self.tree.itemDoubleClicked.connect(lambda *_: self.open_selected())
        self.open_button.clicked.connect(lambda: self.open_selected())
        self.delete_button.clicked.connect(lambda: self.delete_selected())
        self.close_button.clicked.connect(self.reject)
        self._fill()

    def _fill(self) -> None:
        self.tree.clear()
        by_id = {id(e.item): (e, lib) for e, lib in self._entries if e.ok}
        ordered = [
            by_id[id(m)]
            for m in missions.sort_missions(
                [e.item for e, _lib in self._entries if e.ok], self._today
            )
        ]
        ordered += [(e, lib) for e, lib in self._entries if not e.ok]
        for entry, library in ordered:
            row = QTreeWidgetItem()
            mission = entry.item
            if mission is None:
                row.setText(
                    COL_NAME, self.tr("{} (unreadable)").format(entry.path.name)
                )
                row.setToolTip(COL_NAME, style.tooltip(entry.error or ""))
            else:
                name = mission.name
                if entry.is_conflict:
                    name = self.tr("{} (conflict copy)").format(name)
                checks = mission.last_checks
                row.setText(COL_DAY, messages.day_text(mission.day))
                row.setText(COL_NAME, name)
                row.setText(COL_PLACE, short_place(mission.place))
                row.setText(COL_DRONE, mission.drone_name)
                row.setText(COL_PILOT, mission.pilot)
                row.setText(
                    COL_CHECKS,
                    f"{messages.status_mark(checks.get('status', ''))} "
                    f"{messages.day_text(checks.get('date'))}".strip(),
                )
                row.setToolTip(
                    COL_CHECKS, messages.status_word(checks.get("status", ""))
                )
                count = self._flown.get(mission.id, 0)
                row.setText(COL_FLIGHTS, str(count) if count else "")
                row.setToolTip(COL_NAME, style.tooltip(mission.notes))
            row.setText(COL_LIBRARY, library_label(library))
            row.setData(COL_DAY, qenum(Qt, "ItemDataRole.UserRole"), str(entry.path))
            self.tree.addTopLevelItem(row)
        self.apply_filter()
        self._update_buttons()

    def apply_filter(self) -> None:
        wanted = self.search_edit.text().strip().casefold()
        period = self.period_combo.currentData()
        for index in range(self.tree.topLevelItemCount()):
            row = self.tree.topLevelItem(index)
            text = " ".join(
                row.text(c) for c in range(self.tree.columnCount())
            ).casefold()
            hidden = wanted not in text
            if period != self.EVERY:
                entry = self._entry(row)[0]
                coming = entry.ok and entry.item.is_upcoming(self._today)
                hidden = hidden or coming != (period == self.COMING)
                if period == self.DEBRIEF:
                    done = not entry.ok or self._flown.get(entry.item.id)
                    hidden = hidden or bool(done)
            row.setHidden(hidden)

    def _entry(self, row):
        path = row.data(COL_DAY, qenum(Qt, "ItemDataRole.UserRole"))
        return next((e, lib) for e, lib in self._entries if str(e.path) == path)

    def _selected(self):
        rows = self.tree.selectedItems()
        return self._entry(rows[0]) if rows else None

    def _update_buttons(self) -> None:
        selected = self._selected()
        self.open_button.setEnabled(selected is not None and selected[0].ok)
        self.delete_button.setEnabled(selected is not None)

    def open_selected(self) -> None:
        selected = self._selected()
        if selected is None or not selected[0].ok:
            return
        self.chosen = selected[0].path
        self.accept()

    def delete_selected(self) -> None:
        selected = self._selected()
        if selected is not None and self._delete(*selected):
            self._entries.remove(selected)
            self._fill()


class MissionBar(QWidget):
    """The list of the missions and what is done with the one open."""

    #: Another mission is open, or none (New mission).
    opened = pyqtSignal()
    #: "New mission" was picked in the list (not a copy of another one).
    started = pyqtSignal()
    #: The missions were read again (:meth:`count`).
    missionsListed = pyqtSignal()  # noqa: N815 - Qt naming
    #: The line of the mission open was written again (:attr:`alerts`,
    #: :attr:`checked`).
    stateChanged = pyqtSignal()  # noqa: N815 - Qt naming

    def __init__(
        self,
        read: Callable[[], Choices],
        apply: Callable[[Mission], list[str]],
        parent=None,
        libraries: Callable | None = None,
        flights: Callable | None = None,
        today: Callable[[], date] = date.today,
        ask: Callable | None = None,
        point_at: Callable | None = None,
    ):
        """
        :param read: the choices of the tab.
        :param apply: put a mission in the tab; returns what could not be
            found again (its flight zone, its drone), for the user.
        :param libraries: the libraries (``preferences.libraries``).
        :param flights: ``[(flight, library), ...]`` (``api.flights``).
        :param ask: ``ask(title, text) -> bool`` (a Yes/No box).
        :param point_at: ``point_at(cards)``: the tab takes other cards of its
            flight zone and drone (gui/share.py).
        """
        super().__init__(parent)
        self._point_at = point_at or (lambda _cards: None)
        self._read = read
        self._apply = apply
        self._libraries = libraries or preferences.libraries
        self._flights = flights or api.flights
        self._today = today
        self._ask = ask or (lambda title, text: ask_yes_no(self, title, text))
        self._entries: list = []
        self._flown = missions.flown(())
        #: The mission open (as on disk), or None for a new one.
        self.current: Mission | None = None
        self._library: Library | None = None
        self._missing: list[str] = []
        self._baseline: tuple | None = None  # choices when opened or saved
        self._baseline_place: Place | None = None
        self._checks: dict | None = None  # last checks not saved yet
        self._checks_place: tuple | None = None
        self._sheet = ""
        self._data: dict = {}  # data of other plugins to write (save_data)
        self._files: dict = {}  # their files to keep, by name (None: remove)
        self._files_from: Path | None = None  # of the mission duplicated
        self._copy_of = ""  # what the new mission is a copy of, not saved yet
        self._stale = ""  # who changed the mission open meanwhile
        self._tips: dict[str, str] = {}  # name and library, by path
        #: What needs a look in the mission open, and its last checks in a few
        #: words: what stays in sight when its choices are folded.
        self.alerts: list[str] = []
        self.checked = ""

        # Folds the choices below the list (ZonePage.set_folded).
        self.fold_button = QToolButton()
        self.fold_button.setAutoRaise(True)

        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(
            qenum(QComboBox, "SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon")
        )
        self.combo.setMinimumContentsLength(10)
        self.combo.setSizePolicy(
            qenum(QSizePolicy, "Policy.Expanding"), qenum(QSizePolicy, "Policy.Fixed")
        )
        self._combo_help = self.tr(
            "The missions to come, not flown yet, of your libraries, then "
            "those of the last {} days to debrief. New mission: nothing is "
            "saved until you click Save"
        ).format(missions.DEBRIEF_DAYS)
        self.save_button = QPushButton(self.tr("Save"))
        self.save_button.setToolTip(
            self.tr(
                "Keep the place, the day, the category, the drone, the pilot and "
                "the result of the checks"
            )
        )
        self.menu_button = QToolButton()
        self.menu_button.setText("⋯")
        self.menu_button.setPopupMode(
            qenum(QToolButton, "ToolButtonPopupMode.InstantPopup")
        )
        menu = QMenu(self)
        self.edit_action = QAction(self.tr("Name and notes…"), self)
        self.duplicate_action = QAction(self.tr("Duplicate for another day"), self)
        self.copy_action = QAction(self.tr("Copy to another library…"), self)
        self.sheet_action = QAction(self.tr("Open the PDF sheet"), self)
        self.sheet_action.setVisible(False)
        self.delete_action = QAction(self.tr("Delete…"), self)
        self.all_action = QAction(self.tr("All missions…"), self)
        for action in (
            self.edit_action,
            self.duplicate_action,
            self.copy_action,
            self.sheet_action,
            self.delete_action,
        ):
            menu.addAction(action)
        menu.addSeparator()
        menu.addAction(self.all_action)
        self.menu_button.setMenu(menu)
        self.status_label = style.WrappedHelpLabel("")
        self.status_label.hide()
        row = QHBoxLayout()
        row.addWidget(self.fold_button)
        row.addWidget(QLabel(self.tr("Mission")))
        row.addWidget(self.combo, 1)
        row.addWidget(self.save_button)
        row.addWidget(self.menu_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row)
        layout.addWidget(self.status_label)

        self.combo.activated.connect(lambda *_: self._picked())
        self.save_button.clicked.connect(lambda: self.save())
        self.edit_action.triggered.connect(lambda *_: self.edit())
        self.duplicate_action.triggered.connect(lambda *_: self.duplicate())
        self.copy_action.triggered.connect(lambda *_: self.copy_to_library())
        self.sheet_action.triggered.connect(lambda *_: self.open_sheet())
        self.delete_action.triggered.connect(lambda *_: self.delete())
        self.all_action.triggered.connect(lambda *_: self.show_all())
        self._watcher = LibraryWatcher(library_kinds.MISSIONS, self)
        self._watcher.changed.connect(lambda: self.refresh())
        self.refresh()
        self._watcher.watch(self._available())

    # ------------------------------------------------------------------
    # List
    # ------------------------------------------------------------------
    def _available(self) -> list[Library]:
        return [library for library in self._libraries() if library.available()]

    def reload_libraries(self) -> None:
        """The libraries changed (settings)."""
        self.refresh()

    def refresh(self) -> None:
        """Read the missions and the flights again; the one open stays."""
        self._entries = [
            (entry, library)
            for library in self._available()
            for entry in library.mission_store().list_items()
        ]
        try:
            self._flown = missions.flown(flight for flight, _lib in self._flights())
        except Exception:  # noqa: BLE001 - libraries unreadable: none known
            self._flown = missions.flown(())
        self._stale = ""
        if self.current is not None:
            entry = self._find(self.current.path)
            if entry is None or not entry[0].ok:
                self._stale = self.tr(
                    "This mission was deleted meanwhile; Save writes it again."
                )
            elif entry[0].item.source_hash != self.current.source_hash:
                self._stale = self.tr(
                    "This mission was changed by {} meanwhile: open it again to see it."
                ).format(entry[0].item.modified_by or "?")
        self._fill()
        self._watcher.watch(self._available())
        self.update_state()
        self.missionsListed.emit()

    def count(self) -> int:
        """How many missions the libraries hold, flown and past ones too."""
        return sum(1 for e, _lib in self._entries if e.ok and not e.is_conflict)

    def _find(self, path):
        return next(
            ((e, lib) for e, lib in self._entries if path and e.path == path), None
        )

    def listed(self) -> list[Mission]:
        """The missions of the list: to come and not flown, those of the last
        days to debrief, and the one open."""
        today = self._today()
        found = [
            e.item
            for e, _lib in self._entries
            if e.ok
            and not e.is_conflict
            and (e.item.is_upcoming(today) or self._to_debrief(e.item))
            and not self._flown.get(e.item.id)
        ]
        if self.current is not None and all(m.path != self.current.path for m in found):
            found.append(self.current)
        return missions.sort_missions(found, today)

    def _to_debrief(self, mission: Mission) -> bool:
        """Past for a few days, without a flight in the log."""
        return mission.is_to_debrief(self._today()) and not self._flown.get(mission.id)

    def by_kind(self) -> tuple[list[Mission], list[Mission]]:
        """``(to come, to debrief)``, in the order of the list; the one open
        is only there if it is of one kind."""
        today = self._today()
        found = [m for m in self.listed() if not self._flown.get(m.id)]
        return (
            [m for m in found if m.is_upcoming(today)],
            [m for m in found if self._to_debrief(m)],
        )

    def tip(self, mission: Mission) -> str:
        """Whole name of a mission listed, with its library."""
        return self._tips.get(str(mission.path), mission.name)

    def _fill(self) -> None:
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItem(self.tr("New mission"), NEW)
        libraries = {str(e.path): library for e, library in self._entries}
        tooltip = qenum(Qt, "ItemDataRole.ToolTipRole")
        self._tips = {}
        for mission in self.listed():
            name = mission.name
            if self._to_debrief(mission):
                name = self.tr("{} (to debrief)").format(name)
            self.combo.addItem(name, str(mission.path))
            # Whole, with its library: the panel is often narrow.
            library = libraries.get(str(mission.path))
            tip = [name]
            if library is not None:
                tip.append(library_label(library))
            self._tips[str(mission.path)] = "\n".join(tip)
            self.combo.setItemData(
                self.combo.count() - 1, style.tooltip("\n".join(tip)), tooltip
            )
        self.combo.insertSeparator(self.combo.count())
        self.combo.addItem(self.tr("All missions…"), ALL)
        self._select_current()
        self.combo.blockSignals(False)
        # The list opened shows the names whole, up to a reasonable width.
        view = self.combo.view()
        view.setMinimumWidth(min(560, view.sizeHintForColumn(0) + 30))

    def _select_current(self) -> None:
        wanted = str(self.current.path) if self.current is not None else NEW
        self.combo.setCurrentIndex(max(0, self.combo.findData(wanted)))
        tip = self._tips.get(self.combo.currentData())
        self.combo.setToolTip(
            style.tooltip(f"{tip}\n\n{self._combo_help}") if tip else self._combo_help
        )

    def _picked(self) -> None:
        data = self.combo.currentData()
        if data == ALL:
            self._select_current()
            self.show_all()
            return
        wanted = str(self.current.path) if self.current is not None else NEW
        if data == wanted and data != NEW:
            return
        if not self._leave():
            self._select_current()
            return
        if data == NEW:
            self._start()
            return
        entry = next((e for e, _lib in self._entries if str(e.path) == data), None)
        if entry is not None:
            self.open(entry.path)

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------
    def mission_id(self) -> str:
        """The identifier of the mission open, "" for a new one."""
        return self.current.id if self.current is not None else ""

    def is_changed(self) -> bool:
        """The choices of the tab, or checks made, are not saved in the
        mission open."""
        if self.current is None:
            return False
        return (
            self._effective().key() != self._baseline
            or self._checks is not None
            or self._sheet != ""
            or bool(self._data)
            or bool(self._files)
        )

    def checked_short(self) -> str:
        """The day of the last checks kept, and the mark of their result."""
        checks = self._checks or (self.current.last_checks if self.current else {})
        mark = messages.status_mark(checks.get("status", ""))
        return f"{mark} {messages.day_text(checks.get('date'))}".strip()

    def update_state(self) -> None:
        """Buttons and line below, after a change of the choices."""
        saved = self.current is not None
        self.save_button.setEnabled(not saved or self.is_changed() or self._deleted())
        for action in (
            self.edit_action,
            self.duplicate_action,
            self.copy_action,
            self.delete_action,
        ):
            action.setEnabled(saved)
        self.copy_action.setVisible(len(self._available()) > 1)
        kept = self.kept_sheet()
        self.sheet_action.setVisible(kept is not None)
        lines = list(self._missing)
        if saved and self._read().place is None and self.current.place is not None:
            lines.append(
                self.tr(
                    "No place is given here: the mission keeps the one saved ({})."
                ).format(place_text(self.current.place))
            )
        unsaved = self._unsaved()
        if unsaved:
            lines.append(self.tr("Not saved: {}.").format(", ".join(unsaved)))
        if self._stale:
            lines.append(self._stale)
        self.alerts = [f"⚠ {line}" for line in lines]
        self.checked = self.checks_text = ""
        if saved:
            checks = self._checks or self.current.last_checks
            same = self._checks is not None or self._same_place()
            if checks.get("status") and self._checks is None and self._redrawn():
                lines.append(
                    self.tr(
                        "⚠ The outline of the flight zone changed since the checks "
                        "of {}: check again."
                    ).format(messages.day_text(checks.get("date")))
                )
                self.alerts.append(lines[-1])
            elif checks.get("status") and same:
                self.checked = self.tr("Checked on {}: {}").format(
                    messages.day_text(checks.get("date")),
                    messages.status_text(checks["status"]),
                )
                self.checks_text = self.tr(
                    "Checked on {} for {}: {}. Check again before the flight."
                ).format(
                    messages.day_text(checks.get("date")),
                    messages.day_text(checks.get("day")) or "?",
                    messages.status_text(checks["status"]),
                )
            else:
                self.checks_text = self.tr("Not checked yet.")
            if self.current.sheet_kept:
                day = messages.day_text(self.current.sheet_kept.get("saved")) or "?"
                lines.append(
                    self.tr("PDF sheet of {} kept with the mission.").format(day)
                    if kept is not None
                    else self.tr(
                        "The PDF sheet of {} kept with the mission is not on this "
                        "computer."
                    ).format(day)
                )
            count = self._flown.get(self.current.id, 0)
            if count:
                lines.append(messages.counted(self.tr("{} flight[|s] logged."), count))
            elif self._to_debrief(self.current):
                lines.append(
                    self.tr(
                        "Its day is over: add the flight with Debrief, or choose "
                        "another day."
                    )
                )
                self.alerts.append(f"⚠ {lines[-1]}")
        elif self._copy_of:
            lines.append(
                self.tr("Copy of '{}': choose its day, then save it.").format(
                    self._copy_of
                )
            )
        self.status_label.setText("\n".join(lines))
        self.status_label.setVisible(bool(lines))
        self.status_label.setToolTip(style.tooltip(self.current.notes) if saved else "")
        self.stateChanged.emit()

    def _effective(self) -> Choices:
        """The choices of the tab, as saving would take them: when the place
        chosen gives nothing (a FlyPath mission no longer shown, a rectangle
        not drawn), the saved place is never erased."""
        choices = self._read()
        if (
            choices.place is None
            and self.current is not None
            and self._baseline_place is not None
        ):
            return replace(choices, place=self._baseline_place)
        return choices

    def _unsaved(self) -> list[str]:
        """What differs from the mission open, in words."""
        if self.current is None or self._baseline is None:
            return []
        now, before = self._effective().key(), self._baseline
        found = [
            word
            for differs, word in (
                (now[4:] != before[4:], self.tr("place")),
                (now[0] != before[0], self.tr("day")),
                (now[1] != before[1], self.tr("category")),
                (now[2] != before[2], self.tr("drone")),
                (now[3] != before[3], self.tr("pilot")),
                (self._checks is not None or bool(self._sheet), self.tr("checks")),
                (bool(self._data), self.tr("data of other extensions")),
            )
            if differs
        ]
        return found

    def _deleted(self) -> bool:
        return self.current is not None and self._find(self.current.path) is None

    def _same_place(self) -> bool:
        place = self._read().place
        now = place.key() if place is not None else None
        before = self._baseline_place
        return now == (before.key() if before is not None else None)

    def _redrawn(self) -> bool:
        """The outline of the flight zone changed since the mission was saved:
        its checks are not those of the area shown."""
        place = self._read().place
        saved = self.current.place if self.current is not None else None
        return place is not None and place.redrawn(saved)

    def has(self, mission_id: str) -> bool:
        """Whether the libraries hold this mission."""
        return any(e.ok and e.item.id == mission_id for e, _lib in self._entries)

    def leave(self) -> bool:
        """Before something else is prepared: offer to save the changes."""
        return self._leave()

    def _leave(self) -> bool:
        """Before another mission: save the changes if the user wants to.
        False when they could not be saved."""
        if self.current is None and self._copy_of:
            # What it holds (a FlyPath plan) is nowhere in the tab.
            if self._ask(
                self.tr("Copy not saved"),
                self.tr("Save the copy of '{}' first?").format(self._copy_of),
            ):
                return self.save() is not None
            return True
        if not self.is_changed():
            return True
        if self._ask(
            self.tr("Mission changed"),
            self.tr("Save the changes of the mission '{}'?").format(self.current.name),
        ):
            return self.save() is not None
        return True

    def _set_baseline(self) -> None:
        choices = self._effective()
        self._baseline = choices.key()
        self._baseline_place = choices.place

    def _forget_pending(self) -> None:
        self._checks = None
        self._checks_place = None
        self._sheet = ""
        self._data = {}
        self._files = {}
        self._files_from = None
        self._copy_of = ""

    # ------------------------------------------------------------------
    # Open, new
    # ------------------------------------------------------------------
    def start_new(self) -> bool:
        """A new mission asked by the user; False if the one open could not be
        left (its changes not saved)."""
        if not self._leave():
            return False
        self._start()
        return True

    def _start(self) -> None:
        self.new()
        self.started.emit()

    def new(self, copy_of: str = "") -> None:
        """No mission open: the choices of the tab stay, nothing is saved.

        :param copy_of: the mission or flight they come from: they are not
            left without asking.
        """
        self.current = None
        self._baseline_place = None
        self._library = None
        self._missing = []
        self._stale = ""
        self._forget_pending()
        self._copy_of = copy_of
        self._set_baseline()
        self._fill()
        self.opened.emit()
        self.update_state()

    def open(self, path) -> bool:
        """Open the mission of this file: its choices in the tab."""
        found = self._find(path)
        if found is None or not found[0].ok:
            return False
        entry, library = found
        self.current = entry.item.copy()
        self._library = library
        self._stale = ""
        self._forget_pending()
        self.opened.emit()  # what the tab shows of another place is removed
        self._missing = self._apply(self.current)
        self._baseline_place = None  # not the one of the mission left
        self._set_baseline()
        self._fill()
        self.update_state()
        return True

    # ------------------------------------------------------------------
    # Checks made in the tab
    # ------------------------------------------------------------------
    def record_checks(self, status: str, day: str) -> None:
        """Checks were just made. Written at once in the mission open when
        nothing else changed, with Save otherwise."""
        clean = self.current is not None and not self.is_changed()
        place = self._read().place
        self._checks = {"status": status, "date": now_iso(), "day": day}
        self._checks_place = place.key() if place is not None else None
        self._sheet = ""
        if clean:
            self.save()
        else:
            self.update_state()

    def record_sheet(self, path: str) -> None:
        """The PDF sheet of these checks was saved."""
        clean = self.current is not None and not self.is_changed()
        self._sheet = path
        if clean:
            self.save()

    # ------------------------------------------------------------------
    # Save
    # ------------------------------------------------------------------
    def _with_choices(self, mission: Mission) -> Mission:
        """``mission`` with the choices of the tab. A choice not changed since
        it was opened is kept as it is in the file: its flight zone or its
        drone may not be in the libraries of this computer."""
        choices = self._effective()
        now = choices.key()
        before = self._baseline if self.current is not None else None
        automatic = mission.name == mission.proposed_name()
        mission.day = choices.day
        mission.category = choices.category
        mission.pilot = choices.pilot
        if self._drone_changed(now) or choices.drone_id == mission.drone_id:
            mission.drone_id = choices.drone_id
            mission.drone_name = choices.drone_name
        moved = before is None or now[4] != before[4]
        redrawn = choices.place is not None and choices.place.redrawn(mission.place)
        place = mission.place.key() if mission.place is not None else None
        if moved or now[4] == place:
            mission.place = choices.place  # the zone may have another name
            mission.extra.pop("place", None)
        if self._checks is not None and self._checks_place == now[4]:
            mission.last_checks = dict(self._checks)
            mission.sheet = self._sheet
        elif moved or redrawn:
            mission.forget_checks()  # those of another place, or outline
        elif self._sheet:
            mission.sheet = self._sheet
        if self._sheet and mission.sheet == self._sheet:
            digest = file_hash(Path(self._sheet))
            if digest:  # copied next to the mission file once it is written
                mission.sheet_kept = {"sha256": digest, "saved": now_iso()}
        for key, value in self._data.items():
            if value is None:
                mission.plugins.pop(key, None)
            else:
                mission.plugins[key] = value
        if automatic:
            mission.name = mission.proposed_name()
        return mission

    def _drone_changed(self, now: tuple) -> bool:
        return self.current is None or now[2] != self._baseline[2]

    def save_data(self, key: str, value, files: dict | None = None) -> bool:
        """Keep ``value`` (JSON; None removes it) for another plugin in the
        mission open, saved with the choices of the tab; a new mission asks
        its name. ``files`` are kept next to it (``api.save_mission_data``).

        :return: False if it was not saved (cancelled, or refused).
        """
        before = dict(self._data), dict(self._files)  # of a copy not saved yet
        self._data[key] = value
        self._files.update(files or {})
        # A plugin keeps the FlyPath plan in a new mission: named as in
        # FlyPath. Not a copy: FlyPath may still hold the name of the original.
        if self.save("" if self._copy_of else _flypath_name()) is not None:
            return True
        self._data, self._files = before
        self.update_state()
        return False

    def plugin_data(self) -> dict:
        """What other plugins keep in the mission open, by key, with what is
        still to save (the copy of another mission)."""
        data = dict(self.current.plugins) if self.current is not None else {}
        data.update(self._data)
        return {key: value for key, value in data.items() if value is not None}

    def debrief_data(self) -> tuple[dict, str]:
        """What the flight of the mission open takes of its last checks:
        ``(status and date, PDF sheet)``, empty if they are those of another
        place."""
        if self.current is None or not self._same_place():
            return {}, ""
        sheet = self._sheet or self.current.sheet
        if sheet and not self._sheet and not Path(sheet).is_file():
            # Saved on another computer: the copy kept with the mission.
            sheet = str(self.kept_sheet() or sheet)
        return dict(self._checks or self.current.last_checks), sheet

    # ------------------------------------------------------------------
    # Files kept with the mission (core/mission_files.py)
    # ------------------------------------------------------------------
    def kept_sheet(self) -> Path | None:
        """The PDF sheet kept with the mission open, if it is here."""
        current = self.current
        if current is None or current.path is None or not current.sheet_kept:
            return None
        path = mission_files.path_of(current.path, mission_files.SHEET)
        return path if path.is_file() else None

    def open_sheet(self) -> None:
        path = self.kept_sheet()
        if path is not None:
            self._open_file(str(path))

    @staticmethod
    def _open_file(path: str) -> None:
        """With the program of the computer (replaced in the tests)."""
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _keep_files(self, mission: Mission, before: Mission | None) -> None:
        """The files of a mission just written: its PDF sheet, those of the
        mission it was duplicated from, and those another plugin gave.

        :param before: the mission as it was, None for a new one.
        """
        path = mission.path
        sheet = mission_files.path_of(path, mission_files.SHEET)
        failed = []
        if self._files_from is not None:
            failed += mission_files.copy_all(self._files_from, path, sheet=False)
        if mission.sheet_kept and self._sheet and mission.sheet == self._sheet:
            try:
                mission_files.copy_file(self._sheet, sheet)
            except OSError as exc:
                failed.append(f"{sheet.name} ({exc})")
        elif before is not None and before.sheet_kept and not mission.sheet_kept:
            with contextlib.suppress(OSError):  # that of another place
                sheet.unlink(missing_ok=True)
        for name, source in self._files.items():
            target = mission_files.path_of(path, name)
            try:
                if source is None:
                    target.unlink(missing_ok=True)
                else:
                    mission_files.copy_file(source, target)
            except OSError as exc:
                failed.append(f"{target.name} ({exc})")
        if failed:
            PlgLogger.log(
                self.tr("Not all files could be kept with the mission: {}").format(
                    ", ".join(failed)
                ),
                WARNING,
                push=True,
            )

    def _run_dialog(self, mission, libraries, default):
        """Name, notes and library asked; None when cancelled."""
        dialog = MissionDialog(mission, libraries, default, self.window())
        try:
            accepted = dialog.exec() == qenum(QDialog, "DialogCode.Accepted")
            return dialog.values() if accepted else None
        finally:
            dialog.deleteLater()

    def save(self, default_name: str = ""):
        """Write the mission open, or a new one; the path, or None.

        :param default_name: the name offered for a new mission, instead of
            the one made of its day, place and drone.
        """
        if self.current is None:
            return self._save_new(default_name)
        before = self.current
        mission = self._with_choices(before.copy())
        # Asked once: not again at each save of a mission left as it is.
        links = _links_of(mission)
        if any(link and link not in _links_of(before) for link in links):
            self._share(mission, self._library)
        written = self._write(mission, self._library)
        if written is not None:
            self._keep_files(written, before)
        return self._written(written)

    def _share(self, mission: Mission, library: Library) -> None:
        """A mission for a team: what it points at is offered to it too, and
        the tab goes on with the cards of the team."""
        cards = share_links(library, self._ask, *_links_of(mission, drones=True))
        if cards:
            mission.point_at(cards)
            self._point_at(cards)

    def _save_new(self, default_name: str = ""):
        mission = Mission(name="")
        mission = self._with_choices(mission)
        mission.name = default_name or mission.proposed_name()
        libraries = self._available()
        result = self._run_dialog(
            mission,
            libraries if len(libraries) > 1 else [],
            preferences.default_library(),
        )
        if result is None:
            return None
        mission.name, mission.notes, library = result
        library = library or (libraries[0] if libraries else None)
        if library is None:
            return None
        mission.modified_by = preferences.user_name()
        mission.name = library.mission_store().unique_name(mission.name)
        self._library = library
        self._share(mission, library)
        written = self._write(mission, library)
        if written is not None:
            self._keep_files(written, None)
        return self._written(written)

    def _write(self, mission: Mission, library: Library) -> Mission | None:
        """Write a mission (its file follows its name); None if it was not
        written."""
        store = library.mission_store()
        path = mission.path
        old_name = self.current.name if self.current is not None else ""

        def write(force: bool = False):
            if path is not None and path.exists():
                if mission.name == old_name:
                    store.save(mission, force=force)
                    return
                if store.find_by_name(mission.name, exclude=path) is not None:
                    mission.name = store.unique_name(mission.name)
                store.rename(mission, mission.name, force=force)
            else:
                mission.path = None
                mission.name = store.unique_name(mission.name)
                store.save(mission)

        mission.touch(preferences.user_name())
        try:
            try:
                write()
            except ItemChangedError:
                if not self._ask(
                    self.tr("Mission changed"),
                    self.tr(
                        "This mission was changed by someone else since it was "
                        "opened. Overwrite their changes with yours?"
                    ),
                ):
                    return None
                write(force=True)
        except (OSError, ItemStoreError) as exc:
            PlgLogger.log(
                self.tr("Could not save the mission: {}").format(exc),
                CRITICAL,
                push=True,
            )
            return None
        return mission

    def _written(self, mission: Mission | None):
        if mission is None:
            self.refresh()
            return None
        now = self._read().key()
        if (
            self.current is None
            or now[2] != self._baseline[2]
            or not self._same_place()
        ):
            self._missing = []  # something else was chosen instead
        self.current = mission
        self._forget_pending()
        self._set_baseline()
        self.refresh()
        return mission.path

    # ------------------------------------------------------------------
    # Other actions
    # ------------------------------------------------------------------
    def edit(self):
        """Name and notes of the mission open."""
        if self.current is None:
            return None
        result = self._run_dialog(self.current, [], None)
        if result is None:
            return None
        mission = self.current.copy()
        mission.name, mission.notes, _library = result
        written = self._write(mission, self._library)
        if written is not None:
            self.current = written  # the changes of the tab stay to save
        self.refresh()
        return written.path if written is not None else None

    def duplicate(self) -> None:
        """A new mission with the same choices and what other plugins keep
        in it (its FlyPath plan), to give another day."""
        if self.current is None or not self._leave():
            return
        name, kept = self.current.name, dict(self.current.plugins)
        source = self.current.path
        self.new(copy_of=name)
        self._data = kept  # written when the copy is saved
        self._files_from = source  # their files too, not the PDF sheet
        self.opened.emit()  # the data are shown

    def of_zone(self, zone_ids) -> list[Mission]:
        """Every mission of the libraries whose place is this flight zone (or
        a take-off point of it), those to come first.

        :param zone_ids: its identifiers (core/links.py ``ids_of``).
        """
        found = [
            e.item
            for e, _lib in self._entries
            if e.ok
            and not e.is_conflict
            and e.item.place is not None
            and e.item.place.zone_id in zone_ids
        ]
        return missions.sort_missions(found, self._today())

    def open_by_id(self, mission_id: str) -> bool:
        """Open this mission, the changes of the one open offered to be saved;
        False if it is not there or the one open could not be left."""
        self.refresh()
        if self.current is not None and self.current.id == mission_id:
            return True
        entry = next(
            (e for e, _lib in self._entries if e.ok and e.item.id == mission_id), None
        )
        return entry is not None and self._leave() and self.open(entry.path)

    def repeat(self, mission_id: str) -> list[str] | None:
        """Prepare again a mission already flown: a copy of it.

        :return: what of it is not in the libraries, in words; None if the
            mission is not there, or the one open could not be left.
        """
        self.refresh()
        entry = next(
            (e for e, _lib in self._entries if e.ok and e.item.id == mission_id), None
        )
        if entry is None or not self._leave() or not self.open(entry.path):
            return None
        missing = list(self._missing)
        self.duplicate()
        return missing

    def _choose_library(self, libraries) -> Library | None:
        labels = [library_label(library) for library in libraries]
        label, accepted = QInputDialog.getItem(
            self,
            self.tr("Copy to another library"),
            self.tr("Library"),
            labels,
            0,
            False,
        )
        return libraries[labels.index(label)] if accepted else None

    def copy_to_library(self):
        """The mission open (as saved), also in another library."""
        if self.current is None:
            return None
        others = [lib for lib in self._available() if lib.key != self._library.key]
        library = self._choose_library(others) if others else None
        if library is None:
            return None
        mission = self.current.copy()
        links = _links_of(mission, drones=True)
        mission.point_at(share_links(library, self._ask, *links))
        try:
            path = library.mission_store().add_copy(
                mission, modified_by=preferences.user_name()
            )
        except (OSError, ItemStoreError) as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
            return None
        self.refresh()
        return path

    def delete(self) -> bool:
        """Delete the mission open (asked first); the choices stay."""
        found = self._find(self.current.path) if self.current is not None else None
        return found is not None and self.delete_entry(*found)

    def delete_entry(self, entry, library: Library) -> bool:
        question = self.tr(
            "Delete the mission '{}'? This cannot be undone. Its flights stay in "
            "the flight log."
        ).format(entry.display_name)
        if mission_files.names_of(entry.path):
            question += "\n\n" + self.tr("The files kept with it are deleted too.")
        if not library.personal:
            question += "\n\n" + self.tr(
                "It is in a shared library: it will be deleted for everyone."
            )
        if not self._ask(self.tr("Delete mission"), question):
            return False
        try:
            library.mission_store().delete(entry.path)
        except OSError as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
            return False
        if self.current is not None and self.current.path == entry.path:
            self.new()
        self.refresh()
        return True

    def show_all(self) -> None:
        """Every mission, past and flown included."""
        self.refresh()
        dialog = MissionsDialog(
            self._entries, self._flown, self._today(), self.delete_entry, self.window()
        )
        try:
            accepted = dialog.exec() == qenum(QDialog, "DialogCode.Accepted")
            if accepted and dialog.chosen is not None and self._leave():
                self.open(dialog.chosen)
        finally:
            dialog.deleteLater()

    def shutdown(self) -> None:
        self._watcher.stop()
