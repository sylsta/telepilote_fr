# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Working days (*jours ouvrables*) and the public holidays of France.

A declaration to the prefect of the flights in a populated area or an
agglomeration is counted in *jours ouvrables*: every day but Sunday and
the public holidays (page of the prefecture of the Alpes-Maritimes on the
arrêté of 23 December 2025; DSAC guide of the specific category, § 19.5).
The notice of 10 working days does not count the day of the declaration
nor the first day of the flights: between the two, there are at least 10
working days. The first day of the flights comes at most 30 working days
after the declaration.

The public holidays are the eleven of the code du travail (article
L. 3133-1) in metropolitan France: 1 January, Easter Monday, 1 May,
8 May, Ascension Thursday, Whit Monday, 14 July, 15 August, 1 November,
11 November, 25 December. Alsace and Moselle add Good Friday and
26 December, the overseas departments the day of the abolition of
slavery: :func:`public_holidays` takes them with ``region``.

Pure Python, unit tested.
"""

from __future__ import annotations

from datetime import date, timedelta

#: Regions with public holidays of their own.
ALSACE_MOSELLE = "alsace_moselle"
#: Day of the abolition of slavery in the overseas departments (decree of
#: 23 November 1983, as amended): (month, day) by department code.
ABOLITION = {
    "971": (5, 27),  # Guadeloupe
    "972": (5, 22),  # Martinique
    "973": (6, 10),  # Guyane
    "974": (12, 20),  # La Réunion
    "976": (4, 27),  # Mayotte
}
#: Departments of Alsace and Moselle.
ALSACE_MOSELLE_DEPARTMENTS = ("57", "67", "68")


def easter(year: int) -> date:
    """Easter Sunday of ``year`` (Gregorian calendar, anonymous algorithm
    of Meeus, Jones and Butcher)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month, day = divmod(h + ell - 7 * m + 114, 31)
    return date(year, month, day + 1)


def public_holidays(year: int, department: str = "") -> set[date]:
    """The public holidays of ``year``: the eleven of metropolitan France,
    and those of Alsace-Moselle or of an overseas department when
    ``department`` is one of them (code "57", "974"...)."""
    sunday = easter(year)
    found = {
        date(year, 1, 1),
        sunday + timedelta(days=1),  # Easter Monday
        date(year, 5, 1),
        date(year, 5, 8),
        sunday + timedelta(days=39),  # Ascension
        sunday + timedelta(days=50),  # Whit Monday
        date(year, 7, 14),
        date(year, 8, 15),
        date(year, 11, 1),
        date(year, 11, 11),
        date(year, 12, 25),
    }
    code = (department or "").strip().upper()
    if code in ALSACE_MOSELLE_DEPARTMENTS:
        found |= {sunday - timedelta(days=2), date(year, 12, 26)}
    if code in ABOLITION:
        month, day = ABOLITION[code]
        found.add(date(year, month, day))
    return found


def is_working_day(day: date, department: str = "") -> bool:
    """True for a *jour ouvrable*: neither a Sunday nor a public holiday."""
    return day.weekday() != 6 and day not in public_holidays(day.year, department)


def working_days_between(start: date, end: date, department: str = "") -> int:
    """The working days strictly between ``start`` and ``end`` (neither is
    counted)."""
    count, day = 0, start + timedelta(days=1)
    while day < end:
        if is_working_day(day, department):
            count += 1
        day += timedelta(days=1)
    return count


def _back(first_day: date, count: int, department: str) -> date:
    """The ``count``-th working day before ``first_day`` (1: the last
    working day before it)."""
    day, found = first_day, 0
    while found < count:
        day -= timedelta(days=1)
        if is_working_day(day, department):
            found += 1
    return day


def latest_declaration(first_day: date, notice: int = 10, department: str = "") -> date:
    """The last day a declaration can be made for flights starting on
    ``first_day`` with ``notice`` working days between the two."""
    return _back(first_day, notice, department) - timedelta(days=1)


def earliest_declaration(first_day: date, most: int = 30, department: str = "") -> date:
    """The first day a declaration can be made for flights starting on
    ``first_day`` at most ``most`` working days after it (at most ``most``
    working days between the two)."""
    return _back(first_day, most + 1, department)
