# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Go to a place: an address, a place name or coordinates.

::

    [pic saint loup                          ] [Search]
    An address, a place name, a commune, coordinates or the link of a map…
    ┌──────────────────────────────────────────────────┐
    │ Pic Saint-Loup                                   │
    │ pic · Valflaunès (34)                            │
    │ …                                                │
    └──────────────────────────────────────────────────┘
    An address is not a take-off point: adjust it on the map.
    [Centre the map] [Prepare a mission here] [New zone here…]

Opened by the plugin menu, by *New zone* (Flight zones tab) and by the point of
the Mission tab, each with its own buttons (:data:`CENTRE`…). The window only
answers what was chosen: the caller does it.

Coordinates are read as they are typed, without network (core/geocoding.py).
Anything else is asked to the geocoding service of the IGN Géoplateforme, on
**Search** only: nothing is sent while typing.
"""

from __future__ import annotations

import json

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
)
from qgis.PyQt.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from Telepilot_FR.core import geocoding
from Telepilot_FR.core.geocoding import FoundPlace
from Telepilot_FR.gui import style
from Telepilot_FR.gui.list_view import SUBTITLE_ROLE, setup_two_line_tree
from Telepilot_FR.gui.network import network_fetch

#: What can be done with the place, in the order of the buttons given.
CENTRE, USE, MISSION, ZONE = "centre", "use", "mission", "zone"


def _transform(x: float, y: float, source, target) -> tuple[float, float] | None:
    """A point in another CRS, None when it does not exist there."""
    try:
        point = QgsCoordinateTransform(source, target, QgsProject.instance()).transform(
            QgsPointXY(x, y)
        )
    except QgsCsException:
        return None
    return point.x(), point.y()


def centre_map(canvas, place: FoundPlace) -> bool:
    """Show the place in the middle of the map, at a scale suited to what it
    is, and flash it; False when the CRS of the project does not reach it."""
    if canvas is None:
        return False
    wgs84 = QgsCoordinateReferenceSystem(geocoding.WGS84)
    crs = canvas.mapSettings().destinationCrs()
    found = _transform(place.lon, place.lat, wgs84, crs) if crs.isValid() else None
    if found is None:
        return False
    # An extent around the place, not setCenter: the map of a new project may
    # have no extent yet, and nothing to move. The scale then sets its size.
    size = 0.01 if crs.isGeographic() else 1000
    canvas.setExtent(QgsRectangle.fromCenterAndSize(QgsPointXY(*found), size, size))
    canvas.zoomScale(place.scale)
    canvas.refresh()
    canvas.flashGeometries([QgsGeometry.fromPointXY(QgsPointXY(*found))], crs)
    return True


class PlaceDialog(QDialog):
    """The search, its results, and one button per use of the place."""

    def __init__(self, actions, parent=None, fetch=None, text: str = ""):
        """
        :param actions: the buttons, among :data:`CENTRE`, :data:`USE`,
            :data:`MISSION` and :data:`ZONE`; the first one is the default.
        :param fetch: ``fetch(url, done)`` (gui/network.py; the tests give
            their own).
        """
        super().__init__(parent)
        self.setWindowTitle(self.tr("Go to a place"))
        self._fetch = fetch or network_fetch
        self._asked = 0  # the last search: the answers of the others are late
        self._places: list[FoundPlace] = []
        #: What was chosen: (action, place), or None.
        self.chosen: tuple[str, FoundPlace] | None = None

        self.search_edit = QLineEdit(text)
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setPlaceholderText(self.tr("Address, place or coordinates"))
        self.search_button = QPushButton(self.tr("Search"))
        self.search_button.setAutoDefault(False)
        row = QHBoxLayout()
        row.addWidget(self.search_edit, 1)
        row.addWidget(self.search_button)
        self.list = QTreeWidget()
        setup_two_line_tree(self.list)
        self.list.setMinimumHeight(190)
        self.status_label = style.WrappedHelpLabel("")
        labels = {
            CENTRE: self.tr("Centre the map"),
            USE: self.tr("Use as the point"),
            MISSION: self.tr("Prepare a mission here"),
            ZONE: self.tr("New zone here…"),
        }
        self.buttons: dict[str, QPushButton] = {}
        uses = QHBoxLayout()
        for action in actions:
            button = QPushButton(labels[action])
            button.setAutoDefault(False)
            button.clicked.connect(lambda *_, a=action: self._choose(a))
            uses.addWidget(button)
            self.buttons[action] = button
        self._default = actions[0]

        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addWidget(
            style.WrappedHelpLabel(
                self.tr(
                    "An address, a place name, a commune, coordinates or the link "
                    "of a map. Nothing is sent before Search."
                )
            )
        )
        layout.addWidget(self.list, 1)
        layout.addWidget(self.status_label)
        layout.addWidget(
            style.WrappedHelpLabel(
                self.tr(
                    "An address is not a take-off point: adjust it on the map. "
                    "Data: IGN Géoplateforme, Base Adresse Nationale, BD TOPO."
                )
            )
        )
        layout.addLayout(uses)
        self.resize(520, 420)

        self.search_button.clicked.connect(lambda: self.search())
        self.search_edit.returnPressed.connect(lambda: self._enter())
        self.search_edit.textChanged.connect(lambda *_: self._typed())
        self.list.currentItemChanged.connect(lambda *_: self._update_buttons())
        self.list.itemActivated.connect(lambda *_: self._choose(self._default))
        self._typed()

    def _say(self, text: str) -> None:
        """What happens, below the list; no empty line when there is nothing."""
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    def _typed(self) -> None:
        """Another text: the coordinates are shown at once, the places found
        for the text before are not its own."""
        self._asked += 1
        text = self.search_edit.text()
        place = self._coordinates(text)
        self._show([place] if place is not None else [])
        self._say("")
        self.search_button.setEnabled(
            place is None and len(text.strip()) >= geocoding.MIN_CHARACTERS
        )

    def _coordinates(self, text: str) -> FoundPlace | None:
        found = geocoding.parse_coordinates(text)
        if found is None:
            return None
        point = (found.x, found.y)
        if found.crs != geocoding.WGS84:
            point = _transform(
                *point,
                QgsCoordinateReferenceSystem(found.crs),
                QgsCoordinateReferenceSystem(geocoding.WGS84),
            )
        if point is None:
            return None
        lon, lat = point
        name = "{:.5f}° {}, {:.5f}° {}".format(  # noqa: UP032 - two per line
            abs(lat),
            self.tr("N") if lat >= 0 else self.tr("S"),
            abs(lon),
            self.tr("E") if lon >= 0 else self.tr("W"),
        )
        return FoundPlace(name, geocoding.COORDINATES, *point)

    def _enter(self) -> None:
        """Return: the search, or the place when it is already there."""
        if self.search_button.isEnabled() and not self._places:
            self.search()
        elif self._places:
            self._choose(self._default)

    def search(self) -> bool:
        """Ask the service for the text typed (one request)."""
        if not self.search_button.isEnabled():
            return False
        text = self.search_edit.text().strip()
        if text.lower().startswith(("http://", "https://", "geo:")):
            self._say(
                self.tr(
                    "No coordinates in this link. Open a short link in a browser, "
                    "then copy the address of the page."
                )
            )
            return False
        self._asked += 1
        asked = self._asked
        self._show([])
        self.search_button.setEnabled(False)
        self._say(self.tr("Asking the Géoplateforme…"))
        self._fetch(
            geocoding.search_url(text),
            lambda content, error: self._received(asked, content, error),
        )
        return True

    def _received(self, asked: int, content: bytes | None, error: str) -> None:
        if asked != self._asked:
            return  # another text was typed since, or the window is closed
        self.search_button.setEnabled(True)
        try:
            if content is None:
                raise ValueError(error or self.tr("no answer"))
            places = geocoding.parse_places(json.loads(content.decode("utf-8")))
        except ValueError as exc:  # also not JSON, not UTF-8
            self._say(
                self.tr("No search: {}. Coordinates are read without network.").format(
                    exc
                )
            )
            return
        self._show(places)
        self._say("" if places else self.tr("Nothing found."))

    def _describe(self, place: FoundPlace) -> str:
        """The second line: what it is, and where."""
        kinds = {
            geocoding.HOUSE: self.tr("address"),
            geocoding.STREET: self.tr("street"),
            geocoding.LOCALITY: self.tr("locality"),
            geocoding.COMMUNE: self.tr("commune"),
            geocoding.COORDINATES: self.tr("coordinates, read without network"),
        }
        kind = kinds.get(place.kind) or place.category
        if kind == "epci":
            kind = self.tr("group of communes")
        where = place.city if place.kind != geocoding.COMMUNE else ""
        if place.department:
            where = f"{where} ({place.department})".strip()
        return " · ".join(part for part in (kind, where) if part)

    def _show(self, places: list[FoundPlace]) -> None:
        self._places = places
        self.list.clear()
        for place in places:
            item = QTreeWidgetItem([place.name])
            item.setData(0, SUBTITLE_ROLE, self._describe(place))
            self.list.addTopLevelItem(item)
        if places:
            self.list.setCurrentItem(self.list.topLevelItem(0))
        self._update_buttons()

    # ------------------------------------------------------------------
    # Choice
    # ------------------------------------------------------------------
    def place(self) -> FoundPlace | None:
        """The place selected in the list."""
        index = self.list.indexOfTopLevelItem(self.list.currentItem())
        return self._places[index] if 0 <= index < len(self._places) else None

    def _update_buttons(self) -> None:
        for button in self.buttons.values():
            button.setEnabled(self.place() is not None)

    def _choose(self, action: str) -> None:
        place = self.place()
        if place is not None:
            self.chosen = (action, place)
            self.accept()

    def done(self, result):
        """Closed, whatever the way: an answer still to come is ignored."""
        self._asked += 1
        super().done(result)


def ask_place(actions, parent=None, fetch=None) -> tuple[str, FoundPlace] | None:
    """Open the window; what was chosen, or None."""
    dialog = PlaceDialog(actions, parent, fetch)
    dialog.exec()
    chosen = dialog.chosen
    dialog.deleteLater()
    return chosen
