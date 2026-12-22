# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The buttons of other plugins in the Mission tab (core/mission_actions.py).

Layout, one row per plugin, below the choices of the tab::

    [Prepare in FlyPath |▾]  FlyPath plan kept on 2026-12-22

Nothing is shown when no plugin added an action.
"""

from __future__ import annotations

from collections.abc import Callable

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QHBoxLayout,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core import mission_actions
from Telepilot_FR.core.mission_actions import MissionAction, MissionContext
from Telepilot_FR.gui import style
from Telepilot_FR.toolbelt.compat import QAction, qenum


class MissionActionsRow(QWidget):
    """One button per plugin, made again at each :meth:`refresh`."""

    def __init__(self, context: Callable[[], MissionContext], parent=None):
        """:param context: the mission prepared, as given to the actions."""
        super().__init__(parent)
        self._context = context
        #: ``(button, note label, actions)`` of each plugin.
        self.rows: list[tuple] = []
        self._shown: list = []
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self.refresh()

    def refresh(self) -> None:
        """The actions registered now, and their state."""
        groups = mission_actions.by_plugin()
        if groups != self._shown:
            self._build(groups)
        self.setVisible(bool(self.rows))
        if not self.rows:
            return
        context = self._context()
        for button, note, actions in self.rows:
            first = actions[0]
            own = mission_actions.for_action(first, context)
            # With other entries, the arrow stays usable: the click checks.
            usable = mission_actions.is_enabled(first, own)
            button.setEnabled(usable or len(actions) > 1)
            text = " · ".join(
                t for t in (mission_actions.note_of(a, own) for a in actions) if t
            )
            note.setText(text)

    def _build(self, groups) -> None:
        for button, note, _actions in self.rows:
            for widget in (button.parentWidget(), button, note):
                widget.hide()
            button.parentWidget().deleteLater()
        self.rows = []
        self._shown = groups
        for actions in groups:
            holder = QWidget(self)
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            button = QToolButton(holder)
            button.setText(actions[0].label)
            button.setToolTip(actions[0].tooltip)
            button.setToolButtonStyle(qenum(Qt, "ToolButtonStyle.ToolButtonTextOnly"))
            button.clicked.connect(lambda *_, a=actions[0]: self.run(a))
            if len(actions) > 1:
                menu = QMenu(button)
                menu.setToolTipsVisible(True)
                menu.aboutToShow.connect(
                    lambda m=menu, found=actions: self._fill(m, found)
                )
                button.setMenu(menu)
                button.setPopupMode(
                    qenum(QToolButton, "ToolButtonPopupMode.MenuButtonPopup")
                )
            note = style.help_label("")
            row.addWidget(button)
            row.addWidget(note, 1)
            self._layout.addWidget(holder)
            self.rows.append((button, note, actions))

    def _fill(self, menu: QMenu, actions) -> None:
        menu.clear()
        context = self._context()
        for action in actions:
            entry = QAction(action.label, menu)
            entry.setToolTip(action.tooltip)
            own = mission_actions.for_action(action, context)
            entry.setEnabled(mission_actions.is_enabled(action, own))
            entry.triggered.connect(lambda *_, a=action: self.run(a))
            menu.addAction(entry)

    def run(self, action: MissionAction) -> bool:
        """Call ``action`` with the mission as it is now; False when it does
        not apply or failed."""
        context = mission_actions.for_action(action, self._context())
        if not mission_actions.is_enabled(action, context):
            return False
        done = mission_actions.run(action, context)
        self.refresh()
        return done
