#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Import every module of the plugin with stand-ins of QGIS, Qt and GDAL.

The CI job ``test:python39`` runs this script with Python 3.9, the oldest
interpreter the plugin meets (the official macOS installer of QGIS still
bundles it). Importing a module runs its top level: class bodies, function
signatures (whose annotations Python 3.9 evaluates unless the module has
``from __future__ import annotations``), decorators and constants. That is
where the plugin broke on macOS in 0.1.0 (``int | None`` in a signature),
before any test could run. Ruff checks the syntax against Python 3.9; this
script checks what only running the code shows.

QGIS, Qt and GDAL are not installed in a plain Python image: every module
under ``qgis``, ``osgeo`` and ``processing`` is replaced by a stand-in whose
attributes are classes that accept anything (calls, subclassing, attribute
access, operators). Nothing of QGIS is checked here: the QGIS tests do it.

Usage::

    python3 scripts/check_imports.py            # every module of the plugin

Standard library only. Exit status 1, with the tracebacks, if a module
cannot be imported.
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.machinery
import sys
import traceback
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "Telepilot_FR"

#: Top-level packages replaced by stand-ins.
STUBBED = ("qgis", "osgeo", "processing")


class _Anything(type):
    """Metaclass of the stand-in classes: every attribute is another one."""

    def __getattr__(cls, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        return _make(name)

    # Flags and enums are combined at import time (Qt.AlignLeft | ...).
    def __or__(cls, other):
        return cls

    __ror__ = __and__ = __rand__ = __xor__ = __add__ = __radd__ = __or__
    __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __or__

    def __invert__(cls):
        return cls

    def __lt__(cls, other):
        return False

    __le__ = __gt__ = __ge__ = __lt__

    def __int__(cls):
        return 0

    def __index__(cls):
        return 0

    def __float__(cls):
        return 0.0

    def __iter__(cls):
        return iter(())

    def __len__(cls):
        return 0

    def __getitem__(cls, key):
        return cls

    def __bool__(cls):
        return True


class _Base:
    """Instances of the stand-ins: accept every call and attribute too."""

    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        return _make(name)()

    def __call__(self, *args, **kwargs):
        # Used as a decorator (pyqtSlot(...), ...): give the function back.
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]
        return _make("result")()

    def __or__(self, other):
        return self

    __ror__ = __and__ = __rand__ = __add__ = __radd__ = __or__

    def __iter__(self):
        return iter(())

    def __getitem__(self, key):
        return self

    def __int__(self):
        return 0

    def __index__(self):
        return 0

    def __float__(self):
        return 0.0

    def __str__(self):
        return ""

    def __bool__(self):
        return True


def _make(name: str) -> type:
    """A new stand-in class called ``name``."""
    return _Anything(str(name), (_Base,), {})


class _StubModule(types.ModuleType):
    """A stand-in module: its attributes are stand-in classes."""

    __path__: list = []  # a package, so that sub-modules can be imported

    def __getattr__(self, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        value = _make(name)
        setattr(self, name, value)
        return value


class _StubFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Serve a stand-in for every module of :data:`STUBBED`."""

    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in STUBBED:
            return importlib.machinery.ModuleSpec(fullname, self, is_package=True)
        return None

    def create_module(self, spec):
        return _StubModule(spec.name)

    def exec_module(self, module):
        module.__path__ = []


def modules() -> list[str]:
    """Dotted names of every module of the plugin, packages first."""
    names = []
    for path in sorted((ROOT / PACKAGE).rglob("*.py")):
        parts = path.relative_to(ROOT).with_suffix("").parts
        if parts[-1] == "__init__":
            parts = parts[:-1]
        names.append(".".join(parts))
    return names


def main() -> int:
    """Import every module; print and count the failures."""
    sys.path.insert(0, str(ROOT))
    sys.meta_path.insert(0, _StubFinder())
    failures = 0
    names = modules()
    for name in names:
        try:
            importlib.import_module(name)
        except Exception:  # noqa: BLE001 - report every failure
            failures += 1
            print(f"FAILED {name}")
            traceback.print_exc()
    version = ".".join(str(part) for part in sys.version_info[:3])
    print(f"Python {version}: {len(names) - failures}/{len(names)} modules imported")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
