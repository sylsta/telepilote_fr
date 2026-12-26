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


#: Reminders given whatever the checks found: no dataset holds them.
ALWAYS = [
    procedures.PREFECTURE,
    procedures.GATHERINGS,
    procedures.PRIVATE_PROPERTY,
]


def _codes(found):
    return [p.code for p in found]


def test_nothing_found_general_reminders():
    found = procedures.procedures(_report())
    assert _codes(found) == [procedures.NIGHT, *ALWAYS, procedures.ALPHATANGO]
    night = found[0]
    assert night.facts["days"] == 30
    assert night.source in procedures.SOURCES
    assert found[-1].facts == {"operator_g": 250, "aircraft_g": 800}
    # No contacts nor forest: no department known.
    assert found[1].facts == {"departments": []}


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
        # Not OPEN_FORBIDDEN: the open category stays possible there.
        procedures.AGGLOMERATION,
        procedures.A3_DISTANCE,
        procedures.NIGHT,
        *ALWAYS,
        procedures.ALPHATANGO,
    ]
    for procedure in found:
        assert procedure.source in procedures.SOURCES
    by_code = {p.code: p for p in found}
    assert by_code["zicad"].facts == {"sites": ["Prison"], "days": 60}
    # In an agglomeration: a professional flight declared to the prefect 10
    # to 30 working days before (arrêté of 23 December 2025).
    assert by_code["agglomeration"].facts == {"days_min": 10, "days_max": 30}
    assert by_code["agglomeration"].source == "populated"
    assert by_code["park_core"].facts["name"] == "Cévennes"
    assert by_code["park_core"].link == "u"
    assert by_code["sia_zone"].link == "https://x"
    # No drone: the subcategory is not guessed.
    assert by_code["a3_distance"].facts["subcategory"] == ""


def test_subcategory_by_class():
    report = _report(residential=checks.residential(80))

    def sub(mark, mass_g=300):
        aircraft = Drone(name="d", class_mark=mark, mass_g=mass_g)
        return next(
            p
            for p in procedures.procedures(report, aircraft)
            if p.code == "a3_distance"
        ).facts["subcategory"]

    assert sub("C0") == sub("C1") == "A1"
    assert sub("C2") == "A2"
    assert sub("C3") == sub("none") == "A3"
    # Without a class mark: A1 under 250 g, A3 when the mass is not known.
    assert sub("none", 249) == "A1"
    assert sub("none", 250) == sub("none", None) == "A3"


def test_drone_reminders():
    heavy = Drone(name="Mavic", class_mark="C2", mass_g=915, signalling="none")
    found = procedures.procedures(_report(), heavy)
    assert _codes(found) == [
        procedures.NIGHT,
        *ALWAYS,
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
    assert _codes(procedures.procedures(_report(), ready)) == [
        procedures.NIGHT,
        *ALWAYS,
    ]
    specific = Drone(name="S", class_mark="C6", mass_g=3000)
    assert procedures.NOT_OPEN in _codes(procedures.procedures(_report(), specific))


def test_public_forest_and_departments():
    from dataclasses import replace

    from Telepilot_FR.core import contacts

    forest = checks.public_forests(
        [
            {
                "iidtn_frt": "F1",
                "llib_frt": "Forêt domaniale X",
                "cdom_frt": "OUI",
                "cinse_dep": "48",
            }
        ]
    )
    report = _report(forest=forest)
    found = procedures.procedures(report)
    first = found[0]
    assert first.code == procedures.PUBLIC_FOREST
    assert first.facts == {"name": "Forêt domaniale X", "state": True, "days": 60}
    assert first.link == procedures.SOURCES["onf"][1]
    # The departments of the communes and of the forests.
    report = replace(
        report,
        contacts=contacts.Contacts(
            communes=(
                ("34172", "Montpellier"),
                ("2A004", "A"),
                ("97411", "Saint-Denis"),
            )
        ),
    )
    prefecture = next(
        p for p in procedures.procedures(report) if p.code == procedures.PREFECTURE
    )
    assert prefecture.facts["departments"] == ["2A", "34", "48", "974"]


def test_military_low_flying_area():
    """A remark of the restriction map asking for a notification of the
    drones of more than 900 g: the notification to the armed forces, unless
    the drone is lighter (DSAC guide, § 19.6)."""
    report = _report(
        restrictions=checks.drone_restrictions(
            [
                {
                    "limite": "Hauteur maximale de vol de 60 m *",
                    "remarque": "Notification préalable obligatoire pour les "
                    "aéronefs de masse supérieure à 900g",
                }
            ]
        )
    )
    found = procedures.procedures(report)
    military = next(p for p in found if p.code == procedures.MILITARY_NOTICE)
    assert military.facts == {
        "mass_g": 900,
        "days": 2,
        "hour": 4,
        "hours": 12,
        "forbidden": False,
    }
    assert military.source == "military"
    heavy = Drone(name="Matrice", mass_g=3800)
    light = Drone(name="Mini", mass_g=249)
    assert procedures.MILITARY_NOTICE in _codes(procedures.procedures(report, heavy))
    assert procedures.MILITARY_NOTICE not in _codes(
        procedures.procedures(report, light)
    )
    assert procedures.MILITARY_NOTICE not in _codes(procedures.procedures(_report()))


def test_military_area_where_the_map_prohibits_the_flight():
    """Both procedures are listed: the map is one layer, so a place forbidden
    for another reason may lie in a military low flying area."""
    report = _report(
        restrictions=checks.drone_restrictions(
            [
                {
                    "limite": "Vol interdit *",
                    "remarque": "Notification préalable obligatoire pour les "
                    "aéronefs de masse supérieure à 900g",
                }
            ]
        )
    )
    found = procedures.procedures(report)
    codes = _codes(found)
    assert procedures.OPEN_FORBIDDEN in codes
    military = next(p for p in found if p.code == procedures.MILITARY_NOTICE)
    assert military.facts["forbidden"]


def test_agglomeration_next_to_another_prohibition():
    """The map draws both as "Vol interdit *"; only the second one puts the
    flight outside the open category."""
    town = {"limite": "Vol interdit *", "remarque": "Espace public en agglomération"}
    airport = {"limite": "Vol interdit *", "remarque": ""}

    def codes(*zones):
        restrictions = checks.drone_restrictions(zones)
        assert restrictions.status == checks.FORBIDDEN
        return _codes(procedures.procedures(_report(restrictions=restrictions)))

    assert procedures.AGGLOMERATION in codes(town)
    assert procedures.OPEN_FORBIDDEN not in codes(town)
    both = codes(town, airport)
    assert procedures.AGGLOMERATION in both and procedures.OPEN_FORBIDDEN in both
