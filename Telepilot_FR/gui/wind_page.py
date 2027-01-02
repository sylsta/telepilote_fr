# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Weather* section of the Mission tab: a table, and maps of its hours.

Layout (narrow panel, scrolled when it does not fit)::

    Weather at: take-off point of the zone (43.6, 3.9)   [Refresh]
    Favoured by the forecast on 2027-01-03: 09:00–12:00 (by day…)
    Hour  10 m  80 m  120 m  Gusts  Dir.  °C  Rain
    14:00  12    18    22     25    ↗ SW  11   0       km/h; above
    …                        **45**                    the limit:
    Received 13:05 (12 min ago) · altitude 27 m        orange, bold
    Map [Wind – Open-Meteo ▾] [120 m ▾] [Show]
    Around the point, for the hour selected in the table…
    ⚠ Free Open-Meteo service: non-commercial use only…  (no key)
    Forecast for a model cell, not a measurement…
    Data: Open-Meteo.com (CC BY 4.0), Météo-France

* the table is the forecast of Open-Meteo at the point. It opens on the day of
  the mission, at the first window the forecast favours
  (core/weather_window.py), written above it; a day out of reach of the forecast
  is said so, with the day to look again from;
* a forecast is asked only on **Refresh** or **Show** (one request), never on its
  own nor when the map moves: the free service has fair-use limits;
* the point is the one of the place of the Mission tab
  (gui/area_picker.py ``PlacePoint``: the point, the take-off point of the
  flight zone, or the centre of the area), said at the top; used alone
  (tests), the page makes its own point picker;
* an indicative limit (settings) highlights strong winds;
* the last forecast is kept in the personal library (``wind_last.json``) and
  shown again, with its age, when there is no network;
* **Show** draws the map chosen around the point, for **the hour selected in the
  table**: there is one hour for everything. Without an hour in the table, or
  with the one of another place, the forecast is asked first;
* the maps: the wind arrows of Open-Meteo, a grid of 5 × 5 points
  (core/wind.py), one request for all the hours; the maps of the AROME model of
  Météo-France (core/arome.py, gui/arome_loader.py; a free key is needed), the
  wind (one arrow per cell, at 10, 20, 50 or 100 m), the temperature, the
  precipitation or the visibility as coloured grids (gui/weather_map.py);
* another hour, height or place: the AROME maps shown follow, asked one after the
  other (:meth:`WindPage._sync_maps`). A layer removed or unticked is not asked;
* the wind arrows are one layer of the project, whichever source drew them
  last (its name says when they come from AROME).
"""

from __future__ import annotations

import contextlib
import json
from datetime import date, datetime, timedelta, timezone

from qgis.core import QgsCoordinateTransform, QgsCsException, QgsProject
from qgis.PyQt.QtCore import QCoreApplication, Qt, pyqtSignal
from qgis.PyQt.QtGui import QBrush, QColor, QFont, QPalette
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import arome, offline, verification, weather_window, wind
from Telepilot_FR.gui import arome_loader, messages, style, weather_map, wind_map
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui.mission_status import ALERT, BUSY, DONE, TODO, State
from Telepilot_FR.gui.network import network_fetch
from Telepilot_FR.gui.point_picker import PointPicker
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

#: A forecast older than this (hours) is shown with a warning.
OLD_FORECAST_HOURS = 3
#: A forecast whose model cell is farther than this from the point is the one
#: of another place (the cells are 1.5 to 2.5 km wide, more beyond AROME).
OTHER_PLACE_KM = 10

#: Columns of the table.
COLUMNS = ("hour", "10", "80", "120", "gusts", "direction", "temperature", "rain")

#: The map that is not of AROME (the others: core/arome.py ``KIND_*``); also the
#: source of the wind arrows of the map, like :data:`AROME`.
OPEN_METEO, AROME = "open-meteo", "arome"


def _compass(degrees) -> str:
    """Translated point of the compass ("SO" in French for "SW")."""
    # Written one by one, so that the translation tools find them.
    letters = {
        "N": QCoreApplication.translate("WindPage", "N"),
        "E": QCoreApplication.translate("WindPage", "E"),
        "S": QCoreApplication.translate("WindPage", "S"),
        "W": QCoreApplication.translate("WindPage", "W"),
    }
    return "".join(letters[letter] for letter in wind.compass(degrees))


def _hour_text(time: str) -> str:
    """An hour of the table, short to leave room to the columns: "12 14h"."""
    try:
        moment = datetime.fromisoformat(time)
    except ValueError:
        return time
    return f"{moment.day:02d} {moment.hour:02d}h"


class WindPage(QWidget):
    """Hour by hour forecast at a point, and the maps around it."""

    #: What :meth:`flight_state` says may have changed.
    stateChanged = pyqtSignal()  # noqa: N815 - Qt signal naming

    def __init__(
        self,
        parent=None,
        project=None,
        canvas=None,
        fetch=None,
        picker=None,
        arome_request=None,
        settings_opener=None,
        day=None,
    ):
        """
        :param canvas: the map canvas (its centre is the default point).
        :param fetch: ``fetch(url, done)`` (:func:`network_fetch`; the
            tests give their own).
        :param picker: what gives the point (:class:`PointPicker`, or
            ``area_picker.PlacePoint`` in the Mission tab); None: the page
            makes and shows its own.
        :param arome_request: ``request(url, key, done)`` of Météo-France
            (:func:`arome_loader.fetch`; the tests give their own).
        :param settings_opener: opens the settings page (button offered
            without a key of Météo-France); None: no button.
        :param day: ``day() -> date``, the day of the mission (then call
            :meth:`day_changed`); None: no day to look at first.
        """
        super().__init__(parent)
        self._project = project
        self._canvas = canvas
        self._fetch = fetch or network_fetch
        self._settings_opener = settings_opener
        self._day = day
        self._own_picker = picker is None
        self.picker = picker or PointPicker(self, project, canvas)
        self._busy = False
        self._grid_busy = False
        # True once the plugin is unloaded: an answer arriving later (the
        # requests are not blocking) is then ignored.
        self._closed = False
        self.forecast: wind.Forecast | None = None
        #: The forecasts of the arrows of Open-Meteo and their points, or
        #: None when the arrows of the map are not theirs.
        self.grid: tuple[list[wind.Forecast], list[tuple[float, float]]] | None = None
        #: Areas (west, south, east, north) of the maps of AROME asked, by kind.
        self.areas: dict[str, tuple[float, float, float, float]] = {}
        #: What each of them shows, or could not (see :meth:`_job`): it is not
        #: asked again.
        self._settled: dict[str, tuple] = {}
        #: The map of AROME asked with **Show**, until it is there.
        self._adding = ""
        #: The source that asked for arrows last: the answer of the other one is
        #: not drawn over it.
        self._arrows_asked = ""
        #: The map that waits for the forecast asked before it.
        self._map_waiting = ""
        #: Height of the wind chosen for each source.
        self._heights = {
            OPEN_METEO: max(wind.HEIGHTS),
            arome.KIND_WIND: max(arome.HEIGHTS),
        }
        self._arome = arome_loader.AromeLoader(arome_request)
        #: The place or the day changed while the section was hidden.
        self._place_to_follow = False
        self._build_ui()
        # The last forecast kept, shown again (with its age).
        self.show_forecast(wind.load_last(preferences.personal_root()))
        self.refresh_state()

    def project(self):
        return self._project or QgsProject.instance()

    # The point is the picker's (kept here for the callers and the tests).
    @property
    def marker(self):
        return self.picker.marker

    @property
    def point_label(self):
        return self.picker.point_label

    def point(self) -> tuple[float, float] | None:
        return self.picker.point()

    def set_point(self, lon: float, lat: float) -> None:
        self.picker.set_point(lon, lat)

    def use_map_centre(self) -> bool:
        return self.picker.use_map_centre()

    def use_flypath(self) -> bool:
        return self.picker.use_flypath()

    def _picked(self, point, button=None) -> None:
        self.picker._picked(point, button)

    # ------------------------------------------------------------------
    # User interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.off_label = style.help_label(
            self.tr("The weather section is turned off in the settings.")
        )
        #: Which point the weather is asked at (Mission tab).
        self.place_label = style.help_label("")
        self.place_label.setVisible(hasattr(self.picker, "describe"))
        content = QWidget()
        self._fill_content(QVBoxLayout(content))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(qenum(QFrame, "Shape.NoFrame"))
        scroll.setWidget(content)

        layout = QVBoxLayout(self)
        self.intro_label = style.intro_label(
            self.tr("Forecast hour by hour. The maps show the hour selected.")
        )
        layout.addWidget(self.intro_label)
        layout.addWidget(self.off_label)
        if self._own_picker:
            layout.addWidget(self.picker)
        top = QHBoxLayout()
        top.addWidget(self.place_label, 1)
        top.addWidget(self.refresh_button)
        layout.addLayout(top)
        layout.addWidget(scroll, 1)

        self.refresh_button.clicked.connect(lambda: self.refresh())
        self.table.itemSelectionChanged.connect(lambda: self._hour_changed())
        self.map_combo.currentIndexChanged.connect(lambda *_: self._map_chosen())
        self.height_combo.currentIndexChanged.connect(lambda *_: self._height_changed())
        self.map_button.clicked.connect(lambda: self.make_map())
        self.key_button.clicked.connect(lambda: self._open_settings())
        self.picker.failed.connect(self.status_label.setText)
        # A point out of the AROME model: no map of Météo-France there.
        self.picker.changed.connect(lambda: self._place_changed())
        self._offer_heights()

    def _place_changed(self) -> None:
        """Another point: the maps offered there, and a forecast shown for
        another place said so (nothing is asked)."""
        self._update_map_controls()
        self._show_place()
        self._show_windows()
        if self.forecast is not None and not self._busy:
            self.status_label.setText(self._status(self.forecast))
        # The maps of AROME on the screen go to the new place; asked when the
        # section is looked at, not behind another one.
        self._place_to_follow = True
        if self.isVisible():
            self._follow_place()
        self.stateChanged.emit()

    def _follow_place(self) -> None:
        self._place_to_follow = False
        for kind in self.areas:
            self.areas[kind] = self._area_at_place(kind)
        self._sync_maps()

    def _take_point(self) -> bool:
        """Before a request: the point of the place, or the centre of the map
        as it is now when there is no place."""
        if self.point() is None or getattr(self.picker, "at_map_centre", False):
            if not self.use_map_centre():
                return False
            self._show_place()
        return True

    def _show_place(self) -> None:
        describe = getattr(self.picker, "describe", None)
        if describe is None:
            return
        point = self.point()
        where = f" ({point[1]:.4f}, {point[0]:.4f})" if point is not None else ""
        self.place_label.setText(self.tr("Weather at: {}").format(describe()) + where)

    def _fill_content(self, layout) -> None:
        """The table, the row of the maps, then the notes."""
        self.refresh_button = QPushButton(self.tr("Refresh"))
        self.refresh_button.setToolTip(
            self.tr("Ask Open-Meteo for the forecast at the point (one request)")
        )
        #: The windows of the day of the mission.
        self.window_label = style.WrappedHelpLabel("")
        self.window_label.hide()
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(
            [
                self.tr("Hour"),
                self.tr("10 m"),
                self.tr("80 m"),
                self.tr("120 m"),
                self.tr("Gusts"),
                self.tr("Dir."),
                self.tr("°C"),
                self.tr("Rain"),
            ]
        )
        for column, tip in (
            (4, self.tr("Gusts at 10 m")),
            (
                5,
                self.tr(
                    "Where the wind comes from, at 10 m; the arrow shows where it goes"
                ),
            ),
            (6, self.tr("Temperature at 2 m")),
            (7, self.tr("Rain and snow of the hour before, in mm")),
        ):
            self.table.horizontalHeaderItem(column).setToolTip(tip)
        self.table.verticalHeader().setVisible(False)
        # More hours in sight: the default height is made to be clicked and edited.
        self.table.verticalHeader().setDefaultSectionSize(
            self.fontMetrics().height() + 8
        )
        # Read only, and no ask to edit on double click.
        self.table.setEditTriggers(
            qenum(QAbstractItemView, "EditTrigger.NoEditTriggers")
        )
        # One hour selected: the hour of the arrows.
        self.table.setSelectionMode(
            qenum(QAbstractItemView, "SelectionMode.SingleSelection")
        )
        self.table.setSelectionBehavior(
            qenum(QAbstractItemView, "SelectionBehavior.SelectRows")
        )
        header = self.table.horizontalHeader()
        # The values share the width left by the hour: no column is out of
        # sight in a narrow panel.
        header.setSectionResizeMode(qenum(QHeaderView, "ResizeMode.Stretch"))
        # The hour and the direction ("↘ WNW") on one line.
        for column in (0, 5):
            header.setSectionResizeMode(
                column, qenum(QHeaderView, "ResizeMode.ResizeToContents")
            )
        header.setMinimumSectionSize(30)
        self.table.setToolTip(self.tr("Speeds in km/h, local time of the point"))
        # Eight columns in a narrow panel: a slightly smaller text.
        small = QFont(self.table.font())
        if small.pointSizeF() > 0:
            small.setPointSizeF(small.pointSizeF() * 0.9)
            self.table.setFont(small)
            self.table.horizontalHeader().setFont(small)
        # The hours are what is read here: the notes are further down.
        self.table.setMinimumHeight(250)
        self.status_label = style.WrappedHelpLabel("")

        self.map_combo = QComboBox()
        for kind, label in (
            (OPEN_METEO, self.tr("Wind – Open-Meteo")),
            (arome.KIND_WIND, self.tr("Wind – AROME")),
            (arome.KIND_TEMPERATURE, self.tr("Temperature – AROME")),
            (arome.KIND_PRECIPITATION, self.tr("Precipitation – AROME")),
            (arome.KIND_VISIBILITY, self.tr("Visibility – AROME")),
        ):
            self.map_combo.addItem(label, kind)
        self.map_combo.setToolTip(
            self.tr("What the map shows; the AROME maps need a key of Météo-France")
        )
        self.map_combo.setCurrentIndex(
            max(0, self.map_combo.findData(preferences.weather_map()))
        )
        self.height_combo = QComboBox()
        self.height_combo.setToolTip(self.tr("Height of the wind on the map"))
        self.map_button = QPushButton(self.tr("Show"))
        self.key_button = QPushButton(self.tr("Add a key…"))
        self.key_button.setToolTip(self.tr("Open the settings, group Weather"))
        map_row = QHBoxLayout()
        map_row.addWidget(QLabel(self.tr("Map")))
        map_row.addWidget(self.map_combo, 1)
        map_row.addWidget(self.height_combo)
        map_row.addWidget(self.map_button)
        map_row.addWidget(self.key_button)
        self.key_label = style.WrappedHelpLabel(
            self.tr(
                "This map is made by Météo-France: it needs a key, which is free. "
                "The wind of Open-Meteo needs none."
            )
        )
        self.map_status_label = style.WrappedHelpLabel("")
        self.map_status_label.hide()

        self.licence_label = style.WrappedHelpLabel(
            "⚠ "
            + self.tr(
                "Free Open-Meteo service: non-commercial use only. For a "
                "professional use, enter an Open-Meteo API key in the settings."
            )
        )
        self.caveat_label = style.WrappedHelpLabel(
            self.tr(
                "Forecast for a model cell of 1.5 to 2.5 km (about 10 km after two "
                "days), not a measurement: the anemometer on site prevails."
            )
        )
        self.attribution_label = style.WrappedHelpLabel(
            self.tr(
                "Data: {} (CC BY 4.0), Météo-France models; AROME maps: Météo-France "
                "(Licence Ouverte 2.0)"
            ).format('<a href="https://open-meteo.com">Open-Meteo.com</a>')
        )
        self.attribution_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.attribution_label.setOpenExternalLinks(True)

        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.window_label)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.status_label)
        layout.addLayout(map_row)
        layout.addWidget(self.key_label)
        layout.addWidget(self.map_status_label)
        layout.addWidget(self.licence_label)
        layout.addWidget(self.caveat_label)
        layout.addWidget(self.attribution_label)

    def _open_settings(self) -> None:
        if self._settings_opener is not None:
            self._settings_opener()
            self.refresh_state()

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self.refresh_state()
        if self._place_to_follow:
            self._follow_place()

    def refresh_state(self) -> None:
        """Settings or the time may have changed: warning, on/off, limit,
        key of Météo-France."""
        enabled = preferences.wind_enabled()
        self.licence_label.setVisible(enabled and not preferences.has_open_meteo_key())
        self.licence_label.setStyleSheet(
            f"color: {style.css(style.warning_color(self))};"
        )
        self.off_label.setVisible(not enabled)
        if not preferences.has_meteofrance_key():
            self.areas.clear()
        self._show_place()
        self._update_map_controls()
        self.refresh_button.setEnabled(enabled and not self._busy)
        if self._own_picker:
            self.picker.set_enabled(enabled and not self._busy)
        self.show_forecast(self.forecast)

    # ------------------------------------------------------------------
    # Forecast
    # ------------------------------------------------------------------
    def refresh(self) -> bool:
        """Ask the forecast at the point (one request).

        :return: False if nothing was asked (turned off, busy, no point).
        """
        if not preferences.wind_enabled() or self._busy:
            return False
        if not self._take_point():
            self.status_label.setText(self.tr("Choose a point first."))
            return False
        lon, lat = self.point()
        url = wind.forecast_url(lat, lon, preferences.open_meteo_key())
        self._busy = True
        self.refresh_state()
        self.status_label.setText(self.tr("Asking Open-Meteo…"))
        self._fetch(url, self._received)
        return True

    def _received(self, content: bytes | None, error: str) -> None:
        if self._closed:
            return
        self._busy = False
        waiting, self._map_waiting = self._map_waiting, ""
        retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            if content is None:
                raise ValueError(error or self.tr("no answer"))
            data = json.loads(content.decode("utf-8"))
            forecast = wind.parse(data, retrieved)
        except (ValueError, UnicodeDecodeError) as exc:
            self.refresh_state()
            message = self.tr("No forecast: {}.").format(exc)
            if self.forecast is not None:
                message += " " + self.tr("The previous one is still shown.")
            self.status_label.setText(message)
            # A map of AROME does not need it: the hour is then the current one.
            if waiting and waiting != OPEN_METEO:
                self._ask_map(waiting)
            return
        # The forecast is shown even when it cannot be kept (disk full).
        with contextlib.suppress(OSError):
            wind.save_last(preferences.personal_root(), data, retrieved)
        self.refresh_state()
        self.show_forecast(forecast)
        if waiting and (self.table.rowCount() or waiting != OPEN_METEO):
            self._ask_map(waiting)
        else:
            self._sync_maps()  # the hour selected may not be there any more

    def show_forecast(self, forecast: wind.Forecast | None) -> None:
        """Fill the table and the status line."""
        self.forecast = forecast
        selected = self.selected_time()
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self._show_windows()
        if forecast is None:
            self.table.blockSignals(False)
            self.status_label.setText(
                self.tr("No forecast yet: choose a point and click Refresh.")
            )
            self.stateChanged.emit()
            return
        limit = preferences.wind_limit_kmh()
        warn = style.warning_color(self)
        tint = QColor(warn)
        tint.setAlpha(60)
        bold = QFont(self.table.font())
        bold.setBold(True)
        hours = forecast.upcoming()
        self.table.setRowCount(len(hours))
        faint = self.palette().color(
            qenum(QPalette, "ColorGroup.Disabled"), style.palette_role("Text")
        )
        for row, hour in enumerate(hours):
            night = weather_window.is_night(forecast, hour.time)
            values = [hour.speed.get(h) for h in wind.HEIGHTS] + [hour.gusts]
            cells = [_hour_text(hour.time)] + [
                "" if v is None else str(round(v)) for v in values
            ]
            direction = (
                f"{wind.arrow(hour.direction_10m)} {_compass(hour.direction_10m)}"
            )
            cells.append(direction.strip())
            cells.append(
                "" if hour.temperature is None else str(round(hour.temperature))
            )
            cells.append(self._millimetres(hour.precipitation))
            for column, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if night:
                    item.setForeground(QBrush(faint))
                if 1 <= column <= 4 and wind.over_limit(values[column - 1], limit):
                    item.setBackground(QBrush(tint))
                    item.setFont(bold)
                    item.setToolTip(
                        self.tr("Above the indicative limit of {} km/h").format(limit)
                    )
                if column == 5 and hour.direction_120m is not None:
                    item.setToolTip(
                        self.tr("At 120 m: from {}").format(
                            _compass(hour.direction_120m)
                        )
                    )
                if column == 0:
                    item.setData(qenum(Qt, "ItemDataRole.UserRole"), hour.time)
                self.table.setItem(row, column, item)
        # The hour selected before, or the one to look at first.
        if not self._select_time(selected):
            self._select_day()
        self.table.blockSignals(False)
        self.status_label.setText(self._status(forecast))
        self.stateChanged.emit()

    # ------------------------------------------------------------------
    # The day of the mission (core/weather_window.py)
    # ------------------------------------------------------------------
    def day_changed(self) -> None:
        """Another day for the mission: its windows, and the table on it. The
        maps shown follow, when the section is looked at."""
        self._show_windows()
        self.table.blockSignals(True)
        self._select_day()
        self.table.blockSignals(False)
        self.update_forecast_map()
        self._place_to_follow = True
        if self.isVisible():
            self._follow_place()
        self.stateChanged.emit()

    def _select_time(self, time: str | None) -> bool:
        """Select an hour of the table and bring it at the top; False if it is
        not there."""
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if time and item.data(qenum(Qt, "ItemDataRole.UserRole")) == time:
                self.table.selectRow(row)
                self.table.scrollToItem(
                    item, qenum(QAbstractItemView, "ScrollHint.PositionAtTop")
                )
                return True
        return False

    def _select_day(self) -> None:
        """The hour to look at first: of the day of the mission, else now."""
        time = None
        if self._day is not None and self.forecast is not None:
            day = self._day()
            time = weather_window.first_hour(self.forecast, day, self._weather(day))
        if not self._select_time(time) and self.table.rowCount():
            self.table.selectRow(0)
            self.table.scrollToTop()

    def is_current(self, hours: float = OLD_FORECAST_HOURS) -> bool:
        """The forecast shown is the one of the place, received less than this
        ago."""
        if self.forecast is None or not self.forecast.upcoming():
            return False
        age = self.forecast.age_hours()
        return age is not None and age < hours and not self._is_elsewhere(self.forecast)

    def reaches(self, day: date) -> bool:
        """The forecasts go as far as this day (and it is not over)."""
        return 0 <= (day - date.today()).days < wind.FORECAST_DAYS

    def flight_state(self) -> State | None:
        """What the forecast says of the day of the mission, in a few words; None
        when there is nothing to ask (section turned off, day over)."""
        day = self._day() if self._day is not None else date.today()
        if not preferences.wind_enabled() or day < date.today():
            return None
        if self._busy:
            return State(BUSY, self.tr("asking…"))
        text = self._windows_text()
        if not self.reaches(day):
            first = day - timedelta(days=wind.FORECAST_DAYS - 1)
            return State(
                TODO, self.tr("from {}").format(messages.day_text(first)), text
            )
        weather = self._weather(day) if self.is_current() else None
        if weather is None:
            again = self.forecast is not None and not self._is_elsewhere(self.forecast)
            return State(
                TODO,
                self.tr("to refresh") if again else self.tr("to ask"),
                self.status_label.text(),
            )
        if not weather.windows:
            return State(ALERT, self.tr("no favoured hour"), text)
        windows = ", ".join(
            f"{w.start:%H:%M}–{w.end:%H:%M}" for w in weather.windows[:2]
        )
        if len(weather.windows) > 2:
            windows += "…"
        return State(DONE, windows, text)

    def _weather(self, day: date):
        """What the forecast shown says of a day, None for nothing."""
        return weather_window.day_weather(
            self.forecast, day, preferences.wind_limit_kmh()
        )

    def _show_windows(self) -> None:
        text = self._windows_text()
        self.window_label.setText(text)
        self.window_label.setVisible(bool(text))

    def _windows_text(self) -> str:
        """The windows of the day of the mission, in words; "" when there is
        nothing to say (day past, no forecast, forecast of another place)."""
        today = date.today()
        if self._day is None or self._day() < today:
            return ""
        day = self._day()
        written = messages.day_text(day)
        first = day - timedelta(days=wind.FORECAST_DAYS - 1)
        if first > today:
            return self.tr(
                "{} is out of reach of the forecast ({} days, today included): look "
                "again from {}."
            ).format(written, wind.FORECAST_DAYS, messages.day_text(first))
        if (
            self.forecast is None
            or self._is_elsewhere(self.forecast)
            or not self.forecast.upcoming()  # said by the status line
        ):
            return ""
        weather = self._weather(day)
        if weather is None:
            return self.tr("The forecast shown does not reach {}: refresh it.").format(
                written
            )
        limit = preferences.wind_limit_kmh()
        conditions = (
            self.tr("by day, without rain, wind and gusts up to {} km/h").format(limit)
            if limit
            else self.tr("by day, without rain")
        )
        if weather.windows:
            text = self.tr("Favoured by the forecast on {}: {} ({}).").format(
                written,
                ", ".join(f"{w.start:%H:%M}–{w.end:%H:%M}" for w in weather.windows),
                conditions,
            )
        else:
            text = self.tr("No hour favoured by the forecast on {} ({}).").format(
                written, conditions
            )
        if weather.incomplete:
            text += " " + self.tr("Some hours or heights of that day have no value.")
        return text

    def _millimetres(self, value: float | None) -> str:
        """The precipitation of a cell of the table: "", "0" or "1.5"."""
        if value is None:
            return ""
        if value == 0:
            return "0"
        return self.locale().toString(float(value), "f", 1)

    def _is_elsewhere(self, forecast: wind.Forecast) -> bool:
        """The forecast is the one of another place than the one chosen."""
        point = self.point()
        return point is not None and (
            verification.haversine_km(*point, forecast.lon, forecast.lat)
            > OTHER_PLACE_KM
        )

    def _status(self, forecast: wind.Forecast) -> str:
        if not forecast.upcoming():
            # The table is empty: say why.
            last = forecast.utc(forecast.hours[-1].time) if forecast.hours else None
            if last is not None and last > datetime.now(timezone.utc):
                return "⚠ " + self.tr("The service gives no wind there.")
            # Kept from some days ago.
            return "⚠ " + self.tr(
                "The last forecast received is over: click Refresh for a new one."
            )
        parts = []
        age = forecast.age_hours()
        if age is not None:
            received = datetime.fromisoformat(forecast.retrieved).astimezone()
            if age < 1:
                ago = self.tr("{} min ago").format(max(0, round(age * 60)))
            else:
                ago = self.tr("{} h ago").format(round(age))
            parts.append(self.tr("Received {} ({})").format(f"{received:%H:%M}", ago))
        if forecast.elevation is not None:
            parts.append(
                self.tr("altitude of the cell {} m").format(round(forecast.elevation))
            )
        text = " · ".join(parts)
        if age is not None and age >= OLD_FORECAST_HOURS:
            text = (
                "⚠ " + self.tr("Old forecast: refresh it before flying.") + " " + text
            )
        if self._is_elsewhere(forecast):
            text = "⚠ " + self.tr("Forecast of another place: refresh it.") + " " + text
        return text

    # ------------------------------------------------------------------
    # The maps: the one chosen, its hour and its height
    # ------------------------------------------------------------------
    def map_kind(self) -> str:
        """Map chosen in the list: :data:`OPEN_METEO`, or a map of AROME
        (core/arome.py ``KIND_*``)."""
        return self.map_combo.currentData()

    def choose_map(self, kind: str) -> None:
        self.map_combo.setCurrentIndex(self.map_combo.findData(kind))

    def selected_time(self) -> str | None:
        """Hour selected in the table (as in the forecast), or None."""
        rows = (
            self.table.selectionModel().selectedRows()
            if self.table.selectionModel()
            else []
        )
        if not rows:
            return None
        item = self.table.item(rows[0].row(), 0)
        return item.data(qenum(Qt, "ItemDataRole.UserRole")) if item else None

    def selected_valid(self) -> datetime:
        """The hour of the maps of AROME, in UTC: the one selected in the table,
        or the current one when it has none (Open-Meteo did not answer)."""
        time = self.selected_time()
        valid = self.forecast.utc(time) if time and self.forecast else None
        return valid or datetime.now(timezone.utc).replace(
            minute=0, second=0, microsecond=0
        )

    def _hour_changed(self) -> None:
        """Another hour in the table: the maps shown follow."""
        self.update_forecast_map()
        self._sync_maps()

    def _offer_heights(self) -> None:
        """The heights of the wind of the source chosen, with its last one."""
        kind = self.map_kind()
        self.height_combo.blockSignals(True)
        self.height_combo.clear()
        for height in wind.HEIGHTS if kind == OPEN_METEO else arome.HEIGHTS:
            self.height_combo.addItem(self.tr("{} m").format(height), height)
        if kind in self._heights:
            self.height_combo.setCurrentIndex(
                self.height_combo.findData(self._heights[kind])
            )
        self.height_combo.blockSignals(False)

    def _height_changed(self) -> None:
        kind = self.map_kind()
        if kind in self._heights:
            self._heights[kind] = int(self.height_combo.currentData())
        self._hour_changed()

    def _map_chosen(self) -> None:
        """Another map in the list: if it is in the project, it takes the hour
        selected. Nothing else is asked before **Show**."""
        preferences.set_weather_map(self.map_kind())
        self._say_map("")
        self._offer_heights()
        self._update_map_controls()
        self._hour_changed()

    def _update_map_controls(self) -> None:
        """What the row of the maps offers: **Show**, greyed out of the area of
        AROME and while this map is asked, or a key to add."""
        kind = self.map_kind()
        of_arome = kind != OPEN_METEO
        keyed = not of_arome or preferences.has_meteofrance_key()
        self.key_label.setVisible(not keyed)
        self.key_button.setVisible(not keyed and self._settings_opener is not None)
        self.map_button.setVisible(keyed)
        self.height_combo.setVisible(keyed and kind in self._heights)
        covered = not of_arome or self._point_covered()
        if not covered:
            tip = self.tr(
                "The point is out of the area of AROME (metropolitan France and "
                "its neighbours)."
            )
        elif kind == OPEN_METEO:
            tip = self.tr(
                "Arrows of the wind on a grid of {0} × {0} points around the "
                "point, for the hour selected in the table (one request, and one "
                "more for the table when it is empty or for another place)"
            ).format(wind.GRID_SIZE)
        elif kind == arome.KIND_WIND:
            tip = self.tr(
                "Arrows of the wind on the cells of the AROME model around the "
                "point, for the hour selected in the table (Météo-France)"
            )
        else:
            tip = self.tr(
                "Coloured grid of the AROME model, 30 km wide around the point, "
                "for the hour selected in the table (Météo-France)"
            )
        self.map_button.setToolTip(tip)
        asked = (
            self._grid_busy
            if kind == OPEN_METEO
            else self._arome.busy and self._adding == kind
        )
        self.map_button.setEnabled(
            preferences.wind_enabled()
            and keyed
            and covered
            and not asked
            and self._map_waiting != kind
        )

    def make_map(self) -> bool:
        """**Show**: draw the map chosen around the point, for the hour selected
        in the table.

        When the table has no hour (no forecast yet, or one that is over) or is
        the one of another place, its forecast is asked first, and the map
        follows.

        :return: False if nothing was asked (turned off, no key, already asked,
            no point, point out of the model).
        """
        kind = self.map_kind()
        if (
            not preferences.wind_enabled()
            or self._map_waiting == kind
            or (kind == OPEN_METEO and self._grid_busy)
        ):
            return False
        if kind != OPEN_METEO and (
            not preferences.has_meteofrance_key()
            or (self._arome.busy and self._adding == kind)
        ):
            return False
        if not self._take_point():
            self._say_map(self.tr("Choose a point first."))
            return False
        if kind != OPEN_METEO and not self._point_covered():
            self._say_map(self.tr("No map: the point is out of the area of AROME."))
            return False
        if (
            not self._busy
            and self.selected_time() is not None
            and not self._is_elsewhere(self.forecast)
        ):
            return self._ask_map(kind)
        self._map_waiting = kind
        self._update_map_controls()
        return self._busy or self.refresh()

    def _ask_map(self, kind: str) -> bool:
        if kind == OPEN_METEO:
            return self._ask_grid()
        area = self._area_at_point(kind)
        if area is None:  # the point changed in the meantime
            self._update_map_controls()
            return False
        if kind == arome.KIND_WIND:
            self._arrows_asked = AROME
        self.areas[kind] = area
        self._settled.pop(kind, None)
        self._adding = kind
        self._sync_maps()
        return True

    # ------------------------------------------------------------------
    # Wind arrows of Open-Meteo
    # ------------------------------------------------------------------
    def grid_step(self, lon: float, lat: float) -> int:
        """1 km, or more to cover the FlyPath mission around the point."""
        box = offline_gui.flypath_box(self.project())
        if box is None:
            return wind.GRID_STEP_M
        x, y = offline.lonlat_to_mercator(lon, lat)
        if not (box.xmin <= x <= box.xmax and box.ymin <= y <= box.ymax):
            return wind.GRID_STEP_M
        return wind.grid_step(*box.ground_size())

    def _ask_grid(self) -> bool:
        """Ask the forecasts of the grid of the arrows (one request)."""
        lon, lat = self.point()
        points = wind.grid_points(lon, lat, self.grid_step(lon, lat))
        url = wind.grid_url(points, preferences.open_meteo_key())
        self._grid_busy = True
        self._arrows_asked = OPEN_METEO
        if self._adding == arome.KIND_WIND:
            self._adding = ""
        self._update_map_controls()
        self._say_map(self.tr("Asking Open-Meteo for the wind map…"))
        self._fetch(
            url, lambda content, error: self._grid_received(points, content, error)
        )
        return True

    def _grid_received(self, points, content: bytes | None, error: str) -> None:
        if self._closed:
            return
        self._grid_busy = False
        self._update_map_controls()
        # Arrows of AROME were asked in the meantime: they are the ones wanted.
        if self._arrows_asked != OPEN_METEO:
            return
        retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            if content is None:
                raise ValueError(error or self.tr("no answer"))
            forecasts = wind.parse_grid(json.loads(content.decode("utf-8")), retrieved)
        except (ValueError, UnicodeDecodeError) as exc:
            self._say_map(self.tr("No wind map: {}.").format(exc))
            return
        self.grid = (forecasts, points)
        layer = self.update_forecast_map(add=True)
        if layer is None:
            self._say_map(
                self.tr("No wind map: the hour selected is not in the forecast.")
            )
            return
        # The arrows of the map are now these ones.
        self.areas.pop(arome.KIND_WIND, None)
        self._say_map(self._sight_note(layer))

    def update_forecast_map(self, add: bool = False):
        """Draw the hour selected in the table in the layer of the arrows, if
        they are those of Open-Meteo (updated if the layer is in the project;
        added only if ``add``).

        :return: the layer, or None.
        """
        time = self.selected_time()
        if self.grid is None or time is None:
            return None
        forecasts, points = self.grid
        height = self._heights[OPEN_METEO]
        cells = wind.grid_at(
            forecasts, points, time, height, preferences.wind_limit_kmh()
        )
        if not cells:
            return None
        return wind_map.show(
            cells,
            time,
            height,
            preferences.wind_limit_kmh(),
            project=self.project(),
            add=add,
        )

    # ------------------------------------------------------------------
    # Maps of AROME (Météo-France)
    # ------------------------------------------------------------------
    def _point_covered(self) -> bool:
        """The point (if chosen) is in the area of the AROME model."""
        point = self.point()
        return point is None or arome.covers(*point)

    def arome_box(self, lon: float, lat: float, half_side: int = arome.HALF_SIDE_M):
        """Area of an AROME map: ``half_side`` metres around the point (4 km
        for the wind), or more to cover the FlyPath mission around it."""
        half_width = half_height = half_side
        box = offline_gui.flypath_box(self.project())
        if box is not None:
            x, y = offline.lonlat_to_mercator(lon, lat)
            if box.xmin <= x <= box.xmax and box.ymin <= y <= box.ymax:
                width, height = box.ground_size()
                half_width = min(arome.MAX_HALF_SIDE_M, max(half_width, width))
                half_height = min(arome.MAX_HALF_SIDE_M, max(half_height, height))
        return arome.box(lon, lat, half_width, half_height)

    def _area_at_point(self, kind: str):
        """Area of a map of AROME around the point; None out of the model."""
        point = self.point()
        if point is None or not arome.covers(*point):
            return None
        return self.arome_box(
            *point,
            arome.HALF_SIDE_M if kind == arome.KIND_WIND else arome.GRID_HALF_SIDE_M,
        )

    def _area_at_place(self, kind: str):
        """Area a map already asked goes to: around the place of the mission,
        or its own when the place is the map itself, which moves all the time,
        or is out of the model."""
        area = None
        if getattr(self.picker, "is_fixed", True):
            area = self._area_at_point(kind)
        return area or self.areas[kind]

    def _sight_note(self, layer) -> str:
        """Said when what was just asked is drawn where the map is not: the map
        was moved, the place of the mission was not."""
        if layer is None or self._canvas is None:
            return ""
        view = self._canvas.mapSettings()
        try:
            extent = QgsCoordinateTransform(
                layer.crs(), view.destinationCrs(), self.project()
            ).transformBoundingBox(layer.extent())
        except QgsCsException:
            return ""
        shown = view.visibleExtent()
        if shown.isEmpty() or extent.intersects(shown):
            return ""
        return "⚠ " + self.tr(
            "Drawn around the place of the mission, out of sight on the map."
        )

    def _layer(self, kind: str):
        """The layer of a map of AROME in the project, or None."""
        if kind == arome.KIND_WIND:
            return wind_map.find_layer(self.project())
        return weather_map.find_layer(kind, self.project())

    def _is_followed(self, kind: str) -> bool:
        """A map already shown takes the hour selected if it is the one chosen in
        the list, or if it is ticked in the layer tree."""
        layer = self._layer(kind)
        if layer is None:
            return False
        node = self.project().layerTreeRoot().findLayer(layer.id())
        return kind == self.map_kind() or (node is not None and node.isVisible())

    def _job(self, kind: str) -> tuple:
        """What a map of AROME has to show now: (kind, time in UTC, height,
        area); the height is None for the coloured maps."""
        return kind, self.selected_valid(), self._heights.get(kind), self.areas[kind]

    def _sync_maps(self) -> None:
        """Ask Météo-France the maps that do not show what they have to: the one
        asked with **Show**, then those shown, after another hour, height or
        place. One at a time: each answer calls this again, so that the choices
        made while one comes are the ones drawn."""
        if self._arome.busy or self._closed:
            return
        order = [self._adding, self.map_kind(), *self.areas]
        for kind in dict.fromkeys(k for k in order if k in self.areas):
            if kind not in self.areas or self._job(kind) == self._settled.get(kind):
                continue
            if kind == self._adding or self._is_followed(kind):
                self._load_map(self._job(kind))
            if self._arome.busy:
                break
        self._update_map_controls()

    def _load_map(self, job: tuple) -> None:
        """Ask one map of AROME (at once if already received)."""
        kind, valid, height, area = job
        key = preferences.meteofrance_key()
        if not key:
            self._settled[kind] = job
            self._adding = ""
            self._say_map(self.tr("No map: the Météo-France key cannot be read."))
            return
        if self._arome.cached(valid, height, area, kind) is None:
            self._tell(kind, self.tr("Asking Météo-France for the map…"))
        self._arome.load(
            valid,
            height,
            area,
            key,
            lambda result: self._arome_received(job, result),
            kind=kind,
        )

    def _say_map(self, text: str) -> None:
        """The line under the row of the maps; no empty line for nothing."""
        self.map_status_label.setText(text)
        self.map_status_label.setVisible(bool(text))

    def _tell(self, kind: str, text: str) -> None:
        """The line under the maps is about the one asked or chosen, not about
        another one that follows the hour."""
        if kind in (self._adding, self.map_kind()):
            self._say_map(text)

    def _arome_received(self, job: tuple, result) -> None:
        if self._closed:
            return
        kind = job[0]
        failed = isinstance(result, arome_loader.Failure)
        if failed and result.kind in (arome.ERROR_KEY, arome.ERROR_QUOTA):
            # It would be the same for the others.
            self._tell(kind, self.tr("No map: {}.").format(self._arome_reason(result)))
            self._adding = ""
            for other in list(self.areas):
                self._settled[other] = self._job(other)
                if self._layer(other) is None:
                    del self.areas[other]
            self._update_map_controls()
            return
        # Otherwise taken over by the arrows of Open-Meteo, or another hour,
        # height or place was chosen while it was coming.
        if kind in self.areas and self._job(kind) == job:
            self._settled[kind] = job
            add = kind == self._adding
            if failed:
                self._tell(
                    kind, self.tr("No map: {}.").format(self._arome_reason(result))
                )
                if self._layer(kind) is None:
                    del self.areas[kind]
            else:
                # The hour as the table writes it: local to the point.
                time = self.selected_time() or (
                    job[1]
                    .astimezone()
                    .replace(tzinfo=None)
                    .isoformat(timespec="minutes")
                )
                if kind == arome.KIND_WIND:
                    self._show_wind(result, job[2], time, add)
                else:
                    self._show_grid(kind, result, job, time, add)
            if add:
                self._adding = ""
        self._sync_maps()

    def _show_wind(self, result, height: int, time: str, add: bool) -> None:
        cells = arome.cells(
            result.u,
            result.v,
            result.gusts,
            result.geotransform,
            preferences.wind_limit_kmh(),
        )
        layer = wind_map.show(
            cells,
            time,
            height,
            preferences.wind_limit_kmh(),
            project=self.project(),
            add=add,
            source="AROME",
        )
        if layer is not None:
            # The arrows of the map are now these ones.
            self.grid = None
            note = self._sight_note(layer) if add else ""
            self._tell(arome.KIND_WIND, f"{self._run_text(result.run)} {note}".strip())

    def _show_grid(self, kind: str, result, job, time: str, add: bool) -> None:
        _kind, valid, _height, area = job
        # Nothing is written for a layer the user removed.
        if not add and weather_map.find_layer(kind, self.project()) is None:
            return
        values = result.values
        if kind == arome.KIND_TEMPERATURE:
            values = arome.celsius(values)
        path = weather_map.raster_path(kind, valid, result.run, area)
        try:
            weather_map.purge()
            weather_map.write_raster(path, values, result.geotransform)
        except (OSError, RuntimeError) as exc:  # RuntimeError: GDAL
            self._tell(kind, self.tr("No map: {}.").format(exc))
            return
        layer = weather_map.show(kind, path, time, project=self.project(), add=add)
        if layer is None:
            self._tell(
                kind,
                self.tr("No map: {}.").format(self.tr("the raster cannot be read")),
            )
            return
        here = None
        if self.point() is not None:
            here = arome.value_at(values, result.geotransform, *self.point())
        text = self._summary(kind, here, arome.value_range(values))
        note = self._sight_note(layer) if add else ""
        self._tell(kind, f"{text} {self._run_text(result.run)} {note}".strip())

    def _run_text(self, run: datetime) -> str:
        return self.tr("AROME run of {}.").format(f"{run.astimezone():%d/%m %H:%M}")

    def _summary(self, kind: str, here: float | None, extremes) -> str:
        """The numbers of a coloured map: at the point, and on the map."""
        if extremes is None:
            return ""
        low, high = extremes
        parts = []
        if kind == arome.KIND_TEMPERATURE:
            if here is not None:
                parts.append(self.tr("At the point: {} °C.").format(round(here)))
            parts.append(
                self.tr("On the map: {} to {} °C.").format(round(low), round(high))
            )
        elif kind == arome.KIND_PRECIPITATION:
            if high < weather_map.DRY_MM:
                return self.tr("No precipitation forecast on the map in this hour.")
            if here is not None:
                parts.append(
                    self.tr("At the point: {} mm in the hour.").format(
                        self.locale().toString(float(here), "f", 1)
                    )
                )
            parts.append(
                self.tr("On the map: up to {} mm.").format(
                    self.locale().toString(float(high), "f", 1)
                )
            )
        else:
            if here is not None:
                parts.append(
                    self.tr("At the point: {} at the lowest.").format(
                        self._distance(here)
                    )
                )
            parts.append(self.tr("On the map: down to {}.").format(self._distance(low)))
        return " ".join(parts)

    def _distance(self, metres: float) -> str:
        """A visibility: "800 m", "3.5 km", "20 km or more"."""
        if metres >= 19_999:  # the largest value of the model is about 20 km
            return self.tr("20 km or more")
        if metres < 1000:
            return self.tr("{} m").format(round(metres / 10) * 10)
        digits = 1 if metres < 10_000 else 0
        return self.tr("{} km").format(
            self.locale().toString(metres / 1000, "f", digits)
        )

    def _arome_reason(self, failure) -> str:
        texts = {
            arome.ERROR_KEY: self.tr(
                "Météo-France refuses the key (expired, or not subscribed to "
                "the AROME model API)"
            ),
            arome.ERROR_QUOTA: self.tr(
                "too many requests to Météo-France, try again in a minute"
            ),
            arome.ERROR_MISSING: self.tr("AROME does not have this hour yet"),
            "range": self.tr("AROME does not go as far as this hour"),
        }
        text = texts.get(failure.kind)
        if text is None:
            text = self.tr("Météo-France does not answer ({})").format(
                failure.detail or "?"
            )
        return text

    def shutdown(self) -> None:
        """The plugin is unloaded: the page's own picker leaves the map
        (a shared one is shut down by the Mission tab)."""
        self._closed = True
        if self._own_picker:
            self.picker.shutdown()
