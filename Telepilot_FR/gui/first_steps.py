# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""First steps: the library, the remote pilot and the drone to set before the
first flight (rules in core/first_steps.py).

* :class:`FirstStepsDialog`: one window with the three points, each with where
  it stands and the button to do it. The buttons open the forms of the Team
  tab and the settings: nothing is typed here. The library comes first: when
  the team already shares one, its drones and pilots are not to be described
  again. It does not block QGIS, which may have been started for something
  else, and opens by itself only once.
* :class:`SetupReminder`: the line at the top of the Mission tab, as long as a
  drone or a pilot is missing.

Neither reads the libraries: the plugin gives them a
:class:`~Telepilot_FR.core.first_steps.Setup`.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QCoreApplication, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.core.first_steps import Setup, short_list
from Telepilot_FR.gui import style
from Telepilot_FR.toolbelt.compat import qenum

#: Rows of the window.
LIBRARY, PILOT, DRONE = range(3)


class FirstStepsDialog(QDialog):
    """The three points to set once."""

    addLibraryRequested = pyqtSignal(object)  # noqa: N815 - Qt naming
    settingsRequested = pyqtSignal()  # noqa: N815 - Qt naming
    pilotRequested = pyqtSignal()  # noqa: N815 - Qt naming
    droneRequested = pyqtSignal()  # noqa: N815 - Qt naming
    missionRequested = pyqtSignal()  # noqa: N815 - Qt naming

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("First steps with Télépilote FR"))
        self.setMinimumWidth(560)
        #: The library of the team found and not added yet, first of its kind.
        self.found = None
        intro = style.WrappedHelpLabel(
            self.tr(
                "Three points to set once, to prepare flights. All of them can be "
                "changed later, in the Team tab and in the settings."
            )
        )
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.marks, self.states, self.buttons = [], [], []
        for row, title in enumerate(
            (self.tr("Library"), self.tr("Remote pilot"), self.tr("Drone"))
        ):
            mark = QLabel()
            mark.setStyleSheet("font-weight: bold;")
            name = QLabel(title)
            name.setStyleSheet("font-weight: bold;")
            state = style.WrappedHelpLabel("")
            text = QVBoxLayout()
            text.setSpacing(2)
            text.addWidget(name)
            text.addWidget(state)
            text.addStretch()  # a shorter text stays below its title
            button = QPushButton()
            top = qenum(Qt, "AlignmentFlag.AlignTop")
            grid.addWidget(mark, row, 0, top)
            grid.addLayout(text, row, 1)
            grid.addWidget(button, row, 2, top)
            self.marks.append(mark)
            self.states.append(state)
            self.buttons.append(button)
        self.end_label = style.WrappedHelpLabel("")
        self.mission_button = QPushButton(self.tr("Prepare a flight"))
        self.close_button = QPushButton()
        end = QHBoxLayout()
        end.addStretch()
        end.addWidget(self.mission_button)
        end.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.addWidget(intro)
        layout.addLayout(grid)
        layout.addWidget(self.end_label)
        layout.addLayout(end)
        self.buttons[LIBRARY].clicked.connect(lambda: self._library())
        self.buttons[PILOT].clicked.connect(lambda: self.pilotRequested.emit())
        self.buttons[DRONE].clicked.connect(lambda: self.droneRequested.emit())
        self.mission_button.clicked.connect(lambda: self._mission())
        self.close_button.clicked.connect(lambda: self.close())

    def show_setup(self, setup: Setup, teams=(), found=()) -> None:
        """Where each point stands.

        :param teams: names of the team libraries declared.
        :param found: libraries found in the Nextcloud folders and not added
            (``core.library_info.FoundLibrary``).
        """
        self.found = found[0] if found else None
        # A library found and not added, or out of reach, is what to look at
        # first.
        self._row(
            LIBRARY,
            done=self.found is None and not setup.unread,
            state=self._library_state(setup, teams),
            button=(
                self.tr("Add it")
                if self.found is not None
                else self.tr("Settings…")
                if teams
                else self.tr("Team library…")
            ),
        )
        self._row(
            PILOT,
            done=bool(setup.pilots),
            state=short_list(setup.pilots)
            or self.tr(
                "None yet. Give a name and the certificates, to be warned before "
                "they expire."
            ),
            button=self.tr("Add another…") if setup.pilots else self.tr("Add a pilot…"),
        )
        self._row(
            DRONE,
            done=bool(setup.drones),
            state=short_list(setup.drones)
            or self.tr(
                "None yet. Give its model and its class: the rules to apply depend "
                "on them."
            ),
            button=self.tr("Add another…") if setup.drones else self.tr("Add a drone…"),
        )
        if setup.is_complete:
            text = self.tr(
                "Everything is ready for a first flight, in the Mission tab."
            )
        else:
            text = self.tr(
                "This window opens by itself only once. It stays available with the "
                "“?” button of the panel."
            )
        self.end_label.setText(text)
        self.mission_button.setVisible(setup.is_complete)
        # Enter does what is still to do.
        to_do = [
            button
            for button, missing in zip(
                self.buttons,
                (
                    self.found is not None or setup.unread,
                    not setup.pilots,
                    not setup.drones,
                ),
            )
            if missing
        ]
        (to_do[0] if to_do else self.mission_button).setDefault(True)
        self.close_button.setText(
            self.tr("Close") if setup.is_complete else self.tr("Later")
        )

    def _library_state(self, setup: Setup, teams) -> str:
        if self.found is not None:
            return self.tr(
                "“{}” was found in your Nextcloud: the drones and pilots of the team "
                "may already be there."
            ).format(self.found.info.name)
        if setup.unread:
            return "⚠ " + unread_text(setup)
        if teams:
            return self.tr("Shared with the team: {}").format(short_list(tuple(teams)))
        return self.tr(
            "Personal, on this computer. A team shares its own: a folder on "
            "Nextcloud or on a network drive."
        )

    def _row(self, row: int, done: bool, state: str, button: str) -> None:
        self.marks[row].setText("✓" if done else f"{row + 1}.")
        self.states[row].setText(state)
        self.buttons[row].setText(button)

    def _library(self) -> None:
        if self.found is not None:
            self.addLibraryRequested.emit(self.found)
        else:
            self.settingsRequested.emit()

    def _mission(self) -> None:
        self.close()
        self.missionRequested.emit()


def unread_text(setup: Setup) -> str:
    """Why a list may be empty although the drones were described."""
    return QCoreApplication.translate(
        "SetupReminder",
        "Not everything can be read in: {}. Network drive unplugged, or files of "
        "Nextcloud not downloaded?",
    ).format(", ".join(setup.unread))


class SetupReminder(QWidget):
    """One line and one button, hidden when nothing is missing."""

    stepsRequested = pyqtSignal()  # noqa: N815 - Qt naming
    settingsRequested = pyqtSignal()  # noqa: N815 - Qt naming
    pilotRequested = pyqtSignal()  # noqa: N815 - Qt naming
    droneRequested = pyqtSignal()  # noqa: N815 - Qt naming

    def __init__(self, parent=None):
        super().__init__(parent)
        self.label = style.help_label("")
        self.button = QPushButton()
        self._signal = self.stepsRequested
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.button, 0, qenum(Qt, "AlignmentFlag.AlignTop"))
        self.button.clicked.connect(lambda: self._signal.emit())
        self.hide()

    def show_setup(self, setup: Setup) -> None:
        self.setVisible(not setup.is_complete)
        if setup.is_complete:
            return
        if setup.unread:
            text, button = unread_text(setup), self.tr("Settings…")
            self._signal = self.settingsRequested
        elif setup.is_empty:
            text = self.tr("No drone and no remote pilot registered yet.")
            button, self._signal = self.tr("First steps…"), self.stepsRequested
        elif not setup.drones:
            text = self.tr("No drone registered yet.")
            button, self._signal = self.tr("Add a drone…"), self.droneRequested
        else:
            text = self.tr("No remote pilot registered yet.")
            button, self._signal = self.tr("Add a pilot…"), self.pilotRequested
        self.label.setText("⚠ " + text)
        self.button.setText(button)
