# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The tabs of the panel: an icon and a name each, when there is room.

With their icons, the four tabs need about 445 pixels in the default theme of
QGIS and 500 in *Night Mapping*, more than a narrow panel has. :class:`PanelTabs`
measures what the icons and the names need together. What a narrower panel
shows is a choice of the user (settings page, *Panel*):

* ``NARROW_ALL`` (default): the icons and the names, with the arrows of Qt to
  scroll to the tabs out of sight;
* ``NARROW_NAMES``: the names alone;
* ``NARROW_CURRENT``: the name of the open tab, the icons of the others;
* ``NARROW_ICONS``: the icons alone.

A tab without its name says it in its tooltip and to the screen readers.

The names are kept here, and changed with :meth:`PanelTabs.set_title`, since
``tabText`` is empty when only the icon is shown.
"""

from __future__ import annotations

from dataclasses import dataclass

from qgis.PyQt.QtCore import QEvent, Qt, QTimer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QTabWidget

from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum


@dataclass
class _Tab:
    """What a tab shows when there is room."""

    title: str
    icon: QIcon
    tooltip: str


class PanelTabs(QTabWidget):
    """A tab widget able to show less when its tabs do not fit."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tabs: list[_Tab] = []
        self._narrow = preferences.narrow_tabs()
        # Arrows when the tabs do not fit, names never cut: said here, since
        # some styles (macOS) do otherwise.
        self.setUsesScrollButtons(True)
        self.setElideMode(qenum(Qt, "TextElideMode.ElideNone"))
        #: Width of the tabs with their icons and names; None: to measure.
        self._full_width: int | None = None
        # The theme and the font change the widths. The tab bar takes them
        # after this widget: measured once the event loop is back.
        self._later = QTimer(self)
        self._later.setSingleShot(True)
        self._later.setInterval(0)
        self._later.timeout.connect(self._measure_again)
        self.currentChanged.connect(lambda *_: self.arrange())

    # ------------------------------------------------------------------
    # Content
    # ------------------------------------------------------------------
    def add_page(self, widget, title: str, icon: QIcon, tooltip: str = "") -> int:
        """Add a page at the end; returns its index."""
        # Before addTab: the first page becomes the current one at once.
        self._tabs.append(_Tab(title, icon, tooltip))
        index = self.addTab(widget, icon, title)
        self.tabBar().setAccessibleTabName(index, title)
        self._measure_again()
        return index

    def title(self, index: int) -> str:
        """The name of a tab, shown or not."""
        return self._tabs[index].title

    def set_title(self, index: int, title: str) -> None:
        """Rename a tab."""
        if title != self._tabs[index].title:
            self._tabs[index].title = title
            self.tabBar().setAccessibleTabName(index, title)
            self._measure_again()

    def apply_preferences(self) -> None:
        """Read again what to show in a narrow panel (settings saved)."""
        self._narrow = preferences.narrow_tabs()
        self.arrange()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def fits(self) -> bool:
        """Whether every tab has room for its icon and its name."""
        if self._full_width is None:
            for index in range(len(self._tabs)):
                self._show(index, icon=True, name=True)
            self._full_width = self.tabBar().sizeHint().width()
        corner = self.cornerWidget()
        taken = corner.sizeHint().width() if corner is not None else 0
        return self._full_width + taken <= self.width()

    def arrange(self) -> None:
        """Show on each tab what the width and the choice of the user allow."""
        if self.count() != len(self._tabs):
            return  # a page is being added
        whole = self._narrow == preferences.NARROW_ALL or self.fits()
        for index in range(len(self._tabs)):
            if whole:
                icon = name = True
            elif self._narrow == preferences.NARROW_CURRENT:
                icon, name = True, index == self.currentIndex()
            else:
                icon = self._narrow == preferences.NARROW_ICONS
                name = not icon
            self._show(index, icon, name)

    def _show(self, index: int, icon: bool, name: bool) -> None:
        """Set what one tab shows, touching only what changes: each change
        has the tab bar laid out again."""
        tab = self._tabs[index]
        text = tab.title if name else ""
        if self.tabText(index) != text:
            self.setTabText(index, text)
        if self.tabIcon(index).isNull() == icon:
            self.setTabIcon(index, tab.icon if icon else QIcon())
        tooltip = tab.tooltip
        if not name:
            tooltip = f"{tab.title}\n{tooltip}" if tooltip else tab.title
        if self.tabToolTip(index) != tooltip:
            self.setTabToolTip(index, tooltip)

    def _measure_again(self) -> None:
        self._full_width = None
        self.arrange()

    # ------------------------------------------------------------------
    # Qt events
    # ------------------------------------------------------------------
    def resizeEvent(self, event):  # noqa: N802 - Qt name
        super().resizeEvent(event)
        self.arrange()

    def showEvent(self, event):  # noqa: N802 - Qt name
        super().showEvent(event)
        # Before its first display, a widget has not the font of the theme yet.
        self._later.start()

    def changeEvent(self, event):  # noqa: N802 - Qt name
        super().changeEvent(event)
        if event.type() in (
            qenum(QEvent, "Type.StyleChange"),
            qenum(QEvent, "Type.FontChange"),
        ):
            self._later.start()
