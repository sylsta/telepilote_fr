# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Every module of the plugin imports, with stand-ins of QGIS and Qt.

scripts/check_imports.py is what the CI job test:python39 runs with Python
3.9; here it runs with the Python of the unit tests, so that a module that
does not import at all is caught in the ordinary job too. It runs in a
child process: its stand-ins of QGIS must not leak into the other tests.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_imports.py"


def test_every_module_imports():
    result = subprocess.run(
        [sys.executable, str(SCRIPT)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "modules imported" in result.stdout
