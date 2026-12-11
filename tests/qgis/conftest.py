# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Fixtures of the QGIS tests: a QGIS application and a fake ``iface``.

These tests run inside a QGIS Python environment (the CI uses the official
QGIS 3 and QGIS 4 Docker images), with real Qt widgets.
"""

import pytest
from qgis.core import QgsApplication, QgsSettings
from qgis.gui import QgsMessageBar
from qgis.PyQt.QtCore import QObject, pyqtSignal
from qgis.PyQt.QtWidgets import QMainWindow, QMenu

from telepilote_fr.plugin_main import KEY_DOCK_PLACED
from telepilote_fr.toolbelt import preferences

_APP = None


@pytest.fixture(scope="session", autouse=True)
def qgis_app():
    """One QGIS application for the whole session (offscreen in the CI)."""
    global _APP
    if QgsApplication.instance() is None:
        _APP = QgsApplication([], True)
        _APP.initQgis()
    yield QgsApplication.instance()


class FakeIface(QObject):
    """Just what the plugin uses of ``QgisInterface``, on a real window."""

    initializationCompleted = pyqtSignal()  # noqa: N815 - QgisInterface name

    def __init__(self):
        super().__init__()
        self.window = QMainWindow()
        self.plugins_menu = QMenu("Plugins")
        self.toolbar_actions = []
        self.options_factories = []
        self.options_opened = []
        self.message_bar = QgsMessageBar()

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

    def addToolBarIcon(self, action):  # noqa: N802
        self.toolbar_actions.append(action)

    def removeToolBarIcon(self, action):  # noqa: N802
        self.toolbar_actions.remove(action)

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


@pytest.fixture
def iface():
    """A fresh fake iface, with the "panel placed" setting cleared."""
    QgsSettings().remove(KEY_DOCK_PLACED)
    fake = FakeIface()
    yield fake
    QgsSettings().remove(KEY_DOCK_PLACED)
    fake.window.deleteLater()


#: Settings reset around the tests using a temporary personal library.
_KEYS = (
    preferences.KEY_TEAM_LIBRARIES,
    preferences.KEY_DEFAULT_LIBRARY,
    preferences.KEY_USER_NAME,
    preferences.KEY_ANNOUNCED,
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
