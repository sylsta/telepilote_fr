# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Texts that agree with a number: "1 flight", "2 flights".

A text holds both forms, ``[singular|plural]``, wherever one is needed::

    {} zone[|s] meet[s|] the area     ->  1 zone meets the area
                                          3 zones meet the area

Each pair follows the last whole number written before it, so that a text may
count several things ("{} tile[|s], {} file[|s]"). The translations use the
same notation, with as many pairs as their language needs. Qt has its own
plural forms, but they need a translation file for every language, English
included, and their own editor: one notation in the text is simpler to read and
to translate.

Used through ``gui.messages.counted``, which knows the language.
"""

from __future__ import annotations

import re
from string import Formatter

#: ``[singular|plural]``.
PAIR = re.compile(r"\[([^\[\]|{}]*)\|([^\[\]|{}]*)\]")


def agree(text: str, args: tuple, zero_is_plural: bool = True) -> str:
    """``text.format(*args)``, its pairs resolved.

    :param zero_is_plural: "0 flights" in English, "0 vol" in French.
    """
    written = []
    count = None  # the last whole number written
    position = 0
    for literal, field, spec, conversion in Formatter().parse(text):

        def form(pair, count=count):
            plural = count is None or count > 1 or (count == 0 and zero_is_plural)
            return pair.group(2 if plural else 1)

        written.append(PAIR.sub(form, literal))
        if field is None:
            continue
        if field:
            value = args[int(field)]
        else:
            value = args[position]
            position += 1
        if isinstance(value, int) and not isinstance(value, bool):
            count = value
        pattern = "{" + (f"!{conversion}" if conversion else "") + f":{spec}" + "}"
        written.append(pattern.format(value))
    return "".join(written)
