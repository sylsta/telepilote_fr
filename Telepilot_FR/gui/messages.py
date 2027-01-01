# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""User-facing texts shared by the pages and dialogs.

The core modules report with codes (reminder codes, signalling values,
relative date forms) so that they stay free of Qt and unit testable; this
module turns those codes into translated sentences, in one place, so that
the list, the details and the dialogs always say the same thing.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache

from qgis.PyQt.QtCore import QCoreApplication, QDate, QLocale
from qgis.PyQt.QtGui import QGuiApplication, QTextLayout

from Telepilot_FR.core import checks, dates
from Telepilot_FR.core import drone as drone_rules
from Telepilot_FR.core.plural import agree


def _translate(context: str, text: str) -> str:
    """``QCoreApplication.translate``, under a shorter name.

    The context is always the literal ``"Messages"``, written at each call:
    the translation tools (pylupdate) only collect literal strings.
    """
    return QCoreApplication.translate(context, text)


def counted(text: str, *args) -> str:
    """``text.format(*args)``, its words agreeing with the numbers: "1 flight",
    "2 flights" from "{} flight[|s]" (see core/plural.py)."""
    # Translators: "0 is singular" if your language says "0 vol" and not
    # "0 vols", else the text as it is. Never shown.
    zero = _translate("Messages", "0 is plural")
    return agree(text, args, zero_is_plural=zero != "0 is singular")


# ----------------------------------------------------------------------
# Libraries
# ----------------------------------------------------------------------
def pending_message(library_label: str, count: int) -> str:
    """Files of a library left in the cloud by Nextcloud's virtual files."""
    return counted(
        _translate(
            "Messages",
            "{} file[|s] of library {} [is|are] not downloaded by Nextcloud (virtual "
            "files) and [is|are] not listed. In the Nextcloud client, make this folder "
            "always available offline.",
        ),
        count,
        library_label,
    )


def pending_label(library_label: str, count: int) -> str:
    """Library name followed by its number of files not downloaded."""
    return _translate("Messages", "{} ({} not downloaded)").format(library_label, count)


# ----------------------------------------------------------------------
# Dates and numbers
# ----------------------------------------------------------------------
class _Shown(float):
    """A number that is written with the decimal point of the language."""

    def __format__(self, spec: str) -> str:
        text = super().__format__(spec)
        point = str(QLocale().decimalPoint())
        return text.replace(".", point) if point else text


def number(value: float) -> float:
    """``value``, to give to ``format``: ``"{:.1f} ha".format(number(12.4))`` is
    "12,4 ha" in French, as in the fields where numbers are typed. Not for
    coordinates, which keep a point: they are read in pairs, and copied into
    other tools."""
    return _Shown(value)


def flights_text(totals) -> str:
    """The flights of a drone or of a site, and the hours flown: the flights
    noted without a duration are told apart, not counted for nothing.

    :param totals: ``core/flight.py`` ``Totals``.
    """
    if totals.untimed == totals.flights:
        return counted(
            _translate("Messages", "{} flight[|s], duration not noted"), totals.flights
        )
    text = counted(
        _translate("Messages", "{} flight[|s], {:.1f} h"),
        totals.flights,
        number(totals.hours),
    )
    if totals.untimed:
        text += " " + _translate("Messages", "({} without duration)").format(
            totals.untimed
        )
    return text


def date_format() -> str:
    """The one format of the dates of the interface, texts and fields (Qt
    codes): ISO in English, day first in French. The names of the missions, of
    the flights and of the files keep ISO dates, which sort well."""
    # Translators: format of the dates, with the codes yyyy, MM and dd only.
    return _translate("Messages", "yyyy-MM-dd")


def date_hint() -> str:
    """:func:`date_format` for the user."""
    return _translate("Messages", "YYYY-MM-DD")


def day_text(value) -> str:
    """A day for display: a date, an ISO date, or the local day of an ISO time
    stamp. What cannot be read is shown as it is."""
    day = value
    if not isinstance(value, date):
        text = str(value or "")
        try:
            day = date.fromisoformat(text)
        except ValueError:
            moment = dates.parse_iso(text)
            if moment is None:
                return text
            day = moment.astimezone().date()
    return QDate(day.year, day.month, day.day).toString(date_format())


def local_time(iso: str) -> str:
    """Format an ISO 8601 timestamp (stored in UTC) in local time.

    Unparsable values (hand-edited files) are shown as they are rather than
    hidden: the user can still see something is odd.
    """
    # parse_iso also reads a trailing "Z", which Python 3.9 (QGIS on macOS)
    # does not; a value without offset is taken as UTC, as everywhere else.
    moment = dates.parse_iso(iso)
    if moment is None:
        return iso or ""
    return time_text(moment.astimezone())


def time_text(moment) -> str:
    """A date and time, as they are (:func:`date_format`)."""
    return f"{day_text(moment.date())} {moment:%H:%M}"


def labelled(name: str, text: str) -> str:
    """``name: text``, with the space of French before the colon."""
    return _translate("Messages", "{}: {}").format(name, text)


def relative_time(iso: str) -> str:
    """How long ago ``iso`` was, in words ("2 h ago", "yesterday").

    Short forms on purpose: this text goes into the second line of the list
    rows, in a narrow panel. Beyond a month, or for an invalid time stamp,
    the date itself is shown (see :func:`Telepilot_FR.core.dates.age`).
    """
    form, number = dates.age(iso)
    if form == dates.AGE_NOW:
        return _translate("Messages", "just now")
    if form == dates.AGE_MINUTES:
        return _translate("Messages", "{} min ago").format(number)
    if form == dates.AGE_HOURS:
        return _translate("Messages", "{} h ago").format(number)
    if form == dates.AGE_YESTERDAY:
        return _translate("Messages", "yesterday")
    if form == dates.AGE_DAYS:
        return _translate("Messages", "{} days ago").format(number)
    return day_text(iso)


def mass_text(mass_g: int | None) -> str:
    """A mass for display: "915 g", "1,05 kg" (locale decimal point), "".

    Grams below one kilogram, kilograms above, so that the 250 g, 800 g and
    900 g thresholds read naturally and heavy drones stay short.
    """
    if mass_g is None:
        return ""
    if mass_g < 1000:
        return f"{mass_g} g"
    return f"{number(round(mass_g / 1000, 3)):g} kg"


# ----------------------------------------------------------------------
# Drones
# ----------------------------------------------------------------------
def class_label(class_mark: str) -> str:
    """Text of a class marking: "C2", "no class", "" when not filled in."""
    if class_mark == drone_rules.NO_CLASS:
        return _translate("Messages", "no class")
    return class_mark


def class_choices() -> list[tuple[str, str]]:
    """``[(value, label), ...]`` offered by the drone dialog."""
    return [
        ("", _translate("Messages", "Not specified")),
        *((mark, mark) for mark in drone_rules.CLASS_MARKS),
        (
            drone_rules.NO_CLASS,
            _translate("Messages", "No class (bought before 2024, or privately built)"),
        ),
    ]


def signalling_label(value: str) -> str:
    """Text of the electronic signalling device of a drone."""
    return {
        drone_rules.SIGNALLING_BUILTIN: _translate("Messages", "built into the drone"),
        drone_rules.SIGNALLING_MODULE: _translate("Messages", "added beacon"),
        drone_rules.SIGNALLING_NONE: _translate("Messages", "none"),
    }.get(value, "")


def signalling_choices() -> list[tuple[str, str]]:
    """``[(value, label), ...]`` offered by the drone dialog."""
    return [
        ("", _translate("Messages", "Not specified")),
        (
            drone_rules.SIGNALLING_BUILTIN,
            _translate("Messages", "Built into the drone"),
        ),
        (drone_rules.SIGNALLING_MODULE, _translate("Messages", "Added beacon")),
        (drone_rules.SIGNALLING_NONE, _translate("Messages", "None")),
    ]


def reminder_text(code: str) -> str:
    """Sentence of a reminder code of :func:`Telepilot_FR.core.drone.reminders`."""
    texts = {
        drone_rules.REMIND_OPERATOR: _translate(
            "Messages",
            "No operator registration number: it is required from 250 g "
            "(and below, for a drone with a camera that is not a toy).",
        ),
        drone_rules.REMIND_OPERATOR_FORMAT: _translate(
            "Messages",
            "The operator registration number usually reads FRA followed by "
            "13 characters.",
        ),
        drone_rules.REMIND_REGISTRATION: _translate(
            "Messages",
            "No AlphaTango registration (UAS-FR-…): it is required from 800 g, "
            "or for a drone fitted with an electronic signalling device.",
        ),
        drone_rules.REMIND_REGISTRATION_FORMAT: _translate(
            "Messages",
            "The AlphaTango registration usually reads UAS-FR- followed by digits.",
        ),
        drone_rules.REMIND_SIGNALLING: _translate(
            "Messages", "From 800 g, France requires an electronic signalling device."
        ),
        drone_rules.REMIND_SIGNALLING_ID: _translate(
            "Messages",
            "The identifier of the added beacon is missing (it is declared on "
            "AlphaTango).",
        ),
        drone_rules.REMIND_CLASS_MASS: _translate(
            "Messages", "The mass does not fit the class marking: check both."
        ),
    }
    return texts.get(code, code)


def reminders_notice() -> str:
    """What the reminders are, and are not."""
    return _translate(
        "Messages",
        "Indicative reminders, based on the French rules known to this "
        "version: only the official texts count.",
    )


# ----------------------------------------------------------------------
# Deadlines (core/deadline.py)
# ----------------------------------------------------------------------
def deadline_kind_label(kind: str) -> str:
    """Name of a kind of certificate or paper."""
    from Telepilot_FR.core import deadline as deadlines

    texts = {
        deadlines.OPEN_A1_A3: _translate("Messages", "OPEN A1/A3 certificate"),
        deadlines.OPEN_A2: _translate("Messages", "OPEN A2 (BAPD)"),
        deadlines.CATS: _translate("Messages", "CATS (standard scenarios)"),
        deadlines.PRACTICAL_STS01: _translate("Messages", "Practical training STS-01"),
        deadlines.PRACTICAL_STS02: _translate("Messages", "Practical training STS-02"),
        deadlines.CATT: _translate(
            "Messages", "CATT (former national certificate, not valid since 2026)"
        ),
        deadlines.PRACTICAL: _translate("Messages", "Practical training (other)"),
        deadlines.INSURANCE: _translate("Messages", "Liability insurance"),
        deadlines.REGISTRATION: _translate("Messages", "AlphaTango registration"),
        deadlines.MAINTENANCE: _translate("Messages", "Maintenance"),
        deadlines.OTHER: _translate("Messages", "Other"),
    }
    return texts.get(kind, kind)


def deadline_state_text(item, on) -> str:
    """``⚠ expired on 2026-11-30``, ``⚠ until 2027-01-15 (24 days)``,
    ``until 2028-04-01``, or ``no end date``."""
    from Telepilot_FR.core import deadline as deadlines

    state = item.state(on)
    if state == deadlines.NO_DATE:
        return _translate("Messages", "no end date")
    if state == deadlines.EXPIRED:
        return "✕ " + _translate("Messages", "expired on {}").format(
            day_text(item.until)
        )
    if state == deadlines.SOON:
        return "⚠ " + _translate("Messages", "until {} ({} days)").format(
            day_text(item.until), item.days_left(on)
        )
    return _translate("Messages", "until {}").format(day_text(item.until))


def deadline_line(item, on) -> str:
    """``OPEN A1/A3 certificate: until 2028-04-01``."""
    return labelled(deadline_kind_label(item.kind), deadline_state_text(item, on))


def pilot_issue_text(
    code: str, pilot_name: str, category: str, drone_class: str = ""
) -> str:
    """Why the pilot of a flight is not covered (deadline.pilot_issue);
    ``drone_class`` names the standard scenario of a flight in STS."""
    from Telepilot_FR.core import deadline as deadlines

    if code in (deadlines.NO_PRACTICAL, deadlines.PRACTICAL_EXPIRED):
        scenario = deadlines.sts_scenario(drone_class) or _translate(
            "Messages", "STS-01 or STS-02"
        )
        if code == deadlines.PRACTICAL_EXPIRED:
            return _translate(
                "Messages",
                "The practical training certificate {} of {} is out of date on "
                "the day of the flight.",
            ).format(scenario, pilot_name)
        return _translate(
            "Messages",
            "No practical training certificate {} for {} (pilots of the Team tab): a "
            "standard scenario needs it besides the CATS.",
        ).format(scenario, pilot_name)
    if code == deadlines.CERTIFICATE_EXPIRED:
        return _translate(
            "Messages",
            "The certificate of {} for {} is out of date on the day of the flight.",
        ).format(pilot_name, category)
    return _translate(
        "Messages",
        "No certificate of {} covers the category {} (pilots of the Team tab).",
    ).format(pilot_name, category)


# ----------------------------------------------------------------------
# Procedures of the flight zones (core/zone_plan.py)
# ----------------------------------------------------------------------
def zone_procedure_name(code: str) -> str:
    """Short name of a procedure of a flight zone."""
    from Telepilot_FR.core import procedures, zone_plan

    texts = {
        procedures.ZICAD: _translate("Messages", "ZICAD derogation"),
        procedures.PARK_CORE: _translate("Messages", "Authorisation of the park"),
        procedures.PUBLIC_FOREST: _translate("Messages", "Agreement of the ONF"),
        procedures.SIA_ZONE: _translate("Messages", "Conditions of the UAS zone"),
        procedures.AGGLOMERATION: _translate("Messages", "Declaration to the prefect"),
        procedures.MILITARY_NOTICE: _translate(
            "Messages", "Notification to the armed forces"
        ),
        procedures.NIGHT: _translate("Messages", "Night derogation"),
        zone_plan.OTHER: _translate("Messages", "Other procedure"),
    }
    return texts.get(code, code)


def zone_status_label(status: str) -> str:
    """Where a procedure of a zone stands (core/zone.py STATUSES)."""
    from Telepilot_FR.core import zone as zones

    texts = {
        zones.TODO: _translate("Messages", "To do"),
        zones.REQUESTED: _translate("Messages", "Requested"),
        zones.OBTAINED: _translate("Messages", "Obtained"),
        zones.NOT_NEEDED: _translate("Messages", "Not needed"),
    }
    return texts.get(status, status)


def window_text(window) -> str:
    """When a procedure is asked: ``by 2027-01-09``, ``from 2027-02-02 to
    2027-02-25``, ``each day: from 2 days before, 4:00``, or ``—``."""
    from Telepilot_FR.core import procedures

    if window is None or window.latest is None:
        return "—"
    if window.each_day:
        return _translate(
            "Messages",
            "each day of flights: from {} days before, {}:00, to the day, {}:00",
        ).format(
            procedures.MILITARY_NOTICE_DAYS,
            procedures.MILITARY_NOTICE_HOUR,
            procedures.MILITARY_NOTICE_HOUR,
        )
    if window.earliest is not None:
        return _translate("Messages", "from {} to {}").format(
            day_text(window.earliest), day_text(window.latest)
        )
    return _translate("Messages", "by {}").format(day_text(window.latest))


def plan_state_text(step, today) -> str:
    """A procedure of a zone on ``today``: ``✕ late (by 2027-01-09)``,
    ``⚠ to ask by 2027-02-25 (12 days)``, ``requested``..."""
    from Telepilot_FR.core import zone as zones
    from Telepilot_FR.core import zone_plan

    window = step.window
    state = step.state
    if state == zone_plan.LATE:
        return "✕ " + _translate("Messages", "late: {}").format(window_text(window))
    if state == zone_plan.ENDS:
        return "✕ " + _translate(
            "Messages", "valid until {}, before the last day of flights"
        ).format(day_text(step.procedure.valid_until))
    if state == zone_plan.DUE:
        return "⚠ " + _translate("Messages", "to ask {} ({} days left)").format(
            window_text(window), (window.latest - today).days
        )
    if state == zone_plan.WAIT:
        return _translate("Messages", "not yet: {}").format(window_text(window))
    if state == zone_plan.OPEN:
        return _translate("Messages", "to ask {}").format(window_text(window))
    if state == zone_plan.TO_DO:
        return _translate("Messages", "to do")
    if state == zone_plan.REQUESTED:
        if step.procedure.requested:
            return _translate("Messages", "requested on {}").format(
                day_text(step.procedure.requested)
            )
        return _translate("Messages", "requested")
    if step.procedure.status == zones.NOT_NEEDED:
        return _translate("Messages", "not needed")
    if step.procedure.valid_until:
        return "✓ " + _translate("Messages", "obtained, valid until {}").format(
            day_text(step.procedure.valid_until)
        )
    return "✓ " + _translate("Messages", "obtained")


def plan_line(step, today) -> str:
    """``Declaration to the prefect: ⚠ to ask from … (12 days left)``, with
    what it is about."""
    name = zone_procedure_name(step.procedure.code)
    if step.procedure.label:
        name = f"{name} ({step.procedure.label})"
    return labelled(name, plan_state_text(step, today))


# ----------------------------------------------------------------------
# Third-party exclusion (core/exclusion.py)
# ----------------------------------------------------------------------
def exclusion_ring_text(ring, outer_m: float) -> str:
    """One ring of the perimeter, in words, with its width and how far its
    outer edge is from the flight zone."""
    from Telepilot_FR.core import exclusion

    width = ring.width_m
    texts = {
        exclusion.RULE_A2: _translate(
            "Messages", "{:.0f} m from uninvolved persons (A2)"
        ),
        exclusion.RULE_A2_LOW_SPEED: _translate(
            "Messages",
            "{:.0f} m from uninvolved persons, low speed mode active (A2)",
        ),
        exclusion.RULE_ONE_TO_ONE: _translate(
            "Messages", "{:.0f} m from uninvolved persons: the height (1:1 rule)"
        ),
        exclusion.RULE_A3: _translate(
            "Messages",
            "no residential, commercial, industrial or recreational area within "
            "{:.0f} m (A3)",
        ),
        exclusion.RULE_STS_INTERVENTION: _translate(
            "Messages", "intervention zone of {:.0f} m (standard scenarios)"
        ),
        exclusion.RULE_STS01: _translate(
            "Messages", "buffer of {:.0f} m (STS-01, table A: height and mass)"
        ),
        exclusion.RULE_STS02: _translate(
            "Messages",
            "buffer of {:.0f} m: distance after the flight termination given "
            "by the manufacturer (STS-02)",
        ),
        exclusion.RULE_SORA: _translate(
            "Messages",
            "ground risk buffer of {:.0f} m: the height (1:1 principle of the SORA)",
        ),
        exclusion.RULE_MARGIN: _translate("Messages", "extra margin of {:.0f} m"),
    }
    text = texts.get(ring.rule, "{:.0f} m").format(width)
    return _translate("Messages", "{} — up to {:.0f} m from the zone").format(
        text, outer_m
    )


def exclusion_issue_text(code: str) -> str:
    """What the page says next to the rings (core/exclusion.py issues)."""
    from Telepilot_FR.core import exclusion

    texts = {
        exclusion.A1_NO_DISTANCE: _translate(
            "Messages",
            "A1: no distance is set; never over gatherings of people, and with "
            "a C1 drone no overflight of uninvolved persons is expected.",
        ),
        exclusion.MASS_UNKNOWN: _translate(
            "Messages",
            "The mass of the drone is not known: the column above 10 kg is used.",
        ),
        exclusion.HEIGHT_ABOVE: _translate(
            "Messages",
            "Above 120 m: not a standard scenario (the last row of the table is used).",
        ),
        exclusion.NO_TERMINATION_DISTANCE: _translate(
            "Messages",
            "STS-02: type in the drone card the distance after the flight "
            "termination given by the manufacturer; no buffer drawn without it.",
        ),
        exclusion.CLASS_UNKNOWN: _translate(
            "Messages",
            "The drone is neither C5 nor C6: the rules of the STS-01 are used.",
        ),
        exclusion.SORA_OWN: _translate(
            "Messages",
            "PDRA or authorisation: the contingency volume and the ground risk "
            "buffer are those of the authorisation; the height is only a start.",
        ),
    }
    return texts.get(code, code)


def exclusion_conditions(plan) -> str:
    """What a third-party exclusion was computed for: ``STS-01, 60 m, Mavic``."""
    parts = [plan.scenario, _translate("Messages", "{:.0f} m").format(plan.height_m)]
    if plan.drone_name:
        parts.append(plan.drone_name)
    return ", ".join(parts)


def exclusion_summary(plan) -> str:
    """``STS-01, 60 m, Mavic: 25 m around the zone``."""
    return _translate("Messages", "{}: {:.0f} m around the zone").format(
        exclusion_conditions(plan), plan.total_m()
    )


def crossing_lines(found) -> list[str]:
    """What crosses a perimeter (core/crossing.py Crossing), line by line:
    the roads, the paths, the railways, the buildings, what could not be
    read, and the source with its date."""
    from Telepilot_FR.core import crossing

    def names(rows, limit=6):
        labels = []
        for row in rows[:limit]:
            label = " ".join(t for t in (row.get("number"), row.get("name")) if t)
            labels.append(label or row.get("nature") or "?")
        more = len(rows) - limit
        text = ", ".join(labels)
        if more > 0:
            text += " " + _translate("Messages", "and {} more").format(more)
        return text

    lines = []
    if found.empty:
        lines.append(_translate("Messages", "Nothing of the BD TOPO crosses it."))
    if found.roads:
        lines.append(
            _translate("Messages", "Roads ({}): {}").format(
                len(found.roads), names(found.roads)
            )
        )
    if found.paths:
        lines.append(
            _translate("Messages", "Paths ({}): {}").format(
                len(found.paths), names(found.paths)
            )
        )
    if found.railways:
        lines.append(
            _translate("Messages", "Railways ({}): {}").format(
                len(found.railways), names(found.railways)
            )
        )
    if found.buildings:
        uses = ", ".join(
            f"{use or '?'} {count}" for use, count in found.buildings.items()
        )
        text = _translate("Messages", "Buildings ({}): {}").format(
            found.building_count, uses
        )
        if found.dwellings:
            text += " · " + counted(
                _translate("Messages", "{} dwelling[|s]"), found.dwellings
            )
        lines.append(text)
    for kind in found.truncated:
        lines.append(
            "⚠ "
            + _translate("Messages", "{}: many objects, some may be missing.").format(
                kind.split(":")[-1]
            )
        )
    for error in found.errors:
        lines.append(
            "⚠ " + _translate("Messages", "Could not be read: {}").format(error)
        )
    lines.append(
        _translate("Messages", "Source: {}, on {}.").format(
            crossing.SOURCE, day_text(found.date) or "?"
        )
    )
    return lines


def crossing_summary(found) -> str:
    """``3 roads, 1 path, 12 buildings (2026-12-22)``."""
    parts = []
    if found.roads:
        parts.append(counted(_translate("Messages", "{} road[|s]"), len(found.roads)))
    if found.paths:
        parts.append(counted(_translate("Messages", "{} path[|s]"), len(found.paths)))
    if found.railways:
        parts.append(
            counted(_translate("Messages", "{} railway[|s]"), len(found.railways))
        )
    if found.buildings:
        parts.append(
            counted(_translate("Messages", "{} building[|s]"), found.building_count)
        )
    text = ", ".join(parts) or _translate("Messages", "nothing")
    return f"{text} ({day_text(found.date)})"


# ----------------------------------------------------------------------
# Flights and checks
# ----------------------------------------------------------------------
def category_label(code: str) -> str:
    """A category of flight (``flight.CATEGORIES``) in words."""
    labels = {
        "A1": "A1",
        "A2": "A2",
        "A3": "A3",
        "STS": QCoreApplication.translate(
            "FlightDialog", "Specific: standard scenario (STS)"
        ),
        "PDRA": QCoreApplication.translate("FlightDialog", "Specific: PDRA"),
        "specific": QCoreApplication.translate(
            "FlightDialog", "Specific: authorisation"
        ),
    }
    return labels.get(code, code)


#: Mark of each status of the checks: no tick for "nothing found", which
#: must not read as "allowed".
_STATUS_MARKS = {
    checks.FORBIDDEN: "⛔",
    checks.LIMITED: "⚠",
    checks.UNKNOWN: "?",
    checks.CLEAR: "○",
}
#: "Something to read": the circled i, and the one of the fonts without it.
INFO_MARK, INFO_MARK_FALLBACK = "\U0001f6c8", "ℹ"


@lru_cache(maxsize=1)
def info_mark() -> str:
    """🛈, or ℹ when no font of the computer has it (it would be an empty
    box)."""
    return INFO_MARK if _has_glyph(INFO_MARK) else INFO_MARK_FALLBACK


def with_smiley(text: str) -> str:
    """``text`` without its last word, a smiley, when no font has it."""
    words, _space, smiley = text.rpartition(" ")
    return text if _has_glyph(smiley) or not words else words


def _has_glyph(text: str) -> bool:
    """Whether Qt finds a glyph for ``text`` in the font of the application
    or in the ones it falls back on (glyph 0: the empty box)."""
    try:
        layout = QTextLayout(text, QGuiApplication.font())
        layout.beginLayout()
        layout.createLine()
        layout.endLayout()
        glyphs = [i for run in layout.glyphRuns() for i in run.glyphIndexes()]
    except Exception:  # noqa: BLE001 - never worth breaking a page
        return False
    return bool(glyphs) and 0 not in glyphs


def status_mark(status: str) -> str:
    """The mark of a status of the checks ("" for an unknown one)."""
    return info_mark() if status == checks.NOTE else _STATUS_MARKS.get(status, "")


def status_word(status: str) -> str:
    """A status of the checks in words."""
    return {
        checks.FORBIDDEN: QCoreApplication.translate(
            "CheckSheet", "Forbidden by the data"
        ),
        checks.LIMITED: QCoreApplication.translate("CheckSheet", "Constraint"),
        checks.UNKNOWN: QCoreApplication.translate("CheckSheet", "Could not be read"),
        checks.NOTE: QCoreApplication.translate("CheckSheet", "To read"),
        checks.CLEAR: QCoreApplication.translate("CheckSheet", "Nothing found"),
    }.get(status, status)


def status_text(status: str) -> str:
    """A status of the checks, its mark and its words."""
    return f"{status_mark(status)} {status_word(status)}".strip()
