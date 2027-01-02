# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *To do* list: a small window, and the button that opens it.

::

    Late
      ⚠ Third-party liability insurance – Mapping
         ✕ expired on 2026-12-30
    This week
      Check: January orthophoto
         Never checked · flight on 2027-01-04
    Later
      Declaration to the prefect – Hortus vineyards
         to ask by 2027-02-01 · flight on 2027-02-15
                                             [Open] [Close]

The lines are those of core/todo.py. A click opens what each is about: the
procedures of the zone, the mission, the card of the pilot or of the drone, the
Layers tab. The window stays open beside the panel, and follows what is done
there.

The button is at the end of the tabs of the panel, with the number of lines
that are late (red) or for this week (orange). Nothing opens by itself, and
nothing is read but what the pages already hold: no network, no folder of a
team library.
"""

from __future__ import annotations

from datetime import date

from qgis.PyQt.QtCore import QObject, QRectF, QSize, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from qgis.PyQt.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from Telepilot_FR.core import sia, todo, zone_plan
from Telepilot_FR.gui import messages, sia_files, style
from Telepilot_FR.gui.list_view import (
    PADDING,
    STATE_CONFLICT,
    STATE_ROLE,
    SUBTITLE_ROLE,
    TwoLineDelegate,
    setup_two_line_tree,
    user_role,
)
from Telepilot_FR.toolbelt.compat import qenum

#: Row of a task in the list; no value: the title of a group.
TASK_ROLE = user_role(4)
#: The pages often change several times in a row (ms).
DELAY_MS = 200


class TodoButton(QToolButton):
    """The button of the panel, with the number of lines that are late or for
    this week over its icon: beside it, it would hide a tab of a narrow panel."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.count, self.late = 0, False
        self.setIcon(style.plugin_icon("todo"))
        self.setIconSize(QSize(18, 18))

    def show_count(self, late: int, week: int) -> None:
        self.count, self.late = late + week, bool(late)
        text = (
            self.tr("To do: {} late, {} this week").format(late, week)
            if self.count
            else self.tr("To do: nothing this week")
        )
        self.setToolTip(text)
        self.setAccessibleName(text)
        self.update()

    def paintEvent(self, event):  # noqa: N802 - Qt override
        super().paintEvent(event)
        if not self.count:
            return
        painter = QPainter(self)
        painter.setRenderHint(qenum(QPainter, "RenderHint.Antialiasing"))
        text = str(self.count) if self.count < 10 else "9+"
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(9)
        painter.setFont(font)
        # White on a dark enough colour, whatever the theme.
        badge = QRectF(self.width() - 15, self.height() - 14, 13, 13)
        painter.setPen(QPen(self.palette().color(self.backgroundRole()), 1))
        painter.setBrush(QColor("#c62828" if self.late else "#b35c00"))
        painter.drawEllipse(badge)
        painter.setPen(QColor("white"))
        painter.drawText(badge, qenum(Qt, "AlignmentFlag.AlignCenter"), text)
        painter.end()


class _Delegate(TwoLineDelegate):
    """Two lines for a task, one for the title of a group."""

    def sizeHint(self, option, index):  # noqa: N802 - Qt override
        if index.data(TASK_ROLE) is not None:
            return super().sizeHint(option, index)
        return QSize(120, QFontMetrics(option.font).height() + 2 * PADDING)

    def paint(self, painter, option, index):
        if index.data(TASK_ROLE) is not None:
            super().paint(painter, option, index)
            return
        painter.save()
        font = QFont(option.font)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(style.muted_color(option.widget))
        painter.drawText(
            option.rect.adjusted(PADDING, PADDING, -PADDING, 0),
            0,
            str(index.data() or ""),
        )
        painter.restore()


class TodoDialog(QDialog):
    """The window: filled by :meth:`show_tasks`."""

    def __init__(self, open_task, parent=None):
        """
        :param open_task: called with the task clicked.
        """
        super().__init__(parent)
        self.setWindowTitle(self.tr("To do"))
        self.setWindowIcon(style.plugin_icon("todo"))
        self._open_task = open_task
        self._tasks: list[todo.Task] = []
        self.list = QTreeWidget()
        setup_two_line_tree(self.list)
        self.list.setUniformRowHeights(False)
        self.list.setItemDelegate(_Delegate(self.list))
        self.list.setMinimumHeight(220)
        self.empty_label = style.WrappedHelpLabel(
            self.tr("Nothing to do for now, from what your libraries hold.")
        )
        self.note_label = style.WrappedHelpLabel(
            self.tr(
                "From the flight zones, missions, pilots and drones of your "
                "libraries. A reminder, not an authorisation to fly."
            )
        )
        buttons = QDialogButtonBox()
        self.open_button = buttons.addButton(
            self.tr("Open"), qenum(QDialogButtonBox, "ButtonRole.ActionRole")
        )
        self.open_button.setDefault(True)
        buttons.addButton(qenum(QDialogButtonBox, "StandardButton.Close"))
        layout = QVBoxLayout(self)
        layout.addWidget(self.empty_label)
        layout.addWidget(self.list, 1)
        layout.addWidget(self.note_label)
        layout.addWidget(buttons)
        self.resize(460, 480)
        # Not itemActivated: some desktops also send it for a single click.
        self.list.itemClicked.connect(lambda *_: self.open_current())
        self.list.currentItemChanged.connect(lambda *_: self._update_button())
        self.open_button.clicked.connect(lambda: self.open_current())
        buttons.rejected.connect(self.close)

    # ------------------------------------------------------------------
    # Lines
    # ------------------------------------------------------------------
    def show_tasks(self, tasks: list[todo.Task], today: date) -> None:
        row = self.list.indexOfTopLevelItem(self.list.currentItem())
        self._tasks = list(tasks)
        self.list.clear()
        titles = {
            todo.LATE: self.tr("Late"),
            todo.WEEK: self.tr("This week"),
            todo.LATER: self.tr("Later"),
        }
        group = None
        for index, task in enumerate(self._tasks):
            if task.group != group:
                group = task.group
                heading = QTreeWidgetItem([titles[group]])
                heading.setFlags(qenum(Qt, "ItemFlag.ItemIsEnabled"))
                self.list.addTopLevelItem(heading)
            title, text = self.describe(task, today)
            item = QTreeWidgetItem([title])
            item.setData(0, TASK_ROLE, index)
            item.setData(0, SUBTITLE_ROLE, text)
            item.setToolTip(0, style.tooltip(f"{title}\n{text}"))
            if group == todo.LATE:
                item.setData(0, STATE_ROLE, STATE_CONFLICT)  # the warning colour
            self.list.addTopLevelItem(item)
        if row > 0 and self.list.topLevelItemCount():
            # The next one, when the line opened is done.
            row = min(row, self.list.topLevelItemCount() - 1)
            self.list.setCurrentItem(self.list.topLevelItem(row))
        self.list.setVisible(bool(self._tasks))
        self.empty_label.setVisible(not self._tasks)
        self._update_button()

    def describe(self, task: todo.Task, today: date) -> tuple[str, str]:
        """``(what, when)`` of a task, in words."""
        flight = (
            self.tr("flight on {}").format(messages.day_text(task.flight))
            if task.flight is not None
            else ""
        )
        if task.kind == todo.PROCEDURE:
            procedure = task.detail.procedure
            name = messages.zone_procedure_name(procedure.code)
            if procedure.label:
                name = f"{name} ({procedure.label})"
            state = messages.plan_state_text(task.detail, today)
            if task.detail.state == zone_plan.REQUESTED:
                state = self.tr("{}, answer awaited").format(state)
            return f"{name} – {task.item.name}", f"{state} · {flight}"
        if task.kind == todo.CHECK:
            state = (
                self.tr("checked on {}, to do again").format(
                    messages.day_text(task.detail)
                )
                if task.detail
                else self.tr("never checked")
            )
            return self.tr("Check: {}").format(task.item.name), f"{state} · {flight}"
        if task.kind == todo.DEBRIEF:
            return (
                self.tr("Debrief: {}").format(task.item.name),
                self.tr("{}, no flight logged yet").format(flight),
            )
        if task.kind == todo.DEADLINE:
            return (
                f"{messages.deadline_kind_label(task.detail.kind)} – {task.item.name}",
                messages.deadline_state_text(task.detail, today),
            )
        return (
            self.tr("Import the new UAS zones of the SIA"),
            self.tr("those of {} are no longer in force").format(
                messages.day_text(task.detail)
            ),
        )

    # ------------------------------------------------------------------
    # Opening
    # ------------------------------------------------------------------
    def current_task(self) -> todo.Task | None:
        item = self.list.currentItem()
        index = item.data(0, TASK_ROLE) if item is not None else None
        return None if index is None else self._tasks[index]

    def _update_button(self) -> None:
        self.open_button.setEnabled(self.current_task() is not None)

    def open_current(self) -> None:
        task = self.current_task()
        if task is not None:
            # Once the click is over: what opens may fill this list again.
            QTimer.singleShot(0, lambda: self._open_task(task))


class TodoList(QObject):
    """Keeps the button and the window up to date with the pages."""

    def __init__(self, dock, pages, parent):
        """
        :param dock: the panel (``show_page``).
        :param pages: object holding ``zone_page`` (Mission tab),
            ``zones_page``, ``drones_page``, ``drones_tab``, ``layers_page`` and
            ``main_menu`` (the plugin).
        """
        super().__init__(parent)
        self._dock, self._pages = dock, pages
        self.tasks: list[todo.Task] = []
        self._day: date | None = None  # of the tasks
        self.button = TodoButton()
        self.button.clicked.connect(lambda: self.show())
        self.dialog: TodoDialog | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DELAY_MS)
        self._timer.timeout.connect(lambda: self.refresh())
        for changed in (
            pages.zone_page.missions.missionsListed,
            pages.zones_page.zonesChanged,
            pages.drones_tab.pilots.pilotsChanged,
            pages.drones_page.dronesChanged,
            pages.layers_page.siaImported,
        ):
            changed.connect(lambda *_: self._timer.start())
        # QGIS left open overnight.
        dock.visibilityChanged.connect(lambda shown: self._day_passed(shown))
        self.refresh()

    def _day_passed(self, shown: bool) -> None:
        if shown and self._day != date.today():
            self._timer.start()

    def refresh(self) -> None:
        """Read the pages again."""
        pages, today = self._pages, date.today()
        if pages.zone_page is None:  # the plugin is being unloaded
            return
        coming, past = pages.zone_page.missions.by_kind()
        dataset = sia.best_file(sia_files.sia_folder(), today)
        self.tasks = todo.collect(
            today,
            zones=pages.zones_page.zones(),
            coming=coming,
            past=past,
            pilots=pages.drones_tab.pilots.pilots(),
            drones=[drone for drone, _library in pages.drones_page.drones()],
            sia_date=dataset[0] if dataset is not None else None,
        )
        self._day = today
        self.button.show_count(*todo.pressing(self.tasks))
        if self.dialog is not None and self.dialog.isVisible():
            self.dialog.show_tasks(self.tasks, today)

    def show(self) -> None:
        """Open the window, or bring it to the front."""
        if self.dialog is None:
            self.dialog = TodoDialog(self.open_task, self.parent())
        self.refresh()
        self.dialog.show_tasks(self.tasks, date.today())
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def open_task(self, task: todo.Task) -> None:
        """Show what a task is about, in the panel."""
        pages = self._pages
        if pages.zone_page is None:
            return
        if task.kind == todo.PROCEDURE:
            pages.show_procedures(task.item)
        elif task.kind in (todo.CHECK, todo.DEBRIEF):
            pages.main_menu.open_mission(task.item.id)
        elif task.kind == todo.DEADLINE:
            self._dock.show_page(pages.drones_tab)
            pages.drones_tab.show_card(task.item)
        else:
            self._dock.show_page(pages.layers_page)

    def shutdown(self) -> None:
        self._timer.stop()
        if self.dialog is not None:
            self.dialog.close()
            self.dialog.deleteLater()
            self.dialog = None
        self.deleteLater()
