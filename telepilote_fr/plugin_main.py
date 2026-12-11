# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Plugin class: the "Télépilote FR" panel, menu entries and toolbar button.

Where the panel goes
--------------------
Télépilote FR has its own panel (it works without FlyPath). When the
FlyPath mission planner is installed, the panel is placed **the first time**
as a tab next to FlyPath's panel, with ``QMainWindow.tabifyDockWidget``:
both are then side by side, and Télépilote FR never touches FlyPath's own
widgets. Without FlyPath, the panel goes to the right dock area.

Afterwards the user may move, detach or close the panel: QGIS saves the
window layout (by the panels' object names) and restores it at the next
start, so the automatic placement is done only once (a setting remembers
it), and never fights the user's own layout.

QGIS loads plugins in an unspecified order: FlyPath's panel may not exist
yet when our ``initGui`` runs. The placement is therefore attempted at
``initGui`` and again when QGIS emits ``initializationCompleted`` (every
plugin loaded).
"""

from __future__ import annotations

import contextlib

from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QCoreApplication, QLocale, Qt, QTranslator, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon
from qgis.PyQt.QtWidgets import QDockWidget

from telepilote_fr.__about__ import (
    DIR_PLUGIN_ROOT,
    __slug__,
    __title__,
    __uri_documentation__,
)
from telepilote_fr.gui.about_page import AboutPage
from telepilote_fr.gui.dock import TelepiloteDock
from telepilote_fr.toolbelt.compat import QAction, qenum

#: Icon of the toolbar button, the menu and the panel (16-24 px drawing);
#: the plugin manager shows the larger icon.svg (metadata.txt).
ICON_PATH = DIR_PLUGIN_ROOT / "resources" / "images" / "icon-small.svg"

#: Object name of FlyPath's panel (set by FlyPath in its initGui).
FLYPATH_DOCK = "FlyPathDock"

#: Setting remembering that the panel was placed once (see module docstring).
KEY_DOCK_PLACED = f"{__slug__}/dock_placed"


class TelepiloteFrPlugin:
    """The object QGIS creates through ``classFactory``."""

    def __init__(self, iface):
        """:param iface: the ``QgisInterface`` given by QGIS."""
        self.iface = iface
        self.dock: TelepiloteDock | None = None
        self._actions: list = []
        self._translator = None
        self._install_translator()

    @staticmethod
    def tr(text: str) -> str:
        """Translate ``text`` (the class is not a QObject, so no self.tr)."""
        return QCoreApplication.translate("TelepiloteFrPlugin", text)

    @staticmethod
    def _language() -> str:
        """Two-letter code of the language chosen in the QGIS options.

        The QGIS setting can differ from the system locale; when it is not
        set (QGIS follows the system), the system locale is used.
        """
        locale = QgsSettings().value("locale/userLocale", "", type=str)
        return (locale or QLocale().name())[:2]

    def _install_translator(self):
        """Load ``resources/i18n/telepilote_fr_<lang>.qm`` if it exists.

        The interface is written in English; the French translation is used
        when QGIS is in French. Other languages fall back to English.
        """
        language = self._language()
        qm_file = DIR_PLUGIN_ROOT / "resources" / "i18n" / f"{__slug__}_{language}.qm"
        if not qm_file.exists():
            return
        translator = QTranslator()
        if translator.load(str(qm_file)):
            QCoreApplication.installTranslator(translator)
            self._translator = translator  # keep a reference (Qt does not)

    def documentation_url(self) -> str:
        """Documentation in the language of QGIS (French or English)."""
        if self._language() == "fr":
            return __uri_documentation__.rstrip("/") + "/fr/"
        return __uri_documentation__

    # ------------------------------------------------------------------
    # QGIS plugin API
    # ------------------------------------------------------------------
    def initGui(self):  # noqa: N802 - QGIS plugin API
        """Create the panel, the menu entries and the toolbar button."""
        icon = QIcon(str(ICON_PATH))
        main_window = self.iface.mainWindow()

        self.dock = TelepiloteDock(main_window)
        self.dock.setWindowIcon(icon)
        self.about_page = AboutPage(self.documentation_url())
        self.dock.add_page(self.about_page, self.tr("About"))

        # The panel's own show/hide action, checked while it is visible.
        self.action_show = self.dock.toggleViewAction()
        self.action_show.setIcon(icon)
        self.action_show.setText(__title__)
        self.action_show.setToolTip(self.tr("Show or hide the Télépilote FR panel"))

        self.action_help = QAction(
            QgsApplication.getThemeIcon("mActionHelpContents.svg"),
            self.tr("Help"),
            main_window,
        )
        self.action_help.triggered.connect(self.open_documentation)

        self._actions = [self.action_show, self.action_help]
        for action in self._actions:
            self.iface.addPluginToMenu(__title__, action)
        self._set_plugin_menu_icon(icon)
        self.iface.addToolBarIcon(self.action_show)

        self._place_dock()
        self.iface.initializationCompleted.connect(self._on_initialization_completed)

    def unload(self):
        """Remove everything ``initGui`` added (called on disable/reload)."""
        # TypeError/RuntimeError: the slot was already disconnected.
        with contextlib.suppress(TypeError, RuntimeError):
            self.iface.initializationCompleted.disconnect(
                self._on_initialization_completed
            )
        for action in self._actions:
            self.iface.removePluginMenu(__title__, action)
        self.iface.removeToolBarIcon(self.action_show)
        self._actions = []
        if self.dock is not None:
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None
        if self._translator is not None:
            QCoreApplication.removeTranslator(self._translator)
            self._translator = None

    # ------------------------------------------------------------------
    # Panel placement
    # ------------------------------------------------------------------
    def _on_initialization_completed(self):
        """Every plugin is loaded: FlyPath's panel exists if it ever will."""
        self._place_dock()

    def _flypath_dock(self) -> QDockWidget | None:
        """FlyPath's panel, if FlyPath is loaded."""
        return self.iface.mainWindow().findChild(QDockWidget, FLYPATH_DOCK)

    def _place_dock(self) -> None:
        """Put the panel next to FlyPath's the first time (module docstring).

        The panel is added to the main window once (right area); then, as
        long as it was never placed next to FlyPath, it is tabified with
        FlyPath's panel as soon as that one exists. The tab of FlyPath stays
        in front: our panel is one click away, it does not take its place.
        """
        main_window = self.iface.mainWindow()
        right = qenum(Qt, "DockWidgetArea.RightDockWidgetArea")
        if main_window.dockWidgetArea(self.dock) == qenum(
            Qt, "DockWidgetArea.NoDockWidgetArea"
        ):
            self.iface.addDockWidget(right, self.dock)
        settings = QgsSettings()
        if settings.value(KEY_DOCK_PLACED, False, type=bool):
            return
        flypath = self._flypath_dock()
        if flypath is None:
            return
        main_window.tabifyDockWidget(flypath, self.dock)
        flypath.raise_()
        settings.setValue(KEY_DOCK_PLACED, True)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def open_documentation(self):
        """Open the documentation in the web browser."""
        QDesktopServices.openUrl(QUrl(self.documentation_url()))

    def _set_plugin_menu_icon(self, icon: QIcon) -> None:
        """Show the plugin icon in front of its submenu of the Plugins menu.

        ``iface.addPluginToMenu`` creates the submenu without icon and does
        not return it: it is found among the actions of the Plugins menu by
        its title (QGIS may add an "&" accelerator). If QGIS organises its
        menu differently one day, the submenu simply stays without icon.
        """
        plugin_menu = self.iface.pluginMenu()
        if plugin_menu is None:
            return
        for action in plugin_menu.actions():
            if (
                action.menu() is not None
                and action.text().replace("&", "") == __title__
            ):
                action.setIcon(icon)
                return
