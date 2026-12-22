# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What is still to set before a first flight can be prepared: a drone and a
remote pilot in one of the libraries.

Two ways to say it (gui/first_steps.py): the *First steps* window, opened by
itself once, for someone who starts from nothing; then one line at the top of
the Mission tab, as long as something is missing.

An empty list does not always mean that nothing was set: the library of the
team may be on a network drive unplugged, or in a Nextcloud folder whose files
are not on this computer yet. Nothing is then opened, and the line says so:
the same drones would be described twice.

Pure Python, unit tested.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Setup:
    """What the libraries hold.

    :ivar drones: names of the drones read.
    :ivar pilots: names of the remote pilots read.
    :ivar unread: names of the libraries declared whose content cannot be
        read now, or not all of it.
    """

    drones: tuple[str, ...] = ()
    pilots: tuple[str, ...] = ()
    unread: tuple[str, ...] = ()

    @property
    def is_empty(self) -> bool:
        """Neither a drone nor a pilot."""
        return not self.drones and not self.pilots

    @property
    def is_complete(self) -> bool:
        return bool(self.drones and self.pilots)

    def opens_window(self, seen: bool) -> bool:
        """The window opens by itself: once, and only from nothing. Someone
        who already has drones (a first version had no pilots) knows the
        plugin: the line of the Mission tab is enough."""
        return not seen and self.is_empty and not self.unread

    def settles(self) -> bool:
        """The window will not be needed any more, even if everything is
        deleted one day."""
        return not self.is_empty


def short_list(names: tuple[str, ...], most: int = 3) -> str:
    """``Alice, Bob, Carol…``: the first names of a list."""
    text = ", ".join(names[:most])
    return text + "…" if len(names) > most else text
