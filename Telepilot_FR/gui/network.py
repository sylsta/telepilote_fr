# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""One small request to an online service, without blocking QGIS."""

from __future__ import annotations

from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest


def network_fetch(url: str, done) -> None:
    """Ask ``url`` through QGIS's network manager (proxy, SSL), without
    blocking; ``done(content, error)`` is called in the main thread.

    The content is given even for an HTTP error: the services explain their
    refusals in JSON (Open-Meteo: ``{"error": true, "reason": ...}``).
    """
    reply = QgsNetworkAccessManager.instance().get(QNetworkRequest(QUrl(url)))

    def finished():
        content = bytes(reply.readAll())
        error = "" if content else reply.errorString()
        reply.deleteLater()
        done(content or None, error)

    reply.finished.connect(finished)
