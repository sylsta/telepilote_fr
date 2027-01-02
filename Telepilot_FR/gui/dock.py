# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The "Télépilote FR" panel: a dock holding one tab per feature.

Télépilote FR works on its own: it has its own panel rather than tabs in
FlyPath's, which it does not need. Each
feature adds a page with :meth:`TelepiloteDock.add_page`: the layers,
the flight zones, the mission, the team.

When FlyPath is installed, the panel is placed, the first time, as a tab
next to FlyPath's panel (see :mod:`Telepilot_FR.Telepilot_FR_main`), so that both
are side by side without Télépilote FR touching FlyPath's widgets.
"""

from __future__ import annotations

from qgis.gui import QgsDockWidget
from qgis.PyQt.QtCore import QRect, QSize, Qt
from qgis.PyQt.QtWidgets import (
    QHBoxLayout,
    QStyle,
    QStyleOptionDockWidget,
    QStylePainter,
    QWidget,
)

from Telepilot_FR.__about__ import __title__
from Telepilot_FR.gui.panel_tabs import PanelTabs
from Telepilot_FR.toolbelt.compat import qenum

#: Object name of the panel: QGIS saves and restores the window layout by
#: object name, so it must never change.
DOCK_OBJECT_NAME = "TelepiloteFrDock"

#: Space on each side of the icon of the title bar, in pixels.
ICON_MARGIN = 4


class TelepiloteDock(QgsDockWidget):
    """The plugin's panel: a tab widget, one page per feature."""

    def __init__(self, parent=None):
        super().__init__(__title__, parent)
        self.setObjectName(DOCK_OBJECT_NAME)
        self.tabs = PanelTabs(self)
        self.tabs.setDocumentMode(True)
        self.setWidget(self.tabs)

    def title_area(self) -> QRect:
        """The title bar drawn by this widget; empty when there is none: the
        window of a panel detached on Windows and macOS has its own, with the
        icon."""
        content = self.widget()
        option = QStyleOptionDockWidget()
        self.initStyleOption(option)
        if (
            content is None
            or self.titleBarWidget() is not None
            or getattr(option, "verticalTitleBar", False)
            or content.y() < option.rect.height()  # kept from before: not shown
        ):
            return QRect()
        return option.rect

    def icon_area(self) -> QRect:
        """Where the icon is, at the left of the title; empty without one."""
        area = self.title_area()
        if area.isEmpty() or self.windowIcon().isNull() or self.isRightToLeft():
            return QRect()
        size = self.style().pixelMetric(
            qenum(QStyle, "PixelMetric.PM_SmallIconSize"), None, self
        )
        size = min(size, area.height() - 2)
        return QRect(
            area.left() + ICON_MARGIN,
            area.top() + (area.height() - size) // 2,
            size,
            size,
        )

    def paintEvent(self, event):  # noqa: N802 - Qt override
        """The title bar of Qt, with the icon of the plugin before the title.

        Qt has no icon there. A title bar of our own (``setTitleBarWidget``)
        would lose the look of the theme, and the window of the system once the
        panel is detached: here the style draws its title bar as usual, only
        further to the right, and the buttons stay those of Qt.
        """
        icon = self.icon_area()
        if icon.isEmpty():
            super().paintEvent(event)
            return
        painter = QStylePainter(self)
        if self.isFloating():
            frame = QStyleOptionDockWidget()
            self.initStyleOption(frame)
            frame.rect = self.rect()
            painter.drawPrimitive(
                qenum(QStyle, "PrimitiveElement.PE_FrameDockWidget"), frame
            )
        title = QStyleOptionDockWidget()
        self.initStyleOption(title)
        whole, text = QRect(title.rect), title.title
        element = qenum(QStyle, "ControlElement.CE_DockWidgetTitle")
        # Under the icon, the bar without its title; then the rest, moved.
        left = QRect(whole)
        left.setRight(icon.right())
        painter.setClipRect(left)
        title.title = ""
        painter.drawControl(element, title)
        right = QRect(whole)
        right.setLeft(icon.right() + 1)
        painter.setClipRect(right)
        title.title = text
        title.rect = right
        painter.drawControl(element, title)
        painter.setClipping(False)
        self.windowIcon().paint(painter, icon)
        painter.end()  # before Qt paints the rest, whenever Python frees it

    def set_corner_buttons(self, buttons) -> None:
        """Small buttons at the right end of the tab bar (help, settings):
        what is not a page of its own stays at hand without taking a tab."""
        corner = QWidget(self.tabs)
        layout = QHBoxLayout(corner)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        for button in buttons:
            button.setAutoRaise(True)
            # The size of the icons of the tabs: each pixel is one less for them.
            button.setIconSize(QSize(16, 16))
            layout.addWidget(button)
        self.tabs.setCornerWidget(corner, qenum(Qt, "Corner.TopRightCorner"))
        self.corner = corner

    def add_page(self, widget, title: str, icon, tooltip: str = "") -> int:
        """Add a feature page; returns its index."""
        return self.tabs.add_page(widget, title, icon, tooltip)

    def set_page_title(self, widget, title: str) -> None:
        """Rename the tab of a page."""
        self.tabs.set_title(self.tabs.indexOf(widget), title)

    def show_page(self, widget) -> None:
        """Show the panel on a given page (and raise it if tabified)."""
        index = self.tabs.indexOf(widget)
        if index >= 0:
            self.tabs.setCurrentIndex(index)
        self.setUserVisible(True)
        self.raise_()
