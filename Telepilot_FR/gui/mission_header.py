# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The flight prepared in the Mission tab: its day, category, drone and pilot.

Layout (narrow panel)::

    Day   [21/12/2026]      Category [A3 ▾]
    Drone [Mavic 3E (C3) ▾] Pilot    [Sylvain Théry ▾]
    ⚠ Liability insurance of Mavic 3E is out of date on the day of the flight

* chosen once, above the sections of the tab: the checks take the day (times
  of the sun, cycle of the UAS zones) and the drone (procedures), the PDF
  sheet and the flight logged take them all;
* the category follows the class of the drone until it is chosen by hand or
  given by the flight zone;
* the line below says what the certificates of the pilot and the papers of
  the drone lack that day (:func:`team_issues`, also used by the form of a
  flight, gui/flights_page.py); hidden when there is nothing to say;
* the last choice of the drones and of the pilots, "<New drone>" and "<New
  pilot>", asks for the form of a new one (:attr:`MissionHeader.newDroneRequested`,
  the forms belong to the Team tab), then chosen; it is never the choice itself;
* the drone, the pilot and the category are remembered
  (toolbelt/preferences.py), the day is today again when QGIS starts.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from qgis.PyQt.QtCore import QCoreApplication, QDate, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDateEdit,
    QGridLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR import api
from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core import flight as flight_log
from Telepilot_FR.core import links
from Telepilot_FR.core.drone import rule_class
from Telepilot_FR.core.pilot import find_by_name
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.share import names_apart
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

#: Data of the "<New drone>" and "<New pilot>" choices.
NEW = "__new__"


class ChoiceCombo(QComboBox):
    """A list the mouse wheel does not change: scrolling over it would
    otherwise reach its last choice, which opens a form."""

    def wheelEvent(self, event):  # noqa: N802 - Qt override
        event.ignore()


def team_issues(drone, pilot_name: str, category: str, on: date, pilots) -> list[str]:
    """What the certificate of the pilot and the papers of the drone lack on
    the day ``on`` of a flight (core/deadline.py).

    :param drone: the drone, or None.
    :param pilots: the pilots of the libraries; without any, the pilot is not
        looked at.
    """
    issues = []
    pilot = find_by_name(pilots, pilot_name) if pilots else None
    if pilot is not None and category:
        mark = rule_class(drone)
        code = pilot.issue(category, on, mark)
        if code:
            issues.append(messages.pilot_issue_text(code, pilot.name, category, mark))
    elif pilot_name and pilot is None and pilots and category in deadlines.COVERS:
        issues.append(
            QCoreApplication.translate(
                "MissionHeader",
                "{} is not one of the pilots of the Team tab: their certificate is "
                "not checked.",
            ).format(pilot_name)
        )
    if drone is not None:
        for item in deadlines.expired_on(drone.deadlines, on):
            issues.append(
                QCoreApplication.translate(
                    "MissionHeader",
                    "{} of {} is out of date on the day of the flight ({}).",
                ).format(
                    messages.deadline_kind_label(item.kind),
                    drone.name,
                    messages.day_text(item.until),
                )
            )
    return issues


class MissionHeader(QWidget):
    """Day, category, drone and pilot of the flight prepared."""

    #: The day changed.
    dayChanged = pyqtSignal()  # noqa: N815 - Qt naming
    #: The drone changed (another one, or its card).
    droneChanged = pyqtSignal()  # noqa: N815 - Qt naming
    #: Any of the four changed.
    changed = pyqtSignal()
    #: "<New drone>" or "<New pilot>" was picked: open the form, then call
    #: :meth:`choose_drone` or :meth:`choose_pilot`.
    newDroneRequested = pyqtSignal()  # noqa: N815 - Qt naming
    newPilotRequested = pyqtSignal()  # noqa: N815 - Qt naming

    def __init__(
        self,
        parent=None,
        drones: Callable | None = None,
        pilots: Callable | None = None,
    ):
        """
        :param drones: returns ``[(drone, library), ...]`` (``api.drones``).
        :param pilots: returns ``[(pilot, library), ...]`` (``api.pilots``).
        """
        super().__init__(parent)
        self._drones = drones or api.drones
        self._pilots = pilots or api.pilots
        self._drone_by_id: dict = {}
        self._pilot_list: list = []
        # The choices themselves: the lists show "<New …>" for a moment when
        # it is picked, while Qt tells the change.
        self._drone_id: str | None = None
        self._pilot_name = ""
        self._zone_id = ""  # the flight zone the day and category come from
        self._category_chosen = False  # by hand, or by the flight zone

        self.day_edit = QDateEdit(QDate.currentDate())
        self.day_edit.setCalendarPopup(True)
        self.day_edit.setDisplayFormat(messages.date_format())
        self.day_edit.setToolTip(
            self.tr(
                "Day of the flight: sun times and cycle of the UAS zones, "
                "certificates and papers valid that day. The first day planned "
                "of a flight zone, when it is chosen"
            )
        )
        self.category_combo = QComboBox()
        self.category_combo.addItem(self.tr("Not said"), "")
        for code in flight_log.CATEGORIES:
            self.category_combo.addItem(messages.category_label(code), code)
        self.category_combo.setToolTip(
            self.tr(
                "Category of the flight: it follows the class of the drone, or "
                "the flight zone, until you choose it. The certificate of the "
                "pilot is checked for it"
            )
        )
        self.drone_combo = ChoiceCombo()
        self.drone_combo.setToolTip(
            self.tr(
                "Drone of the flight, from the inventory: the procedures follow "
                "its class and its card"
            )
        )
        self.pilot_combo = ChoiceCombo()
        self.pilot_combo.setEditable(True)
        self.pilot_combo.setInsertPolicy(qenum(QComboBox, "InsertPolicy.NoInsert"))
        self.pilot_combo.setToolTip(
            self.tr("Remote pilot of the flight: one of the team, or a name typed")
        )
        line: QLineEdit = self.pilot_combo.lineEdit()
        line.setPlaceholderText(self.tr("No pilot chosen"))
        # A long name does not widen the panel.
        for combo in (self.category_combo, self.drone_combo, self.pilot_combo):
            combo.setSizeAdjustPolicy(
                qenum(
                    QComboBox, "SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon"
                )
            )
            combo.setMinimumContentsLength(6)
            combo.setSizePolicy(
                qenum(QSizePolicy, "Policy.Expanding"),
                qenum(QSizePolicy, "Policy.Fixed"),
            )
        self.team_label = style.WrappedHelpLabel("")
        self.team_label.hide()

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        for row, column, text, widget in (
            (0, 0, self.tr("Day"), self.day_edit),
            (0, 2, self.tr("Category"), self.category_combo),
            (1, 0, self.tr("Drone"), self.drone_combo),
            (1, 2, self.tr("Pilot"), self.pilot_combo),
        ):
            grid.addWidget(QLabel(text), row, column)
            grid.addWidget(widget, row, column + 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(grid)
        layout.addWidget(self.team_label)

        # What was chosen last time.
        drone_id, pilot, category = preferences.mission_team()
        self._select_category(category)
        self._category_chosen = bool(category)
        self.refresh(drone_id, pilot)
        # The user of this computer, if they are one of the pilots.
        user = find_by_name(self._pilot_list, preferences.user_name())
        if not pilot and user is not None:
            self.refresh(pilot=user.name)

        self.day_edit.dateChanged.connect(lambda *_: self._day_changed())
        self.category_combo.currentIndexChanged.connect(
            lambda *_: self._category_picked()
        )
        self.drone_combo.currentIndexChanged.connect(lambda *_: self._drone_changed())
        self.pilot_combo.currentTextChanged.connect(lambda *_: self._pilot_changed())
        # Picked by the user only, not set by the code.
        self.drone_combo.activated.connect(lambda *_: self._drone_picked())
        self.pilot_combo.activated.connect(lambda *_: self._pilot_picked())

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self.refresh()  # the inventory or the team may have changed meanwhile

    # ------------------------------------------------------------------
    # The choices
    # ------------------------------------------------------------------
    def day(self) -> date:
        value = self.day_edit.date()
        return date(value.year(), value.month(), value.day())

    def drone(self):
        """The drone chosen, or None."""
        return self._drone_by_id.get(self._drone_id)

    def pilot_name(self) -> str:
        return self._pilot_name

    def category(self) -> str:
        """One of ``flight.CATEGORIES``, or ""."""
        return self.category_combo.currentData() or ""

    # ------------------------------------------------------------------
    # Lists
    # ------------------------------------------------------------------
    def refresh(self, drone_id=None, pilot: str | None = None) -> None:
        """Fill the drones and the pilots from the libraries, keeping the
        choices (or taking those given)."""
        before = self.drone()
        wanted = drone_id or self._drone_id
        self.drone_combo.blockSignals(True)
        self.drone_combo.clear()
        self.drone_combo.addItem(self.tr("No drone chosen"), None)
        try:
            entries = self._drones()
        except Exception:  # noqa: BLE001 - libraries unreadable: none listed
            entries = []
        self._drone_by_id = {}
        names = names_apart([aircraft for aircraft, _library in entries])
        for aircraft, _library in sorted(entries, key=lambda e: e[0].name.lower()):
            self._drone_by_id[aircraft.id] = aircraft
            label = names[aircraft.id]
            if aircraft.class_mark:
                label += f" ({aircraft.class_mark})"
            self.drone_combo.addItem(label, aircraft.id)
        self.drone_combo.insertSeparator(self.drone_combo.count())
        self.drone_combo.addItem(self.tr("<New drone>"), NEW)
        self._show_drone(wanted)
        self.drone_combo.blockSignals(False)

        name = self.pilot_name() if pilot is None else pilot
        try:
            self._pilot_list = [person for person, _library in self._pilots()]
        except Exception:  # noqa: BLE001 - libraries unreadable: none listed
            self._pilot_list = []
        self.pilot_combo.blockSignals(True)
        self.pilot_combo.clear()
        self.pilot_combo.addItems([person.name for person in self._pilot_list])
        if self._pilot_list:
            self.pilot_combo.insertSeparator(self.pilot_combo.count())
        self.pilot_combo.addItem(self.tr("<New pilot>"), NEW)
        self._show_pilot(name)
        self.pilot_combo.blockSignals(False)
        self._follow_class()
        self.update_team()
        if before is not None and before != self.drone():
            self.droneChanged.emit()  # removed, or its card edited
            self.changed.emit()

    def _drone_index(self, drone_id) -> int:
        """Row of the drone ``drone_id``, or of a copy of its card in another
        library (core/links.py); -1 if there is none."""
        found = links.find(self._drone_by_id.values(), drone_id or "")
        return -1 if found is None else self.drone_combo.findData(found.id)

    def drone_ids(self) -> frozenset:
        """The identifiers of the drone chosen: its card and its copies."""
        drone = self.drone()
        if drone is None:
            return frozenset()
        return links.ids_of(drone, self._drone_by_id.values())

    def _show_drone(self, drone_id) -> None:
        """Select a drone, "No drone chosen" when it is not in the list."""
        self.drone_combo.setCurrentIndex(max(0, self._drone_index(drone_id)))
        self._drone_id = self.drone_combo.currentData()

    def _show_pilot(self, name: str) -> None:
        """Show a name, of the list or typed."""
        # An empty name would be found: it is the text of the separator.
        index = self.pilot_combo.findText(name) if name else -1
        self.pilot_combo.setCurrentIndex(index)
        self.pilot_combo.setEditText(name)
        # The start of a name too long for the field, not its end.
        self.pilot_combo.lineEdit().setCursorPosition(0)
        self._pilot_name = name.strip()

    def choose_drone(self, drone_id: str) -> None:
        """Read the lists again and choose this drone (just created)."""
        self.refresh()
        index = self.drone_combo.findData(drone_id)
        if index >= 0:
            self.drone_combo.setCurrentIndex(index)

    def replace_drone(self, drone) -> None:
        """Another card of the drone chosen: the category stays."""
        chosen = self._category_chosen
        self._category_chosen = True
        self.refresh(drone.id)
        self._category_chosen = chosen

    def choose_pilot(self, name: str) -> None:
        """Read the lists again and choose this pilot (just created)."""
        self.refresh()
        index = self.pilot_combo.findText(name)
        if index >= 0:
            self.pilot_combo.setCurrentIndex(index)

    def set_choices(self, day: date, category: str, drone_id: str, pilot: str) -> bool:
        """The choices of a mission opened, the place already chosen.

        :return: False if the drone is not in the libraries.
        """
        if drone_id and self._drone_index(drone_id) < 0:
            # Lists read when the tab is shown: not yet, when the mission is
            # opened from the Flight zones tab just after QGIS started.
            self.refresh()
        for widget in (self.day_edit, self.drone_combo, self.pilot_combo):
            widget.blockSignals(True)
        self.day_edit.setDate(QDate(day.year, day.month, day.day))
        self._show_drone(drone_id)
        self._show_pilot(pilot)
        for widget in (self.day_edit, self.drone_combo, self.pilot_combo):
            widget.blockSignals(False)
        self._select_category(category)
        self._category_chosen = bool(category)
        self._follow_class()
        self._team_changed()
        self.droneChanged.emit()
        self.dayChanged.emit()
        return not drone_id or self.drone() is not None

    def follow(self, zone) -> None:
        """``zone`` is the one of the place, without taking its day nor its
        category (those of a mission opened)."""
        self._zone_id = zone.id if zone is not None else ""

    def use_zone(self, zone) -> None:
        """The flight zone of the place (or None): when it is another one, its
        next day planned is taken, with the drone and the category of its
        third-party exclusion, or else its planned category."""
        zone_id = zone.id if zone is not None else ""
        if zone_id == self._zone_id:
            return
        self._zone_id = zone_id
        if zone is None:
            return
        plan = zone.exclusion
        if plan is not None:
            self._take_perimeter(plan)
        category = (plan.category if plan is not None else "") or zone.category
        if category:
            self._select_category(category)
            self._category_chosen = True
        planned = next_day(zone.planned_from, zone.planned_to, date.today())
        if planned is not None:
            self.day_edit.setDate(QDate(planned.year, planned.month, planned.day))
        self.update_team()
        self.changed.emit()

    def _take_perimeter(self, plan) -> None:
        # The drone first: the category follows its class until one is set.
        index = self._drone_index(plan.drone_id)
        if index >= 0:  # in the libraries of this computer
            self.drone_combo.setCurrentIndex(index)
        if plan.category:
            self._select_category(plan.category)
            self._category_chosen = True

    def take_perimeter(self, plan) -> None:
        """Fly as the third-party exclusion was computed: its drone and its
        category."""
        self._take_perimeter(plan)
        self.update_team()
        self.changed.emit()

    def can_take_perimeter(self, plan) -> bool:
        """Whether :meth:`take_perimeter` would change something."""
        if plan.category and plan.category != self.category():
            return True
        return (
            self._drone_index(plan.drone_id) >= 0
            and plan.drone_id not in self.drone_ids()
        )

    # ------------------------------------------------------------------
    # Changes
    # ------------------------------------------------------------------
    def _select_category(self, code: str) -> None:
        self.category_combo.blockSignals(True)
        self.category_combo.setCurrentIndex(max(0, self.category_combo.findData(code)))
        self.category_combo.blockSignals(False)

    def _follow_class(self) -> None:
        """The category of the class of the drone, unless one was chosen."""
        drone = self.drone()
        if not self._category_chosen and drone is not None:
            self._select_category(flight_log.default_category(rule_class(drone)))

    def _category_picked(self) -> None:
        # "Not said": the category follows the drone again (its next change).
        self._category_chosen = bool(self.category())
        self._team_changed()

    def _drone_picked(self) -> None:
        if self.drone_combo.currentData() != NEW:
            return
        self.drone_combo.blockSignals(True)
        self._show_drone(self._drone_id)
        self.drone_combo.blockSignals(False)
        self.newDroneRequested.emit()

    def _pilot_picked(self) -> None:
        if self.pilot_combo.currentData() != NEW:
            self.pilot_combo.lineEdit().setCursorPosition(0)
            return
        self.pilot_combo.blockSignals(True)
        self._show_pilot(self._pilot_name)
        self.pilot_combo.blockSignals(False)
        self.newPilotRequested.emit()

    def _pilot_changed(self) -> None:
        text = self.pilot_combo.currentText()
        if text == self.tr("<New pilot>"):
            return  # not a name: _pilot_picked follows
        self._pilot_name = text.strip()
        self._team_changed()

    def _drone_changed(self) -> None:
        if self.drone_combo.currentData() == NEW:
            return  # not a drone: _drone_picked follows
        self._drone_id = self.drone_combo.currentData()
        self._follow_class()
        self._team_changed()
        self.droneChanged.emit()

    def _day_changed(self) -> None:
        self.update_team()
        self.dayChanged.emit()
        self.changed.emit()

    def _team_changed(self) -> None:
        preferences.set_mission_team(
            self._drone_id or "",
            self.pilot_name(),
            self.category() if self._category_chosen else "",
        )
        self.update_team()
        self.changed.emit()

    def issues(self) -> list[str]:
        """What the pilot and the drone chosen lack on the day chosen."""
        return team_issues(
            self.drone(),
            self.pilot_name(),
            self.category(),
            self.day(),
            self._pilot_list,
        )

    def update_team(self) -> None:
        issues = self.issues()
        self.team_label.setStyleSheet(f"color: {style.css(style.warning_color(self))};")
        self.team_label.setText("\n".join("⚠ " + issue for issue in issues))
        self.team_label.setVisible(bool(issues))


def next_day(first: str, last: str, today: date) -> date | None:
    """The next day of the flights planned from ``first`` to ``last`` (ISO
    dates, ``last`` empty for one day): today when they have begun, None when
    they are past or unknown."""
    try:
        start = date.fromisoformat(first)
        end = date.fromisoformat(last) if last else start
    except (TypeError, ValueError):
        return None
    if end < today:
        return None
    return max(start, today)
