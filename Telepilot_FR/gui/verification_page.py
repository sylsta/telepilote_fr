# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Verification* page of the panel: what the data say at a take-off
point.

Layout (narrow panel)::

    What the data say at the point. "Nothing found" never means that the
    flight is allowed: the regulations and the decision stay with you.
    Day [21/12/2026]          [          Check          ]
    ⛔ 1 · ⚠ 2 · ℹ 3 · ○ 2                                   (summary)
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
* the point is the take-off point of the Point page (gui/point_picker.py,
  shared with the wind); used alone (tests), the page makes its own.
"""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import date, datetime

from qgis.core import QgsApplication, QgsBlockingNetworkRequest, QgsTask
from qgis.PyQt.QtCore import QCoreApplication, QDate, Qt, QUrl
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.PyQt.QtWidgets import (
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import checks, sia, verification
from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.gui import sia_files, style
from Telepilot_FR.gui.layer_styles import restriction_label
from Telepilot_FR.gui.point_picker import PointPicker
from Telepilot_FR.toolbelt.compat import qenum

#: Mark of each status in the first column: no tick for "nothing found",
#: which must not read as "allowed".
MARKS = {
    checks.FORBIDDEN: "⛔",
    checks.LIMITED: "⚠",
    checks.UNKNOWN: "?",
    checks.NOTE: "ℹ",
    checks.CLEAR: "○",
}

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

    def __init__(self, check, status, mark, title, summary, details, source, colour):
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
            label.setToolTip(tip or text)
            layout.addWidget(label)
            self.detail_labels.append(label)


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
    """Run :func:`Telepilot_FR.core.verification.run` in the background.

    :param on_done: ``on_done(report, error)`` in the main thread.
    """

    def __init__(self, lon, lat, day, sia_folder, on_done, fetch=None):
        super().__init__(
            QCoreApplication.translate(
                "VerificationPage", "Télépilote FR: checks at the take-off point"
            )
        )
        self._args = (lon, lat, day, sia_folder)
        self._on_done = on_done
        self._fetch = fetch or json_get
        self.report = None
        self.error = ""

    def run(self) -> bool:
        lon, lat, day, folder = self._args
        steps = len(verification.ORDER)
        done = []

        def progress(_check):
            done.append(_check)
            self.setProgress(100.0 * len(done) / steps)

        try:
            self.report = verification.run(
                lon, lat, self._fetch, folder, day, progress=progress
            )
        except Exception as exc:  # noqa: BLE001 - reported, never raised
            self.error = str(exc)
            return False
        return True

    def finished(self, result: bool) -> None:  # noqa: ARG002 - QgsTask API
        self._on_done(self.report, self.error)


#: Tasks running (see :func:`task_runner`).
_RUNNING: list[VerificationTask] = []


def task_runner(lon, lat, day, sia_folder, on_done) -> None:
    """Start a :class:`VerificationTask` in QGIS's task manager."""
    task = VerificationTask(lon, lat, day, sia_folder, on_done)
    # Keep the Python wrapper alive until the task ends (the task manager
    # owns the C++ object only).
    _RUNNING.append(task)
    task.taskCompleted.connect(lambda: _RUNNING.remove(task))
    task.taskTerminated.connect(lambda: _RUNNING.remove(task))
    QgsApplication.taskManager().addTask(task)


class VerificationPage(QWidget):
    """Checks of the data at a take-off point."""

    def __init__(
        self,
        parent=None,
        project=None,
        canvas=None,
        runner: Callable | None = None,
        picker: PointPicker | None = None,
    ):
        """
        :param canvas: the map canvas (its centre is the default point).
        :param runner: ``runner(lon, lat, day, sia_folder, on_done)``
            (:func:`task_runner`; the tests give a synchronous one).
        :param picker: the shared :class:`PointPicker` of the Point page;
            None: the page makes and shows its own.
        """
        super().__init__(parent)
        self._project = project
        self._runner = runner or task_runner
        self._own_picker = picker is None
        self.picker = picker or PointPicker(self, project, canvas)
        self._busy = False
        self._closed = False
        self.report: verification.Report | None = None
        self._build_ui()
        self.refresh_state()

    def point(self) -> tuple[float, float] | None:
        return self.picker.point()

    def set_point(self, lon: float, lat: float) -> None:
        self.picker.set_point(lon, lat)

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.caveat_label = style.help_label(
            self.tr(
                'What the data say at the point. "Nothing found" never means '
                "that the flight is allowed: the regulations in force and the "
                "decision stay with the remote pilot."
            )
        )
        self.day_edit = QDateEdit(QDate.currentDate())
        self.day_edit.setCalendarPopup(True)
        self.day_edit.setToolTip(
            self.tr("Day of the flight: sun times and cycle of the UAS zones")
        )
        self.check_button = QPushButton(self.tr("Check"))
        self.check_button.setToolTip(
            self.tr(
                "Ask the services about the point (about fifteen requests, in "
                "the background)"
            )
        )
        day_row = QHBoxLayout()
        day_row.addWidget(QLabel(self.tr("Day")))
        day_row.addWidget(self.day_edit)
        day_row.addWidget(self.check_button, 1)

        self.summary_label = QLabel()
        self.summary_label.setToolTip(
            self.tr(
                "⛔ forbidden by the data · ⚠ a constraint applies · ? could not "
                "be read · ℹ something to read · ○ nothing found"
            )
        )
        self.summary_label.setVisible(False)
        # The cards, stacked in a scroll area as wide as the panel: their
        # text wraps instead of being cut.
        self.cards: list[CheckCard] = []
        holder = QWidget()
        self.cards_layout = QVBoxLayout(holder)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(4)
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
        layout.addLayout(day_row)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.cards_area, 1)
        layout.addWidget(self.status_label)

        self.check_button.clicked.connect(lambda: self.check())
        self.picker.failed.connect(self.status_label.setText)

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self.refresh_state()

    def refresh_state(self) -> None:
        for widget in (self.check_button, self.day_edit):
            widget.setEnabled(not self._busy)
        if self._own_picker:
            self.picker.set_enabled(not self._busy)
        if self.report is None and not self._busy:
            self.status_label.setText(
                self.tr("Choose the take-off point and the day, then click Check.")
            )

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------
    def day(self) -> date:
        value = self.day_edit.date()
        return date(value.year(), value.month(), value.day())

    def check(self) -> bool:
        """Run the checks at the point (in the background).

        :return: False if nothing was started (busy, no point).
        """
        if self._busy:
            return False
        if self.point() is None and not self.picker.use_map_centre():
            self.status_label.setText(self.tr("Choose a point first."))
            return False
        self._busy = True
        self.refresh_state()
        self.status_label.setText(self.tr("Asking the services…"))
        lon, lat = self.point()
        self._runner(lon, lat, self.day(), sia_files.sia_folder(), self._received)
        return True

    def _received(self, report, error: str) -> None:
        if self._closed:
            return  # the plugin was unloaded meanwhile
        self._busy = False
        self.refresh_state()
        if report is None:
            self.clear_cards()
            self.status_label.setText(
                self.tr("The checks failed: {}.").format(error or self.tr("no answer"))
            )
            return
        self.show_report(report)

    def clear_cards(self) -> None:
        for card in self.cards:
            self.cards_layout.removeWidget(card)
            card.deleteLater()
        self.cards = []
        self.summary_label.setVisible(False)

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
                "☀" if sun else MARKS[status],
                self.title(result.check),
                text,
                details,
                self.source_text(result),
                None if sun else self._colour(status),
            )
            # Before the stretch that keeps the cards at the top.
            self.cards_layout.insertWidget(len(self.cards), card)
            self.cards.append(card)
        statuses = [r.finding.status for r in results if r.check != verification.SUN]
        counts = [
            f"{MARKS[status]} {statuses.count(status)}"
            for status in CARD_ORDER
            if status in statuses
        ]
        self.summary_label.setText(" · ".join(counts))
        self.summary_label.setVisible(bool(counts))
        self.status_label.setText(
            self.tr(
                "Checked at {}, with the data of the services at that time. "
                "Hover a card for its source."
            ).format(datetime.now().strftime("%H:%M"))
        )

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
                return self.tr("UAS zones of the SIA imported on the Layers page")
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
            text += "\n" + self.tr(
                "Too many objects around the point: some may be missing."
            )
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
                    "No UAS zones of the SIA imported: import them on the Layers page."
                ),
                [],
            )
        cycle = report.sia_cycle.isoformat()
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
                + self.tr("No UAS zone at the point (cycle of {}).").format(cycle),
                [],
            )
        details = []
        for zone in finding.items:
            label = restriction_label(zone["restriction"])
            if zone["restriction"] == checks.SIA_NO_RESTRICTION:
                label = self.tr("No restriction")
            text = f"{zone['name']}: {label}"
            if zone["limits"]:
                text += f" ({zone['limits']})"
            tip = "\n".join(
                t for t in (zone["message"], zone["conditions"], zone["authority"]) if t
            )
            details.append((text, zone["authority_site"], tip))
        return (
            prefix
            + self.tr(
                "{} zone(s) at the point (cycle of {}): read their conditions."
            ).format(len(finding.items), cycle),
            details,
        )

    def _describe_restrictions(self, result, _report):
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
            return self.tr("Flight prohibited on the drone restriction map."), details
        if finding.status == checks.LIMITED:
            height = finding.facts.get("max_height_m")
            if height is not None:
                return (
                    self.tr("Maximum height {} m on the drone restriction map.").format(
                        height
                    ),
                    details,
                )
            return self.tr("Restricted on the drone restriction map."), details
        return self.tr("Nothing at the point on the drone restriction map."), []

    def _describe_zicad(self, result, _report):
        finding = result.finding
        if not finding.items:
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
                "In a ZICAD: no photo, video or other data captured from the "
                "aircraft without a derogation."
            ),
            details,
        )

    def _describe_protected(self, result, _report):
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
            text = self.tr("In none of the protected areas of the INPN.")
        else:
            text = self.tr(
                "In {} protected area(s): read their rules (their INPN page is linked)."
            ).format(len(details))
        if result.error:
            text = (
                "⚠ "
                + text
                + " "
                + self.tr("Some could not be read: {}").format(result.error)
            )
        return text, details

    def _describe_residential(self, result, _report):
        facts = result.finding.facts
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

    def _describe_sensitive(self, result, _report):
        items = result.finding.items
        if not items:
            return (
                self.tr("No activity or interest area within {} m.").format(
                    checks.NEARBY_M
                ),
                [],
            )
        details = [
            (self.tr("{}: {} m").format(item["label"], item["distance_m"]), "", "")
            for item in items
        ]
        return (
            self.tr("{} activity or interest area(s) within {} m.").format(
                len(items), checks.NEARBY_M
            ),
            details,
        )

    def _describe_obstacles(self, result, _report):
        items = result.finding.items
        if not items:
            return (
                self.tr(
                    "No power line or point structure within {} m in the BD TOPO."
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
            self.tr("{} obstacle(s) within {} m (nearest listed).").format(
                len(items), checks.NEARBY_M
            ),
            details,
        )

    def _describe_centipede(self, result, _report):
        finding = result.finding
        if finding.facts.get("none_active"):
            return self.tr("No active Centipède base found."), []
        base = finding.items[0]
        text = self.tr("Nearest active base: {}, at {:.1f} km.").format(
            base["mount_point"], base["distance_km"]
        )
        if finding.status == checks.NOTE:
            text += " " + self.tr("Far: the RTK precision drops with the distance.")
        details = []
        if base.get("horizontal_gap_m") is not None:
            details.append(
                (
                    self.tr(
                        "Position control: {} m horizontally, {} m in height"
                    ).format(base["horizontal_gap_m"], base.get("height_gap_m")),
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

    def shutdown(self) -> None:
        """The plugin is unloaded: cancel a check still running; the
        page's own picker leaves the map (a shared one is shut down by the
        Point page)."""
        self._closed = True
        for task in list(_RUNNING):
            task.cancel()
        if self._own_picker:
            self.picker.shutdown()
