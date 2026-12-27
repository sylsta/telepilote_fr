# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the two-line lists: the selected row can be read."""

import pytest
from qgis.PyQt.QtGui import QColor, QPalette
from qgis.PyQt.QtWidgets import QTreeWidget, QTreeWidgetItem
from qt_helpers import destroy

from Telepilot_FR.gui import list_view, messages, style
from Telepilot_FR.toolbelt.compat import qenum


@pytest.mark.parametrize(
    "selection, dark", [("#c1e0f5", True), ("#1a5fb4", False)], ids=["pale", "strong"]
)
def test_selected_row_can_be_read(qgis_app, selection, dark):
    """Breeze: white text wanted, on a selection paler without the focus."""
    tree = QTreeWidget()
    try:
        tree.setColumnCount(1)
        list_view.setup_two_line_tree(tree)
        palette = QPalette()
        for role, color in (
            ("Base", "#ffffff"),
            ("Text", "#202020"),
            ("Highlight", "#1a5fb4"),
            ("HighlightedText", "#ffffff"),
        ):
            palette.setColor(style.palette_role(role), QColor(color))
        inactive = qenum(QPalette, "ColorGroup.Inactive")
        palette.setColor(inactive, style.palette_role("Highlight"), QColor(selection))
        tree.setPalette(palette)
        item = QTreeWidgetItem(["MMMMMMMM"])
        item.setData(0, list_view.SUBTITLE_ROLE, "MMMMMMMM")
        tree.addTopLevelItem(item)
        item.setSelected(True)
        tree.resize(300, 120)
        image = tree.viewport().grab().toImage()
        row = tree.visualItemRect(item)
        back = image.pixelColor(row.right() - 20, row.center().y())
        assert style.contrast(back, QColor(selection)) < 1.1
        # The two lines: the farthest colour from the background is the text.
        middle = row.center().y()
        for top, bottom in ((row.top() + 2, middle), (middle + 1, row.bottom() - 2)):
            pixels = [
                image.pixelColor(x, y)
                for x in range(row.left(), row.left() + 100)
                for y in range(top, bottom)
            ]
            text = max(pixels, key=lambda pixel: style.contrast(pixel, back))
            assert style.contrast(text, back) > 3
            assert (text.lightness() < back.lightness()) is dark
    finally:
        destroy(tree)


def test_smiley_only_when_a_font_has_it(qgis_app, monkeypatch):
    monkeypatch.setattr(messages, "_has_glyph", lambda _text: True)
    assert messages.with_smiley("Debrief 🙂") == "Debrief 🙂"
    monkeypatch.setattr(messages, "_has_glyph", lambda _text: False)
    assert messages.with_smiley("Debrief 🙂") == "Debrief"
