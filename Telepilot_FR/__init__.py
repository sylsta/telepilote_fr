# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Télépilote FR: preparing drone flights in France with QGIS.

QGIS imports this package when the plugin is enabled and calls
:func:`classFactory` to obtain the plugin instance.

Nothing QGIS-related is imported at module level on purpose: this keeps the
package importable from the pure-Python unit tests (``tests/unit``), which run
without QGIS. The real plugin class is only imported when QGIS asks for it.
"""


def classFactory(iface):  # noqa: N802 - name imposed by the QGIS plugin API
    """Create the plugin instance (entry point called by QGIS).

    :param iface: the QGIS interface (``QgisInterface``) given by QGIS.
    :return: the plugin instance.
    :rtype: Telepilot_FR.Telepilot_FR_main.TelepiloteFrPlugin
    """
    from .Telepilot_FR_main import TelepiloteFrPlugin

    return TelepiloteFrPlugin(iface)
