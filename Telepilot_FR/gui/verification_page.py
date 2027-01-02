# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Checks* section of the Mission tab: what the data say at a take-off
point, or over the area of a mission.

Layout (narrow panel)::

    What the data say at the point. "Nothing found" never means that the
    flight is allowed: the regulations and the decision stay with you.
    [                      Check                       ]
    ⛔ 1 · ⚠ 2 · 🛈 3 · ○ 2                                   (summary)
    ┌────────────────────────────────────────────────────┐
    │ ⛔ ZICAD                                            │  one card per
    │ In a ZICAD: no photo, video or other data captured  │  check, the
    │ from the aircraft without a derogation.             │  most serious
    │   Prison – X                                        │  first
    └────────────────────────────────────────────────────┘
    ┌────────────────────────────────────────────────────┐
    │ ○ Drone restrictions                                │
    │ Nothing at the point on the drone restriction map.  │
    └────────────────────────────────────────────────────┘
    Checked at 16:40, with the data of the services at that time.

* the checks are run only on **Check**, in the background
  (:class:`VerificationTask`): about fifteen requests to the Géoplateforme
  and Centipède, the UAS zones of the SIA read from the imported file;
* the statuses (core/checks.py) never say that a flight is allowed; the
  cards are stacked, the most serious first (the sun last), their text
  wrapped on the whole width of the narrow panel; each card gives the
  data it was read in, in its tooltip, and a detail with a page (INPN,
  authority of a UAS zone) is a link;
* the point or the area is the place of the Mission tab
  (gui/area_picker.py), its texts follow the kind of place; used alone
  (tests), the page makes its own point picker;
* a flight zone chosen (its take-off point, or its polygon) is kept with
  the report (``zone_id``, ``zone_name``) and its result
  is sent with ``zoneChecked`` to be written in the zone, with the
  procedures found that the zone keeps (core/zone_plan.py).
"""

from __future__ import annotations

import html
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

from qgis.core import QgsApplication, QgsBlockingNetworkRequest, QgsTask
from qgis.PyQt.QtCore import QCoreApplication, Qt, QTimer, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QColor, QDesktopServices
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.PyQt.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import (
    checks,
    contacts,
    geocoding,
    links,
    procedures,
    sia,
    verification,
    zone_plan,
)
from Telepilot_FR.core import drone as drone_rules
from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.gui import check_sheet, messages, sia_files, style
from Telepilot_FR.gui.layer_styles import restriction_label
from Telepilot_FR.gui.mission_header import MissionHeader
from Telepilot_FR.gui.mission_status import ALERT, BUSY, DONE, TODO, State
from Telepilot_FR.gui.point_picker import PointPicker
from Telepilot_FR.toolbelt.compat import qenum

#: Order of the cards: the most serious first; the sun, not a status,
#: last.
CARD_ORDER = (
    checks.FORBIDDEN,
    checks.LIMITED,
    checks.UNKNOWN,
    checks.NOTE,
    checks.CLEAR,
)


class CheckCard(QFrame):
    """One check: its mark and title, its summary, its details.

    :ivar check: the id of the check (core/verification.py).
    :ivar status: its status (core/checks.py).
    :ivar details: ``[(text, link), ...]``, as shown.
    """

    def __init__(
        self,
        check,
        status,
        mark,
        title,
        summary,
        details,
        source,
        colour,
        action=None,
    ):
        """
        :param action: ``(text, callback)`` of a button at the end, or None.
        """
        super().__init__()
        self.check = check
        self.status = status
        self.details = [(text, link) for text, link, _tip in details]
        self.setFrameShape(qenum(QFrame, "Shape.StyledPanel"))
        self.setToolTip(source)
        self.title_label = QLabel(f"{mark} {title}")
        font = self.title_label.font()
        font.setBold(True)
        self.title_label.setFont(font)
        if colour is not None:
            self.title_label.setStyleSheet(f"color: {style.css(colour)};")
        self.summary_label = QLabel(summary)
        self.summary_label.setWordWrap(True)
        self.summary_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(2)
        layout.addWidget(self.title_label)
        layout.addWidget(self.summary_label)
        self.detail_labels = []
        for text, link, tip in details:
            label = QLabel()
            label.setWordWrap(True)
            label.setContentsMargins(12, 0, 0, 0)
            if link:
                # The text of the data is escaped: only the link is HTML.
                label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
                label.setText(f'<a href="{html.escape(link)}">{html.escape(text)}</a>')
                label.setOpenExternalLinks(True)
            else:
                label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
                label.setText(text)
            label.setToolTip(style.tooltip(tip or text))
            layout.addWidget(label)
            self.detail_labels.append(label)
        self.action_button = None
        if action is not None:
            text, callback = action
            self.action_button = QPushButton(text)
            self.action_button.clicked.connect(lambda: callback())
            row = QHBoxLayout()
            row.addWidget(self.action_button)
            row.addStretch(1)
            layout.addLayout(row)


def json_get(url: str) -> bytes:
    """Content of ``url`` (any HTTP 200 answer), through QGIS's network
    manager (proxy, SSL); usable from a background task.

    :raises OSError: network error or HTTP status other than 200.
    """
    request = QgsBlockingNetworkRequest()
    error = request.get(QNetworkRequest(QUrl(url)))
    if error != qenum(QgsBlockingNetworkRequest, "ErrorCode.NoError"):
        raise OSError(request.errorMessage() or "network error")
    reply = request.reply()
    status = reply.attribute(
        qenum(QNetworkRequest, "Attribute.HttpStatusCodeAttribute")
    )
    if status not in (None, 200):
        raise OSError(f"HTTP {status}")
    return bytes(reply.content())


class VerificationTask(QgsTask):
    """Run the checks of a point or an area in the background
    (:func:`Telepilot_FR.core.verification.run` or ``run_area``).

    :param area: a :class:`~Telepilot_FR.core.verification.Area` (a point
        is one of no size).
    :param on_done: ``on_done(report, error)`` in the main thread.
    """

    def __init__(self, area, day, sia_folder, on_done, fetch=None):
        super().__init__(
            QCoreApplication.translate(
                "VerificationPage", "Télépilote FR: checks at the take-off point"
            )
            if area.is_point
            else QCoreApplication.translate(
                "VerificationPage", "Télépilote FR: checks over the mission area"
            )
        )
        self._args = (area, day, sia_folder)
        self._on_done = on_done
        self._fetch = fetch or json_get
        self.report = None
        self.error = ""

    def run(self) -> bool:
        area, day, folder = self._args
        steps = len(verification.ORDER)
        done = []

        def progress(_check):
            done.append(_check)
            self.setProgress(100.0 * len(done) / steps)

        try:
            if area.is_point:
                report = verification.run(
                    *area.centre(), self._fetch, folder, day, progress=progress
                )
            else:
                report = verification.run_area(
                    area, self._fetch, folder, day, progress=progress
                )
            # The address to give to someone who has to come, then the town
            # halls, gendarmerie and police of the communes.
            self.report = replace(
                report,
                nearest=geocoding.find_nearest(*area.centre(), self._fetch),
                contacts=contacts.find(area, self._fetch),
            )
        except Exception as exc:  # noqa: BLE001 - reported, never raised
            self.error = str(exc)
            return False
        return True

    def finished(self, result: bool) -> None:  # noqa: ARG002 - QgsTask API
        self._on_done(self.report, self.error)


#: Tasks running (see :func:`task_runner`).
_RUNNING: list[VerificationTask] = []


def _gap(value):
    """A gap of a Centipède base, for display (a number, a text or None)."""
    return messages.number(value) if isinstance(value, float) else value


def task_runner(area, day, sia_folder, on_done) -> None:
    """Start a :class:`VerificationTask` in QGIS's task manager."""
    task = VerificationTask(area, day, sia_folder, on_done)
    # Keep the Python wrapper alive until the task ends (the task manager
    # owns the C++ object only).
    _RUNNING.append(task)
    task.taskCompleted.connect(lambda: _RUNNING.remove(task))
    task.taskTerminated.connect(lambda: _RUNNING.remove(task))
    QgsApplication.taskManager().addTask(task)


class VerificationPage(QWidget):
    """Checks of the data at a take-off point, or over a mission area."""

    #: "Debrief" clicked: ``(report or None, drone or None, sheet path or
    #: "")``; the plugin opens the flight log on a new flight filled in
    #: from them, or from the mission open (:attr:`can_log`) without checks
    #: of its place (gui/flights_page.py).
    logFlightRequested = pyqtSignal(object, object, str)  # noqa: N815
    #: Checks of a flight zone done: (zone id, worst status, "point" or
    #: "area", [(procedure code, label)…] of the procedures the zone keeps),
    #: to be kept as the last checks and procedures of the zone.
    zoneChecked = pyqtSignal(str, str, str, object)  # noqa: N815
    #: Checks done, whatever the place: their report.
    checksDone = pyqtSignal(object)  # noqa: N815
    #: The PDF sheet of the checks shown was written: its path.
    sheetSaved = pyqtSignal(str)  # noqa: N815
    #: "Import…" clicked on the card of the UAS zones.
    siaImportRequested = pyqtSignal()  # noqa: N815
    #: What :meth:`flight_state` says may have changed.
    stateChanged = pyqtSignal()  # noqa: N815

    def __init__(
        self,
        parent=None,
        project=None,
        canvas=None,
        runner: Callable | None = None,
        picker: PointPicker | None = None,
        area_picker=None,
        drones: Callable | None = None,
        header: MissionHeader | None = None,
    ):
        """
        :param canvas: the map canvas (its centre is the default point).
        :param runner: ``runner(area, day, sia_folder, on_done)``
            (:func:`task_runner`; the tests give a synchronous one).
        :param picker: a shared :class:`PointPicker`; None: the page makes
            and shows its own.
        :param area_picker: the :class:`AreaPicker` of the Mission tab: the
            page then checks the place chosen there, an area or a point.
        :param drones: returns the drones of the inventory, as
            ``[(drone, library), ...]`` (``api.drones`` by default).
        :param header: the day, drone and pilot of the Mission tab
            (gui/mission_header.py); None: the page makes and shows its own.
        """
        super().__init__(parent)
        self._project = project
        self._runner = runner or task_runner
        self.area_picker = area_picker
        self._own_header = header is None
        self.header = header or MissionHeader(self, drones=drones)
        #: The fields of the header the checks use.
        self.day_edit = self.header.day_edit
        self.drone_combo = self.header.drone_combo
        self._own_picker = picker is None and area_picker is None
        self.picker = (
            area_picker.points
            if area_picker is not None
            else picker or PointPicker(self, project, canvas)
        )
        self._busy = False
        self._closed = False
        self._zone = None  # the flight zone of the checks running
        self._checked_area = False  # they are over an area, not at a point
        self._asked_place: tuple | None = None  # the place of the checks running
        #: The place of the report shown (:meth:`place_key`); None: not known,
        #: taken for the place chosen.
        self._report_place: tuple | None = None
        self._checked_at: datetime | None = None  # when the services answered
        self._run = 0  # an answer to checks given up (reset) is not shown
        #: Returns what is added to the PDF sheet after the checks, or None:
        #: ``(title, image, warnings, lines)`` (the profile, in the Mission
        #: tab).
        self.extra_parts = lambda: None
        self.report: verification.Report | None = None
        self._build_ui()
        self.refresh_state()

    @property
    def is_area(self) -> bool:
        """True if the place to check is an area, not a point."""
        return self.area_picker is not None and not self.area_picker.is_point

    def point(self) -> tuple[float, float] | None:
        return self.picker.point()

    def set_point(self, lon: float, lat: float) -> None:
        (self.area_picker or self.picker).set_point(lon, lat)

    def _update_texts(self) -> None:
        """The texts that depend on the kind of place."""
        self.caveat_label.setText(
            self.tr(
                'What the data say over the mission area. "Nothing found" never '
                "means allowed."
            )
            if self.is_area
            else self.tr(
                'What the data say at the point. "Nothing found" never means allowed.'
            )
        )
        self.check_button.setToolTip(
            self.tr(
                "Ask the services about the mission area (about fifteen "
                "requests, in the background); 10 km a side at most"
            )
            if self.is_area
            else self.tr(
                "Ask the services about the point (about fifteen requests, in "
                "the background)"
            )
        )
        self.refresh_state()

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.caveat_label = style.intro_label(
            "",
            self.tr(
                "The regulations in force and the decision stay with the remote pilot."
            ),
            warning=True,
        )
        self.check_button = QPushButton(self.tr("Check"))
        self.summary_label = QLabel()
        self.summary_label.setToolTip(
            self.tr(
                "⛔ forbidden by the data · ⚠ a constraint applies · ? could not "
                "be read · ℹ something to read · ○ nothing found"
            ).replace(messages.INFO_MARK_FALLBACK, messages.info_mark())
        )
        self.summary_label.setVisible(False)
        # The place chosen is no longer the one of the results shown.
        self.stale_label = QLabel()
        self.stale_label.setWordWrap(True)
        self.stale_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.stale_label.hide()
        # The PDF sheet of the checks shown (gui/check_sheet.py).
        self.pdf_button = QPushButton(self.tr("PDF sheet…"))
        self.pdf_button.setToolTip(
            self.tr(
                "Save the checks shown, the procedures, the drone and a map "
                "extract as a PDF file (nothing is asked again)"
            )
        )
        self.pdf_button.setEnabled(False)
        # A flight of the log filled in from the checks (gui/flights_page.py).
        self.log_button = QPushButton(messages.with_smiley(self.tr("Debrief 🙂")))
        self.log_button.setToolTip(
            self.tr(
                "Add a flight to the flight log, filled in from these checks: "
                "point or area, drone, result, PDF sheet. For a saved mission, "
                "the checks need not be made again"
            )
        )
        self.log_button.setEnabled(False)
        #: Whether a flight can be noted without checks shown (a mission is
        #: open); set by the page.
        self.can_log: Callable[[], bool] = lambda: False
        #: The last PDF sheet saved for the report shown ("" if none).
        self.last_sheet = ""
        summary_row = QHBoxLayout()
        summary_row.addWidget(self.summary_label, 1)
        summary_row.addWidget(self.pdf_button)
        summary_row.addWidget(self.log_button)
        # The cards, stacked in a scroll area as wide as the panel: their
        # text wraps instead of being cut.
        self.cards: list[CheckCard] = []
        holder = self.cards_holder = QWidget()
        self.cards_layout = QVBoxLayout(holder)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(4)
        # What to plan, after the checks (core/procedures.py).
        self.procedure_cards: list[CheckCard] = []
        self.procedures_label = QLabel(self.tr("Procedures to plan"))
        font = self.procedures_label.font()
        font.setBold(True)
        self.procedures_label.setFont(font)
        self.procedures_label.setToolTip(
            self.tr(
                "Reminders for the open category, from what was found and the "
                "drone chosen; each one gives its official source and the day "
                "it was read. Never an authorisation."
            )
        )
        self.procedures_label.setVisible(False)
        self.cards_layout.addWidget(self.procedures_label)
        # Contacts of the communes (core/contacts.py), last.
        self.contact_cards: list[CheckCard] = []
        self.contacts_label = QLabel(self.tr("Contacts"))
        self.contacts_label.setFont(font)
        self.contacts_label.setToolTip(
            self.tr(
                "Town halls, municipal police, gendarmerie and police competent "
                "for the communes, from the Annuaire de l'administration "
                "(Service-Public.gouv.fr / DILA, Licence Ouverte 2.0)"
            )
        )
        self.contacts_label.setVisible(False)
        self.cards_layout.addWidget(self.contacts_label)
        self.cards_layout.addStretch(1)
        self.cards_area = QScrollArea()
        self.cards_area.setWidgetResizable(True)
        self.cards_area.setFrameShape(qenum(QFrame, "Shape.NoFrame"))
        self.cards_area.setHorizontalScrollBarPolicy(
            qenum(Qt, "ScrollBarPolicy.ScrollBarAlwaysOff")
        )
        self.cards_area.setWidget(holder)

        self.status_label = style.help_label("")
        layout = QVBoxLayout(self)
        layout.addWidget(self.caveat_label)
        if self._own_picker:
            layout.addWidget(self.picker)
        if self._own_header:
            layout.addWidget(self.header)
        layout.addWidget(self.check_button)
        layout.addLayout(summary_row)
        layout.addWidget(self.stale_label)
        layout.addWidget(self.cards_area, 1)
        layout.addWidget(self.status_label)

        self.check_button.clicked.connect(lambda: self.check())
        self.pdf_button.clicked.connect(lambda: self.export_pdf())
        self.log_button.clicked.connect(
            lambda: self.logFlightRequested.emit(
                self.current_report(),
                self.drone(),
                self.last_sheet if self.current_report() is not None else "",
            )
        )
        self.header.droneChanged.connect(lambda: self._drone_changed())
        self.header.dayChanged.connect(lambda: self._day_changed())
        self.picker.failed.connect(self.status_label.setText)
        if self.area_picker is not None:
            self.area_picker.changed.connect(lambda: self._place_changed())
        else:
            self.picker.changed.connect(lambda: self._place_changed())
        self._update_texts()

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self.refresh_drones()  # the inventory may have changed meanwhile
        self.refresh_state()

    def refresh_state(self) -> None:
        for widget in (self.check_button, self.day_edit):
            widget.setEnabled(not self._busy)
        if self._own_picker:
            self.picker.set_enabled(not self._busy)
        if self.report is None and not self._busy:
            self.status_label.setText(
                self.tr("Choose the mission area, then click Check.")
                if self.is_area
                else self.tr("Choose the take-off point, then click Check.")
            )
        self.stateChanged.emit()

    # ------------------------------------------------------------------
    # Drone
    # ------------------------------------------------------------------
    def refresh_drones(self) -> None:
        """Read the inventory again, keeping the choice."""
        self.header.refresh()

    def drone(self):
        """The drone chosen, or None."""
        return self.header.drone()

    def _drone_changed(self) -> None:
        if self.report is not None:
            self.show_report(self.report)

    def _day_changed(self) -> None:
        """Another day: the sun and the UAS zones of the cycle in force that
        day (imported file) are worked out again, nothing is asked."""
        if self.report is None or self._busy or self.report.day == self.day():
            return
        self.last_sheet = ""  # the sheet saved is of the other day
        self.show_report(
            verification.with_day(self.report, sia_files.sia_folder(), self.day())
        )

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------
    def day(self) -> date:
        return self.header.day()

    def target(self) -> verification.Area | None:
        """What to check: the mission area, or the point (map centre by
        default); None, with the reason in the status line, if there is
        none or the area is too large."""
        if self.is_area:
            box = self.area_picker.box()
            if box is None:
                self.status_label.setText(self.tr("Choose the mission area first."))
                return None
            area = self.target_area()
            side = max(area.sides_m())
            if side > verification.AREA_MAX_SIDE_M:
                text = (
                    self.tr(
                        "The line spans {:.1f} km: {} km at most can be checked. "
                        "Draw it in several parts."
                    )
                    if self.area_picker.line()
                    else self.tr(
                        "The area is {:.1f} km a side: {} km at most can be "
                        "checked. Draw a smaller rectangle or zone."
                    )
                )
                self.status_label.setText(
                    text.format(
                        messages.number(side / 1000),
                        verification.AREA_MAX_SIDE_M // 1000,
                    )
                )
                return None
            return area
        if self.point() is None and not self.picker.use_map_centre():
            self.status_label.setText(self.tr("Choose a point first."))
            return None
        return verification.Area.point(*self.point())

    def target_area(self) -> verification.Area | None:
        """The area of the place chosen: the polygon of a flight zone (the
        objects meeting it), or the rectangle; None if there is none."""
        box = self.area_picker.box()
        if box is None:
            return None
        return self.area_picker.zone_area() or verification.Area(
            box.xmin, box.ymin, box.xmax, box.ymax
        )

    def check(self) -> bool:
        """Run the checks at the point or over the area (in the
        background).

        :return: False if nothing was started (busy, no point or area).
        """
        if self._busy:
            return False
        area = self.target()
        if area is None:
            return False
        self._asked_place = self.place_key()
        self._zone = self.checked_zone()
        self._checked_area = not area.is_point
        self._busy = True
        self.refresh_state()
        self.status_label.setText(self.tr("Asking the services…"))
        self._run += 1
        run = self._run
        self._runner(
            area,
            self.day(),
            sia_files.sia_folder(),
            lambda report, error: self._received(report, error, run),
        )
        return True

    # ------------------------------------------------------------------
    # Results of another place
    # ------------------------------------------------------------------
    def place_key(self) -> tuple | None:
        """What tells the place chosen from another one: its flight zone and
        its shape, to the decimetre; None without a place."""
        if self.is_area:
            area = self.target_area()
        else:
            point = self.point()
            area = verification.Area.point(*point) if point is not None else None
        if area is None:
            return None
        zone = self.checked_zone()
        corners = (area.xmin, area.ymin, area.xmax, area.ymax)
        return (
            # The copy of the zone in another library is the same place.
            links.origin_of(zone) if zone is not None else "",
            tuple(round(value, 1) for value in corners),
            tuple((round(x, 1), round(y, 1)) for x, y in area.outline),
        )

    def is_stale(self) -> bool:
        """The results shown are those of another place than the one chosen
        now: they must not be used for it."""
        return (
            self.report is not None
            and self._report_place is not None
            and self._report_place != self.place_key()
        )

    def current_report(self) -> verification.Report | None:
        """The report shown, if it is the one of the place chosen."""
        return None if self.is_stale() else self.report

    def _place_changed(self) -> None:
        self._update_texts()
        self._show_stale()

    def _show_stale(self) -> None:
        """Grey the results of another place, and say so; the PDF sheet waits
        for new checks. Back to that place, they are used again."""
        stale = self.is_stale()
        if stale:
            name = self.report.zone_name
            self.stale_label.setText(
                "⚠ "
                + (
                    self.tr("Results of another place ({}): check again.").format(name)
                    if name
                    else self.tr("Results of another place: check again.")
                )
            )
            self.stale_label.setStyleSheet(
                f"color: {style.css(style.warning_color(self))}; font-weight: bold;"
            )
            if self.cards_holder.graphicsEffect() is None:
                effect = QGraphicsOpacityEffect(self.cards_holder)
                effect.setOpacity(0.4)
                self.cards_holder.setGraphicsEffect(effect)
        else:
            self.cards_holder.setGraphicsEffect(None)
        self.stale_label.setVisible(stale)
        self.summary_label.setEnabled(not stale)
        self.pdf_button.setEnabled(self.current_report() is not None)
        self.update_log_button()
        self.stateChanged.emit()

    def flight_state(self) -> State:
        """Where the checks of the place stand, in a few words: the worst of what
        was found."""
        if self._busy:
            return State(BUSY, self.tr("asking…"))
        report = self.current_report()
        if report is None:
            if self.report is not None:
                return State(TODO, self.tr("to do again"), self.stale_label.text())
            return State(TODO, self.tr("to do"), self.status_label.text())
        worst = report.worst()
        serious = worst in (checks.FORBIDDEN, checks.LIMITED, checks.UNKNOWN)
        return State(
            ALERT if serious else DONE,
            messages.status_word(worst),
            "\n".join([self.summary_label.text(), self.status_label.text()]),
            messages.status_mark(worst),
        )

    def update_log_button(self) -> None:
        self.log_button.setEnabled(self.current_report() is not None or self.can_log())

    def reset(self) -> None:
        """Another mission: the checks shown, or still running, are those of
        another place."""
        self._run += 1
        self._busy = False
        self.report = None
        self._report_place = None
        self.last_sheet = ""
        self.clear_cards()
        self._show_stale()
        self.refresh_state()

    def _received(self, report, error: str, run: int | None = None) -> None:
        if self._closed or (run is not None and run != self._run):
            return  # the plugin was unloaded, or another mission opened
        self._busy = False
        self.refresh_state()
        if report is None:
            self.clear_cards()
            self.status_label.setText(
                self.tr("The checks failed: {}.").format(error or self.tr("no answer"))
            )
            return
        if report.unanswered and self.report is not None:
            asked, shown = self._asked_place, self._report_place
            if shown is None or asked == shown:
                # Without network, the results already there say more.
                self.status_label.setText(
                    self.tr(
                        "No service answered at {} (no network?): the checks shown "
                        "are those made at {}."
                    ).format(
                        datetime.now().strftime("%H:%M"),
                        (self._checked_at or datetime.now()).strftime("%H:%M"),
                    )
                )
                return
        self.last_sheet = ""  # a new report: no sheet of it yet
        self._checked_at = datetime.now()
        self._report_place = self._asked_place
        if report.day != self.day():  # changed while the services answered
            report = verification.with_day(report, sia_files.sia_folder(), self.day())
        zone = self._zone
        if zone is not None:
            report = replace(report, zone_id=zone.id, zone_name=zone.name)
        self.show_report(report)
        if report.unanswered:
            # The last checks of the mission and of the zone are kept: these
            # ones say nothing.
            self.status_label.setText(
                self.tr(
                    "No service answered (no network?): nothing could be checked. "
                    "The result kept with the mission and the zone is not changed."
                )
            )
            return
        self._announce(report)

    def _announce(self, report) -> None:
        """Tell the result, kept with the mission and the flight zone."""
        zone = self._zone
        if zone is not None:
            found = zone_plan.found_procedures(
                procedures.procedures(report, self.drone())
            )
            self.zoneChecked.emit(
                zone.id,
                report.worst(),
                "area" if self._checked_area else "point",
                found,
            )
        if not self.is_stale():  # else another place was chosen meanwhile
            self.checksDone.emit(report)

    def checked_zone(self):
        """The flight zone of the point or of the area, or None."""
        if self.is_area:
            return self.area_picker.zone()
        return self.picker.zone()

    def clear_cards(self) -> None:
        for card in self.cards + self.procedure_cards + self.contact_cards:
            self.cards_layout.removeWidget(card)
            card.deleteLater()
        self.cards = []
        self.procedure_cards = []
        self.contact_cards = []
        self.procedures_label.setVisible(False)
        self.contacts_label.setVisible(False)
        self.summary_label.setVisible(False)
        self.pdf_button.setEnabled(False)
        self.log_button.setEnabled(self.can_log())

    def show_report(self, report: verification.Report) -> None:
        """Stack one card per check, the most serious first, the sun last;
        the count of each status on top."""
        self.report = report
        self.clear_cards()
        results = [r for r in report.results if r.check != verification.SUN]
        results.sort(key=lambda r: CARD_ORDER.index(r.finding.status))
        results += [r for r in report.results if r.check == verification.SUN]
        for result in results:
            text, details = self.describe(result, report)
            status = result.finding.status
            sun = result.check == verification.SUN
            card = CheckCard(
                result.check,
                status,
                "☀" if sun else messages.status_mark(status),
                self.title(result.check),
                text,
                details,
                self.source_text(result),
                None if sun else self._colour(status),
                self._card_action(result, report),
            )
            # Before the stretch that keeps the cards at the top.
            self.cards_layout.insertWidget(len(self.cards), card)
            self.cards.append(card)
        statuses = [r.finding.status for r in results if r.check != verification.SUN]
        counts = [
            f"{messages.status_mark(status)} {statuses.count(status)}"
            for status in CARD_ORDER
            if status in statuses
        ]
        self.summary_label.setText(" · ".join(counts))
        self.summary_label.setVisible(bool(counts))
        self.show_procedures(report)
        self.show_contacts(report)
        self.status_label.setText(
            self.tr(
                "Checked at {}, with the data of the services at that time. "
                "Hover a card for its source."
            ).format((self._checked_at or datetime.now()).strftime("%H:%M"))
        )
        self._show_stale()

    def _card_action(self, result, report):
        """The button of a card: to import the UAS zones, none or too old."""
        if result.check != verification.SIA or (
            report.sia_cycle is not None and report.sia_status != sia.OUTDATED
        ):
            return None
        # Once the click is over: the cards are made again after the import.
        return (
            self.tr("Import…"),
            lambda: QTimer.singleShot(0, self.siaImportRequested.emit),
        )

    def refresh_sia(self) -> None:
        """UAS zones were imported: read again in the checks shown, without
        asking the services."""
        if self.report is None or self._busy:
            return
        report = verification.with_day(
            # As if none had been read: the same cycle may be imported again.
            replace(self.report, sia_cycle=None),
            sia_files.sia_folder(),
            self.report.day,
        )
        self.last_sheet = ""  # the sheet saved does not have them
        self.show_report(report)
        if not report.unanswered:
            self._announce(report)

    def show_procedures(self, report: verification.Report) -> None:
        """The procedures to plan, after the checks (the drone chosen
        changes them without asking the services again)."""
        for card in self.procedure_cards:
            self.cards_layout.removeWidget(card)
            card.deleteLater()
        self.procedure_cards = []
        found = procedures.procedures(report, self.drone())
        # After the cards of the checks and their heading.
        index = self.cards_layout.indexOf(self.procedures_label) + 1
        for procedure in found:
            title, text, details = self.describe_procedure(procedure)
            title_source, _url = procedures.SOURCES.get(procedure.source, ("", ""))
            card = CheckCard(
                procedure.code,
                procedure.status,
                messages.status_mark(procedure.status),
                title,
                text,
                details,
                self.tr("Source: {}; read on {}").format(
                    title_source, messages.day_text(procedures.CHECKED)
                ),
                self._colour(procedure.status),
            )
            self.cards_layout.insertWidget(index + len(self.procedure_cards), card)
            self.procedure_cards.append(card)
        self.procedures_label.setVisible(bool(found))

    def nearest_texts(self, report) -> tuple[str, str] | None:
        """``(title, text)`` of the address nearest to the place, or of the
        reason why there is none (also used by the PDF sheet)."""
        found = report.nearest
        if found is None:
            return None
        title = (
            self.tr("Address nearest to the centre of the area")
            if report.is_area
            else self.tr("Address nearest to the point")
        )
        if found.error:
            return title, self.tr("Could not be read: {}").format(found.error)
        if found.address is None:
            return title, self.tr("None found around")
        return title, self.tr("{} ({} m away as the crow flies)").format(
            found.address.label, found.address.distance_m
        )

    def contact_texts(self, report) -> list[tuple[str, str, list]]:
        """``(title, text, details)`` of each contact, or of the reason why
        there is none (also used by the PDF sheet)."""
        found = report.contacts
        if found is None:
            return []
        kinds = {
            contacts.TOWN_HALL: self.tr("Town hall"),
            contacts.MUNICIPAL_POLICE: self.tr("Municipal police"),
            contacts.GENDARMERIE: self.tr("Gendarmerie"),
            contacts.POLICE_STATION: self.tr("Police station"),
        }
        out = []
        for contact in found.contacts:
            details = [
                (phone, f"tel:{phone.replace(' ', '')}", "") for phone in contact.phones
            ]
            details += [(email, f"mailto:{email}", "") for email in contact.emails]
            if contact.website:
                details.append((contact.website, contact.website, ""))
            if contact.address:
                details.append((contact.address, "", ""))
            if contact.page:
                details.append(
                    (
                        self.tr("Page on service-public.gouv.fr"),
                        contact.page,
                        contact.page,
                    )
                )
            text = kinds.get(contact.kind, contact.kind)
            if contact.commune:
                text = self.tr("{}, for {}").format(text, contact.commune)
            out.append((contact.name, text, details))
        if found.truncated:
            out.append(
                (
                    self.tr("More communes"),
                    self.tr(
                        "The area meets more than {} communes: only the first ones "
                        "are listed."
                    ).format(contacts.MAX_COMMUNES),
                    [],
                )
            )
        if found.error:
            out.append(
                (
                    self.tr("Contacts not read"),
                    self.tr("Could not be read: {}").format(found.error),
                    [],
                )
            )
        elif not found.contacts:
            out.append(
                (
                    self.tr("No contact found"),
                    self.tr(
                        "No town hall, police or gendarmerie found in the directory "
                        "for the communes ({})."
                    ).format(", ".join(name for _code, name in found.communes) or "?"),
                    [],
                )
            )
        return out

    def show_contacts(self, report) -> None:
        """The contacts of the communes, after the procedures."""
        index = self.cards_layout.indexOf(self.contacts_label) + 1
        nearest = self.nearest_texts(report)
        if nearest is not None:
            card = CheckCard(
                "nearest",
                checks.NOTE,
                "⌂",
                *nearest,
                [],
                self.tr(
                    "To tell someone where you are, with the coordinates: an "
                    "address as the crow flies, not the way to come. Source: {}."
                ).format(geocoding.ATTRIBUTION),
                None,
            )
            self.cards_layout.insertWidget(index, card)
            self.contact_cards.append(card)
        source = self.tr("Source: Annuaire de l'administration, {}; read on {}").format(
            contacts.ATTRIBUTION, messages.day_text(date.today())
        )
        for title, text, details in self.contact_texts(report):
            card = CheckCard(
                "contact", checks.NOTE, "☎", title, text, details, source, None
            )
            self.cards_layout.insertWidget(index + len(self.contact_cards), card)
            self.contact_cards.append(card)
        self.contacts_label.setVisible(bool(self.contact_cards))

    def export_pdf(self, path: str | None = None, open_it: bool = True):
        """Save the report shown as a PDF sheet (gui/check_sheet.py).

        :param path: the file to write without asking (tests).
        :param open_it: open the file once written.
        :return: the file written, or None.
        """
        if self.current_report() is None:
            return None
        if path is None:
            kind = "zone" if self.report.is_area else "point"
            default = Path.home() / (
                f"Telepilote_FR_{kind}_{self.report.day.isoformat()}.pdf"
            )
            path, _ = QFileDialog.getSaveFileName(
                self, self.tr("PDF sheet"), str(default), self.tr("PDF (*.pdf)")
            )
            if not path:
                return None
        QApplication.setOverrideCursor(qenum(Qt, "CursorShape.WaitCursor"))
        try:
            # The map of the project around the point or the area: drawn now,
            # from the layers shown (online layers may take a moment).
            image = check_sheet.render_map(self.report, self._project)
            text = check_sheet.sheet_html(
                self,
                self.report,
                check_sheet.image_data_uri(image),
                extra=self.extra_parts(),
            )
            written = check_sheet.write_pdf(Path(path), text)
        except Exception as exc:  # noqa: BLE001 - reported, never raised
            QApplication.restoreOverrideCursor()
            self.status_label.setText(
                self.tr("The PDF sheet could not be written: {}").format(exc)
            )
            return None
        QApplication.restoreOverrideCursor()
        self.last_sheet = str(written)
        self.sheetSaved.emit(self.last_sheet)
        self.status_label.setText(self.tr("PDF sheet saved: {}").format(written))
        if open_it:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(written)))
        return written

    def _colour(self, status: str) -> QColor | None:
        if status == checks.FORBIDDEN:
            return style.error_color(self)
        if status in (checks.LIMITED, checks.UNKNOWN):
            return style.warning_color(self)
        return None

    # ------------------------------------------------------------------
    # Texts
    # ------------------------------------------------------------------
    def title(self, check: str) -> str:
        return {
            verification.SIA: self.tr("UAS zones (SIA)"),
            verification.RESTRICTIONS: self.tr("Drone restrictions"),
            verification.ZICAD: self.tr("ZICAD"),
            verification.PROTECTED: self.tr("Protected areas"),
            verification.FOREST: self.tr("Public forests"),
            verification.RESIDENTIAL: self.tr("Residential areas"),
            verification.SENSITIVE: self.tr("Activity or interest areas"),
            verification.OBSTACLES: self.tr("Obstacles"),
            verification.CENTIPEDE: self.tr("Centipède RTK"),
            verification.SUN: self.tr("Sun"),
        }[check]

    def source_text(self, result: verification.Result) -> str:
        if result.check == verification.SUN:
            return self.tr("Computed (NOAA algorithm), about one minute accurate")
        if result.check == verification.SIA:
            if not result.sources:
                return self.tr("UAS zones of the SIA imported in the Layers tab")
            return self.tr("UAS zones of the SIA, file {}").format(result.sources[0])
        if result.check == verification.CENTIPEDE:
            return self.tr("Centipède RTK map (map.centipede-rtk.org), ODbL")
        text = self.tr("Géoplateforme WFS: {}").format(", ".join(result.sources))
        if result.check == verification.RESIDENTIAL:
            text += "\n" + self.tr(
                "150 m: horizontal distance to residential, commercial, "
                "industrial or recreational areas in the A3 subcategory of the "
                "open category (Regulation (EU) 2019/947, UAS.OPEN.040). Only "
                "the residential areas of the BD TOPO are looked for here."
            )
        if result.truncated:
            text += "\n" + self.tr("Too many objects around: some may be missing.")
        return text

    def describe(self, result, report) -> tuple[str, list[tuple[str, str, str]]]:
        """``(summary, [(detail, link, tooltip), ...])`` of a check."""
        finding = result.finding
        status = finding.status
        if result.check == verification.SUN:
            return self._sun(report), []
        if status == checks.UNKNOWN and result.check != verification.SIA:
            return (
                self.tr("Could not be read: {}").format(result.error or "?"),
                [],
            )
        method = {
            verification.SIA: self._describe_sia,
            verification.RESTRICTIONS: self._describe_restrictions,
            verification.ZICAD: self._describe_zicad,
            verification.PROTECTED: self._describe_protected,
            verification.FOREST: self._describe_forest,
            verification.RESIDENTIAL: self._describe_residential,
            verification.SENSITIVE: self._describe_sensitive,
            verification.OBSTACLES: self._describe_obstacles,
            verification.CENTIPEDE: self._describe_centipede,
        }[result.check]
        text, details = method(result, report)
        if result.truncated:
            text = "⚠ " + text
        return text, details

    def _describe_sia(self, result, report):
        finding = result.finding
        if report.sia_cycle is None:
            return (
                self.tr(
                    "No UAS zones of the SIA imported on this computer: download them "
                    "(free), then import the file."
                ),
                [
                    (
                        self.tr("Page of the SIA to download them"),
                        sia_files.SIA_DOWNLOAD_URL,
                        "",
                    )
                ],
            )
        cycle = messages.day_text(report.sia_cycle)
        prefix = ""
        if report.sia_status == sia.OUTDATED:
            prefix = "⚠ " + self.tr("Outdated cycle.") + " "
        elif report.sia_status == sia.FUTURE:
            prefix = "⚠ " + self.tr("Cycle not in force yet.") + " "
        if finding.status == checks.UNKNOWN:
            return prefix + self.tr("Could not be read: {}").format(result.error), []
        if not finding.items:
            return (
                prefix
                + (
                    self.tr("No UAS zone meets the area (cycle of {}).")
                    if report.is_area
                    else self.tr("No UAS zone at the point (cycle of {}).")
                ).format(cycle),
                [],
            )
        details = []
        for zone in finding.items:
            label = restriction_label(zone["restriction"])
            if zone["restriction"] == checks.SIA_NO_RESTRICTION:
                label = self.tr("No restriction")
            text = messages.labelled(zone["name"], label)
            if zone["limits"]:
                text += f" ({zone['limits']})"
            tip = "\n".join(
                t for t in (zone["message"], zone["conditions"], zone["authority"]) if t
            )
            details.append((text, zone["authority_site"], tip))
        return (
            prefix
            + messages.counted(
                self.tr(
                    "{} zone[|s] meet[s|] the area (cycle of {}): read [its|their] "
                    "conditions."
                )
                if report.is_area
                else self.tr(
                    "{} zone[|s] at the point (cycle of {}): read "
                    "[its|their] conditions."
                ),
                len(finding.items),
                cycle,
            ),
            details,
        )

    def _describe_restrictions(self, result, report):
        finding = result.finding
        details = [
            (
                " – ".join(t for t in (item["limit"], item["remark"]) if t),
                "",
                item["remark"],
            )
            for item in finding.items
        ]
        if finding.status == checks.FORBIDDEN:
            if report.is_area:
                return (
                    self.tr(
                        "Flight prohibited in part of the area on the drone "
                        "restriction map."
                    ),
                    details,
                )
            return self.tr("Flight prohibited on the drone restriction map."), details
        if finding.status == checks.LIMITED:
            facts = finding.facts
            height = facts.get("max_height_m")
            if height is None:
                return self.tr("Restricted on the drone restriction map."), details
            text = self.tr("Maximum height {} m on the drone restriction map.").format(
                height
            )
            if facts.get("ceiling_m") is not None:
                # Near an aerodrome the height is counted from its reference
                # altitude (arrêté « espace »), not from the ground.
                text += " " + self.tr(
                    "Near an aerodrome, {:.0f} m above its reference altitude of "
                    "{:.0f} m: at most {:.0f} m of altitude, whatever the ground "
                    "(less above a ground higher than the aerodrome)."
                ).format(
                    facts["ceiling_height_m"],
                    facts["ceiling_reference_m"],
                    facts["ceiling_m"],
                )
            return text, details
        if report.is_area:
            return self.tr("Nothing in the area on the drone restriction map."), []
        return self.tr("Nothing at the point on the drone restriction map."), []

    def _describe_zicad(self, result, report):
        finding = result.finding
        if not finding.items:
            if report.is_area:
                return self.tr("The area meets no ZICAD."), []
            return self.tr("Not in a ZICAD."), []
        details = [
            (
                " – ".join(t for t in (zone["site"], zone["commune"]) if t),
                "",
                self.tr("{}; zone {}, in force since {}").format(
                    zone["ministry"], zone["area"], zone["since"]
                ),
            )
            for zone in finding.items
        ]
        return (
            self.tr(
                "The area meets a ZICAD: no photo, video or other data captured "
                "from the aircraft there without a derogation."
            )
            if report.is_area
            else self.tr(
                "In a ZICAD: no photo, video or other data captured from the "
                "aircraft without a derogation."
            ),
            details,
        )

    def _describe_protected(self, result, report):
        finding = result.finding
        details = []
        for area in finding.items:
            kind = QCoreApplication.translate(
                "Layers", catalog.BY_ID["protected_" + area["kind"]].title
            )
            details.append((f"{area['name']} ({kind})", area["url"], area["url"]))
        if finding.status == checks.UNKNOWN:
            return self.tr("Could not be read: {}").format(result.error), []
        if not details:
            text = (
                self.tr("The area meets none of the protected areas of the INPN.")
                if report.is_area
                else self.tr("In none of the protected areas of the INPN.")
            )
        else:
            text = messages.counted(
                self.tr(
                    "The area meets {} protected area[|s]: read [its|their] rules "
                    "([its|their] INPN page is linked)."
                )
                if report.is_area
                else self.tr(
                    "In {} protected area[|s]: read [its|their] rules ([its|their] "
                    "INPN page is linked)."
                ),
                len(details),
            )
        if result.error:
            text = (
                "⚠ "
                + text
                + " "
                + self.tr("Some could not be read: {}").format(result.error)
            )
        return text, details

    def _describe_forest(self, result, report):
        """The public forests met: State forests (domaniales) and others."""
        items = result.finding.items
        details = [
            (
                self.tr("{} (State forest)").format(f["name"])
                if f.get("state")
                else self.tr("{} (other public forest)").format(f["name"]),
                "",
                f.get("code", ""),
            )
            for f in items
        ]
        if not details:
            text = (
                self.tr("The area meets no public forest managed by the ONF.")
                if report.is_area
                else self.tr("In no public forest managed by the ONF.")
            )
        else:
            text = messages.counted(
                self.tr(
                    "The area meets {} public forest[|s] managed by the ONF: "
                    "pictures for broadcast or commercial use need its agreement."
                )
                if report.is_area
                else self.tr(
                    "In {} public forest[|s] managed by the ONF: pictures for "
                    "broadcast or commercial use need its agreement."
                ),
                len(details),
            )
        return text, details

    def _describe_residential(self, result, report):
        facts = result.finding.facts
        if report.is_area:
            return self._describe_residential_area(result.finding)
        if "beyond_m" in facts:
            return (
                self.tr("No residential area within {} m.").format(facts["beyond_m"]),
                [],
            )
        name = facts.get("name") or ""
        details = [(name, "", "")] if name else []
        if result.finding.status == checks.LIMITED:
            return (
                self.tr(
                    "Residential area at {} m: less than the {} m of the A3 "
                    "subcategory."
                ).format(facts["distance_m"], checks.A3_DISTANCE_M),
                details,
            )
        return (
            self.tr("Nearest residential area at {} m.").format(facts["distance_m"]),
            details,
        )

    def _describe_residential_area(self, finding):
        facts = finding.facts
        if "beyond_m" in facts:
            return (
                self.tr("No residential area within {} m of the area.").format(
                    facts["beyond_m"]
                ),
                [],
            )
        name = facts.get("name") or ""
        details = [(name, "", "")] if name else []
        if facts["distance_m"] == 0:
            return (
                self.tr(
                    "A residential area is in the area: keep {} m from it in the "
                    "A3 subcategory."
                ).format(checks.A3_DISTANCE_M),
                details,
            )
        if finding.status == checks.LIMITED:
            return (
                self.tr(
                    "Residential area at {} m from the area: less than the {} m of "
                    "the A3 subcategory."
                ).format(facts["distance_m"], checks.A3_DISTANCE_M),
                details,
            )
        return (
            self.tr("Nearest residential area at {} m from the area.").format(
                facts["distance_m"]
            ),
            details,
        )

    def _describe_sensitive(self, result, report):
        items = result.finding.items
        if not items:
            return (
                (
                    self.tr("No activity or interest area within {} m of the area.")
                    if report.is_area
                    else self.tr("No activity or interest area within {} m.")
                ).format(checks.NEARBY_M),
                [],
            )
        count = result.finding.facts.get("count", len(items))
        details = [
            (self.tr("{}: {} m").format(item["label"], item["distance_m"]), "", "")
            for item in items
        ]
        return (
            messages.counted(
                self.tr("{} activity or interest area[|s] within {} m of the area.")
                if report.is_area
                else self.tr("{} activity or interest area[|s] within {} m."),
                count,
                checks.NEARBY_M,
            )
            + (
                " " + self.tr("The nearest {} are listed.").format(len(items))
                if count > len(items)
                else ""
            ),
            details,
        )

    def _describe_obstacles(self, result, report):
        items = result.finding.items
        if not items:
            return (
                (
                    self.tr(
                        "No power line or point structure within {} m of the area "
                        "in the BD TOPO."
                    )
                    if report.is_area
                    else self.tr(
                        "No power line or point structure within {} m in the BD TOPO."
                    )
                ).format(checks.NEARBY_M),
                [],
            )
        details = []
        for item in items:
            if item["kind"] == "power_line":
                label = self.tr("Power line")
                if item["label"] and item["label"] != "power_line":
                    label += f" {item['label']}"
            else:
                label = item["label"] or self.tr("Structure")
            text = self.tr("{}: {} m").format(label, item["distance_m"])
            if item.get("height_m"):
                text += " " + self.tr("(height {} m)").format(item["height_m"])
            details.append((text, "", ""))
        return (
            messages.counted(
                self.tr("{} obstacle[|s] within {} m of the area (nearest listed).")
                if report.is_area
                else self.tr("{} obstacle[|s] within {} m (nearest listed)."),
                result.finding.facts.get("count", len(items)),
                checks.NEARBY_M,
            ),
            details,
        )

    def _describe_centipede(self, result, report):
        finding = result.finding
        if finding.facts.get("none_active"):
            return self.tr("No active Centipède base found."), []
        base = finding.items[0]
        text = (
            self.tr("Nearest active base to the centre of the area: {}, at {:.1f} km.")
            if report.is_area
            else self.tr("Nearest active base: {}, at {:.1f} km.")
        ).format(base["mount_point"], messages.number(base["distance_km"]))
        if finding.status == checks.NOTE:
            text += " " + self.tr("Far: the RTK precision drops with the distance.")
        details = []
        if base.get("horizontal_gap_m") is not None:
            details.append(
                (
                    self.tr(
                        "Position control: {} m horizontally, {} m in height"
                    ).format(
                        _gap(base["horizontal_gap_m"]), _gap(base.get("height_gap_m"))
                    ),
                    "",
                    self.tr(
                        "Gap between the declared position of the base and the "
                        "position it broadcasts"
                    ),
                )
            )
        if result.error:
            details.append(
                (self.tr("Position control not read: {}").format(result.error), "", "")
            )
        return text, details

    def _sun(self, report) -> str:
        times = report.sun

        def local(moment):
            return moment.astimezone().strftime("%H:%M") if moment else "–"

        if times.sunrise is None or times.sunset is None:
            return self.tr("No sunrise or sunset that day at the point.")
        return self.tr(
            "Sunrise {}, sunset {}; civil twilight from {} to {} (time of this "
            "computer)."
        ).format(
            local(times.sunrise),
            local(times.sunset),
            local(times.dawn),
            local(times.dusk),
        )

    def describe_procedure(self, procedure) -> tuple[str, str, list]:
        """``(title, text, details)`` of a procedure (core/procedures.py)."""
        facts = procedure.facts
        link = procedure.link
        code = procedure.code
        if code == procedures.ZICAD:
            return (
                self.tr("ZICAD derogation"),
                self.tr(
                    "Capturing photos, videos or other data from the aircraft is "
                    "forbidden in a ZICAD without a derogation, asked at least two "
                    "months before (Haut fonctionnaire de défense)."
                ),
                [(site, "", "") for site in facts.get("sites", [])]
                + [(self.tr("Ask for the derogation"), link, link)],
            )
        if code == procedures.PARK_CORE:
            return (
                self.tr("Core of a national park"),
                self.tr(
                    "{}: the decree of the park usually forbids motorised "
                    "overflight of its core below 1,000 m without an individual "
                    "authorisation of its director. Ask the park well in advance "
                    "(up to two months for the Écrins)."
                ).format(facts.get("name", "")),
                [(self.tr("Page of the park (INPN)"), link, link)] if link else [],
            )
        if code == procedures.PROTECTED:
            kind = facts.get("kind", "")
            source = catalog.BY_ID.get("protected_" + kind)
            label = QCoreApplication.translate("Layers", source.title) if source else ""
            return (
                self.tr("Rules of a protected area"),
                self.tr(
                    "{} ({}): read its decree or order (INPN page, or its manager) "
                    "before flying."
                ).format(facts.get("name", ""), label),
                [(self.tr("INPN page"), link, link)] if link else [],
            )
        if code == procedures.SIA_ZONE:
            restriction = restriction_label(facts.get("restriction", ""))
            details = [
                (text, "", "")
                for text in (facts.get("message"), facts.get("conditions"))
                if text
            ]
            if link:
                details.append((self.tr("Site of the authority"), link, link))
            return (
                self.tr("UAS zone {}").format(facts.get("name", "")),
                self.tr("{}. Authority: {}.").format(
                    restriction, facts.get("authority") or "?"
                ),
                details,
            )
        if code == procedures.OPEN_FORBIDDEN:
            return (
                self.tr("Outside the open category"),
                self.tr(
                    "Flight prohibited here in the open category (restriction "
                    "map): only possible in the specific category, with a "
                    "declaration or an authorisation of the DGAC."
                )
                + " "
                + self.tr(
                    "If the prohibition comes from the military very low "
                    "altitude network (RTBA), it applies only during its hours "
                    "of activity, published the day before (AZBA maps of the "
                    "SIA, or 0800 24 54 66)."
                ),
                [(self.tr("Specific category"), link, link)],
            )
        if code == procedures.AGGLOMERATION:
            return (
                self.tr("Agglomeration"),
                self.tr(
                    "In an agglomeration, or less than 50 m from it, the open "
                    "category allows only a flight for a professional activity, "
                    "declared to the prefect: from {} to {} working days before "
                    "the first day of the flights (Sundays and public holidays "
                    "not counted), with the CERFA 15476 form (on AlphaTango in "
                    "the specific category). The prefect may forbid it or set "
                    "conditions. For leisure, never in public space there."
                ).format(facts.get("days_min"), facts.get("days_max")),
                [
                    (
                        self.tr("Declaration in a populated area (CERFA 15476)"),
                        link,
                        link,
                    )
                ],
            )
        if code == procedures.MILITARY_NOTICE:
            text = self.tr(
                "A drone of more than {} g is notified beforehand to the armed "
                "forces on AlphaTango: at the earliest {} days before the "
                "flight at {}:00, at the latest on its day at {}:00 (Paris "
                "time), {} hours at most per notification. The areas are "
                "active Monday to Friday; the other restrictions still apply."
            ).format(
                facts.get("mass_g"),
                facts.get("days"),
                facts.get("hour"),
                facts.get("hour"),
                facts.get("hours"),
            )
            if facts.get("forbidden"):
                text += " " + self.tr(
                    "This notification does not lift a prohibition of the "
                    "restriction map: it comes on top of what the specific "
                    "category requires there."
                )
            return (
                self.tr("Military low flying area"),
                text,
                [(self.tr("AlphaTango"), link, link)],
            )
        if code == procedures.A3_DISTANCE:
            return (
                self.tr("Distance to residential areas"),
                self._a3_text(facts),
                [(self.tr("Open category"), link, link)],
            )
        if code == procedures.NIGHT:
            return (
                self.tr("Night"),
                self.tr(
                    "Flying at night is forbidden in the open category; a "
                    "derogation of the prefect is asked at least {} days before. "
                    "The times of the sun are in the Sun card."
                ).format(facts.get("days")),
                [(self.tr("Open category sheet (DGAC)"), link, link)],
            )
        if code == procedures.ALPHATANGO:
            return (
                self.tr("AlphaTango"),
                self.tr(
                    "The operator registers from {} g, or with a camera; a drone of "
                    "{} g or more is registered there too, with an electronic "
                    "signalling device. Choose the drone to check its card."
                ).format(facts.get("operator_g"), facts.get("aircraft_g")),
                [(self.tr("AlphaTango"), link, link)],
            )
        if code == procedures.PUBLIC_FOREST:
            name = facts.get("name", "")
            return (
                self.tr("Public forest"),
                self.tr(
                    "{}: taking pictures for broadcast or commercial use (or any "
                    "communication) needs the written agreement of the ONF, "
                    "obtained before any other request (prefecture...), asked at "
                    "least {} days before. Private pictures without broadcast "
                    "are exempt. Ask the ONF agency of the forest; local rules "
                    "may forbid take-off or flight (reserves, Natura 2000)."
                ).format(name, facts.get("days")),
                [
                    (
                        self.tr("Online procedure (forests of eastern Île-de-France)"),
                        link,
                        link,
                    )
                ],
            )
        if code == procedures.PREFECTURE:
            departments = facts.get("departments") or []
            text = self.tr(
                "Read the orders of the prefect before flying (collection of "
                "administrative acts, site of the prefecture): some departments "
                "make take-off and flight in natural areas subject to "
                "authorisation, and temporary bans are taken (prisons, events). "
                "No dataset holds them."
            )
            if departments:
                named = (
                    self.tr("Department: {}.")
                    if len(departments) == 1
                    else self.tr("Departments: {}.")
                )
                text += " " + named.format(", ".join(departments))
            return (
                self.tr("Orders of the prefect"),
                text,
                [
                    (self.tr("The prefectures"), link, link),
                    (
                        self.tr("Example: order of the Ariège of 28 July 2026"),
                        procedures.ARIEGE_ORDER,
                        procedures.ARIEGE_ORDER,
                    ),
                ],
            )
        if code == procedures.GATHERINGS:
            return (
                self.tr("Gatherings of people"),
                self.tr(
                    "Never fly over a gathering of people in the open category "
                    "(markets, events, busy beaches or streets…): no data shows "
                    "them."
                ),
                [(self.tr("Open category"), link, link)],
            )
        if code == procedures.PRIVATE_PROPERTY:
            return (
                self.tr("Private property"),
                self.tr(
                    "Flying over a property is allowed if it does not hinder its "
                    "owner (code des transports, L. 6211-3): ask the agreement of "
                    "the owner to take off from it or to fly low over it, and "
                    "respect privacy and the right to one's image."
                ),
                [(self.tr("Notice of a prefecture"), link, link)],
            )
        if code == procedures.NOT_OPEN:
            return (
                self.tr("Class {}").format(facts.get("class_mark")),
                self.tr(
                    "A drone for the standard scenarios of the specific category, "
                    "not for the open category."
                ),
                [(self.tr("Specific category"), link, link)],
            )
        name = facts.get("name", "")
        texts = {
            procedures.OPERATOR: self.tr(
                "{}: no operator registration number on its card. Register as "
                "operator on AlphaTango."
            ),
            procedures.REGISTRATION: self.tr(
                "{}: no AlphaTango registration on its card (800 g or more, or "
                "electronic signalling)."
            ),
            procedures.SIGNALLING: self.tr(
                "{}: declared without electronic signalling device, required from "
                "800 g."
            ),
        }
        return (
            self.tr("AlphaTango"),
            texts.get(code, "{}").format(name),
            [(self.tr("AlphaTango"), link, link)],
        )

    def _a3_text(self, facts) -> str:
        subcategory = facts.get("subcategory")
        if (
            subcategory == procedures.SUBCATEGORY_A1
            and facts.get("class_mark") == drone_rules.NO_CLASS
        ):
            return self.tr(
                "Closer than 150 m: with this drone without a class mark, under "
                "250 g, the A1 subcategory: never over gatherings of people; "
                "overflight of people tolerated."
            )
        if subcategory == procedures.SUBCATEGORY_A1:
            return self.tr(
                "Closer than 150 m: with this {} drone, the A1 subcategory: never "
                "over gatherings of people; overflight of people tolerated in C0, "
                "accidental only in C1."
            ).format(facts.get("class_mark"))
        if subcategory == procedures.SUBCATEGORY_A2:
            return self.tr(
                "Closer than 150 m: with this C2 drone and the A2 certificate, the "
                "A2 subcategory: never over uninvolved people, at least {} m from "
                "them ({} m in low speed mode)."
            ).format(facts.get("a2_m"), facts.get("a2_low_speed_m"))
        if subcategory == procedures.SUBCATEGORY_A3:
            return self.tr(
                "This drone flies in the A3 subcategory only: 150 m from "
                "residential, commercial, industrial or recreational areas. "
                "Closer, the specific category."
            )
        return self.tr(
            "Closer than 150 m: not in the A3 subcategory. Choose the drone to see "
            "which subcategory its class allows."
        )

    def shutdown(self) -> None:
        """The plugin is unloaded: cancel a check still running; the
        page's own picker leaves the map (a shared one is shut down by the
        Mission tab)."""
        self._closed = True
        for task in list(_RUNNING):
            task.cancel()
        if self._own_picker:
            self.picker.shutdown()
