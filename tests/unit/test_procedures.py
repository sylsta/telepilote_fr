# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the procedures planned from the checks and the drone."""

from datetime import date

from Telepilot_FR.core import checks, procedures, verification
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.core.sun import sun_times


def _report(**found):
    """A report with the given findings (check id → Finding)."""
    results = tuple(
        verification.Result(check, found.get(check, checks.Finding(checks.CLEAR)))
        for check in verification.ORDER
    )
    day = date(2026, 12, 21)
    return verification.Report(3.88, 43.61, day, results, sun_times(day, 43.61, 3.88))


def _codes(found):
    return [p.code for p in found]


def test_nothing_found_general_reminders():
    found = procedures.procedures(_report())
    assert _codes(found) == [procedures.NIGHT, procedures.ALPHATANGO]
    night = found[0]
    assert night.facts["days"] == 30
    assert night.source in procedures.SOURCES
    assert found[1].facts == {"operator_g": 250, "aircraft_g": 800}


def test_every_procedure_has_a_dated_source():
    report = _report(
        zicad=checks.zicad([{"site": "Prison"}]),
        restrictions=checks.drone_restrictions(
            [{"limite": "Vol interdit *", "remarque": "… en agglomération …"}]
        ),
        residential=checks.residential(80),
        protected=checks.protected_areas(
            {
                "pn": [
                    {"nom_site": "Cévennes", "id_mnhn": "FR3300004", "url_fiche": "u"}
                ],
                "rnn": [{"nom_site": "Réserve", "id_mnhn": "FR3600001"}],
            }
        ),
        sia=checks.sia_zones(
            [
                {
                    "identifier": "1",
                    "name": "R 1",
                    "restriction": "CONDITIONAL",
                    "authority": "DSAC",
                    "authority_site": "https://x",
                },
                {"identifier": "2", "name": "Free", "restriction": "NO_RESTRICTION"},
            ]
        ),
    )
    found = procedures.procedures(report)
    assert _codes(found) == [
        procedures.ZICAD,
        procedures.PARK_CORE,
        procedures.PROTECTED,
        procedures.SIA_ZONE,
        procedures.OPEN_FORBIDDEN,
        procedures.AGGLOMERATION,
        procedures.A3_DISTANCE,
        procedures.NIGHT,
        procedures.ALPHATANGO,
    ]
    for procedure in found:
        assert procedure.source in procedures.SOURCES
    by_code = {p.code: p for p in found}
    assert by_code["zicad"].facts == {"sites": ["Prison"], "days": 60}
    assert by_code["park_core"].facts["name"] == "Cévennes"
    assert by_code["park_core"].link == "u"
    assert by_code["sia_zone"].link == "https://x"
    # No drone: the subcategory is not guessed.
    assert by_code["a3_distance"].facts["subcategory"] == ""


def test_subcategory_by_class():
    report = _report(residential=checks.residential(80))

    def sub(mark):
        aircraft = Drone(name="d", class_mark=mark, mass_g=200)
        return next(
            p
            for p in procedures.procedures(report, aircraft)
            if p.code == "a3_distance"
        ).facts["subcategory"]

    assert sub("C0") == sub("C1") == "A1"
    assert sub("C2") == "A2"
    assert sub("C3") == sub("none") == "A3"


def test_drone_reminders():
    heavy = Drone(name="Mavic", class_mark="C2", mass_g=915, signalling="none")
    found = procedures.procedures(_report(), heavy)
    assert _codes(found) == [
        procedures.NIGHT,
        procedures.OPERATOR,
        procedures.REGISTRATION,
        procedures.SIGNALLING,
    ]
    ready = Drone(
        name="Mini",
        class_mark="C0",
        mass_g=249,
        operator_number="FRA1234567890ABC",
    )
    assert _codes(procedures.procedures(_report(), ready)) == [procedures.NIGHT]
    specific = Drone(name="S", class_mark="C6", mass_g=3000)
    assert procedures.NOT_OPEN in _codes(procedures.procedures(_report(), specific))
