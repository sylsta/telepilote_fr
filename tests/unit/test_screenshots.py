# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The launcher of the screenshots (scripts/screenshots.py), without QGIS."""

import json
import re
import struct

import pytest
import qgis_profile as qp
import screenshots


def test_profile_is_apart_and_holds_a_copy(tmp_path):
    profile = screenshots.make_profile(tmp_path, "fr_FR")
    assert profile == tmp_path / "profiles" / "screenshots"
    plugin = profile / "python" / "plugins" / "Telepilot_FR"
    assert (plugin / "metadata.txt").is_file() and not plugin.is_symlink()
    for major in (3, 4):
        settings = qp.settings_file(profile, major).read_text(encoding="utf-8")
        assert "userLocale=fr_FR" in settings and "Telepilot_FR=true" in settings
        assert "first_steps_seen=true" in settings


def test_every_language_of_the_plugin(tmp_path):
    package = qp.find_plugin_package(screenshots.HERE.parent)
    assert screenshots.parse_args([]).lang == screenshots.languages(package)
    assert screenshots.parse_args([]).size == [1280, 960]
    # A language added to the plugin comes by itself, once compiled.
    folder = tmp_path / "resources" / "i18n"
    folder.mkdir(parents=True)
    for name in ("telepilote_fr_fr.ts", "telepilote_fr_es.ts", "telepilote_fr_fr.qm"):
        (folder / name).touch()
    assert screenshots.languages(tmp_path) == ["en", "es", "fr"]
    assert screenshots.not_compiled(tmp_path, ["en", "es", "fr"]) == ["es"]


def png(file, width, height):
    """The start of a PNG file, enough for its size."""
    file.parent.mkdir(parents=True, exist_ok=True)
    start = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, height)
    file.write_bytes(start)


def test_pictures_go_to_the_docs_all_or_none(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(screenshots.shutil, "which", lambda _name: None)
    pages, taken = tmp_path / "help", tmp_path / "taken"
    pages.mkdir()
    for lang in ("en", "fr"):
        link = f"![Zones](img/screenshots/{lang}/zones.png)"
        (pages / f"zones.{lang}.md").write_text(link, encoding="utf-8")
    old = pages / "img" / "screenshots" / "fr" / "old.png"
    png(old, 1280, 960)
    png(taken / "fr" / "zones.png", 1280, 960)
    png(taken / "en" / "zones.png", 1564, 991)
    assert not screenshots.to_docs(taken, pages)
    assert "en/zones.png: not 1280x960" in capsys.readouterr().out
    assert old.is_file()
    png(taken / "en" / "zones.png", 1280, 960)
    assert screenshots.to_docs(taken, pages)
    copied = (pages / "img" / "screenshots").rglob("*.png")
    assert len(list(copied)) == 2 and not old.exists()


def test_docs_show_the_same_pictures_in_each_language():
    names = screenshots.pictures_of_the_docs(screenshots.HELP)
    shown = {}
    for name in names:
        lang, picture = name.split("/")
        shown.setdefault(lang, set()).add(picture)
    assert shown["fr"] == shown["en"] and len(shown["fr"]) == 17
    # Each one is taken by the script: "mission-field-data.png" by "mission-field".
    source = (screenshots.HERE / "screenshots_qgis.py").read_text(encoding="utf-8")
    shots = tuple(re.findall(r'@shot\("([\w-]+)"\)', source))
    assert all(picture.startswith(shots) for picture in shown["fr"])


def test_command_uses_the_profile(tmp_path):
    args = screenshots.parse_args(["--qgis", "qgis4", "--hidden", "--scale", "2"])
    line = screenshots.command(args, tmp_path)
    assert line[0] == "xvfb-run" and "2660x2020x24" in line[3]
    assert line[line.index("--profiles-path") + 1] == str(tmp_path)
    assert line[line.index("--profile") + 1] == "screenshots"


@pytest.mark.parametrize("wrong", [["--size", "big"], ["--place", "3.84"]])
def test_wrong_arguments(wrong):
    with pytest.raises(SystemExit):
        screenshots.parse_args(wrong)


def test_a_crash_of_qgis_is_told(tmp_path, capsys):
    report = tmp_path / "report.json"
    log = tmp_path / "qgis.log"
    assert not screenshots.tell("fr", tmp_path, report, log)
    done = {"taken": ["zones.png"], "notes": [], "failed": [], "finished": False}
    report.write_text(json.dumps(done), encoding="utf-8")
    assert not screenshots.tell("fr", tmp_path, report, log)
    assert "stopped before the end" in capsys.readouterr().out
    report.write_text(json.dumps({**done, "finished": True}), encoding="utf-8")
    assert screenshots.tell("fr", tmp_path, report, log)
    assert not report.exists()
