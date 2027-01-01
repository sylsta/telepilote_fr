# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Fixtures of the QGIS tests: a QGIS application and a fake ``iface``.

These tests run inside a QGIS Python environment (the CI uses the official
QGIS 3 and QGIS 4 Docker images), with real Qt widgets.
"""

import pytest
from qgis.core import QgsLayerTreeModel, QgsProject, QgsSettings
from qgis.gui import (
    QgsLayerTreeMapCanvasBridge,
    QgsLayerTreeView,
    QgsMapCanvas,
    QgsMessageBar,
)
from qgis.PyQt.QtCore import QObject, pyqtSignal
from qgis.PyQt.QtWidgets import QMainWindow, QMenu
from qgis.testing import start_app
from qt_helpers import destroy

from Telepilot_FR.Telepilot_FR_main import KEY_DOCK_PLACED
from Telepilot_FR.toolbelt import preferences

# One QgsApplication for the whole session, without GUI event loop.
# start_app (from QGIS itself) also registers the clean shutdown of QGIS
# (exitQgis) at interpreter exit. An application created by hand is
# instead destroyed by Python's garbage collector, in no particular order
# with the widgets still alive, which crashes Qt 6 at the end of the run
# ("double free or corruption").
QGIS_APP = start_app()


@pytest.fixture(scope="session")
def qgis_app():
    """The QGIS application of the session (kept for the tests' signature)."""
    return QGIS_APP


class FakeIface(QObject):
    """Just what the plugin uses of ``QgisInterface``, on a real window."""

    initializationCompleted = pyqtSignal()  # noqa: N815 - QgisInterface name

    def __init__(self):
        super().__init__()
        self.window = QMainWindow()
        self.plugins_menu = QMenu("Plugins")
        self.toolbar_actions = []
        self.shortcut_actions = []
        self.options_factories = []
        self.options_opened = []
        # Child of the window: destroyed with it, while QGIS still runs. A
        # parentless widget would be destroyed by Python's garbage collector
        # at interpreter exit, after the application, which crashes Qt 6.
        self.message_bar = QgsMessageBar(self.window)
        self.canvas = QgsMapCanvas(self.window)
        # As in QGIS: the layer tree of the current project drives the canvas.
        self.bridge = QgsLayerTreeMapCanvasBridge(
            QgsProject.instance().layerTreeRoot(), self.canvas, self.window
        )
        # The layer tree panel (info icons of the catalogue layers).
        self.tree_model = QgsLayerTreeModel(
            QgsProject.instance().layerTreeRoot(), self.window
        )
        self.tree_view = QgsLayerTreeView(self.window)
        self.tree_view.setModel(self.tree_model)

    def mainWindow(self):  # noqa: N802
        return self.window

    def pluginMenu(self):  # noqa: N802
        return self.plugins_menu

    def addPluginToMenu(self, title, action):  # noqa: N802
        menu = next(
            (a.menu() for a in self.plugins_menu.actions() if a.text() == title),
            None,
        )
        if menu is None:
            menu = self.plugins_menu.addMenu(title)
        menu.addAction(action)

    def removePluginMenu(self, title, action):  # noqa: N802
        for entry in self.plugins_menu.actions():
            if entry.text() == title and entry.menu() is not None:
                entry.menu().removeAction(action)

    def registerMainWindowAction(self, action, shortcut):  # noqa: N802
        assert action.objectName()
        self.shortcut_actions.append(action)
        return True

    def unregisterMainWindowAction(self, action):  # noqa: N802
        self.shortcut_actions.remove(action)
        return True

    def addToolBarIcon(self, action):  # noqa: N802
        self.toolbar_actions.append(action)

    def removeToolBarIcon(self, action):  # noqa: N802
        self.toolbar_actions.remove(action)

    def addToolBar(self, title):  # noqa: N802
        return self.window.addToolBar(title)

    def addDockWidget(self, area, dock):  # noqa: N802
        self.window.addDockWidget(area, dock)

    def removeDockWidget(self, dock):  # noqa: N802
        self.window.removeDockWidget(dock)

    def registerOptionsWidgetFactory(self, factory):  # noqa: N802
        self.options_factories.append(factory)

    def unregisterOptionsWidgetFactory(self, factory):  # noqa: N802
        self.options_factories.remove(factory)

    def showOptionsDialog(self, parent=None, currentPage=""):  # noqa: N802, N803
        self.options_opened.append(currentPage)

    def messageBar(self):  # noqa: N802
        return self.message_bar

    def layerTreeCanvasBridge(self):  # noqa: N802
        return self.bridge

    def mapCanvas(self):  # noqa: N802
        return self.canvas

    def layerTreeView(self):  # noqa: N802
        return self.tree_view


@pytest.fixture
def iface(personal_root):
    """A fresh fake iface, with the "panel placed" setting cleared.

    It also uses a temporary personal library (``personal_root``): the
    Drones page reads the libraries as soon as the plugin starts, and must
    never read the profile of the person running the tests.
    """
    QgsSettings().remove(KEY_DOCK_PLACED)
    fake = FakeIface()
    yield fake
    QgsSettings().remove(KEY_DOCK_PLACED)
    destroy(fake.window)


#: Settings reset around the tests using a temporary personal library.
_KEYS = (
    preferences.KEY_TEAM_LIBRARIES,
    preferences.KEY_DEFAULT_LIBRARY,
    preferences.KEY_USER_NAME,
    preferences.KEY_ANNOUNCED,
    preferences.KEY_FIRST_STEPS,
    preferences.KEY_MISSION,
    preferences.KEY_MISSION_FOLDED,
    preferences.KEY_HIDDEN_ZONES,
    preferences.KEY_NARROW_TABS,
    preferences.KEY_MAP_LOCATION,
    preferences.KEY_MAP_PERSONAL_ID,
    preferences.KEY_OFFLINE_WARN_MB,
    preferences.KEY_OFFLINE_MAX_MB,
    preferences.KEY_WIND_ENABLED,
    preferences.KEY_WIND_LIMIT,
    preferences.KEY_WIND_HAS_KEY,
    preferences.KEY_AROME_HAS_KEY,
)


@pytest.fixture
def personal_root(tmp_path, monkeypatch):
    """Use a temporary personal library (and default settings) for one test.

    :return: the root of that personal library.
    """
    root = tmp_path / "personal"
    monkeypatch.setattr(preferences, "personal_root", lambda: root)
    for key in _KEYS:
        QgsSettings().remove(key)
    yield root
    for key in _KEYS:
        QgsSettings().remove(key)
