# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""One small request to an online service, without blocking QGIS."""

from __future__ import annotations

from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

#: What waits for an answer (see :func:`when_finished`).
_WAITING = set()


def when_finished(reply, read) -> None:
    """Call ``read(reply)`` once, in the main thread, when a request of QGIS's
    network manager is over, then let Qt delete the reply.

    The function connected is kept here until then. The reply belongs to Qt, and
    nothing else in Python holds it: a function that only its signal knows, and
    that itself holds the reply, is a cycle for the garbage collector of Python.
    It emptied it when it ran between the request and the answer, and QGIS
    crashed when the answer came.
    """

    def finished():
        _WAITING.discard(finished)
        reply.deleteLater()
        read(reply)

    _WAITING.add(finished)
    reply.finished.connect(finished)


def network_fetch(url: str, done) -> None:
    """Ask ``url`` through QGIS's network manager (proxy, SSL), without
    blocking; ``done(content, error)`` is called in the main thread.

    The content is given even for an HTTP error: the services explain their
    refusals in JSON (Open-Meteo: ``{"error": true, "reason": ...}``).
    """

    def read(reply):
        content = bytes(reply.readAll())
        done(content or None, "" if content else reply.errorString())

    when_finished(
        QgsNetworkAccessManager.instance().get(QNetworkRequest(QUrl(url))), read
    )
