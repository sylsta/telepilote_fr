# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""*Plugins > Télépilote FR > Layers*: the layers of the catalogue, by theme::

    Regulation (2/4)          ▸  ☑ UAS geographical zones (SIA)
    Protected areas (0/9)     ▸  ☐ No aerial data capture zones  …
    …
    ─────────────
    Add the default layers
    Import the UAS zones of the SIA…
    Tidy up the layers

A tick says that the layer **is in the project**, whoever added it: ticking
adds it at once, in its place of the layer tree; unticking removes it. The
ticks of the Layers tab are something else, a selection to be added together:
neither changes the other.

A layer removed is kept until the next one, and a message offers to put it back
as it was: its style, filter or labels may have been changed by hand, and QGIS
does not say so reliably (a project opened again looks changed).

The menus stay open when a layer is ticked, to take several in a row, except
in the menu bar of macOS, which is drawn by the system and closes.
"""

from __future__ import annotations

import contextlib

from qgis.core import QgsProject
from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtWidgets import QMenu, QPushButton

from Telepilot_FR.__about__ import __title__
from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.gui import layer_loader, sia_files, style
from Telepilot_FR.toolbelt.compat import QAction
from Telepilot_FR.toolbelt.log_handler import INFO, PlgLogger, bar_text

#: Seconds left to put back a layer just removed.
UNDO_SECONDS = 15


class ThemeMenu(QMenu):
    """The layers of a theme; a click on a tick does not close it."""

    def __init__(self, title: str, closes, parent=None):
        """:param closes: ``closes(action)`` is True for a click that closes
        the menu as usual (a window is about to open)."""
        super().__init__(title, parent)
        self._closes = closes
        self.setToolTipsVisible(True)

    def mouseReleaseEvent(self, event):  # noqa: N802 - Qt override
        action = self.activeAction()
        if (
            action is None
            or not action.isEnabled()
            or not self.actionGeometry(action).contains(event.pos())
            or self._closes(action)
        ):
            super().mouseReleaseEvent(event)
            return
        action.trigger()


class LayersMenu(QMenu):
    """The themes of the catalogue, then what concerns all the layers."""

    def __init__(self, iface, page, others=(), project=None, parent=None):
        """
        :param page: the Layers tab, which adds the layers and reports.
        :param others: entries put at the end.
        :param project: the current one by default.
        """
        super().__init__(parent)
        self.setTitle(self.tr("Layers"))
        self._iface = iface
        self._page = page
        self._project = project or QgsProject.instance()
        self._removed = None  # (catalogue id, layer, was it shown)
        self._notice = None
        #: The tick of each layer, by catalogue id.
        self.ticks: dict[str, QAction] = {}
        #: ``(menu, title, [catalogue ids])`` of each theme.
        self.themes = []
        for key, title, sources in catalog.by_theme():
            title = QCoreApplication.translate(catalog.CONTEXT, title)
            menu = ThemeMenu(title, self._asks_a_file, self)
            menu.setIcon(style.layer_theme_icon(key))
            for source in sources:
                tick = menu.addAction(style.menu_text(layer_loader.title_of(source)))
                tick.setCheckable(True)
                tick.setData(source.id)
                tick.setToolTip(style.tooltip(page.describe(source)))
                tick.triggered.connect(lambda *_, i=source.id: self.toggle(i))
                self.ticks[source.id] = tick
            menu.aboutToShow.connect(self.refresh)
            self.addMenu(menu)
            self.themes.append((menu, title, [s.id for s in sources]))
        self.addSeparator()
        self.default_action = self.addAction(self.tr("Add the default layers"))
        self.default_action.triggered.connect(
            lambda *_: self._page.add(catalog.flight_prep_ids())
        )
        for action in others:
            self.addAction(action)
        # Also when a project is opened, or a layer removed in the tree: the
        # search of QGIS shows the ticks without opening the menus.
        self._project.layersAdded.connect(self.refresh)
        self._project.layersRemoved.connect(self.refresh)
        self._project.cleared.connect(self._forget_removed)
        self.aboutToShow.connect(self.refresh)
        self.refresh()

    def shutdown(self) -> None:
        # TypeError/RuntimeError: already disconnected.
        for signal, slot in (
            (self._project.layersAdded, self.refresh),
            (self._project.layersRemoved, self.refresh),
            (self._project.cleared, self._forget_removed),
        ):
            with contextlib.suppress(TypeError, RuntimeError):
                signal.disconnect(slot)
        self._forget_removed()
        self.deleteLater()

    # ------------------------------------------------------------------
    def refresh(self, *_args) -> None:
        """The ticks as the project is, and how many of each theme."""
        present = layer_loader.layer_ids_in(self._project)
        for layer_id, tick in self.ticks.items():
            tick.setChecked(layer_id in present)
        for menu, title, ids in self.themes:
            count = sum(layer_id in present for layer_id in ids)
            menu.setTitle(f"{style.menu_text(title)} ({count}/{len(ids)})")

    @staticmethod
    def _needs_import(layer_id) -> bool:
        """The UAS zones, while no dataset of the SIA is imported."""
        return (
            catalog.BY_ID[layer_id].kind == catalog.SIA
            and not sia_files.status_text()[1]
        )

    def _asks_a_file(self, action) -> bool:
        layer_id = action.data()
        present = layer_loader.layer_ids_in(self._project)
        return layer_id not in present and self._needs_import(layer_id)

    def toggle(self, layer_id: str) -> None:
        """Add the layer, or remove it if the project holds it (and not after
        the tick: Qt has already changed it)."""
        try:
            if layer_id in layer_loader.layer_ids_in(self._project):
                self.remove(layer_id)
            elif not self._needs_import(layer_id) or self._page.import_sia():
                self._page.add([layer_id])
        finally:
            self.refresh()  # the service may not have answered

    # ------------------------------------------------------------------
    # Remove, put back
    # ------------------------------------------------------------------
    def remove(self, layer_id: str) -> None:
        self._forget_removed()
        layer, shown = layer_loader.take_layer(self._project, layer_id)
        if layer is None:
            return
        self._removed = (layer_id, layer, shown)
        bar = self._iface.messageBar()
        text = self.tr("Layer removed: {}.").format(
            layer_loader.title_of(catalog.BY_ID[layer_id])
        )
        self._notice = bar.createMessage(__title__, bar_text(text))
        button = QPushButton(self.tr("Put it back"))
        button.clicked.connect(lambda *_: self.put_back())
        self._notice.layout().addWidget(button)
        # Closed by its time or by the user: nothing to put back any more.
        self._notice.destroyed.connect(lambda *_: self._notice_closed(layer))
        bar.pushWidget(self._notice, PlgLogger.qgis_level(INFO), UNDO_SECONDS)

    def put_back(self) -> bool:
        """The layer removed last, as it was."""
        if self._removed is None:
            return False
        (layer_id, layer, shown), self._removed = self._removed, None
        self._close_notice()
        if layer_id in layer_loader.layer_ids_in(self._project):
            return False  # added again meanwhile
        layer_loader.put_layer(self._project, layer, shown)
        return True

    def _notice_closed(self, layer) -> None:
        """Its message is gone, maybe after the removal of another layer."""
        if self._removed is not None and self._removed[1] is layer:
            self._removed = self._notice = None

    def _close_notice(self) -> None:
        notice, self._notice = self._notice, None
        if notice is not None:
            with contextlib.suppress(RuntimeError):  # already destroyed
                self._iface.messageBar().popWidget(notice)

    def _forget_removed(self) -> None:
        self._removed = None
        self._close_notice()
