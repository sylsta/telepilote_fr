# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The panel, its placement next to FlyPath, menus and toolbar."""

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QDockWidget

from Telepilot_FR.__about__ import __title__
from Telepilot_FR.Telepilot_FR_main import (
    FLYPATH_DOCK,
    KEY_DOCK_PLACED,
    TelepiloteFrPlugin,
)
from Telepilot_FR.toolbelt.compat import qenum


def _flypath_dock(iface):
    """A dock standing for FlyPath's (same object name)."""
    dock = QDockWidget("FlyPath", iface.window)
    dock.setObjectName(FLYPATH_DOCK)
    iface.window.addDockWidget(qenum(Qt, "DockWidgetArea.RightDockWidgetArea"), dock)
    return dock


def test_without_flypath_the_panel_goes_right(iface):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    right = qenum(Qt, "DockWidgetArea.RightDockWidgetArea")
    assert iface.window.dockWidgetArea(plugin.dock) == right
    assert not QgsSettings().value(KEY_DOCK_PLACED, False, type=bool)
    assert [plugin.dock.tabs.tabText(i) for i in range(plugin.dock.tabs.count())] == [
        "Layers",
        "Flight zones",
        "Point",
        "Mission",
        "Drones",
    ]
    # Help, About and Settings: buttons at the end of the tab bar.
    assert plugin.dock.tabs.cornerWidget() is plugin.dock.corner
    assert plugin.help_button.menu().actions() == [
        plugin.action_help,
        plugin.action_about,
    ]
    submenu = next(
        a.menu() for a in iface.plugins_menu.actions() if a.menu() is not None
    )
    assert plugin.action_about in submenu.actions()
    assert plugin.dock.tabs.currentWidget() is plugin.layers_page
    plugin.unload()


def test_with_flypath_the_panel_is_tabified_once(iface):
    flypath = _flypath_dock(iface)
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    assert plugin.dock in iface.window.tabifiedDockWidgets(flypath)
    assert QgsSettings().value(KEY_DOCK_PLACED, False, type=bool)
    # The user moves the panel away: it is never placed again.
    left = qenum(Qt, "DockWidgetArea.LeftDockWidgetArea")
    iface.window.addDockWidget(left, plugin.dock)
    iface.initializationCompleted.emit()
    assert iface.window.dockWidgetArea(plugin.dock) == left
    plugin.unload()


def test_flypath_loaded_after_us(iface):
    """QGIS may load FlyPath after Télépilote FR: placed when all are loaded."""
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    flypath = _flypath_dock(iface)
    iface.initializationCompleted.emit()
    assert plugin.dock in iface.window.tabifiedDockWidgets(flypath)
    plugin.unload()


def test_menu_toolbar_and_unload(iface):
    plugin = TelepiloteFrPlugin(iface)
    plugin.initGui()
    submenu = next(a for a in iface.plugins_menu.actions() if a.text() == __title__)
    assert not submenu.icon().isNull()
    assert [a.text() for a in submenu.menu().actions()] == [
        __title__,
        "Settings…",
        "Help",
        "About Télépilote FR…",
    ]
    assert plugin.action_show in iface.toolbar_actions
    plugin.unload()
    assert iface.toolbar_actions == []
    assert submenu.menu().actions() == []
    assert plugin.dock is None
