# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The icon files exist, are valid SVG and are the ones referenced.

A missing or broken icon raises no error in QGIS: the button or the plugin
manager entry is simply blank. These checks catch it earlier.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "Telepilot_FR"
IMAGES = PLUGIN / "resources" / "images"
SVG = "{http://www.w3.org/2000/svg}svg"


def test_icons_are_valid_svg():
    for name in (
        "icon.svg",
        "icon-small.svg",
        "select_all.svg",
        "select_none.svg",
        "select_default.svg",
        "fold.svg",
        "unfold.svg",
    ):
        root = ET.parse(IMAGES / name).getroot()
        assert root.tag == SVG, name
        assert root.get("viewBox"), name


def test_style_icons_exist():
    # Every icon named in gui/style.py PLUGIN_ICONS is in resources/images.
    import re

    source = (PLUGIN / "gui" / "style.py").read_text(encoding="utf-8")
    block = source.split("PLUGIN_ICONS: dict[str, str] = {", 1)[1].split("}", 1)[0]
    names = re.findall(r'"([\w-]+\.svg)"', block)
    assert "select_default.svg" in names
    for name in names:
        assert (IMAGES / name).is_file(), name


def test_metadata_uses_the_large_icon():
    metadata = (PLUGIN / "metadata.txt").read_text(encoding="utf-8")
    assert "icon=resources/images/icon.svg" in metadata.splitlines()


def test_code_uses_the_small_icon():
    source = (PLUGIN / "Telepilot_FR_main.py").read_text(encoding="utf-8")
    assert '"icon-small.svg"' in source
