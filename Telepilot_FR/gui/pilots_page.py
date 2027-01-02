# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Pilots* section of the Team tab: the remote pilots of the team
and their certificates (core/pilot.py, core/deadline.py).

Layout (narrow panel)::

    [New pilot…] [Filter…               ]
    ┌──────────────────────────────────────┐
    │ ⇄ Sylvain Théry                      │  two-line list, every library;
    │   OPEN A1/A3 · ⚠ OPEN A2 in 24 days  │  ✕ out of date, ⚠ soon
    └──────────────────────────────────────┘
    details: each certificate, its number, its state
    [   Edit…   ] [Delete…]

The flight log checks, when a flight is logged, that the pilot of that
name holds a valid certificate for its category (gui/flights_page.py).
"""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import date
from pathlib import Path

from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core.item_store import ItemChangedError, ItemStoreError
from Telepilot_FR.core.library import Library
from Telepilot_FR.core.pilot import Pilot
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.deadlines_editor import DeadlinesEditor
from Telepilot_FR.gui.dialogs import ask_yes_no
from Telepilot_FR.gui.list_view import (
    BADGES_ROLE,
    PATH_ROLE,
    STATE_ERROR,
    STATE_ROLE,
    SUBTITLE_ROLE,
    setup_two_line_tree,
)
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum
from Telepilot_FR.toolbelt.log_handler import CRITICAL, WARNING, PlgLogger

COL_PILOT, COL_LIBRARY = 0, 1


class PilotDialog(QDialog):
    """Name, certificates and notes of a pilot, and its library when new."""

    def __init__(self, pilot: Pilot, libraries=None, default=None, parent=None):
        super().__init__(parent)
        self.pilot = pilot
        self.setWindowTitle(self.tr("Remote pilot"))
        self.setMinimumWidth(720)
        self.name_edit = QLineEdit(pilot.name)
        self.certificates = DeadlinesEditor(deadlines.PILOT_KINDS, pilot.certificates)
        self.notes_edit = QPlainTextEdit(pilot.notes)
        self.notes_edit.setMaximumHeight(70)
        self.library_combo = QComboBox()
        for label, library in libraries or []:
            self.library_combo.addItem(label, library)
            if default is not None and library.key == default.key:
                self.library_combo.setCurrentIndex(self.library_combo.count() - 1)
        form = QFormLayout()
        form.addRow(self.tr("Name"), self.name_edit)
        form.addRow(self.tr("Certificates"), self.certificates)
        form.addRow(self.tr("Notes"), self.notes_edit)
        if libraries:
            form.addRow(self.tr("Library"), self.library_combo)
        source, _url = deadlines.SOURCES["dgac_exams"]
        help_label = style.help_label(
            self.tr(
                "OPEN A1/A3, OPEN A2 and CATS are valid 5 years: the end of "
                "validity is proposed from the day obtained ({}, read on {})."
            ).format(source, messages.day_text(deadlines.CHECKED))
        )
        self.buttons = QDialogButtonBox(
            qenum(QDialogButtonBox, "StandardButton.Ok")
            | qenum(QDialogButtonBox, "StandardButton.Cancel")
        )
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(help_label)
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.name_edit.textChanged.connect(lambda *_: self._update_ok())
        self._update_ok()

    def _update_ok(self) -> None:
        self.buttons.button(qenum(QDialogButtonBox, "StandardButton.Ok")).setEnabled(
            bool(self.name_edit.text().strip())
        )

    def apply(self) -> Pilot:
        pilot = self.pilot
        pilot.name = " ".join(self.name_edit.text().split())
        pilot.certificates = self.certificates.deadlines()
        pilot.notes = self.notes_edit.toPlainText().strip()
        return pilot

    def library(self) -> Library | None:
        return self.library_combo.currentData()


class PilotsPage(QWidget):
    """The remote pilots of every library."""

    #: The pilots changed (written, deleted, read again).
    pilotsChanged = pyqtSignal()  # noqa: N815 - Qt signal naming

    def __init__(
        self,
        parent=None,
        edit: Callable | None = None,
        ask: Callable | None = None,
        today: Callable | None = None,
    ):
        """
        :param edit: ``edit(pilot, libraries or None, library) -> (pilot,
            library) or None``: the form (the tests give their own).
        :param ask: ``ask(title, text) -> bool``.
        :param today: returns the day the states are computed for.
        """
        super().__init__(parent)
        self._edit = edit or self._run_dialog
        self._ask = ask or (lambda title, text: ask_yes_no(self, title, text))
        self._today = today or date.today
        self.libraries: list[Library] = []
        self._entries: dict[str, tuple] = {}
        self._build_ui()
        self.reload_libraries()

    def _build_ui(self) -> None:
        self.new_button = QPushButton(self.tr("New pilot…"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(self.tr("Filter…"))
        self.filter_edit.setClearButtonEnabled(True)
        top = QHBoxLayout()
        top.addWidget(self.new_button)
        top.addWidget(self.filter_edit, 1)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([self.tr("Pilot"), self.tr("Library")])
        setup_two_line_tree(self.tree)
        self.empty_label = style.help_label(
            self.tr(
                "No remote pilot yet: add the pilots of the team with their "
                "certificates (OPEN A1/A3, OPEN A2, CATS…) and their ends of "
                "validity, to be warned before they expire."
            )
        )
        self.details = QTextBrowser()
        self.details.setOpenExternalLinks(True)
        self.details.setMaximumHeight(160)
        self.edit_button = QPushButton(self.tr("Edit…"))
        self.edit_button.setSizePolicy(
            qenum(QSizePolicy, "Policy.Expanding"), qenum(QSizePolicy, "Policy.Fixed")
        )
        self.delete_button = QPushButton(self.tr("Delete…"))
        actions = QHBoxLayout()
        actions.addWidget(self.edit_button, 1)
        actions.addWidget(self.delete_button)
        layout = QVBoxLayout(self)
        self.intro_label = style.intro_label(
            self.tr(
                "The remote pilots and their certificates, with a warning before they "
                "expire."
            )
        )
        layout.addWidget(self.intro_label)
        layout.addLayout(top)
        layout.addWidget(self.tree, 1)
        layout.addWidget(self.empty_label)
        layout.addWidget(self.details)
        layout.addLayout(actions)
        self.new_button.clicked.connect(lambda: self.new_pilot())
        self.edit_button.clicked.connect(lambda: self.edit_selected())
        self.delete_button.clicked.connect(lambda: self.delete_selected())
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit_selected())
        self.tree.itemSelectionChanged.connect(lambda: self._selection_changed())
        self.filter_edit.textChanged.connect(lambda *_: self._apply_filter())

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------
    def reload_libraries(self) -> None:
        self.libraries = preferences.libraries()
        self.refresh()

    def library_label(self, library: Library) -> str:
        return self.tr("Personal") if library.personal else library.name

    def pilots(self) -> list[Pilot]:
        """The readable pilots (conflict copies excluded)."""
        return [
            entry.item
            for entry, _library in self._entries.values()
            if entry.ok and not entry.is_conflict
        ]

    def refresh(self, select_path=None) -> None:
        if select_path is None:
            items = self.tree.selectedItems()
            select_path = items[0].data(COL_PILOT, PATH_ROLE) if items else None
        self.tree.clear()
        self._entries.clear()
        read = []
        for library in self.libraries:
            if library.available():
                label = self.library_label(library)
                read += [
                    (e, library, label) for e in library.pilot_store().list_items()
                ]
        read.sort(key=lambda found: found[0].display_name.casefold())
        selected = None
        for entry, library, label in read:
            item = self._make_item(entry, library, label)
            self.tree.addTopLevelItem(item)
            self._entries[str(entry.path)] = (entry, library)
            if select_path is not None and Path(select_path) == entry.path:
                selected = item
        self.empty_label.setVisible(not read)
        if selected is not None:
            self.tree.setCurrentItem(selected)
        self._apply_filter()
        self._selection_changed()
        self.pilotsChanged.emit()

    def summary(self, pilot: Pilot) -> str:
        """``OPEN A1/A3 · ⚠ OPEN A2 until 2027-01-15 (24 days)``."""
        today = self._today()
        parts = []
        for certificate in pilot.certificates:
            label = messages.deadline_kind_label(certificate.kind)
            state = certificate.state(today)
            if state == deadlines.EXPIRED:
                label = "✕ " + label
            elif state == deadlines.SOON:
                label = "⚠ " + label
            parts.append(label)
        return " · ".join(parts) or self.tr("No certificate")

    def _make_item(self, entry, library, label) -> QTreeWidgetItem:
        item = QTreeWidgetItem()
        item.setData(COL_PILOT, PATH_ROLE, str(entry.path))
        item.setText(COL_LIBRARY, label)
        item.setData(COL_PILOT, BADGES_ROLE, [] if library.personal else ["team"])
        if not entry.ok:
            item.setText(COL_PILOT, entry.path.name)
            item.setData(COL_PILOT, SUBTITLE_ROLE, self.tr("Unreadable file"))
            item.setData(COL_PILOT, STATE_ROLE, STATE_ERROR)
            return item
        item.setText(COL_PILOT, entry.item.name)
        item.setData(
            COL_PILOT,
            SUBTITLE_ROLE,
            self.tr("Synchronisation conflict: keep one of the files")
            if entry.is_conflict
            else self.summary(entry.item),
        )
        return item

    def _apply_filter(self) -> None:
        text = self.filter_edit.text().strip().casefold()
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            item.setHidden(bool(text) and text not in item.text(COL_PILOT).casefold())

    def show_pilot(self, pilot_id: str) -> bool:
        """Select the pilot with this identifier; False if not listed."""
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            found = self._entries.get(item.data(COL_PILOT, PATH_ROLE))
            if found is not None and found[0].ok and found[0].item.id == pilot_id:
                self.filter_edit.clear()
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item)
                return True
        return False

    def _selected(self):
        items = self.tree.selectedItems()
        if not items:
            return None
        return self._entries.get(items[0].data(COL_PILOT, PATH_ROLE))

    def selected_pilot(self) -> Pilot | None:
        found = self._selected()
        return found[0].item if found and found[0].ok else None

    def _selection_changed(self) -> None:
        pilot = self.selected_pilot()
        self.edit_button.setEnabled(pilot is not None)
        self.delete_button.setEnabled(self._selected() is not None)
        self.details.setHtml(self.details_html(pilot) if pilot else "")

    def details_html(self, pilot: Pilot) -> str:
        esc = html.escape
        today = self._today()
        parts = [f"<h3>{esc(pilot.name)}</h3>"]
        for certificate in pilot.certificates:
            line = messages.deadline_line(certificate, today)
            if certificate.number:
                line += f" · {certificate.number}"
            if certificate.obtained:
                line += " · " + self.tr("obtained on {}").format(certificate.obtained)
            parts.append(f"<p>{esc(line)}</p>")
        if not pilot.certificates:
            parts.append(f"<p>{esc(self.tr('No certificate'))}</p>")
        if pilot.notes:
            parts.append("<p>{}</p>".format(esc(pilot.notes).replace("\n", "<br>")))
        return "".join(parts)

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------
    def _available(self) -> list[Library]:
        return [lib for lib in self.libraries if lib.available()]

    def _run_dialog(self, pilot, libraries, library):
        choices = [(self.library_label(lib), lib) for lib in libraries or []]
        dialog = PilotDialog(pilot, choices or None, library, self)
        if dialog.exec() != qenum(QDialog, "DialogCode.Accepted"):
            return None
        return dialog.apply(), dialog.library()

    def _save(self, pilot: Pilot, library: Library, new: bool = False):
        store = library.pilot_store()
        try:
            if new:
                pilot.name = store.unique_name(pilot.name)
            pilot.touch(preferences.user_name())
            return store.save(pilot)
        except ItemChangedError:
            if not self._ask(
                self.tr("Pilot changed"),
                self.tr(
                    "This pilot was changed by someone else since it was shown. "
                    "Overwrite their changes with yours?"
                ),
            ):
                self.refresh()
                return None
            return store.save(pilot, force=True)
        except (OSError, ItemStoreError) as exc:
            PlgLogger.log(
                self.tr("Could not save the pilot: {}").format(exc), CRITICAL, push=True
            )
            return None

    def new_pilot(self):
        libraries = self._available()
        if not libraries:
            return None
        pilot = Pilot(name=preferences.user_name())
        result = self._edit(pilot, libraries, preferences.default_library())
        if result is None:
            return None
        pilot, library = result
        path = self._save(pilot, library or libraries[0], new=True)
        if path is not None:
            self.refresh(path)
        return path

    def edit_selected(self):
        found = self._selected()
        if found is None or not found[0].ok:
            return None
        entry, library = found
        result = self._edit(entry.item.copy(), None, None)
        if result is None:
            return None
        path = self._save(result[0], library)
        if path is not None:
            self.refresh(path)
        return path

    def delete_selected(self) -> bool:
        found = self._selected()
        if found is None:
            return False
        entry, library = found
        question = self.tr("Delete the pilot '{}'? This cannot be undone.").format(
            entry.display_name
        )
        if not library.personal:
            question += "\n\n" + self.tr(
                "It is in a shared library: it will be deleted for everyone."
            )
        if not self._ask(self.tr("Delete pilot"), question):
            return False
        try:
            library.pilot_store().delete(entry.path)
        except OSError as exc:
            PlgLogger.log(str(exc), WARNING, push=True)
        self.refresh()
        return True


def urgent_lines(pilots, drones, on: date) -> list[str]:
    """``Sylvain Théry – OPEN A2 (BAPD): ⚠ until …`` for every certificate
    and paper expired or soon, pilots first."""
    lines = []
    for owner, items in [(p.name, p.certificates) for p in pilots] + [
        (d.name, d.deadlines) for d in drones
    ]:
        for item in deadlines.urgent(items, on):
            lines.append(f"{owner} – {messages.deadline_line(item, on)}")
    return lines
