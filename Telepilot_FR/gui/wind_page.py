# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Wind* section of the Point tab: wind forecast at the take-off point.

Layout (narrow panel)::

    ⚠ Free Open-Meteo service: non-commercial use only…   (until a key)
    Forecast for a model cell, not a measurement…          (always)
    [                    Refresh                    ]
    ┌──────┬──────┬──────┬───────┬────────┬───────────┐
    │ Hour │ 10 m │ 80 m │ 120 m │ Gusts  │ Direction │  km/h; above
    │ 14:00│  12  │  18  │  22   │   25   │  ↗ SW     │  the limit:
    │ …    │      │      │       │ **45** │           │  orange, bold
    └──────┴──────┴──────┴───────┴────────┴───────────┘
    Received 13:05 (12 min ago) · altitude 27 m
    Map  [Wind ▾] [100 m ▾] [Show]     map of the hour selected
    Data: Open-Meteo.com (CC BY 4.0), Météo-France models

* a forecast is asked only on **Refresh** (one request), never on its
  own nor when the map moves: the free service has fair-use limits;
* the point is the take-off point of the Point page (gui/point_picker.py,
  shared with the checks); used alone (tests), the page makes its own;
* the last forecast is kept (personal library) and shown again without
  network, with its age, never as a fresh one;
* the indicative limit and the Open-Meteo key are in the settings; the
  page can be turned off there (no request at all then);
* **Show** draws the wind as a map: it asks the forecast of a grid of
  5 × 5 points around the point (one request, core/wind.py) and draws it as
  arrows in a layer of the project (gui/wind_map.py), for the hour selected
  in the table and the height chosen; another hour or height updates the
  layer without a new request;
* with a key of Météo-France in the settings, and a point in the area of
  the AROME model, the maps come from the cells of that model
  (core/arome.py, gui/arome_loader.py): the wind (one arrow per cell, at
  10, 20, 50 or 100 m), and, in the first list then shown, the temperature,
  the precipitation or the visibility as coloured grids
  (gui/weather_map.py). Each hour is asked when chosen, for the map chosen
  in that list, as long as its layer is in the project; the table stays on
  Open-Meteo.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from qgis.core import QgsNetworkAccessManager, QgsProject
from qgis.PyQt.QtCore import QCoreApplication, Qt, QUrl
from qgis.PyQt.QtGui import QBrush, QColor, QFont
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import arome, offline, wind
from Telepilot_FR.gui import arome_loader, style, weather_map, wind_map
from Telepilot_FR.gui import offline as offline_gui
from Telepilot_FR.gui.point_picker import PointPicker
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

#: A forecast older than this (hours) is shown with a warning.
OLD_FORECAST_HOURS = 3

#: Columns of the table.
COLUMNS = ("hour", "10", "80", "120", "gusts", "direction")


def _compass(degrees) -> str:
    """Translated point of the compass ("SO" in French for "SW")."""
    code = wind.compass(degrees)
    return "".join(QCoreApplication.translate("WindPage", letter) for letter in code)


def network_fetch(url: str, done) -> None:
    """Ask ``url`` through QGIS's network manager (proxy, SSL), without
    blocking; ``done(content, error)`` is called in the main thread.

    The content is given even for an HTTP error: Open-Meteo explains its
    refusals in JSON (``{"error": true, "reason": ...}``).
    """
    reply = QgsNetworkAccessManager.instance().get(QNetworkRequest(QUrl(url)))

    def finished():
        content = bytes(reply.readAll())
        error = "" if content else reply.errorString()
        reply.deleteLater()
        done(content or None, error)

    reply.finished.connect(finished)


class WindPage(QWidget):
    """Hour by hour wind forecast at a point."""

    def __init__(
        self,
        parent=None,
        project=None,
        canvas=None,
        fetch=None,
        picker=None,
        arome_request=None,
    ):
        """
        :param canvas: the map canvas (its centre is the default point).
        :param fetch: ``fetch(url, done)`` (:func:`network_fetch`; the
            tests give their own).
        :param picker: the shared :class:`PointPicker` of the Point page;
            None: the page makes and shows its own.
        :param arome_request: ``request(url, key, done)`` of Météo-France
            (:func:`arome_loader.fetch`; the tests give their own).
        """
        super().__init__(parent)
        self._project = project
        self._fetch = fetch or network_fetch
        self._own_picker = picker is None
        self.picker = picker or PointPicker(self, project, canvas)
        self._busy = False
        self._grid_busy = False
        # True once the plugin is unloaded: an answer arriving later (the
        # requests are not blocking) is then ignored.
        self._closed = False
        self.forecast: wind.Forecast | None = None
        #: The forecasts of the last wind map and their points.
        self.grid: tuple[list[wind.Forecast], list[tuple[float, float]]] | None = None
        #: Area of the last AROME map (west, south, east, north), or None
        #: when the map comes from Open-Meteo.
        self.arome_area: tuple[float, float, float, float] | None = None
        #: Areas of the coloured maps asked, by kind (core/arome.py).
        self.grid_areas: dict[str, tuple[float, float, float, float]] = {}
        self._arome = arome_loader.AromeLoader(arome_request)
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
        self.licence_label = QLabel(
            "⚠ "
            + self.tr(
                "Free Open-Meteo service: non-commercial use only. For a "
                "professional use, enter an Open-Meteo API key in the settings."
            )
        )
        self.licence_label.setWordWrap(True)
        self.caveat_label = style.help_label(
            self.tr(
                "Forecast for a model cell of 1.5 to 2.5 km, not a "
                "measurement: the anemometer on site prevails."
            )
        )
        self.off_label = style.help_label(
            self.tr("The wind forecast is turned off in the settings.")
        )

        self.refresh_button = QPushButton(self.tr("Refresh"))
        self.refresh_button.setToolTip(
            self.tr("Ask Open-Meteo for the forecast at the point (one request)")
        )

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(
            [
                self.tr("Hour"),
                self.tr("10 m"),
                self.tr("80 m"),
                self.tr("120 m"),
                self.tr("Gusts"),
                self.tr("Direction"),
            ]
        )
        self.table.horizontalHeaderItem(4).setToolTip(self.tr("Gusts at 10 m"))
        self.table.horizontalHeaderItem(5).setToolTip(
            self.tr("Where the wind comes from, at 10 m; the arrow shows where it goes")
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(
            qenum(QAbstractItemView, "EditTrigger.NoEditTriggers")
        )
        # One hour selected: the hour of the wind map.
        self.table.setSelectionMode(
            qenum(QAbstractItemView, "SelectionMode.SingleSelection")
        )
        self.table.setSelectionBehavior(
            qenum(QAbstractItemView, "SelectionBehavior.SelectRows")
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(qenum(QHeaderView, "ResizeMode.ResizeToContents"))
        header.setStretchLastSection(True)
        self.table.setToolTip(self.tr("Speeds in km/h, local time of the point"))

        # The map: what, height (wind) and button.
        self.map_kind_combo = QComboBox()
        for kind, label in (
            (arome.KIND_WIND, self.tr("Wind")),
            (arome.KIND_TEMPERATURE, self.tr("Temperature")),
            (arome.KIND_PRECIPITATION, self.tr("Precipitation")),
            (arome.KIND_VISIBILITY, self.tr("Visibility")),
        ):
            self.map_kind_combo.addItem(label, kind)
        self.map_kind_combo.setVisible(False)
        self.map_height_combo = QComboBox()
        self._offer_heights()
        self.map_height_combo.setToolTip(self.tr("Height of the wind on the map"))
        self.map_button = QPushButton(self.tr("Show"))
        map_row = QHBoxLayout()
        map_row.addWidget(QLabel(self.tr("Map")))
        map_row.addWidget(self.map_kind_combo)
        map_row.addWidget(self.map_height_combo)
        map_row.addWidget(self.map_button, 1)

        self.status_label = style.help_label("")
        self.attribution_label = QLabel()  # text set by refresh_state
        self.attribution_label.setOpenExternalLinks(True)
        self.attribution_label.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(self.licence_label)
        layout.addWidget(self.caveat_label)
        layout.addWidget(self.off_label)
        if self._own_picker:
            layout.addWidget(self.picker)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.table, 1)
        layout.addLayout(map_row)
        layout.addWidget(self.status_label)
        layout.addWidget(self.attribution_label)

        self.refresh_button.clicked.connect(lambda: self.refresh())
        self.map_button.clicked.connect(lambda: self.make_map())
        self.table.itemSelectionChanged.connect(lambda: self.update_map())
        self.map_height_combo.currentIndexChanged.connect(lambda *_: self.update_map())
        self.map_kind_combo.currentIndexChanged.connect(lambda *_: self._kind_chosen())
        self.picker.failed.connect(self.status_label.setText)
        # A point out of the AROME model: the wind of Open-Meteo only.
        self.picker.changed.connect(lambda: self._offer_maps())

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self.refresh_state()

    def refresh_state(self) -> None:
        """Settings may have changed: warning, on/off, limit."""
        enabled = preferences.wind_enabled()
        self.licence_label.setVisible(enabled and not preferences.has_open_meteo_key())
        self.licence_label.setStyleSheet(
            f"color: {style.css(style.warning_color(self))};"
        )
        self.off_label.setVisible(not enabled)
        if not preferences.has_meteofrance_key():
            self.arome_area = None
            self.grid_areas.clear()
        self._offer_maps()
        credit = self.tr("Data: {} (CC BY 4.0), Météo-France models").format(
            '<a href="https://open-meteo.com">Open-Meteo.com</a>'
        )
        if preferences.has_meteofrance_key():
            credit += " · " + self.tr("maps: Météo-France AROME (Licence Ouverte 2.0)")
        self.attribution_label.setText(credit)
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
        if self.point() is None and not self.use_map_centre():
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
        wind.save_last(preferences.personal_root(), data, retrieved)
        self.refresh_state()
        self.show_forecast(forecast)

    def _update_map_button(self) -> None:
        """The wind map needs a forecast (its hours are those of the
        table) and no grid request running."""
        self.map_button.setEnabled(
            preferences.wind_enabled()
            and not self._grid_busy
            and not self._arome.busy
            and self.forecast is not None
        )

    def show_forecast(self, forecast: wind.Forecast | None) -> None:
        """Fill the table and the status line."""
        self.forecast = forecast
        # Here, not in refresh_state: a new forecast arrives after it.
        self._update_map_button()
        selected = self.selected_time()
        self.table.blockSignals(True)
        self.table.setRowCount(0)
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
        bold = QFont(self.font())
        bold.setBold(True)
        hours = forecast.upcoming()
        self.table.setRowCount(len(hours))
        for row, hour in enumerate(hours):
            values = [hour.speed.get(h) for h in wind.HEIGHTS] + [hour.gusts]
            cells = [hour.label] + ["" if v is None else str(round(v)) for v in values]
            direction = (
                f"{wind.arrow(hour.direction_10m)} {_compass(hour.direction_10m)}"
            )
            cells.append(direction.strip())
            for column, text in enumerate(cells):
                item = QTableWidgetItem(text)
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
        # The hour selected before, or the first one.
        times = [hour.time for hour in hours]
        if hours:
            self.table.selectRow(times.index(selected) if selected in times else 0)
        self.table.blockSignals(False)
        self.status_label.setText(self._status(forecast))

    def _status(self, forecast: wind.Forecast) -> str:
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
        return text

    # ------------------------------------------------------------------
    # Wind map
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

    def map_height(self) -> int:
        return int(self.map_height_combo.currentData())

    def grid_step(self, lon: float, lat: float) -> int:
        """1 km, or more to cover the FlyPath mission around the point."""
        box = offline_gui.flypath_box(self.project())
        if box is None:
            return wind.GRID_STEP_M
        x, y = offline.lonlat_to_mercator(lon, lat)
        if not (box.xmin <= x <= box.xmax and box.ymin <= y <= box.ymax):
            return wind.GRID_STEP_M
        return wind.grid_step(*box.ground_size())

    def _arome_wanted(self) -> bool:
        """The map comes from Météo-France: a key is saved and the point (if
        chosen) is in the area of the model."""
        if not preferences.has_meteofrance_key():
            return False
        point = self.point()
        return point is None or arome.covers(*point)

    def map_kind(self) -> str:
        """Map chosen in the first list (core/arome.py ``KIND_*``)."""
        return self.map_kind_combo.currentData()

    def _offer_maps(self) -> None:
        """The coloured maps need Météo-France: their list is shown with a
        key and a point in the area of the model, or when one of them is in
        the project."""
        offered = preferences.has_meteofrance_key() and (
            self._arome_wanted() or bool(self.grid_areas)
        )
        if not offered and self.map_kind() != arome.KIND_WIND:
            self.map_kind_combo.setCurrentIndex(0)
        self.map_kind_combo.setVisible(offered)
        self.map_height_combo.setVisible(self.map_kind() == arome.KIND_WIND)
        self._offer_heights()
        if self.map_kind() != arome.KIND_WIND:
            tip = self.tr(
                "Coloured grid of the AROME model, 30 km wide around the point, "
                "for the hour selected in the table (Météo-France)"
            )
        elif self._arome_wanted():
            tip = self.tr(
                "Arrows of the wind on the cells of the AROME model around the "
                "point, for the hour selected in the table (Météo-France)"
            )
        else:
            tip = self.tr(
                "Arrows of the wind on a grid of {0} × {0} points around the "
                "point, for the hour selected in the table (one request)"
            ).format(wind.GRID_SIZE)
        self.map_button.setToolTip(tip)

    def _kind_chosen(self) -> None:
        """Another map in the first list: its layer, if in the project,
        takes the hour selected."""
        self._offer_maps()
        self.update_map()

    def _offer_heights(self) -> None:
        """The heights of the map are those of its source; the height chosen
        is kept, or the nearest one."""
        # An AROME map shown keeps its heights, wherever the point goes.
        wanted = self.arome_area is not None or self._arome_wanted()
        heights = arome.HEIGHTS if wanted else wind.HEIGHTS
        combo = self.map_height_combo
        offered = tuple(combo.itemData(i) for i in range(combo.count()))
        if offered == heights:
            return
        chosen = combo.currentData() or heights[-1]
        combo.blockSignals(True)
        combo.clear()
        for height in heights:
            combo.addItem(self.tr("{} m").format(height), height)
        nearest = min(heights, key=lambda h: abs(h - chosen))
        combo.setCurrentIndex(heights.index(nearest))
        combo.blockSignals(False)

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

    def make_map(self) -> bool:
        """Draw the map chosen around the point: from the cells of AROME
        with a key of Météo-France, else the wind from a grid of Open-Meteo
        forecasts.

        :return: False if nothing was asked (turned off, busy, no point).
        """
        if not preferences.wind_enabled() or self._grid_busy or self._arome.busy:
            return False
        if self.point() is None and not self.use_map_centre():
            self.status_label.setText(self.tr("Choose a point first."))
            return False
        lon, lat = self.point()
        kind = self.map_kind()
        if kind != arome.KIND_WIND:
            area = self.arome_box(lon, lat, arome.GRID_HALF_SIDE_M)
            if area is None:
                self.status_label.setText(
                    self.tr("No map: the point is out of the area of AROME.")
                )
                return False
            self.grid_areas[kind] = area
            return self._load_arome(add=True)
        self.arome_area = None
        self._offer_heights()
        if self._arome_wanted():
            self.arome_area = self.arome_box(lon, lat)
            self.grid = None
            return self._load_arome(add=True)
        points = wind.grid_points(lon, lat, self.grid_step(lon, lat))
        url = wind.grid_url(points, preferences.open_meteo_key())
        self._grid_busy = True
        self._update_map_button()
        self.status_label.setText(self.tr("Asking Open-Meteo for the wind map…"))
        self._fetch(
            url, lambda content, error: self._grid_received(points, content, error)
        )
        return True

    def _grid_received(self, points, content: bytes | None, error: str) -> None:
        if self._closed:
            return
        self._grid_busy = False
        self._update_map_button()
        retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            if content is None:
                raise ValueError(error or self.tr("no answer"))
            forecasts = wind.parse_grid(json.loads(content.decode("utf-8")), retrieved)
        except (ValueError, UnicodeDecodeError) as exc:
            self.status_label.setText(self.tr("No wind map: {}.").format(exc))
            return
        self.grid = (forecasts, points)
        if self.update_map(add=True) is None:
            self.status_label.setText(
                self.tr("No wind map: the hour selected is not in the forecast.")
            )
            return
        self.status_label.setText(self._status(self.forecast) if self.forecast else "")

    def _arome_job(self):
        """(kind, time in UTC, height, area) of the AROME map to draw, or
        None; the height is None for the coloured maps."""
        kind = self.map_kind()
        time = self.selected_time()
        area = self.arome_area if kind == arome.KIND_WIND else self.grid_areas.get(kind)
        if area is None or time is None or self.forecast is None:
            return None
        valid = self.forecast.utc(time)
        height = self.map_height() if kind == arome.KIND_WIND else None
        if valid is None or (height is not None and height not in arome.HEIGHTS):
            return None
        return kind, valid, height, area

    def _load_arome(self, add: bool = False) -> bool:
        """Ask Météo-France the map chosen, for the hour selected (at once
        if already received). While one is being asked, a new choice waits:
        it is asked when the answer comes (:meth:`_arome_received`)."""
        job = self._arome_job()
        key = preferences.meteofrance_key() if job else ""
        if job is None or not key:
            if job is not None:
                self.status_label.setText(
                    self.tr("No map: the Météo-France key cannot be read.")
                )
            return False
        kind, valid, height, area = job
        if self._arome.cached(valid, height, area, kind) is None:
            if self._arome.busy:
                return False
            self.status_label.setText(self.tr("Asking Météo-France for the map…"))
        self.map_button.setEnabled(False)
        time = self.selected_time()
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
        self._update_map_button()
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
        elif kind == arome.KIND_WIND:
            self._show_wind(result, job[2], time, add)
        else:
            self._show_grid(kind, result, job, time, add)
        # Another map was chosen while the answer was coming.
        if chosen is not None and chosen[0] != kind:
            self.update_map()

    def _arome_failed(self, kind: str, failure) -> None:
        # No map at all: the page is as before the request.
        if kind == arome.KIND_WIND:
            if wind_map.find_layer(self.project()) is None:
                self.arome_area = None
                self._offer_heights()
        elif weather_map.find_layer(kind, self.project()) is None:
            self.grid_areas.pop(kind, None)
        self.status_label.setText(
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
            self.status_label.setText(self._run_text(result.run))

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
            self.status_label.setText(self.tr("No map: {}.").format(exc))
            return
        layer = weather_map.show(kind, path, time, project=self.project(), add=add)
        if layer is None:
            self.status_label.setText(
                self.tr("No map: {}.").format(self.tr("the raster cannot be read"))
            )
            return
        here = None
        if self.point() is not None:
            here = arome.value_at(values, result.geotransform, *self.point())
        text = self._summary(kind, here, arome.value_range(values))
        self.status_label.setText(f"{text} {self._run_text(result.run)}".strip())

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

    def update_map(self, add: bool = False):
        """Draw the hour selected in the layer of the map chosen (updated if
        it is in the project; added only if ``add``). An AROME map may have
        to be asked first: it is drawn when the answer comes.

        :return: the layer, or None.
        """
        kind = self.map_kind()
        if kind != arome.KIND_WIND:
            # Nothing is asked for a layer the user removed.
            if kind not in self.grid_areas or (
                not add and weather_map.find_layer(kind, self.project()) is None
            ):
                return None
            self._load_arome(add=add)
            return weather_map.find_layer(kind, self.project())
        if self.arome_area is not None:
            # Nothing is asked for a layer the user removed.
            if not add and wind_map.find_layer(self.project()) is None:
                return None
            self._load_arome(add=add)
            return wind_map.find_layer(self.project())
        if self.grid is None:
            return None
        time = self.selected_time()
        if time is None:
            return None
        forecasts, points = self.grid
        height = self.map_height()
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

    def shutdown(self) -> None:
        """The plugin is unloaded: the page's own picker leaves the map
        (a shared one is shut down by the Point page)."""
        self._closed = True
        if self._own_picker:
            self.picker.shutdown()
