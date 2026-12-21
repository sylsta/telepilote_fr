# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the contacts of the town halls, gendarmerie and police."""

import json
from urllib.parse import parse_qs, urlsplit

from Telepilot_FR.core import contacts, verification
from Telepilot_FR.core.offline import lonlat_to_mercator

LON, LAT = 3.8767, 43.6108
X, Y = lonlat_to_mercator(LON, LAT)


def _square(cx, cy, half):
    ring = [
        [cx - half, cy - half],
        [cx + half, cy - half],
        [cx + half, cy + half],
        [cx - half, cy + half],
        [cx - half, cy - half],
    ]
    return {"type": "Polygon", "coordinates": [ring]}


def _record(nom, kind, codes, **fields):
    """A record as the directory gives it: JSON fields written as text."""
    record = {
        "nom": nom,
        "pivot": json.dumps(
            [{"type_service_local": kind, "code_insee_commune": codes}]
        ),
        "code_insee_commune": codes[0] if codes else "",
    }
    record.update(fields)
    return record


TOWN_HALL = _record(
    "Mairie - Montpellier",
    "mairie",
    ["34172"],
    telephone='[{"valeur": "04 67 34 70 00", "description": ""}]',
    adresse_courriel="contact@montpellier.fr",
    site_internet='[{"libelle": "", "valeur": "https://www.montpellier.fr"}]',
    adresse=json.dumps(
        [
            {
                "type_adresse": "Adresse",
                "numero_voie": "1 place Georges-Frêche",
                "code_postal": "34000",
                "nom_commune": "Montpellier",
            }
        ]
    ),
    url_service_public="https://lannuaire.service-public.gouv.fr/x",
)
BRIGADE = _record(
    "Brigade de gendarmerie - Castelnau",
    "gendarmerie",
    ["34057", "34172"],
    telephone=[{"valeur": "04 67 00 00 00"}],
)
CAF = _record("CAF de l'Hérault", "caf", ["34172"])
ELSEWHERE = _record("Mairie - Lattes", "mairie", ["34129"])


def test_parse_records():
    found = contacts.parse_records([CAF, BRIGADE, TOWN_HALL, ELSEWHERE], "34172", "M")
    assert [c.kind for c in found] == ["gendarmerie", "mairie"]
    town_hall = found[1]
    assert town_hall.phones == ("04 67 34 70 00",)
    assert town_hall.emails == ("contact@montpellier.fr",)
    assert town_hall.website == "https://www.montpellier.fr"
    assert town_hall.address == "1 place Georges-Frêche, 34000 Montpellier"
    assert town_hall.page.startswith("https://lannuaire")
    # JSON already decoded is read too.
    assert found[0].phones == ("04 67 00 00 00",)


def test_unexpected_shapes_give_empty_fields():
    odd = {"nom": "Mairie", "pivot": "not json", "telephone": "{bad"}
    assert contacts.parse_records([odd], "34172", "M") == []
    delegated = _record("Mairie déléguée", "mairie_mairie_deleguee", ["34172"])
    delegated["telephone"] = "{bad"
    delegated["adresse"] = None
    found = contacts.parse_records([delegated], "34172", "M")
    assert found[0].kind == "mairie"
    assert found[0].phones == ("{bad",)  # kept as written
    assert found[0].address == ""


def test_annuaire_url():
    query = parse_qs(urlsplit(contacts.annuaire_url("34172")).query)
    assert query["where"] == ['pivot LIKE "34172" OR code_insee_commune = "34172"']
    assert "telephone" in query["select"][0]
    assert query["limit"] == ["100"]


class Services:
    def __init__(self, failing=()):
        self.failing = failing
        self.asked = []

    def __call__(self, url):
        self.asked.append(url)
        if any(code in url for code in self.failing):
            raise OSError("HTTP 403")
        if "geopf" in url:
            return json.dumps(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "properties": {
                                "code_insee": "34172",
                                "nom_officiel": "Montpellier",
                            },
                            "geometry": _square(X, Y, 5000),
                        },
                        {
                            "type": "Feature",
                            "properties": {
                                "code_insee": "34129",
                                "nom_officiel": "Lattes",
                            },
                            "geometry": _square(X + 20000, Y, 5000),
                        },
                    ],
                }
            ).encode()
        code = "34172" if "34172" in url else "34129"
        records = [TOWN_HALL, BRIGADE, CAF] if code == "34172" else [ELSEWHERE, BRIGADE]
        return json.dumps({"total_count": len(records), "results": records}).encode()


def test_find_at_a_point():
    services = Services()
    found = contacts.find(verification.Area.point(LON, LAT), services)
    # Only Montpellier contains the point.
    assert found.communes == (("34172", "Montpellier"),)
    assert [c.name for c in found.contacts] == [
        "Mairie - Montpellier",
        "Brigade de gendarmerie - Castelnau",
    ]
    assert found.error == ""


def test_find_over_an_area_one_card_per_service():
    area = verification.Area(X, Y - 100, X + 16000, Y + 100)
    found = contacts.find(area, Services())
    assert [c[1] for c in found.communes] == ["Lattes", "Montpellier"]
    names = [c.name for c in found.contacts]
    assert names.count("Brigade de gendarmerie - Castelnau") == 1
    assert "Mairie - Lattes" in names


def test_failures_are_said():
    found = contacts.find(
        verification.Area.point(LON, LAT), Services(failing=["34172"])
    )
    assert found.contacts == ()
    assert "HTTP 403" in found.error

    def down(url):
        raise OSError("Host not found")

    assert (
        "Host not found" in contacts.find(verification.Area.point(LON, LAT), down).error
    )
