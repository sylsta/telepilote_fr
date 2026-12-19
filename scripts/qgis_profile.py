#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Create a lean QGIS user profile to test Télépilote FR (or fly with it).

A fresh profile is the easiest way to see the plugin as a new user sees
it, and to try the offline mode without the plugins and settings piled up
in one's everyday profile. This script (run with ``make profile``) creates
one next to the existing profiles, or in a separate folder with ``--root``.
It never touches an existing profile unless ``--force`` is given, and
always refuses to touch the ``default`` profile.

The profile contains:

* the main settings file, ``QGIS/QGIS3.ini`` (``QGIS4.ini`` for QGIS 4;
  in ``qgis.org/`` instead of ``QGIS/`` on macOS, where Qt names the
  folder after the organisation domain). It sets the interface language
  and the enabled Python plugins: Télépilote FR, FlyPath and FlyPath Plus
  on; the core plugins a pilot does not need (MetaSearch, DB Manager,
  GRASS, SAGA, OTB) off. Processing stays on, other plugins may use it.
  Plugins that are missing are enabled anyway, so that once installed from
  the plugin manager in this profile they start without an extra click.
* ``python/startup.py``, which QGIS runs at every start. On the first start
  only, once the interface is built, it hides the core toolbars a pilot
  does not need (digitizing, raster, vector, database, web, labels...).
  Toolbars added by plugins are never touched, and every hidden toolbar
  can be shown again from *View > Toolbars*: QGIS then remembers the
  layout itself. The Interface Customization file was not used on
  purpose: it removes elements instead of hiding them, and its format
  changes in QGIS 4 (XML instead of INI).
* ``python/plugins/``: the plugins, either linked to development checkouts
  (``--dev``; copied when symbolic links are refused, as on Windows
  without developer mode) or copied from another profile
  (``--from-profile``, ``default`` unless told otherwise).

Only the standard library is used, so the script runs with any Python
3.10+, outside QGIS. QGIS should not be running on the profile being
(re)created.

Examples::

    # this working tree linked, FlyPath and FlyPath Plus copied from the
    # default profile, French interface
    python3 scripts/qgis_profile.py --dev .

    # several checkouts, a throw-away profile tree
    python3 scripts/qgis_profile.py --root /tmp/qgis-test \\
        --dev . ~/dev/flypath-plus ~/dev/FlyPath
    qgis --profiles-path /tmp/qgis-test --profile telepilote
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import sys
from pathlib import Path

#: Plugin folder names enabled in the new profile. FlyPath's folder name
#: depends on how it was installed (a clone or the zip of a fork may use
#: another one), so it is also recognised by the ``name=`` of its
#: ``metadata.txt`` (see :func:`is_wanted`).
WANTED_PLUGINS = ("Telepilot_FR", "FlyPath", "FlyPath_Plus")

#: ``name=`` values of the wanted plugins, lower case.
WANTED_NAMES = {"télépilote fr", "flypath", "flypath plus"}

#: Core Python plugins switched off. QGIS ignores unknown names, so the
#: list can cover several QGIS versions (the providers moved in and out of
#: the core over time).
DISABLED_CORE_PLUGINS = (
    "MetaSearch",
    "db_manager",
    "grassprovider",
    "sagaprovider",
    "otbprovider",
)

#: Core Python plugins kept on explicitly: other plugins may rely on them.
ENABLED_CORE_PLUGINS = ("processing",)

#: Core toolbars hidden on the first start (Qt object names). Plugin
#: toolbars are never listed, so they always stay visible. A wrong name is
#: harmless: the toolbar simply stays visible, and the start-up script
#: logs the names it found so that the list can be corrected.
HIDDEN_TOOLBARS = (
    "mDigitizeToolBar",
    "mAdvancedDigitizeToolBar",
    "mShapeDigitizeToolBar",
    "mSnappingToolBar",
    "mRasterToolBar",
    "mVectorToolBar",
    "mDatabaseToolBar",
    "mWebToolBar",
    "mLabelToolBar",
    "mMeshToolBar",
    "mAnnotationsToolBar",
    "mHelpToolBar",
    "mGpsToolBar",
)

#: Settings key set by the start-up script once the toolbars are hidden.
APPLIED_FLAG = "lean_profile/applied"

#: Never copied from a development checkout.
COPY_IGNORE = shutil.ignore_patterns(
    ".git", "__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache", ".venv"
)


# ----------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------
def default_base(qgis_major: int, system: str | None = None) -> Path:
    """Return the folder that holds ``profiles/`` on this platform.

    It is also the value QGIS expects for ``--profiles-path``: profiles
    live in ``<base>/profiles/<name>``.

    :param qgis_major: 3 or 4 (QGIS 4 uses its own ``QGIS4`` tree).
    :param system: ``platform.system()`` value, given by the tests.
    """
    system = system or platform.system()
    folder = f"QGIS{qgis_major}"
    if system == "Windows":
        return Path(os.environ["APPDATA"]) / "QGIS" / folder
    if system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "QGIS" / folder
    data_home = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(data_home) / "QGIS" / folder


def settings_file(profile: Path, qgis_major: int, system: str | None = None) -> Path:
    """Return the main settings file of ``profile`` (see the module doc)."""
    system = system or platform.system()
    sub = "qgis.org" if system == "Darwin" else "QGIS"
    return profile / sub / f"QGIS{qgis_major}.ini"


# ----------------------------------------------------------------------
# Plugins
# ----------------------------------------------------------------------
def find_plugin_package(path: Path) -> Path:
    """Return the plugin package designated by ``path``.

    ``path`` is either the package itself (it holds ``metadata.txt``) or a
    repository whose direct sub-folder is the package, as in the Oslandia
    template (``telepilote_fr/Telepilot_FR/metadata.txt``): ``--dev .``
    therefore works from the root of this repository.

    :raises SystemExit: if no package, or more than one, is found.
    """
    path = path.expanduser().resolve()
    if (path / "metadata.txt").is_file():
        return path
    candidates = sorted(p.parent for p in path.glob("*/metadata.txt"))
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        sys.exit(f"No QGIS plugin (metadata.txt) in {path}")
    names = ", ".join(c.name for c in candidates)
    sys.exit(f"Several plugins in {path} ({names}): give the plugin folder itself.")


def plugin_name(package: Path) -> str:
    """Return the ``name=`` of the plugin's ``metadata.txt`` (folder name if none)."""
    metadata = package / "metadata.txt"
    if metadata.is_file():
        for line in metadata.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip().lower() == "name":
                return value.strip()
    return package.name


def is_wanted(package: Path) -> bool:
    """True for Télépilote FR, FlyPath and FlyPath Plus, whatever their folder."""
    return (
        package.name in WANTED_PLUGINS or plugin_name(package).lower() in WANTED_NAMES
    )


def install_plugin(source: Path, plugins_dir: Path, link: bool) -> str:
    """Link or copy the plugin package ``source`` into ``plugins_dir``.

    A link is preferred for development checkouts: the profile then always
    runs the code being edited, and Plugin Reloader picks up the changes.
    Windows refuses symbolic links without developer mode or administrator
    rights: the plugin is copied instead, with a message.

    :return: the folder name of the installed plugin, which is also its key
        in the ``[PythonPlugins]`` section of the settings.
    """
    target = plugins_dir / source.name
    if link:
        try:
            target.symlink_to(source, target_is_directory=True)
            print(f"  linked  {target.name} -> {source}")
            return target.name
        except OSError as exc:
            print(f"  (cannot link: {exc}; copying instead)")
    shutil.copytree(source, target, ignore=COPY_IGNORE)
    print(f"  copied  {target.name} <- {source}")
    return target.name


# ----------------------------------------------------------------------
# Files of the profile
# ----------------------------------------------------------------------
def build_settings(locale: str | None, enabled: list[str]) -> str:
    """Return the content of the profile's main settings file.

    Only keys read at start-up are written; QGIS adds all the others the
    first time it saves its settings.

    :param locale: interface language (``fr_FR``), ``None`` for the
        language of the system.
    :param enabled: folder names of the plugins to enable.
    """
    lines: list[str] = []
    if locale:
        lines += ["[locale]", "overrideFlag=true", f"userLocale={locale}", ""]
    lines.append("[PythonPlugins]")
    for name in sorted(set(enabled) | set(ENABLED_CORE_PLUGINS), key=str.lower):
        lines.append(f"{name}=true")
    lines += [f"{name}=false" for name in DISABLED_CORE_PLUGINS]
    return "\n".join(lines) + "\n"


STARTUP_TEMPLATE = '''\
# Generated by scripts/qgis_profile.py of Télépilote FR.
# QGIS runs this file at every start of the profile.
"""Hide the core toolbars a drone pilot does not need, on the first start only.

QGIS then remembers the toolbar layout itself: a toolbar shown again from
View > Toolbars stays visible. To hide them again, delete the setting
"{flag}" (Settings > Options > Advanced) and restart QGIS.
"""

from qgis.core import Qgis, QgsMessageLog, QgsSettings
from qgis.PyQt.QtWidgets import QToolBar
from qgis.utils import iface

_FLAG = "{flag}"
_HIDDEN_TOOLBARS = {hidden!r}


def _apply_lean_layout():
    """Hide the listed toolbars once, and log the names of all toolbars."""
    settings = QgsSettings()
    if settings.value(_FLAG, False, type=bool):
        return
    names = []
    for toolbar in iface.mainWindow().findChildren(QToolBar):
        names.append(toolbar.objectName())
        if toolbar.objectName() in _HIDDEN_TOOLBARS:
            toolbar.setVisible(False)
    settings.setValue(_FLAG, True)
    QgsMessageLog.logMessage(
        "Lean profile: core toolbars hidden. Toolbars found: "
        + ", ".join(sorted(names)),
        "Profile",
        Qgis.MessageLevel.Info,
    )


if iface is not None:
    iface.initializationCompleted.connect(_apply_lean_layout)
'''


def build_startup() -> str:
    """Return the content of the profile's ``python/startup.py``."""
    return STARTUP_TEMPLATE.format(flag=APPLIED_FLAG, hidden=HIDDEN_TOOLBARS)


def launch_command(base: Path, name: str, custom_base: bool) -> str:
    """Return the command line that starts QGIS on the new profile."""
    paths = f' --profiles-path "{base}"' if custom_base else ""
    system = platform.system()
    if system == "Windows":
        exe = r'"C:\Program Files\QGIS 3.x\bin\qgis-bin.exe"'
    elif system == "Darwin":
        exe = "open -n -a QGIS --args"
    else:
        exe = "qgis"
    return f"{exe}{paths} --profile {name}"


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(
        description="Create a lean QGIS profile with Télépilote FR, FlyPath "
        "and FlyPath Plus."
    )
    parser.add_argument("--name", default="telepilote", help="profile name")
    parser.add_argument("--qgis", type=int, choices=(3, 4), default=3)
    parser.add_argument(
        "--root",
        type=Path,
        help="folder holding profiles/, as QGIS's --profiles-path "
        "(default: the one QGIS uses on this computer)",
    )
    parser.add_argument(
        "--dev",
        type=Path,
        nargs="+",
        default=[],
        help="plugin checkouts (repository or plugin folder) to link",
    )
    parser.add_argument(
        "--from-profile",
        default="default",
        help="profile to copy the other wanted plugins from; 'none' to skip",
    )
    parser.add_argument(
        "--copy", action="store_true", help="copy the --dev plugins instead of linking"
    )
    parser.add_argument(
        "--locale",
        default="fr_FR",
        help="interface language; 'system' to keep the language of the system",
    )
    parser.add_argument(
        "--force", action="store_true", help="replace an existing profile"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Create the profile described by the command line."""
    args = parse_args(argv)
    if args.name == "default":
        sys.exit("Refused: this script never changes the 'default' profile.")
    base = args.root.expanduser().resolve() if args.root else default_base(args.qgis)
    profile = base / "profiles" / args.name
    if profile.exists():
        if not args.force:
            sys.exit(
                f"The profile already exists: {profile}\nUse --force to replace it."
            )
        # Links to development checkouts are removed, never followed.
        shutil.rmtree(profile)

    plugins_dir = profile / "python" / "plugins"
    plugins_dir.mkdir(parents=True)
    print(f"Profile: {profile}")

    installed: list[Path] = []

    # 1. Development checkouts, linked (copied with --copy).
    for path in args.dev:
        package = find_plugin_package(path)
        installed.append(
            plugins_dir / install_plugin(package, plugins_dir, not args.copy)
        )

    # 2. The other wanted plugins, copied from an existing profile. The
    # profile is looked up in --root first, then in the usual place, so
    # that a throw-away tree can still borrow the everyday plugins.
    if args.from_profile.lower() != "none":
        names_done = {plugin_name(p).lower() for p in installed}
        folders = [
            b / "profiles" / args.from_profile / "python" / "plugins"
            for b in (base, default_base(args.qgis))
        ]
        source_dir = next((f for f in folders if f.is_dir()), None)
        if source_dir is None:
            print(f"  (no plugins copied: {folders[-1]} not found)")
        else:
            for package in sorted(source_dir.iterdir()):
                if (
                    (package / "metadata.txt").is_file()
                    and is_wanted(package)
                    and plugin_name(package).lower() not in names_done
                    and not (plugins_dir / package.name).exists()
                ):
                    installed.append(
                        plugins_dir / install_plugin(package, plugins_dir, False)
                    )

    # 3. Report the wanted plugins still missing, and enable them anyway.
    found = {plugin_name(p).lower() for p in installed} | {p.name for p in installed}
    enabled = [p.name for p in installed]
    # No zip(strict=): new in Python 3.10, and the profile may be made with
    # the Python of QGIS on macOS (3.9).
    for folder, name in zip(
        WANTED_PLUGINS, ("télépilote fr", "flypath", "flypath plus")
    ):
        if folder not in found and name not in found:
            print(f"  ! {folder} missing: install it from the plugin manager.")
            enabled.append(folder)

    # 4. Settings and start-up script.
    locale = None if args.locale.lower() == "system" else args.locale
    settings = settings_file(profile, args.qgis)
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(build_settings(locale, enabled), encoding="utf-8")
    (profile / "python" / "startup.py").write_text(build_startup(), encoding="utf-8")
    print(f"  wrote   {settings.relative_to(profile)}, python/startup.py")

    print("\nStart QGIS on this profile:")
    print("  " + launch_command(base, args.name, custom_base=args.root is not None))
    print(f"or, from QGIS: Settings > User Profiles > {args.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
