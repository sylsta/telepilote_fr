# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the relative dates."""

from datetime import datetime, timedelta, timezone

import pytest

from Telepilot_FR.core import dates as display

# A fixed "now" in the middle of a local day, so that the calendar
# comparisons do not depend on when the tests run. 12:00 local time.
NOW = datetime.now().astimezone().replace(hour=12, minute=0, second=0, microsecond=0)


def _iso(delta: timedelta) -> str:
    """Time stamp ``delta`` before NOW, written in UTC as in the files."""
    return (NOW - delta).astimezone(timezone.utc).isoformat()


@pytest.mark.parametrize(
    ("delta", "expected"),
    [
        (timedelta(seconds=10), (display.AGE_NOW, 0)),
        (timedelta(seconds=-30), (display.AGE_NOW, 0)),  # clock ahead
        (timedelta(minutes=5), (display.AGE_MINUTES, 5)),
        (timedelta(minutes=59), (display.AGE_MINUTES, 59)),
        (timedelta(hours=3, minutes=10), (display.AGE_HOURS, 3)),
        (timedelta(hours=20), (display.AGE_YESTERDAY, 1)),  # 16:00 yesterday
        (timedelta(days=3), (display.AGE_DAYS, 3)),
        (timedelta(days=30), (display.AGE_DAYS, 30)),
        (timedelta(days=45), (display.AGE_DATE, 0)),
    ],
)
def test_age(delta, expected):
    assert display.age(_iso(delta), now=NOW) == expected


def test_age_invalid_or_naive():
    assert display.age("", now=NOW) == (display.AGE_DATE, 0)
    assert display.age(None, now=NOW) == (display.AGE_DATE, 0)
    assert display.age("not a date", now=NOW) == (display.AGE_DATE, 0)
    # Naive values (hand-edited files) are read as UTC, never crash.
    naive = (NOW - timedelta(minutes=2)).astimezone(timezone.utc).replace(tzinfo=None)
    assert display.age(naive.isoformat(), now=NOW) == (display.AGE_MINUTES, 2)


def test_parse_iso_reads_a_trailing_z_as_utc():
    # fromisoformat only reads "Z" from Python 3.11; QGIS on macOS bundles
    # Python 3.9, so parse_iso turns it into "+00:00" itself.
    from datetime import datetime, timezone

    from Telepilot_FR.core.dates import parse_iso

    expected = datetime(2026, 12, 17, 13, 34, tzinfo=timezone.utc)
    assert parse_iso("2026-12-17T13:34:00Z") == expected
    assert parse_iso("2026-12-17T13:34:00z") == expected
    assert parse_iso("2026-12-17T13:34:00+00:00") == expected


def test_day_typed():
    from datetime import date

    for text in ("2028-04-01", "1/4/2028", "01.04.28", " 01-04-2028 ", "1 4 2028"):
        assert display.typed_day(text) == date(2028, 4, 1), text
    for text in ("", None, "2028", "31/02/2028", "04/2028", "next year", "1/4/2028 x"):
        assert display.typed_day(text) is None, text
