# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Relative dates ("2 h ago", "yesterday"), kept free of Qt.

The pages of the panel are often narrow (the panel is a dock, frequently
tabified next to FlyPath's): the second line of the list rows shows how
long ago an item was changed rather than a full time stamp, the full date
being kept for tooltips. :func:`age` decides which form to use; the GUI
only translates the result (see :func:`Telepilot_FR.gui.messages.relative_time`).

Pure Python, unit tested.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone

#: Forms returned by :func:`age`.
AGE_NOW, AGE_MINUTES, AGE_HOURS, AGE_YESTERDAY, AGE_DAYS, AGE_DATE = (
    "now",
    "minutes",
    "hours",
    "yesterday",
    "days",
    "date",
)

#: Beyond this many days, the date itself is clearer than "N days ago".
MAX_RELATIVE_DAYS = 30


def parse_iso(iso: str | None) -> datetime | None:
    """Parse an ISO 8601 time stamp; ``None`` for empty or invalid values.

    Time stamps written by Télépilote FR are always in UTC with an offset;
    a hand-edited value without offset is taken as UTC too, so that the
    comparison with "now" never mixes naive and aware datetimes.
    """
    if not iso:
        return None
    # A trailing "Z" (UTC, as written by many tools) is only read by
    # fromisoformat from Python 3.11; QGIS on macOS bundles 3.9.
    if isinstance(iso, str) and iso.endswith(("Z", "z")):
        iso = iso[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment


def typed_day(text: str | None) -> date | None:
    """A date typed by the user: ``2028-04-01``, or the day first as in
    France, ``1/4/2028``, ``01.04.28``; None for anything else."""
    text = (text or "").strip()
    iso = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if iso:
        year, month, day = (int(part) for part in iso.groups())
    else:
        found = re.fullmatch(r"(\d{1,2})[/. -](\d{1,2})[/. -](\d{4}|\d{2})", text)
        if not found:
            return None
        day, month, year = (int(part) for part in found.groups())
        year += 2000 if year < 100 else 0
    try:
        return date(year, month, day)
    except ValueError:
        return None


def age(iso: str | None, now: datetime | None = None) -> tuple[str, int]:
    """How long ago ``iso`` was, as a ``(form, number)`` pair.

    The calendar comparisons (``yesterday``, number of days) are made in
    the **local** time zone, as the user reads them: a drone saved at
    23:50 is "yesterday" at 00:10 even though only 20 minutes passed.

    :param iso: ISO 8601 time stamp (UTC in the files).
    :param now: current time (for the tests); defaults to the present.
    :return: one of

        * ``(AGE_NOW, 0)``: less than a minute ago (or in the future, e.g.
          a colleague's clock running a little ahead);
        * ``(AGE_MINUTES, n)``: less than an hour;
        * ``(AGE_HOURS, n)``: same day, less than 24 h;
        * ``(AGE_YESTERDAY, 1)``: the previous calendar day;
        * ``(AGE_DAYS, n)``: up to :data:`MAX_RELATIVE_DAYS` days;
        * ``(AGE_DATE, 0)``: older, or not a valid time stamp: the caller
          shows the date itself.
    """
    moment = parse_iso(iso)
    if moment is None:
        return AGE_DATE, 0
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    seconds = (now - moment).total_seconds()
    if seconds < 60:
        return AGE_NOW, 0
    if seconds < 3600:
        return AGE_MINUTES, int(seconds // 60)
    local_then = moment.astimezone().date()
    local_now = now.astimezone().date()
    days = (local_now - local_then).days
    if days <= 0:
        return AGE_HOURS, int(seconds // 3600)
    if days == 1:
        return AGE_YESTERDAY, 1
    if days <= MAX_RELATIVE_DAYS:
        return AGE_DAYS, days
    return AGE_DATE, 0
