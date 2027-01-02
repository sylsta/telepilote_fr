# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Weather* section of the Mission tab, one block per source.

Layout (narrow panel, scrolled when it does not fit)::

    ┌ Forecast at the point – Open-Meteo ───────────────────────────┐
    │ ⚠ Free Open-Meteo service: non-commercial use only…  (no key) │
    │ Forecast for a model cell, not a measurement…                 │
    │ [                         Refresh                           ] │
    │ Favoured by the forecast on 2027-01-03: 09:00–12:00 (by day…) │
    │ Hour  10 m  80 m  120 m  Gusts  Dir.  °C  Rain                │
    │ 14:00  12    18    22     25    ↗ SW  11   0     km/h; above  │
    │ …                        **45**                  the limit:   │
    │ Received 13:05 (12 min ago) · altitude 27 m      orange, bold │
    │ Wind arrows on the map  [120 m ▾] [Show]                      │
    │ Data: Open-Meteo.com (CC BY 4.0), Météo-France models         │
    └───────────────────────────────────────────────────────────────┘
    ┌ AROME maps – Météo-France ────────────────────────────────────┐
    │ Map   [Wind ▾] [100 m ▾]                                      │
    │ Hour  [Today 14:00 ▾]                                         │
    │ [                          Show                             ] │
    │ Data: Météo-France AROME (Licence Ouverte 2.0)                │
    └───────────────────────────────────────────────────────────────┘

Without a key of Météo-France, the second block says what it would give and
holds a button to the settings.

* the two blocks do not depend on each other: the table and its arrows are
  Open-Meteo, the maps of the second block are Météo-France, each with its
  own hour and heights;
* the table opens on the day of the mission, at the first window the forecast
  favours (core/weather_window.py), written above it; a day out of reach of the
  forecast is said so, with the day to look again from;
* a map of AROME shown follows the place of the mission, as it follows the hour
  and the height chosen;
* a forecast is asked only on **Refresh** (one request), never on its own
  nor when the map moves: the free service has fair-use limits;
* the point is the one of the place of the Mission tab
  (gui/area_picker.py ``PlacePoint``: the point, the take-off point of the
  flight zone, or the centre of the area), said at the top; used alone
  (tests), the page makes its own point picker;
* the last forecast is kept (personal library) and shown again without
  network, with its age, never as a fresh one;
* the indicative limit and the keys are in the settings; the page can be
  turned off there (no request at all then);
* **Show** of the first block draws the wind as arrows: it asks the
  forecast of a grid of 5 × 5 points around the point (one request,
  core/wind.py), drawn by gui/wind_map.py for the hour selected in the table
  and the height chosen; another hour or height updates the layer without a
  new request;
* **Show** of the second block draws a map of the AROME model (core/arome.py,
  gui/arome_loader.py): the wind (one arrow per cell, at 10, 20, 50 or
  100 m), the temperature, the precipitation or the visibility as coloured
  grids (gui/weather_map.py). Each hour is asked when chosen, for the map
  chosen, as long as its layer is in the project;
* the wind arrows are one layer of the project, whichever block drew them
  last (its name says when they come from AROME); the hour and height of the
  other block then leave it alone.
"""

from __future__ import annotations

import contextlib
import json
from datetime import date, datetime, timedelta, timezone

from qgis.core import QgsCoordinateTransform, QgsCsException, QgsProject
from qgis.PyQt.QtCore import QCoreApplication, QDate, Qt
from qgis.PyQt.QtGui import QBrush, QColor, QFont, QPalette
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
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

#: Hours offered for the maps of AROME, from the current one (the model goes
#: to 51 hours after its run).
AROME_HOURS = 48

#: Sources of the wind arrows of the map.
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
        #: Area of the arrows of AROME (west, south, east, north), or None
        #: when the arrows of the map are not its own.
        self.arome_area: tuple[float, float, float, float] | None = None
        #: The block that asked for arrows last (:data:`OPEN_METEO`,
        #: :data:`AROME`): the answer of the other one is not drawn over it.
        self._arrows_asked = ""
        #: The arrows of Open-Meteo wait for the forecast asked before them.
        self._arrows_waiting = False
        #: Areas of the coloured maps asked, by kind (core/arome.py).
        self.grid_areas: dict[str, tuple[float, float, float, float]] = {}
        self._arome = arome_loader.AromeLoader(arome_request)
        #: The place changed while the section was hidden.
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
        blocks = QVBoxLayout(content)
        blocks.setContentsMargins(0, 0, 0, 0)
        blocks.addWidget(self._forecast_block(), 1)
        blocks.addWidget(self._arome_block())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(qenum(QFrame, "Shape.NoFrame"))
        scroll.setWidget(content)

        layout = QVBoxLayout(self)
        self.intro_label = style.intro_label(
            self.tr(
                "Forecast at the place, hour by hour; maps of the wind, the "
                "temperature and the rain."
            )
        )
        layout.addWidget(self.intro_label)
        layout.addWidget(self.off_label)
        if self._own_picker:
            layout.addWidget(self.picker)
        layout.addWidget(self.place_label)
        layout.addWidget(scroll, 1)

        self.refresh_button.clicked.connect(lambda: self.refresh())
        self.forecast_map_button.clicked.connect(lambda: self.make_forecast_map())
        self.table.itemSelectionChanged.connect(lambda: self.update_forecast_map())
        self.forecast_height_combo.currentIndexChanged.connect(
            lambda *_: self.update_forecast_map()
        )
        self.arome_button.clicked.connect(lambda: self.make_arome_map())
        self.arome_key_button.clicked.connect(lambda: self._open_settings())
        self.arome_kind_combo.currentIndexChanged.connect(
            lambda *_: self._kind_chosen()
        )
        for combo in (self.arome_height_combo, self.arome_hour_combo):
            combo.currentIndexChanged.connect(lambda *_: self.update_arome_map())
        self.picker.failed.connect(self.status_label.setText)
        # A point out of the AROME model: no map of Météo-France there.
        self.picker.changed.connect(lambda: self._place_changed())

    def _place_changed(self) -> None:
        """Another point: the maps offered there, and a forecast shown for
        another place said so (nothing is asked)."""
        self._update_arome_controls()
        self._show_place()
        self._show_windows()
        if self.forecast is not None and not self._busy:
            self.status_label.setText(self._status(self.forecast))
        # A map of AROME on the screen goes to the new place; asked when the
        # section is looked at, not behind another one.
        self._place_to_follow = True
        if self.isVisible():
            self._follow_place()

    def _follow_place(self) -> None:
        self._place_to_follow = False
        kind = self.map_kind()
        if self._arome_area(kind) not in (None, self._area_at_place(kind)):
            self.update_arome_map()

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

    def _height_combo(self, heights, tooltip: str) -> QComboBox:
        """A list of heights, the highest chosen."""
        combo = QComboBox()
        for height in heights:
            combo.addItem(self.tr("{} m").format(height), height)
        combo.setCurrentIndex(len(heights) - 1)
        combo.setToolTip(tooltip)
        return combo

    def _forecast_block(self) -> QGroupBox:
        """The block of Open-Meteo: the table at the point, its arrows."""
        box = QGroupBox(self.tr("Forecast at the point – Open-Meteo"))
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
        # A few hours stay readable; more when the panel is tall.
        self.table.setMinimumHeight(150)
        self.status_label = style.WrappedHelpLabel("")

        self.forecast_height_combo = self._height_combo(
            wind.HEIGHTS, self.tr("Height of the wind on the map")
        )
        self.forecast_map_button = QPushButton(self.tr("Show"))
        self.forecast_map_button.setToolTip(
            self.tr(
                "Arrows of the wind on a grid of {0} × {0} points around the "
                "point, for the hour selected in the table (one request, and one "
                "more for the table when it is empty or for another place)"
            ).format(wind.GRID_SIZE)
        )
        map_row = QHBoxLayout()
        map_row.addWidget(QLabel(self.tr("Wind arrows")))
        map_row.addWidget(self.forecast_height_combo)
        map_row.addWidget(self.forecast_map_button, 1)

        self.attribution_label = style.WrappedHelpLabel(
            self.tr("Data: {} (CC BY 4.0), Météo-France models").format(
                '<a href="https://open-meteo.com">Open-Meteo.com</a>'
            )
        )
        self.attribution_label.setTextFormat(qenum(Qt, "TextFormat.RichText"))
        self.attribution_label.setOpenExternalLinks(True)

        layout = QVBoxLayout(box)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self.licence_label)
        layout.addWidget(self.caveat_label)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.window_label)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.status_label)
        layout.addLayout(map_row)
        layout.addWidget(self.attribution_label)
        return box

    def _arome_block(self) -> QGroupBox:
        """The block of Météo-France: the maps of the AROME model."""
        box = QGroupBox(self.tr("AROME maps – Météo-France"))
        self.arome_hint_label = style.WrappedHelpLabel(
            self.tr(
                "Detailed wind, temperature, precipitation and visibility as "
                "maps, with a free key of Météo-France."
            )
        )
        self.arome_key_button = QPushButton(self.tr("Add a key…"))
        self.arome_key_button.setToolTip(self.tr("Open the settings, group Weather"))

        self.arome_kind_combo = QComboBox()
        for kind, label in (
            (arome.KIND_WIND, self.tr("Wind")),
            (arome.KIND_TEMPERATURE, self.tr("Temperature")),
            (arome.KIND_PRECIPITATION, self.tr("Precipitation")),
            (arome.KIND_VISIBILITY, self.tr("Visibility")),
        ):
            self.arome_kind_combo.addItem(label, kind)
        self.arome_height_combo = self._height_combo(
            arome.HEIGHTS, self.tr("Height of the wind on the map")
        )
        self.arome_hour_combo = QComboBox()
        self.arome_hour_combo.setToolTip(
            self.tr("Hour of the map, in the time of this computer")
        )
        self.arome_button = QPushButton(self.tr("Show"))

        # The controls, hidden together without a key.
        self.arome_controls = QWidget()
        kind_row = QHBoxLayout()
        kind_row.addWidget(self.arome_kind_combo, 1)
        kind_row.addWidget(self.arome_height_combo)
        form = QFormLayout()
        form.addRow(self.tr("Map"), kind_row)
        form.addRow(self.tr("Hour"), self.arome_hour_combo)
        controls = QVBoxLayout(self.arome_controls)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.addLayout(form)
        controls.addWidget(self.arome_button)

        self.arome_status_label = style.WrappedHelpLabel("")
        self.arome_attribution_label = style.WrappedHelpLabel(
            self.tr("Data: Météo-France AROME (Licence Ouverte 2.0)")
        )

        layout = QVBoxLayout(box)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self.arome_hint_label)
        layout.addWidget(self.arome_key_button)
        layout.addWidget(self.arome_controls)
        layout.addWidget(self.arome_status_label)
        layout.addWidget(self.arome_attribution_label)
        return box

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
        key of Météo-France, hours of its maps."""
        enabled = preferences.wind_enabled()
        self.licence_label.setVisible(enabled and not preferences.has_open_meteo_key())
        self.licence_label.setStyleSheet(
            f"color: {style.css(style.warning_color(self))};"
        )
        self.off_label.setVisible(not enabled)
        if not preferences.has_meteofrance_key():
            self.arome_area = None
            self.grid_areas.clear()
        self._offer_hours()
        self._show_place()
        self._update_arome_controls()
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
        # Arrows of AROME asked in the meantime are the ones wanted.
        arrows = self._arrows_waiting and self._arrows_asked == OPEN_METEO
        self._arrows_waiting = False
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
            return
        # The forecast is shown even when it cannot be kept (disk full).
        with contextlib.suppress(OSError):
            wind.save_last(preferences.personal_root(), data, retrieved)
        self.refresh_state()
        self.show_forecast(forecast)
        if arrows and self.table.rowCount():
            self._ask_grid()

    def _update_forecast_map_button(self) -> None:
        """One request of arrows at a time. Without a forecast, whose hours
        are those of the arrows, **Show** asks it first."""
        self.forecast_map_button.setEnabled(
            preferences.wind_enabled()
            and not self._grid_busy
            and not self._arrows_waiting
        )

    def show_forecast(self, forecast: wind.Forecast | None) -> None:
        """Fill the table and the status line."""
        self.forecast = forecast
        # Here, not in refresh_state: a new forecast arrives after it.
        self._update_forecast_map_button()
        selected = self.selected_time()
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self._show_windows()
        if forecast is None:
            self.table.blockSignals(False)
            self.status_label.setText(
                self.tr("No forecast yet: choose a point and click Refresh.")
            )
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

    # ------------------------------------------------------------------
    # The day of the mission (core/weather_window.py)
    # ------------------------------------------------------------------
    def day_changed(self) -> None:
        """Another day for the mission: its windows, and the table on it."""
        self._show_windows()
        self._select_day()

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
    # Wind arrows of Open-Meteo
    # ------------------------------------------------------------------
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

    def grid_step(self, lon: float, lat: float) -> int:
        """1 km, or more to cover the FlyPath mission around the point."""
        box = offline_gui.flypath_box(self.project())
        if box is None:
            return wind.GRID_STEP_M
        x, y = offline.lonlat_to_mercator(lon, lat)
        if not (box.xmin <= x <= box.xmax and box.ymin <= y <= box.ymax):
            return wind.GRID_STEP_M
        return wind.grid_step(*box.ground_size())

    def make_forecast_map(self) -> bool:
        """Draw the arrows of Open-Meteo around the point, from a grid of
        forecasts.

        They are those of the hour selected in the table: when it has none (no
        forecast yet, or one that is over) or is the one of another place, its
        forecast is asked first, and the arrows follow.

        :return: False if nothing was asked (turned off, busy, no point).
        """
        if not preferences.wind_enabled() or self._grid_busy or self._arrows_waiting:
            return False
        if not self._take_point():
            self.status_label.setText(self.tr("Choose a point first."))
            return False
        if (
            not self._busy
            and self.selected_time() is not None
            and not self._is_elsewhere(self.forecast)
        ):
            return self._ask_grid()
        self._arrows_asked = OPEN_METEO
        self._arrows_waiting = True
        self._update_forecast_map_button()
        return self._busy or self.refresh()

    def _ask_grid(self) -> bool:
        """Ask the forecasts of the grid of the arrows (one request)."""
        lon, lat = self.point()
        points = wind.grid_points(lon, lat, self.grid_step(lon, lat))
        url = wind.grid_url(points, preferences.open_meteo_key())
        self._grid_busy = True
        self._arrows_asked = OPEN_METEO
        self._update_forecast_map_button()
        self.status_label.setText(self.tr("Asking Open-Meteo for the wind map…"))
        self._fetch(
            url, lambda content, error: self._grid_received(points, content, error)
        )
        return True

    def _grid_received(self, points, content: bytes | None, error: str) -> None:
        if self._closed:
            return
        self._grid_busy = False
        self._update_forecast_map_button()
        # Arrows of AROME were asked in the meantime: they are the ones wanted.
        if self._arrows_asked != OPEN_METEO:
            self.status_label.setText(
                self._status(self.forecast) if self.forecast else ""
            )
            return
        retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            if content is None:
                raise ValueError(error or self.tr("no answer"))
            forecasts = wind.parse_grid(json.loads(content.decode("utf-8")), retrieved)
        except (ValueError, UnicodeDecodeError) as exc:
            self.status_label.setText(self.tr("No wind map: {}.").format(exc))
            return
        self.grid = (forecasts, points)
        if self.update_forecast_map(add=True) is None:
            self.status_label.setText(
                self.tr("No wind map: the hour selected is not in the forecast.")
            )
            return
        # The arrows of the map are now these ones.
        self.arome_area = None
        text = self._status(self.forecast) if self.forecast else ""
        note = self._sight_note(wind_map.find_layer(self.project()))
        self.status_label.setText(f"{text} {note}".strip())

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
        height = int(self.forecast_height_combo.currentData())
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
    def map_kind(self) -> str:
        """Map chosen in the list of AROME (core/arome.py ``KIND_*``)."""
        return self.arome_kind_combo.currentData()

    def selected_valid(self) -> datetime | None:
        """Hour chosen for the maps of AROME (UTC), or None."""
        text = self.arome_hour_combo.currentData()
        return datetime.fromisoformat(text) if text else None

    def _offer_hours(self) -> None:
        """The hours of the list, from the current one; the hour chosen is
        kept while it is still to come."""
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        hours = [now + timedelta(hours=i) for i in range(AROME_HOURS)]
        combo = self.arome_hour_combo
        if combo.count() and combo.itemData(0) == hours[0].isoformat():
            return
        chosen = combo.currentData()
        today = datetime.now().astimezone().date()
        combo.blockSignals(True)
        combo.clear()
        for hour in hours:
            local = hour.astimezone()
            days = (local.date() - today).days
            if days == 0:
                day = self.tr("Today")
            elif days == 1:
                day = self.tr("Tomorrow")
            else:
                day = self.locale().toString(QDate(local.date()), "ddd d")
            combo.addItem(f"{day} {local:%H:%M}", hour.isoformat())
        combo.setCurrentIndex(max(0, combo.findData(chosen)))
        combo.blockSignals(False)

    def _point_covered(self) -> bool:
        """The point (if chosen) is in the area of the AROME model."""
        point = self.point()
        return point is None or arome.covers(*point)

    def _update_arome_controls(self) -> None:
        """What the block of Météo-France offers: a key asked for, or the
        maps, **Show** greyed out of the area of the model."""
        keyed = preferences.has_meteofrance_key()
        self.arome_hint_label.setVisible(not keyed)
        self.arome_key_button.setVisible(
            not keyed and self._settings_opener is not None
        )
        for widget in (self.arome_controls, self.arome_attribution_label):
            widget.setVisible(keyed)
        self.arome_status_label.setVisible(keyed)
        self.arome_height_combo.setVisible(self.map_kind() == arome.KIND_WIND)
        covered = self._point_covered()
        if self.map_kind() == arome.KIND_WIND:
            tip = self.tr(
                "Arrows of the wind on the cells of the AROME model around the "
                "point, for the hour chosen (Météo-France)"
            )
        else:
            tip = self.tr(
                "Coloured grid of the AROME model, 30 km wide around the point, "
                "for the hour chosen (Météo-France)"
            )
        if not covered:
            tip = self.tr(
                "The point is out of the area of AROME (metropolitan France and "
                "its neighbours)."
            )
        self.arome_button.setToolTip(tip)
        self.arome_button.setEnabled(
            preferences.wind_enabled() and keyed and covered and not self._arome.busy
        )

    def _kind_chosen(self) -> None:
        """Another map in the list: its layer, if in the project, takes the
        hour chosen."""
        self._update_arome_controls()
        self.update_arome_map()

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

    def _arome_area(self, kind: str):
        """Area of the map of AROME asked last, or None."""
        return self.arome_area if kind == arome.KIND_WIND else self.grid_areas.get(kind)

    def _set_arome_area(self, kind: str, area) -> None:
        if kind == arome.KIND_WIND:
            self.arome_area = area
        else:
            self.grid_areas[kind] = area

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
        return area or self._arome_area(kind)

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

    def make_arome_map(self) -> bool:
        """Draw the map of AROME chosen around the point, for the hour
        chosen.

        :return: False if nothing was asked (turned off, no key, busy, no
            point, point out of the model).
        """
        if (
            not preferences.wind_enabled()
            or not preferences.has_meteofrance_key()
            or self._arome.busy
        ):
            return False
        if not self._take_point():
            self.arome_status_label.setText(self.tr("Choose a point first."))
            return False
        self._offer_hours()
        kind = self.map_kind()
        area = self._area_at_point(kind)
        if area is None:
            self.arome_status_label.setText(
                self.tr("No map: the point is out of the area of AROME.")
            )
            return False
        self._set_arome_area(kind, area)
        if kind == arome.KIND_WIND:
            self._arrows_asked = AROME
        return self._load_arome(add=True)

    def update_arome_map(self, add: bool = False):
        """Draw the hour chosen in the layer of the map chosen (updated if it
        is in the project; added only if ``add``), at the place of the mission
        as it is now. It may have to be asked
        first: it is then drawn when the answer comes.

        :return: the layer, or None.
        """
        kind = self.map_kind()
        if kind == arome.KIND_WIND:
            find = wind_map.find_layer
        else:

            def find(project):
                return weather_map.find_layer(kind, project)

        # Nothing is asked for a layer the user removed.
        if self._arome_area(kind) is None or (not add and find(self.project()) is None):
            return None
        self._set_arome_area(kind, self._area_at_place(kind))
        self._load_arome(add=add)
        return find(self.project())

    def _arome_job(self):
        """(kind, time in UTC, height, area) of the AROME map to draw, or
        None; the height is None for the coloured maps."""
        kind = self.map_kind()
        valid = self.selected_valid()
        area = self._arome_area(kind)
        if area is None or valid is None:
            return None
        height = (
            int(self.arome_height_combo.currentData())
            if kind == arome.KIND_WIND
            else None
        )
        return kind, valid, height, area

    def _load_arome(self, add: bool = False) -> bool:
        """Ask Météo-France the map chosen, for the hour chosen (at once if
        already received). While one is being asked, a new choice waits: it
        is asked when the answer comes (:meth:`_arome_received`)."""
        job = self._arome_job()
        key = preferences.meteofrance_key() if job else ""
        if job is None or not key:
            if job is not None:
                self.arome_status_label.setText(
                    self.tr("No map: the Météo-France key cannot be read.")
                )
            return False
        kind, valid, height, area = job
        if self._arome.cached(valid, height, area, kind) is None:
            if self._arome.busy:
                return False
            self.arome_status_label.setText(self.tr("Asking Météo-France for the map…"))
        self.arome_button.setEnabled(False)
        # The hour as the layers write it: local, without zone.
        time = valid.astimezone().replace(tzinfo=None).isoformat(timespec="minutes")
        return self._arome.load(
            valid,
            height,
            area,
            key,
            lambda result: self._arome_received(job, time, add, result),
            kind=kind,
        )

    def _arome_received(self, job, time: str, add: bool, result) -> None:
        if self._closed:
            return
        self._update_arome_controls()
        kind = job[0]
        failed = isinstance(result, arome_loader.Failure)
        # A refusal would be the same for another choice.
        refused = failed and result.kind in (arome.ERROR_KEY, arome.ERROR_QUOTA)
        chosen = None if refused else self._arome_job()
        # The hour or the height changed while the answer was coming: the
        # map asked now is the one of the new choice.
        if chosen is not None and chosen[0] == kind and chosen != job:
            self._load_arome(add=add)
            return
        if failed:
            self._arome_failed(kind, result)
        elif kind != arome.KIND_WIND:
            self._show_grid(kind, result, job, time, add)
        elif self._arrows_asked == AROME:
            self._show_wind(result, job[2], time, add)
        else:
            # Arrows of Open-Meteo were asked in the meantime.
            self.arome_status_label.setText("")
        # Another map was chosen while the answer was coming.
        if chosen is not None and chosen[0] != kind:
            self.update_arome_map()

    def _arome_failed(self, kind: str, failure) -> None:
        # No map at all: the page is as before the request.
        if kind == arome.KIND_WIND:
            if self.grid is not None or wind_map.find_layer(self.project()) is None:
                self.arome_area = None
        elif weather_map.find_layer(kind, self.project()) is None:
            self.grid_areas.pop(kind, None)
        self.arome_status_label.setText(
            self.tr("No map: {}.").format(self._arome_reason(failure))
        )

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
            self.arome_status_label.setText(
                f"{self._run_text(result.run)} {note}".strip()
            )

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
            self.arome_status_label.setText(self.tr("No map: {}.").format(exc))
            return
        layer = weather_map.show(kind, path, time, project=self.project(), add=add)
        if layer is None:
            self.arome_status_label.setText(
                self.tr("No map: {}.").format(self.tr("the raster cannot be read"))
            )
            return
        here = None
        if self.point() is not None:
            here = arome.value_at(values, result.geotransform, *self.point())
        text = self._summary(kind, here, arome.value_range(values))
        note = self._sight_note(layer) if add else ""
        self.arome_status_label.setText(
            f"{text} {self._run_text(result.run)} {note}".strip()
        )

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
