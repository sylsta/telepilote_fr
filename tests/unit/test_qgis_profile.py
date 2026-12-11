# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The lean test profile created by scripts/qgis_profile.py (make profile).

Every test works in a temporary profile tree given with ``--root``: the
real QGIS profiles of the computer running the tests are never touched.
"""

import configparser
import os

import pytest
import qgis_profile as qp


def _plugin(folder, name):
    """Create a minimal plugin package (metadata.txt only) and return it."""
    folder.mkdir(parents=True)
    (folder / "metadata.txt").write_text(
        f"[general]\nname={name}\nversion=0.1.0\n", encoding="utf-8"
    )
    return folder


def _settings(profile):
    """Read the main settings file of ``profile`` as QSettings would."""
    parser = configparser.ConfigParser()
    parser.optionxform = str  # keep the case of the plugin folder names
    parser.read(qp.settings_file(profile, 3), encoding="utf-8")
    return parser


@pytest.fixture
def tree(tmp_path):
    """A profile tree with a default profile holding three plugins, and a
    development checkout of Télépilote FR laid out as this repository."""
    base = tmp_path / "QGIS3"
    plugins = base / "profiles" / "default" / "python" / "plugins"
    _plugin(plugins / "FlyPath-main", "FlyPath")
    _plugin(plugins / "telepilote_fr", "Télépilote FR")
    _plugin(plugins / "other_plugin", "Other")
    checkout = tmp_path / "dev" / "telepilote_fr"
    _plugin(checkout / "telepilote_fr", "Télépilote FR")
    return base, checkout


def test_profile_links_checkouts_and_copies_the_other_plugins(tree):
    base, checkout = tree
    assert qp.main(["--root", str(base), "--dev", str(checkout)]) == 0
    profile = base / "profiles" / "telepilote"
    plugins = profile / "python" / "plugins"

    # The checkout wins over the copy of the default profile, and is linked.
    assert (plugins / "telepilote_fr").is_symlink() or os.name == "nt"
    # FlyPath is recognised by its metadata, whatever its folder name.
    assert (plugins / "FlyPath-main" / "metadata.txt").is_file()
    assert not (plugins / "other_plugin").exists()

    enabled = _settings(profile)["PythonPlugins"]
    assert enabled["telepilote_fr"] == "true"
    assert enabled["FlyPath-main"] == "true"
    # FlyPath Plus is missing but enabled, for when it gets installed.
    assert enabled["flypath_plus"] == "true"
    assert enabled["processing"] == "true"
    assert enabled["MetaSearch"] == "false"


def test_startup_script_is_valid_python(tree):
    base, _ = tree
    qp.main(["--root", str(base), "--from-profile", "none"])
    startup = base / "profiles" / "telepilote" / "python" / "startup.py"
    source = startup.read_text(encoding="utf-8")
    compile(source, str(startup), "exec")
    assert qp.APPLIED_FLAG in source
    assert "mDigitizeToolBar" in source


def test_locale(tree):
    base, _ = tree
    qp.main(["--root", str(base), "--from-profile", "none"])
    settings = _settings(base / "profiles" / "telepilote")
    assert settings["locale"]["userLocale"] == "fr_FR"
    qp.main(
        ["--root", str(base), "--from-profile", "none", "--locale", "system", "--force"]
    )
    settings = _settings(base / "profiles" / "telepilote")
    assert "locale" not in settings


def test_existing_and_default_profiles_are_protected(tree):
    base, checkout = tree
    qp.main(["--root", str(base), "--dev", str(checkout)])
    with pytest.raises(SystemExit):
        qp.main(["--root", str(base)])
    with pytest.raises(SystemExit):
        qp.main(["--root", str(base), "--name", "default", "--force"])
    # --force removes the links, never the linked checkout.
    qp.main(["--root", str(base), "--force", "--from-profile", "none"])
    assert (checkout / "telepilote_fr" / "metadata.txt").is_file()
    plugins = base / "profiles" / "default" / "python" / "plugins"
    assert (plugins / "telepilote_fr" / "metadata.txt").is_file()


def test_find_plugin_package(tmp_path):
    package = _plugin(tmp_path / "repo" / "pkg", "Pkg")
    assert qp.find_plugin_package(tmp_path / "repo") == package
    assert qp.find_plugin_package(package) == package
    with pytest.raises(SystemExit):
        qp.find_plugin_package(tmp_path / "empty")


@pytest.mark.parametrize(
    ("system", "folder"),
    [("Linux", "QGIS"), ("Windows", "QGIS"), ("Darwin", "qgis.org")],
)
def test_settings_file_location(tmp_path, system, folder):
    assert qp.settings_file(tmp_path, 4, system) == tmp_path / folder / "QGIS4.ini"
