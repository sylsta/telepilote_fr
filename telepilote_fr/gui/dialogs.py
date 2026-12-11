# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Message boxes that always show their text as plain text.

``QMessageBox`` guesses whether its text is HTML ("auto text"). Our
questions contain names typed by colleagues (drone and library
names, descriptions) that arrive through a shared folder: a name such as
``<b>Vineyard</b>`` must be shown as typed, not interpreted. Every message
box of the plugin therefore goes through these helpers, which force
``Qt.TextFormat.PlainText``.
"""

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QMessageBox

from telepilote_fr.toolbelt.compat import qenum


def plain_box(parent, title: str, text: str) -> QMessageBox:
    """A message box whose text is never interpreted as HTML."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
    box.setText(text)
    return box


def ask_yes_no(parent, title: str, text: str) -> bool:
    """Yes/No question, *No* by default; True if the user answers Yes."""
    box = plain_box(parent, title, text)
    box.setIcon(qenum(QMessageBox, "Icon.Question"))
    yes = qenum(QMessageBox, "StandardButton.Yes")
    no = qenum(QMessageBox, "StandardButton.No")
    box.setStandardButtons(yes | no)
    box.setDefaultButton(no)
    return box.exec() == yes


def inform(parent, title: str, text: str) -> None:
    """Information message with an OK button."""
    box = plain_box(parent, title, text)
    box.setIcon(qenum(QMessageBox, "Icon.Information"))
    box.exec()
