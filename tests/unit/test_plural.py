# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The texts that agree with a number (core/plural.py), in the code and in the
translations."""

import ast
import re
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from string import Formatter

import pytest

from Telepilot_FR.core.plural import PAIR, agree

PLUGIN_DIR = Path(__file__).resolve().parents[2] / "Telepilot_FR"


@pytest.mark.parametrize(
    "count, zero_is_plural, expected",
    [
        (0, True, "0 zones meet it"),
        (0, False, "0 zone meets it"),
        (1, True, "1 zone meets it"),
        (2, False, "2 zones meet it"),
    ],
)
def test_words_follow_the_number(count, zero_is_plural, expected):
    assert agree("{} zone[|s] meet[s|] it", (count,), zero_is_plural) == expected


def test_each_pair_follows_the_last_whole_number():
    text = "{} tile[|s], {} file[|s], {} at most"
    assert agree(text, (1, 3, "2 MB")) == "1 tile, 3 files, 2 MB at most"
    # Neither a name nor a decimal number counts, and a name is left as it is.
    text = "“{}”: {} file[|s] missing, {:.1f} h"
    assert agree(text, ("a[b|c] 5", 1, 2.25)) == "“a[b|c] 5”: 1 file missing, 2.2 h"
    assert agree("{1} then {0} flight[|s]", (1, 4)) == "4 then 1 flight"


def _fields(text):
    return [f[1:] for f in Formatter().parse(text) if f[1] is not None]


def test_translations_hold_the_same_numbers():
    tree = ElementTree.parse(PLUGIN_DIR / "resources/i18n/telepilote_fr_fr.ts")
    pairs = 0
    for message in tree.iter("message"):
        source, translation = (
            message.findtext("source"),
            message.findtext("translation"),
        )
        for text in (source, translation):
            assert not re.search(r"\w\((s|x|es)\)", text), text
        if PAIR.search(source) or PAIR.search(translation):
            pairs += 1
            assert PAIR.search(source) and PAIR.search(translation), source
            assert _fields(source) == _fields(translation), source
    assert pairs > 20


def test_every_text_with_pairs_is_counted():
    """Formatted otherwise, it would show its brackets."""
    for path in PLUGIN_DIR.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))

        def texts(node):
            return {
                (n.lineno, n.value)
                for n in ast.walk(node)
                if isinstance(n, ast.Call)
                and getattr(n.func, "attr", getattr(n.func, "id", ""))
                in ("tr", "translate", "_translate")
                for n in n.args
                if isinstance(n, ast.Constant)
                and isinstance(n.value, str)
                and PAIR.search(n.value)
            }

        counted = set()
        for node in ast.walk(tree):
            name = getattr(node, "func", None)
            if getattr(name, "attr", getattr(name, "id", "")) == "counted":
                counted |= texts(node)
        assert texts(tree) == counted, path.name
