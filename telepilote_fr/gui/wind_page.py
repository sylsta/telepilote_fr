# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The *Wind* page of the panel: wind forecast at the take-off point.

Layout (narrow panel)::

    ⚠ Free Open-Meteo service: non-commercial use only…   (until a key)
    Forecast for a model cell, not a measurement…          (always)
    Point  43.611 N, 3.877 E                                 marked on
    [Map centre] [Pick on map] [FlyPath mission]             the map
    [                    Refresh                    ]
    ┌──────┬──────┬──────┬───────┬────────┬───────────┐
    │ Hour │ 10 m │ 80 m │ 120 m │ Gusts  │ Direction │  km/h; above
    │ 14:00│  12  │  18  │  22   │   25   │  ↗ SW     │  the limit:
    │ …    │      │      │       │ **45** │           │  orange, bold
    └──────┴──────┴──────┴───────┴────────┴───────────┘
    Received 13:05 (12 min ago) · altitude 27 m
    Data: Open-Meteo.com (CC BY 4.0), Météo-France models

* a forecast is asked only on **Refresh** (one request), never on its
  own nor when the map moves: the free service has fair-use limits;
* the point: the centre of the map (default), a point clicked on the map
  (**Pick on map**), or the centre of the FlyPath mission shown in the
  project; it is marked on the map while the page is shown;
* the last forecast is kept (personal library) and shown again without
  network, with its age, never as a fresh one;
* the indicative limit and the Open-Meteo key are in the settings; the
  page can be turned off there (no request at all then).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsNetworkAccessManager,
    QgsPointXY,
    QgsProject,
)
from qgis.gui import QgsMapToolEmitPoint, QgsRubberBand
from qgis.PyQt.QtCore import QCoreApplication, QUrl
from qgis.PyQt.QtGui import QBrush, QColor, QFont
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from telepilote_fr.core import offline, wind
from telepilote_fr.gui import offline as offline_gui
from telepilote_fr.gui import style
from telepilote_fr.toolbelt import preferences
from telepilote_fr.toolbelt.compat import qenum

WGS84 = "EPSG:4326"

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

    def __init__(self, parent=None, project=None, canvas=None, fetch=None):
        """
        :param canvas: the map canvas (its centre is the default point).
        :param fetch: ``fetch(url, done)`` (:func:`network_fetch`; the
            tests give their own).
        """
        super().__init__(parent)
        self._project = project
        self._canvas = canvas
        self._fetch = fetch or network_fetch
        self._point: tuple[float, float] | None = None  # (lon, lat) WGS 84
        self._pick_tool = None
        self._previous_tool = None
        self._busy = False
        self.forecast: wind.Forecast | None = None
        self.marker = None
        if canvas is not None:
            self.marker = QgsRubberBand(canvas, Qgis.GeometryType.Point)
            self.marker.setColor(QColor(230, 120, 0))
            self.marker.setIcon(qenum(QgsRubberBand, "IconType.ICON_CIRCLE"))
            self.marker.setIconSize(12)
            self.marker.setWidth(3)
            self.marker.hide()
        self._build_ui()
        # The last forecast kept, shown again (with its age).
        self.show_forecast(wind.load_last(preferences.personal_root()))
        self.refresh_state()

    def project(self):
        return self._project or QgsProject.instance()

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

        self.point_label = QLabel()
        self.centre_button = QPushButton(self.tr("Map centre"))
        self.centre_button.setToolTip(self.tr("Forecast at the centre of the map"))
        self.pick_button = QPushButton(self.tr("Pick on map"))
        self.pick_button.setToolTip(self.tr("Click the take-off point on the map"))
        self.flypath_button = QPushButton(self.tr("FlyPath mission"))
        self.flypath_button.setToolTip(
            self.tr("Forecast at the centre of the mission shown by FlyPath")
        )
        point_row = QHBoxLayout()
        point_row.addWidget(self.centre_button)
        point_row.addWidget(self.pick_button)
        point_row.addWidget(self.flypath_button)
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
        self.table.setSelectionMode(
            qenum(QAbstractItemView, "SelectionMode.NoSelection")
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(qenum(QHeaderView, "ResizeMode.ResizeToContents"))
        header.setStretchLastSection(True)
        self.table.setToolTip(self.tr("Speeds in km/h, local time of the point"))

        self.status_label = style.help_label("")
        self.attribution_label = QLabel(
            self.tr("Data: {} (CC BY 4.0), Météo-France models").format(
                '<a href="https://open-meteo.com">Open-Meteo.com</a>'
            )
        )
        self.attribution_label.setOpenExternalLinks(True)
        self.attribution_label.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(self.licence_label)
        layout.addWidget(self.caveat_label)
        layout.addWidget(self.off_label)
        layout.addWidget(self.point_label)
        layout.addLayout(point_row)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.status_label)
        layout.addWidget(self.attribution_label)

        self.centre_button.clicked.connect(lambda: self.use_map_centre())
        self.pick_button.clicked.connect(lambda: self.start_picking())
        self.flypath_button.clicked.connect(lambda: self.use_flypath())
        self.refresh_button.clicked.connect(lambda: self.refresh())

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self.refresh_state()
        self._show_marker()

    def hideEvent(self, event):  # noqa: N802 - Qt override
        super().hideEvent(event)
        if self.marker is not None:
            self.marker.hide()

    def refresh_state(self) -> None:
        """Settings may have changed: warning, on/off, limit."""
        enabled = preferences.wind_enabled()
        self.licence_label.setVisible(enabled and not preferences.has_open_meteo_key())
        self.licence_label.setStyleSheet(
            f"color: {style.css(style.warning_color(self))};"
        )
        self.off_label.setVisible(not enabled)
        for widget in (
            self.centre_button,
            self.pick_button,
            self.flypath_button,
            self.refresh_button,
        ):
            widget.setEnabled(enabled and not self._busy)
        self.pick_button.setEnabled(
            self.pick_button.isEnabled() and self._canvas is not None
        )
        self._show_point()
        self.show_forecast(self.forecast)

    # ------------------------------------------------------------------
    # Point
    # ------------------------------------------------------------------
    def set_point(self, lon: float, lat: float) -> None:
        """Use (lon, lat), WGS 84 degrees, as the take-off point."""
        self._point = (lon, lat)
        self._show_point()
        self._show_marker()

    def point(self) -> tuple[float, float] | None:
        return self._point

    def _to_wgs84(self, x: float, y: float, crs) -> tuple[float, float]:
        transform = QgsCoordinateTransform(
            crs, QgsCoordinateReferenceSystem(WGS84), self.project()
        )
        point = transform.transform(QgsPointXY(x, y))
        return point.x(), point.y()

    def use_map_centre(self) -> bool:
        if self._canvas is None:
            return False
        centre = self._canvas.extent().center()
        crs = self._canvas.mapSettings().destinationCrs()
        self.set_point(*self._to_wgs84(centre.x(), centre.y(), crs))
        return True

    def use_flypath(self) -> bool:
        """Centre of the FlyPath mission shown in the project."""
        box = offline_gui.flypath_box(self.project())
        if box is None:
            self.status_label.setText(
                self.tr("FlyPath shows no mission in the project.")
            )
            return False
        self.set_point(
            *offline.mercator_to_lonlat(
                (box.xmin + box.xmax) / 2, (box.ymin + box.ymax) / 2
            )
        )
        return True

    def start_picking(self) -> None:
        """Let the user click the take-off point on the map."""
        if self._canvas is None:
            return
        if self._pick_tool is None:
            self._pick_tool = QgsMapToolEmitPoint(self._canvas)
            self._pick_tool.canvasClicked.connect(self._picked)
        current = self._canvas.mapTool()
        if current is not self._pick_tool:
            self._previous_tool = current
        self._canvas.setMapTool(self._pick_tool)

    def _picked(self, point, _button=None) -> None:
        crs = self._canvas.mapSettings().destinationCrs()
        self.set_point(*self._to_wgs84(point.x(), point.y(), crs))
        if self._previous_tool is not None:
            self._canvas.setMapTool(self._previous_tool)
        else:
            self._canvas.unsetMapTool(self._pick_tool)

    def _show_point(self) -> None:
        if self._point is None:
            self.point_label.setText(self.tr("Point: centre of the map"))
            return
        lon, lat = self._point
        self.point_label.setText(
            self.tr("Point: {lat:.4f}° {ns}, {lon:.4f}° {ew}").format(
                lat=abs(lat),
                ns=self.tr("N") if lat >= 0 else self.tr("S"),
                lon=abs(lon),
                ew=self.tr("E") if lon >= 0 else self.tr("W"),
            )
        )

    def _show_marker(self) -> None:
        if self.marker is None:
            return
        if self._point is None or not self.isVisible():
            self.marker.hide()
            return
        self.marker.setToGeometry(
            QgsGeometry.fromPointXY(QgsPointXY(*self._point)),
            QgsCoordinateReferenceSystem(WGS84),
        )
        self.marker.show()

    # ------------------------------------------------------------------
    # Forecast
    # ------------------------------------------------------------------
    def refresh(self) -> bool:
        """Ask the forecast at the point (one request).

        :return: False if nothing was asked (turned off, busy, no point).
        """
        if not preferences.wind_enabled() or self._busy:
            return False
        if self._point is None and not self.use_map_centre():
            self.status_label.setText(self.tr("Choose a point first."))
            return False
        lon, lat = self._point
        url = wind.forecast_url(lat, lon, preferences.open_meteo_key())
        self._busy = True
        self.refresh_state()
        self.status_label.setText(self.tr("Asking Open-Meteo…"))
        self._fetch(url, self._received)
        return True

    def _received(self, content: bytes | None, error: str) -> None:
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

    def show_forecast(self, forecast: wind.Forecast | None) -> None:
        """Fill the table and the status line."""
        self.forecast = forecast
        self.table.setRowCount(0)
        if forecast is None:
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
                self.table.setItem(row, column, item)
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

    def shutdown(self) -> None:
        """The plugin is unloaded: remove the marker and the map tool."""
        if self.marker is not None and self._canvas is not None:
            self._canvas.scene().removeItem(self.marker)
            self.marker = None
        if self._pick_tool is not None and self._canvas is not None:
            self._canvas.unsetMapTool(self._pick_tool)
            self._pick_tool = None
