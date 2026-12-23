# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Links between items, when these are copied from one library to another.

Items point at each other by their identifier: a mission at its flight zone
and its drone, a flight at both, the third-party exclusion of a zone at the
drone it was computed for, the items of other plugins at drones and zones.
Copying a card to another library makes a **new** card, with an identifier of
its own: each library then has its version, changed on its own. A colleague
who only has the copy would not find what a mission points at.

So a copy made for another library remembers the card it comes from:
``copy_of``, the identifier of the *first* one (a copy of a copy names the
same first card), written in the file only when there is one. An item is
looked for by its identifier, and otherwise among the copies of it
(:func:`find`); two cards tell of the same drone, or of the same zone, when
they come from the same first card (:func:`same`). Nothing is rewritten in
the files that hold the links.

A duplicate made on purpose (a second drone, another zone drawn from this
one) is another thing: it has no ``copy_of``.

The copies made before this was added do not have it. Two cards of a drone
with the same serial number and the same model are taken for the same drone
all the same; there is nothing of the kind for a flight zone.

Pure Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def origin_of(item: Any) -> str:
    """Identifier of the first card ``item`` comes from: its own if it is not
    a copy."""
    return getattr(item, "copy_of", "") or item.id


def library_copy(item: Any) -> Any:
    """``item`` as a new card for another library, which remembers it."""
    clone = item.as_new()
    if hasattr(clone, "copy_of"):
        clone.copy_of = origin_of(item)
    return clone


def _aircraft(item: Any) -> tuple[str, str] | None:
    """What tells an aircraft from another one, whatever its card; None when
    the serial number is not known (or for something else than a drone)."""
    serial = "".join(str(getattr(item, "serial", "") or "").split()).casefold()
    model = str(getattr(item, "model", "") or "").strip().casefold()
    return (model, serial) if serial else None


def same(first: Any, second: Any) -> bool:
    """True if two cards are copies of one another, or tell of one aircraft."""
    if origin_of(first) == origin_of(second):
        return True
    aircraft = _aircraft(first)
    return aircraft is not None and aircraft == _aircraft(second)


def find(items: Iterable[Any], item_id: str) -> Any | None:
    """What ``item_id`` points at among ``items``: the card of this
    identifier, or else the first copy of it; None if there is neither."""
    if not item_id:
        return None
    copy = None
    for item in items:
        if item.id == item_id:
            return item
        if copy is None and origin_of(item) == item_id:
            copy = item
    return copy


def ids_of(item: Any, items: Iterable[Any] = ()) -> frozenset[str]:
    """Every identifier by which a link may point at ``item``: its own, the
    one of the card it comes from, and those of its copies among ``items``."""
    found = {item.id, origin_of(item)}
    for other in items:
        if same(item, other):
            found |= {other.id, origin_of(other)}
    return frozenset(found)
