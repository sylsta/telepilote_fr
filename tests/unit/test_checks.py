# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the statuses of the Verification page."""

import pytest

from Telepilot_FR.core import checks
from Telepilot_FR.core.checks import CLEAR, FORBIDDEN, LIMITED, NOTE, UNKNOWN


def test_worst():
    assert checks.worst([]) == CLEAR
    assert checks.worst([CLEAR, NOTE]) == NOTE
    assert checks.worst([NOTE, UNKNOWN]) == UNKNOWN
    assert checks.worst([LIMITED, FORBIDDEN, CLEAR]) == FORBIDDEN


def test_no_status_says_allowed():
    """Nothing in the statuses claims that a flight is allowed."""
    for status in checks.SEVERITY:
        assert "allow" not in status and "autoris" not in status


def test_sia_zones():
    assert checks.sia_zones(None).status == UNKNOWN
    assert checks.sia_zones([]).status == CLEAR
    found = checks.sia_zones(
        [
            {"identifier": "2", "name": "B", "restriction": "CONDITIONAL", "volume": 0},
            {"identifier": "1", "name": "A", "restriction": "PROHIBITED", "volume": 0},
            {"identifier": "1", "name": "A", "restriction": "PROHIBITED", "volume": 0},
        ]
    )
    assert found.status == FORBIDDEN
    assert [item["name"] for item in found.items] == ["A", "B"]


def test_sia_no_restriction_is_a_note():
    found = checks.sia_zones([{"identifier": "3", "restriction": "NO_RESTRICTION"}])
    assert found.status == NOTE
    assert found.items[0]["name"] == "3"


def test_drone_restrictions():
    assert checks.drone_restrictions(None).status == UNKNOWN
    assert checks.drone_restrictions([]).status == CLEAR
    found = checks.drone_restrictions(
        [
            {"limite": "Hauteur maximale de vol de 50 m *", "remarque": ""},
            {"limite": "Hauteur maximale de vol de 30 m *", "remarque": "x"},
        ]
    )
    assert found.status == LIMITED
    assert found.facts["max_height_m"] == 30
    assert found.items[0]["height_m"] == 30
    assert found.facts["ground_height_m"] == 30
    assert "ceiling_m" not in found.facts
    forbidden = checks.drone_restrictions([{"limite": "Vol interdit *"}])
    assert forbidden.status == FORBIDDEN
    assert forbidden.facts == {}


def test_reference_altitude_of_aerodromes():
    """Near an aerodrome the height of the restriction map is counted from
    its reference altitude, written in the remark (as on the WFS)."""
    assert checks.reference_altitude(
        "Altitude de référence de la plateforme : 275 m"
    ) == pytest.approx(275)
    assert checks.reference_altitude("altitude de reference : 42,5 m") == 42.5
    assert checks.reference_altitude("Notification préalable obligatoire") is None
    assert checks.reference_altitude(None) is None
    found = checks.drone_restrictions(
        [
            # Civil control zone: 50 m above the ground, no remark.
            {"limite": "Hauteur maximale de vol de 50 m *", "remarque": None},
            # Two aerodromes: 60 m above 480 m, 30 m above 42 m.
            {
                "limite": "Hauteur maximale de vol de 60 m *",
                "remarque": "Altitude de référence de la plateforme : 480 m",
            },
            {
                "limite": "Hauteur maximale de vol de 30 m *",
                "remarque": "Altitude de référence de la plateforme : 42 m",
            },
        ]
    )
    assert found.facts["max_height_m"] == 30  # the lowest height written
    assert found.facts["ground_height_m"] == 50  # the control zone
    # The lowest ceiling is the second aerodrome: 42 + 30 = 72 m.
    assert found.facts["ceiling_m"] == 72
    assert found.facts["ceiling_height_m"] == 30
    assert found.facts["ceiling_reference_m"] == 42
    assert [i["reference_m"] for i in found.items] == [42, None, 480]


def test_zicad():
    assert checks.zicad(None).status == UNKNOWN
    assert checks.zicad([]).status == CLEAR
    found = checks.zicad([{"site": "S", "comm": "C", "dateeffet": "26-06-2024"}])
    assert found.status == FORBIDDEN
    assert found.items[0]["since"] == "26-06-2024"


def test_protected_areas():
    assert checks.protected_areas({}).status == CLEAR
    assert checks.protected_areas({"pn": None}).status == UNKNOWN
    found = checks.protected_areas(
        {
            "pn": [{"nom_site": "Cévennes", "url_fiche": "https://inpn.mnhn.fr/x"}],
            "rnn": None,
        }
    )
    assert found.status == NOTE
    assert found.items[0]["kind"] == "pn"
    assert found.items[0]["name"] == "Cévennes"
    assert found.items[0]["url"] == "https://inpn.mnhn.fr/x"


def test_residential():
    assert checks.residential(None, searched=False).status == UNKNOWN
    beyond = checks.residential(None)
    assert beyond.status == CLEAR
    assert beyond.facts["beyond_m"] == checks.RESIDENTIAL_SEARCH_M
    assert checks.residential(149.4).status == LIMITED
    near = checks.residential(150.2)
    assert near.status == CLEAR
    assert near.facts["distance_m"] == 150


def test_nearby():
    assert checks.nearby(None).status == UNKNOWN
    assert checks.nearby([]).status == CLEAR
    found = checks.nearby(
        [{"label": "b", "distance_m": 300}, {"label": "a", "distance_m": 20}]
    )
    assert found.status == NOTE
    assert [item["label"] for item in found.items] == ["a", "b"]


def test_centipede():
    assert checks.centipede(None).status == UNKNOWN
    none_active = checks.centipede([{"mp": "X", "ping": "inactive", "distance_km": 2}])
    assert none_active.status == NOTE
    assert none_active.facts["none_active"]
    bases = [
        {"mp": "FAR", "ping": "active", "distance_km": 12.0},
        {"mp": "NEAR", "ping": "inactive", "distance_km": 1.0},
        {"mp": "MID", "ping": "Active", "distance_km": 8.5},
    ]
    controls = {"MID": {"dif_planimetry": 0.01, "dif_elev": 0.02}}
    found = checks.centipede(bases, controls)
    assert found.status == CLEAR
    assert found.items[0]["mount_point"] == "MID"
    assert found.items[0]["horizontal_gap_m"] == 0.01
    far = checks.centipede([{"mp": "F", "ping": "active", "distance_km": 45}])
    assert far.status == NOTE


def test_public_forests():
    assert checks.public_forests([]).status == checks.CLEAR
    found = checks.public_forests(
        [
            {"iidtn_frt": "F2", "llib_frt": "Forêt communale de Y", "cdom_frt": "NON"},
            {"iidtn_frt": "F2", "llib_frt": "Forêt communale de Y"},
            {"iidtn_frt": "F3", "cdom_frt": "oui"},
        ]
    )
    assert found.status == checks.NOTE
    assert [(f["name"], f["state"]) for f in found.items] == [
        ("Forêt communale de Y", False),
        ("F3", True),  # no name: its code
    ]
