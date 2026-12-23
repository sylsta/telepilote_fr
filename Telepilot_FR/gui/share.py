# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What an item shared with a team points at, shared with it.

A mission saved in a team library points at a flight zone and a drone; so do
the items of other plugins (the presets of FlyPath Plus, through
``api.share_links``). When these are only in the personal library, or in the
library of another team, the colleagues do not find them. :func:`share_links`
says so, and offers to copy them to the library too; the item is then to be
pointed at the cards of the library, which the caller does.

The remote pilot is never copied: a mission keeps the name, and the card holds
the certificates of a person.

A copy already in the library (core/links.py) is used, and nothing is asked.

The author then has both cards, of the same name: :func:`names_apart` tells them
apart in the lists.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from qgis.PyQt.QtCore import QCoreApplication

from Telepilot_FR.core import links
from Telepilot_FR.core.item_store import ItemStoreError
from Telepilot_FR.core.library import Library
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.events import events
from Telepilot_FR.toolbelt.log_handler import WARNING, PlgLogger

_translate = QCoreApplication.translate


def names_apart(cards: Iterable[Any]) -> dict[str, str]:
    """The name of each card in a list to choose from, by identifier. Two cards
    of the same name, often one zone or drone in the personal library and in
    the one of the team, are followed by their library."""
    cards = list(cards)
    count = Counter(card.name.casefold() for card in cards)
    names = {}
    for card in cards:
        library = _library_name(card) if count[card.name.casefold()] > 1 else ""
        names[card.id] = f"{card.name} – {library}" if library else card.name
    return names


def _library_name(card: Any) -> str:
    """The library a card was read from, "" when it is not known."""
    if card.path is None:
        return ""
    root = Path(card.path).parent.parent
    for library in preferences.libraries():
        if Path(library.root) == root:
            if library.personal:
                return _translate("ShareLinks", "Personal")
            return library.name
    return ""


def _cards(store) -> list:
    return [e.item for e in store.list_items() if e.ok and not e.is_conflict]


def _held(card: Any, cards: Iterable[Any]) -> Any | None:
    """The card itself, or its copy, among those of a library."""
    cards = list(cards)
    exact = next((other for other in cards if other.id == card.id), None)
    return exact or next((other for other in cards if links.same(card, other)), None)


def share_links(
    library: Library,
    ask: Callable[[str, str], bool],
    zone_id: str = "",
    drone_ids: Iterable[str] = (),
) -> dict[str, Any]:
    """Make sure that ``library`` holds what an item kept there points at.

    :param ask: ``ask(title, text) -> bool``.
    :param zone_id: the flight zone, "" if none; ``drone_ids``: the drones.
    :return: ``{identifier: card of the library}``, only for the links to
        change: the item pointed at a card that the library does not hold, and
        now has a copy there. Empty for the personal library, whose items are
        read by the user alone.
    """
    if library.personal:
        return {}
    from Telepilot_FR import api

    # (what is pointed at, its store in the library, how it is called)
    wanted = []
    if zone_id:
        found = api.find_zone(zone_id)
        if found is not None:
            text = _translate("ShareLinks", "flight zone {}").format(found[0].name)
            wanted.append((zone_id, found[0], library.zone_store(), text))
    if drone_ids:
        pairs = [drone for drone, _library in api.drones()]
        for drone_id in dict.fromkeys(drone_ids):
            drone = links.find(pairs, drone_id)
            if drone is not None:
                text = _translate("ShareLinks", "drone {}").format(drone.name)
                wanted.append((drone_id, drone, library.drone_store(), text))

    changes, missing = {}, []
    for item_id, card, store, text in wanted:
        held = _held(card, _cards(store))
        if held is None:
            missing.append((item_id, card, store, text))
        elif held.id != item_id:
            changes[item_id] = held
    if not missing:
        return changes
    question = _translate(
        "ShareLinks",
        "The library {} does not hold:\n{}\n\nYour colleagues may not find it. "
        "Copy it there too?",
    ).format(library.name, "\n".join(f"• {text}" for *_rest, text in missing))
    if not ask(_translate("ShareLinks", "Share what goes with it"), question):
        return changes
    copied = []
    for item_id, card, store, text in missing:
        try:
            path = store.add_copy(
                card, modified_by=preferences.user_name(), linked=True
            )
            changes[item_id] = store.load(path)
        except (OSError, ItemStoreError) as exc:
            PlgLogger.log(
                _translate("ShareLinks", "Could not copy the {}: {}").format(text, exc),
                WARNING,
                push=True,
            )
            continue
        copied.append((card, changes[item_id]))
    if copied:
        events().cardsCopied.emit(copied)
    return changes
