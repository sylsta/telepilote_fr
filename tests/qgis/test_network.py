# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The requests that do not block QGIS, on addresses answered by Qt itself."""

import gc
import time

import pytest
from qgis.PyQt.QtCore import QCoreApplication

from Telepilot_FR.gui import arome_loader, network


@pytest.mark.parametrize("service", ["weather", "arome"])
def test_the_garbage_collector_before_the_answer(qgis_app, service):
    """It emptied the function waiting for the answer, and QGIS crashed."""
    received = []

    def done(*answer):
        received.append(answer)

    url = "data:application/json,[1]"
    if service == "weather":
        network.network_fetch(url, done)
    else:
        arome_loader.fetch(url, "key", done)
    assert network._WAITING
    gc.collect()
    end = time.monotonic() + 5
    while not received and time.monotonic() < end:
        QCoreApplication.processEvents()
    assert len(received) == 1 and b"[1]" in received[0]
    assert not network._WAITING
