# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The "Drones" toolbar shared by the drone plugins.

This module is deliberately the same file in FlyPath Plus and in Télépilote FR:
neither plugin depends on the other for its button. Whichever starts first
creates the toolbar, the other one finds it by its object name, and whichever
leaves last removes it. **Keep the two copies identical**, above all
:data:`TOOLBAR_NAME` and :data:`RANK_PROPERTY`.

Buttons are ordered by a rank stored on each action, so that their order does
not depend on the order in which QGIS started the plugins.
"""

from qgis.PyQt import sip
from qgis.PyQt.QtWidgets import QToolBar

#: Object name of the toolbar: how each plugin finds it, and how QGIS saves
#: its place in the window.
TOOLBAR_NAME = "DroneToolbar"
#: Title of the toolbar (View > Toolbars, and the group's name in a ribbon).
TOOLBAR_TITLE = "Drones"
#: Name of the dynamic property holding the rank of an action.
RANK_PROPERTY = "droneToolbarRank"

#: Ranks, left to right.
RANK_FLYPATH = 10
RANK_FLYPATH_PLUS = 20
RANK_TELEPILOTE = 30


def find_toolbar(iface):
    """Return the shared toolbar, or ``None`` if no plugin created it yet."""
    return iface.mainWindow().findChild(QToolBar, TOOLBAR_NAME)


def add_action(iface, action, rank):
    """Put ``action`` in the shared toolbar, creating the toolbar if needed.

    :return: the toolbar, so that the caller can set up the action's button.
    """
    toolbar = find_toolbar(iface)
    if toolbar is None:
        toolbar = iface.addToolBar(TOOLBAR_TITLE)
        toolbar.setObjectName(TOOLBAR_NAME)
        # iface.addToolBar() gives the toolbar to Python (/Factory/ in QGIS's
        # qgisinterface.sip): it would be destroyed with the last variable
        # holding it. The window owns it instead, as no plugin does.
        sip.transferto(toolbar, iface.mainWindow())
    action.setProperty(RANK_PROPERTY, rank)
    # Insert before the first button of a higher rank (None: at the end).
    before = next(
        (
            other
            for other in toolbar.actions()
            if (other.property(RANK_PROPERTY) or 0) > rank
        ),
        None,
    )
    toolbar.insertAction(before, action)
    return toolbar


def remove_action(iface, action):
    """Take ``action`` out of the shared toolbar; remove the toolbar if empty."""
    toolbar = find_toolbar(iface)
    if toolbar is None:
        return
    toolbar.removeAction(action)
    if not toolbar.actions():
        iface.mainWindow().removeToolBar(toolbar)
        # deleteLater() only deletes at the next turn of the event loop: drop
        # the name now, so that a plugin reloaded meanwhile creates a new one.
        toolbar.setObjectName("")
        toolbar.deleteLater()
