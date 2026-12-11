# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Helpers shared by the QGIS tests (kept out of conftest.py, so that test
modules can import them without importing conftest a second time)."""

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QCoreApplication, QEvent

from telepilote_fr.toolbelt.compat import qenum


def destroy(widget):
    """Destroy ``widget`` (and its children) now, while QGIS still runs.

    ``deleteLater`` needs an event loop, which the tests never run: the
    widgets would then be destroyed by Python's garbage collector at
    interpreter exit, after the application, which crashes Qt 6 ("double
    free or corruption"). The deletions already posted (``deleteLater`` of
    the plugin's ``unload``) are processed first.
    """
    QCoreApplication.sendPostedEvents(None, qenum(QEvent, "Type.DeferredDelete"))
    if not sip.isdeleted(widget):
        sip.delete(widget)
