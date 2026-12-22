# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the working days and public holidays (core/workdays.py)."""

from datetime import date, timedelta

from Telepilot_FR.core import workdays


def _working_days_between(start, end):
    """Counted one by one, neither day included."""
    days = ((start + timedelta(days=n)) for n in range(1, (end - start).days))
    return sum(workdays.is_working_day(day) for day in days)


def test_easter_and_public_holidays():
    assert workdays.easter(2024) == date(2024, 3, 31)
    assert workdays.easter(2026) == date(2026, 4, 5)
    assert workdays.easter(2027) == date(2027, 3, 28)
    assert workdays.easter(2038) == date(2038, 4, 25)  # the latest possible
    found = workdays.public_holidays(2027)
    assert len(found) == 11
    assert date(2027, 3, 29) in found  # Easter Monday
    assert date(2027, 5, 6) in found  # Ascension
    assert date(2027, 5, 17) in found  # Whit Monday
    assert date(2027, 12, 26) not in found
    # Alsace-Moselle: Good Friday and 26 December; La Réunion: 20 December.
    assert {date(2027, 3, 26), date(2027, 12, 26)} <= workdays.public_holidays(
        2027, "67"
    )
    assert date(2027, 12, 20) in workdays.public_holidays(2027, "974")


def test_working_days():
    assert not workdays.is_working_day(date(2027, 1, 3))  # a Sunday
    assert not workdays.is_working_day(date(2027, 1, 1))  # 1 January
    assert workdays.is_working_day(date(2027, 1, 2))  # a Saturday counts
    assert _working_days_between(date(2027, 1, 3), date(2027, 1, 15)) == 10
    assert _working_days_between(date(2027, 1, 15), date(2027, 1, 3)) == 0


def test_declaration_to_the_prefect():
    """10 working days at least between the declaration and the first day
    of the flights (neither counted), 30 at most."""
    first = date(2027, 1, 15)  # a Friday
    latest = workdays.latest_declaration(first)
    assert latest == date(2027, 1, 3)
    assert _working_days_between(latest, first) == 10
    assert _working_days_between(latest + timedelta(days=1), first) == 9
    earliest = workdays.earliest_declaration(first)
    assert _working_days_between(earliest, first) == 30
    assert _working_days_between(earliest - timedelta(days=1), first) == 31
    # Easter Monday and Ascension are not counted.
    first = date(2027, 5, 14)
    latest = workdays.latest_declaration(first)
    assert _working_days_between(latest, first) == 10
    assert latest == date(2027, 4, 28)
