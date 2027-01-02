# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Right click on the map, and on a layer of the layer tree.

On the map, a "Télépilote FR" submenu starts from the place clicked::

    Check this point
    Weather forecast here
    Prepare a mission on "Vineyards"     one per flight zone under the click

QGIS opens this menu with its tools to pan, zoom and select. A right click has
another meaning with the others (identify, measure, draw, edit).

The place clicked is the one of a mission *being prepared*. A saved mission
that is open is left first, with the usual question about its changes: looking
at a point must never move the place of a saved mission.

On a layer of polygons or points: "New flight zone from this layer…".
"""

from __future__ import annotations

import contextlib

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsProject,
)
from qgis.PyQt.QtCore import QObject

from Telepilot_FR.__about__ import __title__
from Telepilot_FR.core import offline, verification
from Telepilot_FR.gui import style, zone_map
from Telepilot_FR.gui.share import names_apart

#: Flight zones offered under one click: more would hide the rest.
MAX_ZONES = 5


def zones_at(zones, lon: float, lat: float) -> list:
    """The flight zones whose outline holds this point, WGS 84 degrees."""
    x, y = offline.lonlat_to_mercator(lon, lat)
    return [
        zone
        for zone in zones
        if zone.has_outline and verification.inside_outline(x, y, zone.area().outline)
    ]


class MapMenu(QObject):
    """Adds the entries to the menus QGIS is about to show."""

    def __init__(self, iface, dock, pages, icon):
        """
        :param pages: object holding ``zone_page`` (Mission tab),
            ``zones_page`` and ``main_menu``.
        """
        super().__init__(iface.mainWindow())
        self._canvas = iface.mapCanvas()
        self._tree = iface.layerTreeView()
        self._dock = dock
        self._pages = pages
        self._icon = icon
        if self._canvas is not None:
            self._canvas.contextMenuAboutToShow.connect(self._map_menu)
        if self._tree is not None:
            self._tree.contextMenuAboutToShow.connect(self._layer_menu)

    def shutdown(self) -> None:
        # TypeError/RuntimeError: already disconnected, or destroyed by QGIS.
        with contextlib.suppress(TypeError, RuntimeError):
            self._canvas.contextMenuAboutToShow.disconnect(self._map_menu)
        with contextlib.suppress(TypeError, RuntimeError, AttributeError):
            self._tree.contextMenuAboutToShow.disconnect(self._layer_menu)
        self.deleteLater()

    # ------------------------------------------------------------------
    # Map
    # ------------------------------------------------------------------
    def _map_menu(self, menu, event) -> None:
        place = self._lonlat(event.mapPoint())
        if place is not None:
            self.fill(menu, *place)

    def _lonlat(self, point) -> tuple[float, float] | None:
        """The point of the map in degrees; None outside the domain of the
        CRS of the project, or without CRS."""
        crs = self._canvas.mapSettings().destinationCrs()
        if not crs.isValid():
            return None
        wgs84 = QgsCoordinateReferenceSystem("EPSG:4326")
        try:
            found = QgsCoordinateTransform(crs, wgs84, QgsProject.instance()).transform(
                point
            )
        except QgsCsException:
            return None
        inside = abs(found.x()) <= 180 and abs(found.y()) <= 85
        return (found.x(), found.y()) if inside else None

    def fill(self, menu, lon: float, lat: float) -> None:
        """The submenu for the place (lon, lat), at the end of ``menu``."""
        sub = menu.addMenu(__title__)
        sub.setIcon(self._icon)
        self._add(sub, self.tr("Check this point"), lambda: self.check_point(lon, lat))
        self._add(
            sub, self.tr("Weather forecast here"), lambda: self.forecast(lon, lat)
        )
        zones = zones_at(self._pages.zones_page.zones(), lon, lat)
        if zones:
            sub.addSeparator()
        names = names_apart(zones)
        for zone in zones[:MAX_ZONES]:
            self._add(
                sub,
                self.tr('Prepare a mission on "{}"').format(
                    style.menu_text(names[zone.id])
                ),
                lambda z=zone: self.prepare(z),
            )

    @staticmethod
    def _add(menu, text: str, callback):
        entry = menu.addAction(text)
        entry.triggered.connect(lambda *_: callback())
        return entry

    def _leave_mission(self) -> bool:
        """No saved mission open any more; False if the user gave up. What is
        being prepared without being saved keeps its day, drone and pilot."""
        missions = self._pages.zone_page.missions
        return missions.current is None or missions.start_new()

    def check_point(self, lon: float, lat: float) -> bool:
        """The point in the Mission tab, and the checks started."""
        page = self._pages.zone_page
        if not self._leave_mission():
            return False
        page.picker.set_point(lon, lat)
        self._dock.show_page(page)
        page.show_section("checks")
        return page.checks.check()

    def forecast(self, lon: float, lat: float) -> bool:
        """The point in the Mission tab, and its forecast asked."""
        page = self._pages.zone_page
        if not self._leave_mission():
            return False
        page.picker.set_point(lon, lat)
        self._dock.show_page(page)
        page.show_section("weather")
        return page.wind.refresh()

    def prepare_at(self, lon: float, lat: float, first=None) -> bool:
        """A new mission at this point; nothing is asked to a service.

        :param first: called once the mission open is left, before the point
            is set and drawn.
        """
        page = self._pages.zone_page
        if not self._leave_mission():
            return False
        if first is not None:
            first()
        page.picker.set_point(lon, lat)
        self._dock.show_page(page)
        return True

    def prepare(self, zone) -> bool:
        """A new mission on this flight zone; nothing is asked to a service."""
        page = self._pages.zone_page
        if not self._leave_mission():
            return False
        page.picker.set_zone(zone)
        self._dock.show_page(page)
        return True

    # ------------------------------------------------------------------
    # Layer tree
    # ------------------------------------------------------------------
    def _layer_menu(self, menu) -> None:
        """The layer clicked is the current one: QGIS makes it active, and the
        window "New zone from a layer" opens on the active layer."""
        layer = self._tree.currentLayer()
        if layer is None:
            return
        if all(other.id() != layer.id() for other in zone_map.zone_layers()):
            return
        menu.addSeparator()
        entry = self._add(
            menu,
            self.tr("New flight zone from this layer…"),
            lambda: self._pages.main_menu.new_zone(self._pages.zones_page.layer_action),
        )
        entry.setIcon(self._icon)
