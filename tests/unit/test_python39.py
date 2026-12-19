# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Calls that Python 3.9 (QGIS on macOS) cannot run.

Ruff checks the syntax against Python 3.9 and scripts/check_imports.py the
import of every module, but a call inside a function only fails when it
runs: ``zip(..., strict=True)``, new in Python 3.10, raised a TypeError when
the Centipède bases were styled. This test looks for such calls in the
code of the plugin and in the scripts.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ("Telepilot_FR", "scripts")


def _calls():
    for folder in FOLDERS:
        for path in sorted((ROOT / folder).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    yield path.relative_to(ROOT), node


def test_no_zip_strict():
    found = [
        f"{path}:{node.lineno}"
        for path, node in _calls()
        if getattr(node.func, "id", None) == "zip"
        and any(keyword.arg == "strict" for keyword in node.keywords)
    ]
    assert found == [], "zip(strict=) needs Python 3.10"
