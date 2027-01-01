# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Mission* page of the panel: the place of the mission, checked,
with its weather, taken offline or downloaded.

Layout (narrow panel)::

    Mission [2026-12-23 – Vignes – Mavic 3E ▾] [Save] [⋯]
    Place [Drawn rectangle ▾] [Draw]                       outlined on
    Day   [21/12/2026]  Category [A3 ▾]                    the map
    Drone [Mavic 3E ▾]  Pilot    [Sylvain Théry ▾]
    [Prepare in FlyPath |▾]            actions of other plugins, if any
    ┌ Checks ┬ Field ┬ Profile ┬ Weather ┐
    │ (gui/verification_page.py, gui/wind_page.py,         │
    │  gui/profile_page.py or gui/field_page.py)           │
    └──────────────────────────────────────────────────────┘

The missions saved are at the top (gui/mission_bar.py, core/mission.py): one
of them, or a new one, fills the choices below.

The place is chosen once (gui/area_picker.py: drawn rectangle,
map view, FlyPath mission, flight zone or take-off point), and outlined on
the map while the page is shown; so are the day, the category, the drone and
the pilot of the flight (gui/mission_header.py). The sections below use them:

* **Checks**: what the data say over the area or at the point
  (gui/verification_page.py), and the procedures to plan, without margin;
* **Weather**: the forecast and the maps at the point, at the take-off point
  of the flight zone, or else at the centre of the area (gui/wind_page.py);
* **Profile**: the ground, the buildings and trees and the drone along the
  flight path of the FlyPath mission (gui/profile_page.py); it reads the
  mission itself, not the area;
* **Field** (gui/field_page.py), one of two pages: the visible layers of the
  project taken offline (gui/offline_page.py), with a margin around the
  area, which the outline includes while this page is shown; and the
  elevation models, point clouds and BD TOPO of the area to keep and process
  (gui/download_page.py), without margin.

This last section takes a square around a point. Each section keeps its own
button, because each asks other services: nothing is asked when the place
changes.
"""

from __future__ import annotations

import html
from datetime import date

from qgis.core import QgsCoordinateReferenceSystem, QgsRectangle
from qgis.PyQt.QtCore import QDate, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from Telepilot_FR.core import offline, profile, verification, zone_plan
from Telepilot_FR.core.flight import Flight, from_mission
from Telepilot_FR.core.mission import (
    AREA,
    FROM_FLYPATH,
    LINE,
    POINT,
    ZONE,
    Mission,
    Place,
    default_name,
    procedure_steps,
)
from Telepilot_FR.core.mission_actions import MissionContext
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.area_picker import AreaPicker, PlacePoint
from Telepilot_FR.gui.download_page import DownloadPage
from Telepilot_FR.gui.exclusion_dialog import sheet_part as exclusion_sheet_part
from Telepilot_FR.gui.field_page import FieldPage
from Telepilot_FR.gui.first_steps import SetupReminder
from Telepilot_FR.gui.mission_actions_row import MissionActionsRow
from Telepilot_FR.gui.mission_bar import Choices, MissionBar, short_place
from Telepilot_FR.gui.mission_header import MissionHeader
from Telepilot_FR.gui.mission_summary import MissionSummary
from Telepilot_FR.gui.obstacle_block import ObstacleBlock
from Telepilot_FR.gui.offline_page import OfflinePage
from Telepilot_FR.gui.profile_page import ProfilePage
from Telepilot_FR.gui.verification_page import VerificationPage
from Telepilot_FR.gui.wind_page import WindPage
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum


class ZonePage(QWidget):
    """The place and the team of the mission, with the Checks, Field,
    Profile and Field sections."""

    #: "Procedures…" clicked: the flight zone of the place.
    proceduresRequested = pyqtSignal(object)  # noqa: N815 - Qt naming
    #: Open the third-party exclusion of this flight zone.
    exclusionRequested = pyqtSignal(object)  # noqa: N815 - Qt naming

    def __init__(
        self,
        parent=None,
        project=None,
        canvas=None,
        task_manager=None,
        runner=None,
        profile_runner=None,
        fetch=None,
        settings_opener=None,
        drones=None,
        pilots=None,
        flights=None,
        obstacle_runner=None,
    ):
        """
        :param task_manager: where the downloads run (QGIS's task manager
            by default; False: not started, the tests run them).
        :param runner: runner of the checks (VerificationPage; tests).
        :param profile_runner: runner of the profile (ProfilePage; tests).
        :param fetch: fetch of the forecast (WindPage; tests).
        :param settings_opener: opens the settings page (WindPage).
        :param drones: the drones offered (MissionHeader; tests).
        :param pilots: the pilots offered (MissionHeader; tests).
        :param flights: the flights logged (MissionBar; tests).
        :param obstacle_runner: runner of the tallest obstacle (tests).
        """
        super().__init__(parent)
        self.picker = AreaPicker(
            canvas=canvas,
            project=project,
            margin_m=offline.DEFAULT_MARGIN_M,
            tooltip=self.tr(
                "Place of the mission. Drawn rectangle: drag it on the map "
                "(Draw). Map view: the whole map window, often much larger "
                "than the flight area. FlyPath mission: the mission shown by "
                "FlyPath. Flight zone: a zone of the Flight zones tab, its "
                "polygon for the checks. Point: a take-off point. Taken offline "
                "with a margin of {} m around it."
            ).format(offline.DEFAULT_MARGIN_M),
            parent=self,
            label=self.tr("Place"),
        )
        self.header = MissionHeader(self, drones=drones, pilots=pilots)
        self.offline = OfflinePage(
            project=project,
            canvas=canvas,
            task_manager=task_manager,
            picker=self.picker,
        )
        self.data = DownloadPage(
            project=project,
            canvas=canvas,
            task_manager=task_manager,
            picker=self.picker,
        )
        self.checks = VerificationPage(
            project=project,
            canvas=canvas,
            runner=runner,
            area_picker=self.picker,
            header=self.header,
        )
        self.field = FieldPage(self.offline, self.data)
        # The profile knows the flight zone of the area (its height limit,
        # its outline) and the drone restrictions found by the checks; the
        # PDF sheet of the checks shows the profile computed, and the
        # perimeter free of uninvolved persons of the zone.
        self.profile = ProfilePage(
            project=project,
            runner=profile_runner,
            zone=lambda: self.picker.zone(),
            restriction_height=lambda: self._restriction_height(),
            restriction_ceiling=lambda: self._restriction_ceiling(),
        )
        # The tallest object of the area, above the profile of the path: it
        # needs no flight path.
        self.obstacles = ObstacleBlock(
            self._obstacle_place,
            project=project,
            canvas=canvas,
            runner=obstacle_runner,
        )
        self.profile_section = QWidget()
        section = QVBoxLayout(self.profile_section)
        section.setContentsMargins(0, 0, 0, 0)
        section.addWidget(self.obstacles)
        section.addWidget(self.profile, 1)
        self.checks.extra_parts = lambda: [
            self.obstacles.sheet_part(),
            self.profile.sheet_part(),
            exclusion_sheet_part(self.picker.zone()),
        ]
        self.wind = WindPage(
            project=project,
            canvas=canvas,
            fetch=fetch,
            picker=PlacePoint(self.picker),
            settings_opener=settings_opener,
            day=self.header.day,
        )
        self.header.dayChanged.connect(lambda: self.wind.day_changed())
        self.sections = QTabWidget()
        for page, title, tooltip in (
            (
                self.checks,
                self.tr("Checks"),
                self.tr("What the data say at the place, and the procedures to plan"),
            ),
            (
                self.field,
                self.tr("Field"),
                self.tr("Layers for the field without network, data to keep"),
            ),
            (
                style.scrolled(self.profile_section),
                self.tr("Profile"),
                self.tr(
                    "Ground, buildings and trees, and the drone along the flight "
                    "path of the FlyPath mission"
                ),
            ),
            (
                self.wind,
                self.tr("Weather"),
                self.tr("Forecast hour by hour, and weather maps"),
            ),
        ):
            index = self.sections.addTab(page, title)
            self.sections.setTabIcon(index, style.section_icon(self.SECTIONS[index]))
            self.sections.setTabToolTip(index, tooltip)
        self._folded = False  # the choices (set_folded)
        # The procedures of the flight zone, for the day of the mission.
        self.procedures_label = style.WrappedHelpLabel("")
        self.procedures_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.procedures_label.linkActivated.connect(
            lambda *_: self.proceduresRequested.emit(self.picker.zone())
        )
        self.procedures_label.hide()
        # The third-party exclusion of the zone, and where this flight
        # differs from the one it was computed for.
        self.exclusion_label = style.WrappedHelpLabel("")
        self.exclusion_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.exclusion_label.linkActivated.connect(self._exclusion_link)
        self.exclusion_label.hide()
        self.actions_row = MissionActionsRow(self.mission_context)
        self.missions = MissionBar(
            self.choices,
            self.apply_mission,
            self,
            flights=flights,
            point_at=self.point_at,
        )
        layout = QVBoxLayout(self)
        self.intro_label = style.intro_label(
            self.tr(
                "Prepare a flight: choose the place, day, drone and pilot, then check. "
                "Save it if needed."
            )
        )
        layout.addWidget(self.intro_label)
        # A drone or a pilot still to register (filled by the plugin).
        self.reminder = SetupReminder()
        layout.addWidget(self.reminder)
        layout.addWidget(self.missions)
        # The choices, or their summary when they are folded.
        self.summary = MissionSummary()
        self.summary.hide()
        layout.addWidget(self.summary)
        self.choices_box = QWidget()
        choices = QVBoxLayout(self.choices_box)
        choices.setContentsMargins(0, 0, 0, 0)
        choices.addWidget(self.picker)
        choices.addWidget(self.header)
        choices.addWidget(self.procedures_label)
        choices.addWidget(self.exclusion_label)
        layout.addWidget(self.choices_box)
        layout.addWidget(self.actions_row)
        layout.addWidget(self.sections, 1)
        self.sections.currentChanged.connect(lambda *_: self._section_changed())
        self.field.currentChanged.connect(lambda: self._section_changed())
        # Another flight zone: its day planned and its category.
        self.picker.changed.connect(lambda: self._place_changed())
        # Its name typed in FlyPath is part of what a mission keeps.
        self.picker.nameChanged.connect(lambda *_: self._choices_changed())
        self.header.changed.connect(lambda: self._choices_changed())
        # The flight of a mission saved can be noted without new checks.
        self.checks.can_log = lambda: self.missions.current is not None
        self.missions.opened.connect(lambda: self.checks.reset())
        # Nor the profile computed for the mission left.
        self.missions.opened.connect(lambda: self.profile.reset())
        # A new mission is for today: not the day of the one just closed. A
        # copy keeps its choices.
        self.missions.started.connect(
            lambda: self.header.day_edit.setDate(QDate.currentDate())
        )
        self.missions.missionsListed.connect(lambda: self.checks.update_log_button())
        self.checks.checksDone.connect(
            lambda report: self.missions.record_checks(
                report.worst(), report.day.isoformat()
            )
        )
        self.checks.sheetSaved.connect(self.missions.record_sheet)
        self.checks.checksDone.connect(lambda *_: self.actions_row.refresh())
        # The limits of a profile computed are those of the place chosen.
        self.checks.checksDone.connect(lambda *_: self.profile.refresh_limits())
        self.picker.changed.connect(lambda: self.profile.refresh_limits())
        # Its message without FlyPath mission names the flight zone chosen.
        self.picker.changed.connect(lambda: self.profile.refresh_state())
        # A tallest obstacle is the one of one place.
        self.picker.changed.connect(lambda: self.obstacles.refresh())
        self.checks.checksDone.connect(lambda *_: self.obstacles.refresh())
        self.missions.opened.connect(lambda: self.obstacles.reset())
        self.missions.opened.connect(lambda: self.actions_row.refresh())
        self._applying = False
        self.actions_row.refresh()
        # The choices of a mission saved are folded if the user folds them; a
        # new one shows them: they are to be chosen.
        self._shown_mission = ""
        self.missions.fold_button.clicked.connect(
            lambda *_: self.set_folded(not self._folded, remember=True)
        )
        self.summary.clicked.connect(lambda: self.set_folded(False, remember=True))
        self.missions.opened.connect(lambda: self._fold_as_usual())
        self.missions.stateChanged.connect(lambda: self._mission_written())
        self.set_folded(False)

    # ------------------------------------------------------------------
    # The choices folded (gui/mission_summary.py)
    # ------------------------------------------------------------------
    def is_folded(self) -> bool:
        return self._folded

    def set_folded(self, folded: bool, remember: bool = False) -> None:
        """Show the summary of the flight in place of its choices.

        :param remember: the user asked for it: so for the next missions.
        """
        self._folded = folded
        self.intro_label.setVisible(not folded)
        self.missions.status_label.setHidden(
            folded or not self.missions.status_label.text()
        )
        self.choices_box.setVisible(not folded)
        self.summary.setVisible(folded)
        button = self.missions.fold_button
        button.setIcon(style.plugin_icon("unfold" if folded else "fold"))
        text = (
            self.tr("Show the place, the day, the drone and the pilot")
            if folded
            else self.tr("Fold the choices: the sections below have more room")
        )
        button.setToolTip(text)
        button.setAccessibleName(text)
        if remember:
            preferences.set_mission_folded(folded)
        self._show_summary()

    def _fold_as_usual(self) -> None:
        """Another mission is open, or a new one. Not when the one open is only
        written again: it stays as it is."""
        mission_id = self.missions.mission_id()
        if mission_id != self._shown_mission or not mission_id:
            self.set_folded(bool(mission_id) and preferences.mission_folded())
        self._shown_mission = mission_id

    def _mission_written(self) -> None:
        # A new mission just saved is the one shown: it does not fold by itself.
        self._shown_mission = self.missions.mission_id()
        self._show_summary()

    def alerts(self) -> list[str]:
        """What needs a look in the choices folded."""
        today = date.today()
        found = list(self.missions.alerts)
        found += [f"⚠ {issue}" for issue in self.header.issues()]
        zone = self.picker.zone()
        if zone is not None:
            urgent = (zone_plan.LATE, zone_plan.ENDS, zone_plan.DUE)
            found += [
                messages.plan_line(step, today)
                for step in procedure_steps(zone, self.header.day(), today)
                if step.state in urgent
            ]
            if zone.has_outline and zone.exclusion is not None:
                issues = [short for short, _text in self._exclusion_issues(zone)]
                if issues:
                    found.append(
                        "⚠ "
                        + self.tr("Third-party exclusion: {}").format(
                            " · ".join(issues)
                        )
                    )
        return found

    def _show_summary(self) -> None:
        if not self._folded or self._applying:
            return
        self.missions.status_label.hide()
        place = self._place()
        drone = self.header.drone()
        category = self.header.category()
        others = [
            messages.day_text(self.header.day()),
            messages.category_label(category) if category else "",
            drone.name if drone is not None else self.tr("No drone chosen"),
            self.header.pilot_name() or self.tr("No pilot chosen"),
        ]
        self.summary.show_flight(
            short_place(place) if place is not None else self.tr("No place chosen"),
            [part for part in others if part],
            self.missions.checked,
            self.alerts(),
        )

    # ------------------------------------------------------------------
    # Missions (gui/mission_bar.py)
    # ------------------------------------------------------------------
    def _place_changed(self) -> None:
        # A mission opened gives its own day and category.
        if not self._applying:
            self.header.use_zone(self.picker.zone())
            self._choices_changed()

    def _choices_changed(self) -> None:
        if not self._applying:
            self.missions.update_state()
            self.show_procedures()
            self.actions_row.refresh()

    def mission_context(self) -> MissionContext:
        """The mission prepared, for the actions of other plugins."""
        if not hasattr(self, "missions"):  # being built
            return MissionContext()
        current = self.missions.current
        outline = self._outline()
        zone = self.picker.zone()
        limit = profile.height_limit(
            zone.max_height_m if zone is not None else None,
            self._restriction_height(),
        )
        return MissionContext(
            mission_id=self.missions.mission_id(),
            name=current.name if current is not None else "",
            proposed_name=default_name(
                self.header.day().isoformat(),
                self.picker.place_name(),
                self.header.drone().name if self.header.drone() else "",
            ),
            day=self.header.day().isoformat(),
            category=self.header.category(),
            drone=self.header.drone(),
            drone_ids=self.header.drone_ids(),
            pilot=self.header.pilot_name(),
            zone=zone,
            zone_ids=self.picker.zone_ids(),
            outline=outline,
            point=(
                self.picker.points.point_or_centre() if self.picker.is_point else None
            ),
            line=self.picker.line(),
            half_width_m=(
                float(self.picker.width_spin.value()) if self.picker.line() else None
            ),
            height_limit_m=limit.height_m,
            aerodrome_ceiling=self._restriction_ceiling() is not None,
            all_data=self.missions.plugin_data(),
            mission_file=str(current.path) if current is not None else "",
        )

    def choices(self) -> Choices:
        """What a mission keeps of the tab."""
        drone = self.header.drone()
        return Choices(
            self.header.day().isoformat(),
            self.header.category(),
            drone.id if drone is not None else "",
            drone.name if drone is not None else "",
            self.header.pilot_name(),
            self._place(),
        )

    def _place(self) -> Place | None:
        zone = self.picker.zone()
        zone_id = zone.id if zone is not None else ""
        zone_name = zone.name if zone is not None else ""
        if self.picker.is_point:
            point = self.picker.points.point_or_centre()
            if point is None:
                return None
            takeoff = self.picker.points.takeoff_name() if zone is not None else ""
            return Place(POINT, *point, None, zone_id, zone_name, takeoff)
        box = self.picker.box()
        if box is None:
            return None
        west, south = offline.mercator_to_lonlat(box.xmin, box.ymin)
        east, north = offline.mercator_to_lonlat(box.xmax, box.ymax)
        kind = AREA if zone is None else ZONE
        centre = (west + east) / 2, (south + north) / 2
        line = self.picker.line()
        if line:
            return Place(
                LINE,
                *centre,
                (west, south, east, north),
                line=line,
                half_width_m=float(self.picker.width_spin.value()),
            )
        if zone is not None:
            centre = zone.takeoff() or centre
        source, name = self.picker.origin() if kind == AREA else ("", "")
        return Place(
            kind,
            *centre,
            (west, south, east, north),
            zone_id,
            zone_name,
            source=source,
            name=name,
        )

    def repeat_flight(self, flight) -> list[str] | None:
        """Prepare again a flight of the log, for today: a copy of its mission,
        or its place, drone, pilot and category when it has none.

        :return: what could not be found again, in words; None if the user
            kept the mission open.
        """
        if flight.mission_id and self.missions.has(flight.mission_id):
            missing = self.missions.repeat(flight.mission_id)
            if missing is not None:
                self.header.day_edit.setDate(QDate.currentDate())
            return missing
        if not self.missions.leave():
            return None
        mission = Mission(
            name="",
            day=date.today().isoformat(),
            category=flight.category,
            drone_id=flight.drone_id,
            drone_name=flight.drone_name,
            pilot=flight.pilot,
            place=self._place_of(flight),
        )
        missing = self.apply_mission(mission)
        if mission.place is None:
            missing.append(self.tr("The place of this flight is not known: choose it."))
        self.missions.new(copy_of=flight.name)
        return missing

    def debrief(self) -> Flight:
        """The flight to note for the mission open, without checks shown."""
        checked, sheet = self.missions.debrief_data()
        return from_mission(
            self.header.day(),
            self._place(),
            self.header.drone(),
            self.header.pilot_name(),
            checked,
            sheet,
        )

    @staticmethod
    def _place_of(flight) -> Place | None:
        """The place of a flight of the log."""
        zone = flight.zone_id, flight.zone_name
        if flight.zone_id and (flight.area or flight.lon is None):
            return Place(ZONE, flight.lon, flight.lat, flight.area, *zone)
        if flight.area:
            return Place(AREA, flight.lon, flight.lat, flight.area)
        if flight.lon is not None and flight.lat is not None:
            return Place(POINT, flight.lon, flight.lat, None, *zone)
        return None

    def apply_mission(self, mission) -> list[str]:
        """Put the choices of a mission in the tab.

        :return: what is not in the libraries of this computer, in words.
        """
        missing = []
        self._applying = True
        try:
            if mission.place is None:
                self.picker.clear_place()
            elif not self._apply_place(mission.place):
                missing.append(
                    self.tr(
                        "The flight zone {} is not in your libraries: the place "
                        "is the one kept with the mission."
                    ).format(mission.place.zone_name or "?")
                )
            self.header.follow(self.picker.zone())
            day = mission.date or self.header.day()
            if not self.header.set_choices(
                day, mission.category, mission.drone_id, mission.pilot
            ):
                missing.append(
                    self.tr("The drone {} is not in your libraries.").format(
                        mission.drone_name or "?"
                    )
                )
        finally:
            self._applying = False
        self.show_procedures()
        self.actions_row.refresh()
        return missing

    def point_at(self, cards: dict) -> None:
        """Go on with other cards of the flight zone and of the drone chosen
        (their copies in the library of the mission): the place, the day and
        the results of the checks stay.

        :param cards: ``{identifier: card}`` (gui/share.py).
        """
        self._applying = True
        try:
            zone = self.picker.zone()
            if zone is not None and zone.id in cards:
                self.picker.replace_zone(cards[zone.id])
                self.header.follow(self.picker.zone())
            drone = self.header.drone()
            if drone is not None and drone.id in cards:
                self.header.replace_drone(cards[drone.id])
        finally:
            self._applying = False
        self._choices_changed()

    def _apply_place(self, place: Place) -> bool:
        """The place of a mission; False if its flight zone is not found (the
        point or the rectangle kept is then used)."""
        zone = self.picker.find_zone(place.zone_id) if place.zone_id else None
        if place.kind == ZONE and zone is not None and self.picker.set_zone(zone):
            return True
        if place.kind == POINT:
            self.picker.set_point(place.lon, place.lat, zone, place.takeoff)
        elif place.kind == LINE:
            self.picker.set_line(place.line, place.half_width_m)
        elif place.box is not None:
            xmin, ymin = offline.lonlat_to_mercator(place.box[0], place.box[1])
            xmax, ymax = offline.lonlat_to_mercator(place.box[2], place.box[3])
            if place.source != FROM_FLYPATH or not self.picker.use_flypath_mission(
                place.name, offline.Box(xmin, ymin, xmax, ymax)
            ):
                self.picker.set_drawn_extent(
                    QgsRectangle(xmin, ymin, xmax, ymax),
                    QgsCoordinateReferenceSystem("EPSG:3857"),
                    place.source,
                    place.name,
                )
        return not place.zone_id or (place.kind == POINT and zone is not None)

    def show_procedures(self) -> None:
        """The procedures the flight zone still needs for the day chosen: the
        most urgent one, all of them in the tooltip. Also refreshes the line of
        its third-party exclusion."""
        self.show_exclusion()
        zone = self.picker.zone()
        today = date.today()
        lines = []
        if zone is not None:
            lines = [
                messages.plan_line(step, today)
                for step in procedure_steps(zone, self.header.day(), today)
                if step.state != zone_plan.DONE
            ]
        text = ""
        if lines:
            text = html.escape(lines[0])
            if len(lines) > 1:
                text += html.escape(self.tr(" (and {} more)").format(len(lines) - 1))
            text += f' <a href="procedures">{html.escape(self.tr("Procedures…"))}</a>'
        self.procedures_label.setText(text)
        self.procedures_label.setToolTip(style.tooltip("\n".join(lines)))
        self.procedures_label.setVisible(bool(lines))
        self._show_summary()

    def exclusion_lines(self, zone) -> list[str]:
        """The third-party exclusion of ``zone`` for the flight prepared, whole
        (tooltip): its perimeter, what crosses it, then each difference with the
        drone, the category or the height it was computed for (marked ⚠)."""
        plan = zone.exclusion
        if plan is None:
            return [self.tr("Third-party exclusion: not set")]
        lines = [
            self.tr("Third-party exclusion: {}").format(
                messages.exclusion_summary(plan)
            )
        ]
        found = plan.crossing
        if found is None:
            lines.append(self.tr("What crosses it: not searched yet"))
        elif found.empty:
            lines.append(
                self.tr("Crossing it: {}").format(messages.crossing_summary(found))
            )
        return lines + ["⚠ " + text for _short, text in self._exclusion_issues(zone)]

    def _exclusion_issues(self, zone) -> list[tuple[str, str]]:
        """What to look at in the third-party exclusion, ``(in a few words, in a
        sentence)``."""
        plan = zone.exclusion
        issues = []
        found = plan.crossing
        if found is not None and not found.empty:
            text = messages.crossing_summary(found)
            issues.append(
                (
                    messages.counted(
                        self.tr("{} object[|s] cross[es|] it"),
                        len(found.roads)
                        + len(found.paths)
                        + len(found.railways)
                        + found.building_count,
                    ),
                    self.tr("Crossing it: {}").format(text),
                )
            )
        if zone.max_height_m and zone.max_height_m > plan.height_m:
            issues.append(
                (
                    self.tr("height too low"),
                    self.tr(
                        "Computed for {:.0f} m, the height limit of the zone is "
                        "{:.0f} m"
                    ).format(plan.height_m, zone.max_height_m),
                )
            )
        # Last: the link that follows takes these two.
        drone = self.header.drone()
        if (
            plan.drone_id
            and drone is not None
            and plan.drone_id not in self.header.drone_ids()
        ):
            issues.append(
                (
                    self.tr("another drone"),
                    self.tr("Computed for the drone {}, not {}").format(
                        plan.drone_name or "?", drone.name
                    ),
                )
            )
        category = self.header.category()
        if category and category != plan.category:
            issues.append(
                (
                    self.tr("another category"),
                    self.tr("Computed for the category {}, not {}").format(
                        messages.category_label(plan.category),
                        messages.category_label(category),
                    ),
                )
            )
        return issues

    def show_exclusion(self) -> None:
        """The third-party exclusion of a zone with an outline: one line, and a
        second one for what is to look at; whole in the tooltip."""
        zone = self.picker.zone()
        shown = zone is not None and zone.has_outline
        self.exclusion_label.setVisible(shown)
        if not shown:
            self.exclusion_label.setText("")
            return
        plan = zone.exclusion
        lines = self.exclusion_lines(zone)
        text, link = lines[0], self.tr("Set…")
        if plan is not None:
            link = self.tr("Edit…")
            text = self.tr("Third-party exclusion: {:.0f} m ({})").format(
                plan.total_m(), messages.exclusion_conditions(plan)
            )
        parts = [f'{html.escape(text)} <a href="exclusion">{html.escape(link)}</a>']
        if plan is not None:
            issues = [short for short, _text in self._exclusion_issues(zone)]
            if issues:
                parts.append(
                    '<span style="color:{}">⚠ {}</span>'.format(
                        style.css(style.warning_color(self)),
                        html.escape(" · ".join(issues)),
                    )
                )
            elif plan.crossing is None:
                parts.append(html.escape(lines[1]))
            if self.header.can_take_perimeter(plan):
                text = html.escape(self.tr("Take them"))
                parts[-1] += f' <a href="take">{text}</a>'
                lines.append(
                    self.tr(
                        "“Take them”: the mission takes the drone and the category "
                        "of the calculation."
                    )
                )
        self.exclusion_label.setText("<br>".join(parts))
        self.exclusion_label.setToolTip(style.tooltip("\n".join(lines)))

    def _exclusion_link(self, link: str) -> None:
        """A link of the line of the third-party exclusion."""
        zone = self.picker.zone()
        if link == "take" and zone is not None and zone.exclusion is not None:
            self.header.take_perimeter(zone.exclusion)
        else:
            self.exclusionRequested.emit(zone)

    #: Names of the sections for the other plugins (api ``show_mission``), in
    #: the order of the tabs.
    SECTIONS = ("checks", "field", "profile", "weather")

    def _outline(self) -> tuple:
        """The ``(lon, lat)`` outline of the area chosen, or ``()`` without
        area."""
        area = None if self.picker.is_point else self.checks.target_area()
        if area is None:
            return ()
        west, south, east, north = area.lonlat()
        return tuple(area.outline_lonlat()) or (
            (west, south),
            (east, south),
            (east, north),
            (west, north),
        )

    def _obstacle_place(self) -> tuple:
        """What the tallest obstacle is looked for: the outline of the area,
        its flight zone, and the limits of the restrictions found."""
        return (
            self._outline(),
            self.picker.zone(),
            self._restriction_height(),
            self._restriction_ceiling(),
        )

    def show_section(self, name: str) -> None:
        if name in self.SECTIONS:
            self.sections.setCurrentIndex(self.SECTIONS.index(name))

    def _section_changed(self) -> None:
        """The outline shows what the section shown takes: offline areas
        with their margin, as a layer; downloads and checks without."""
        field_shown = self.sections.currentWidget() is self.field
        offline_shown = field_shown and self.field.current() is self.offline
        self.picker.set_margin(
            offline.DEFAULT_MARGIN_M if offline_shown else 0,
            as_layer=offline_shown,
            point_alone=not field_shown,
        )

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        if self._folded:
            # Folded, the header does not see that the tab is shown again: the
            # inventory or the team may have changed.
            self.header.refresh()
            self._show_summary()
        self.actions_row.refresh()
        self._section_changed()
        self.picker.set_outline_visible(True)

    def hideEvent(self, event):  # noqa: N802 - Qt override
        super().hideEvent(event)
        self.picker.set_outline_visible(False)

    def _restriction_facts(self) -> dict:
        """The facts of the drone restrictions found by the checks of the
        place chosen, or an empty dict."""
        report = self.checks.current_report()  # never those of another place
        if report is None:
            return {}
        found = next(
            (r for r in report.results if r.check == verification.RESTRICTIONS), None
        )
        return dict(found.finding.facts) if found else {}

    def _restriction_height(self):
        """The lowest height limit counted from the ground of the drone
        restrictions found by the checks shown, or None."""
        return self._restriction_facts().get("ground_height_m")

    def _restriction_ceiling(self):
        """The lowest ceiling of an aerodrome found by the checks shown
        (a height counted from its reference altitude), or None."""
        return profile.ceiling_of(self._restriction_facts())

    def shutdown(self) -> None:
        """The plugin is unloaded: downloads cancelled, outline and drawing
        tool off the map."""
        self.missions.shutdown()
        self.obstacles.shutdown()
        self.offline.shutdown()
        self.data.shutdown()
        self.checks.shutdown()
        self.wind.shutdown()
        self.profile.shutdown()
        self.picker.shutdown()
