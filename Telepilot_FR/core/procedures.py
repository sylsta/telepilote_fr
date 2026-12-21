# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Procedures to plan, from what the checks found and the drone chosen.

Pure Python (no QGIS). :func:`procedures` turns a
:class:`~Telepilot_FR.core.verification.Report` (and optionally a
:class:`~Telepilot_FR.core.drone.Drone` of the inventory) into a list of
:class:`Procedure`: a code, the facts the page turns into a translated
sentence, a link to the official page, and the source the rule was read
in.

Every rule written here was read in its source on :data:`CHECKED`; the
sources are listed in :data:`SOURCES`, with that date, and shown with
each procedure. They are reminders for the open category, never an
authorisation: the regulations change, only the official texts count,
and the decision stays with the remote pilot.

Rules (December 2026):

* **ZICAD**: aerial capture of data forbidden without a derogation, asked
  at least two months before (procedure of the Haut fonctionnaire de
  défense; list of the zones: decree of 26 June 2024);
* **core of a national park**: motorised overflight of the core below
  1,000 m is forbidden by the decree of most parks, except with an
  individual authorisation of the director of the park, asked to the
  park (up to two months for the Écrins);
* **other protected areas**: their own decree or order, on their INPN page
  or with their manager;
* **UAS zones of the SIA**: the conditions and the authority are those of
  the dataset;
* **flight prohibited** on the restriction map of the open category:
  outside the open category only (specific category, DGAC);
* **agglomeration**: in the open category, flying in public space in an
  agglomeration is forbidden; such flights belong to the specific
  category;
* **150 m of residential areas** (A3): with a C0 or C1 drone, the A1
  subcategory (no overflight of gatherings; overflight of people
  tolerated in C0, accidental only in C1); with a C2 drone and the A2
  certificate, the A2 subcategory (30 m from uninvolved people, 5 m in
  low speed mode); otherwise, the A3 subcategory needs the 150 m;
* **night**: flying at night is forbidden in the open category; a
  derogation of the prefect is asked at least 30 days before;
* **AlphaTango**: operator registered from 250 g or with a camera; drone
  registered, with an electronic signalling device, from 800 g (the
  checks of the drone card itself: core/drone.py, ``reminders``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from Telepilot_FR.core import checks, drone, verification

#: Day the rules and links below were read in their sources.
CHECKED = date(2026, 12, 21)

#: Sources: key → (title, address). The titles are those of the pages.
SOURCES: dict[str, tuple[str, str]] = {
    "open": (
        "Exploitation de drones en catégorie ouverte (ministère chargé des transports)",
        "https://www.ecologie.gouv.fr/politiques-publiques/exploitation-drones-categorie-ouverte",
    ),
    "open_sheet": (
        "Fiche réflexe catégorie Ouverte (DGAC)",
        "https://www.ecologie.gouv.fr/sites/default/files/documents/Fiche_Reflexe_categorie_Ouverte.pdf",
    ),
    "specific": (
        "Exploitation de drones en catégorie spécifique (ministère chargé des "
        "transports)",
        "https://www.ecologie.gouv.fr/politiques-publiques/exploitation-drones-categorie-specifique",
    ),
    "faq": (
        "FAQ Transition européenne UAS (DGAC)",
        "https://www.ecologie.gouv.fr/sites/default/files/documents/FAQ_Transition_europeenne_UAS.pdf",
    ),
    "zicad": (
        "Demande d'autorisation dérogatoire ZICAD (démarche numérique, Haut "
        "fonctionnaire de défense)",
        "https://demarche.numerique.gouv.fr/commencer/derogation-zicad",
    ),
    "park": (
        "Décret de création du parc national ; demandes d'autorisation de "
        "survol (par exemple Parc national des Écrins)",
        "https://demarche.numerique.gouv.fr/commencer/demande-d-autorisation-de-survol-drone-dans-le-coe",
    ),
    "inpn": ("Fiche de l'espace protégé (INPN)", "https://inpn.mnhn.fr"),
    "sia": ("Zones géographiques UAS (SIA), jeu importé", ""),
    "alphatango": (
        "AlphaTango (DGAC)",
        "https://alphatango.aviation-civile.gouv.fr",
    ),
}

# Codes of the procedures, in the order of the page.
ZICAD = "zicad"
PARK_CORE = "park_core"
PROTECTED = "protected"
SIA_ZONE = "sia_zone"
OPEN_FORBIDDEN = "open_forbidden"
AGGLOMERATION = "agglomeration"
A3_DISTANCE = "a3_distance"
NIGHT = "night"
OPERATOR = "operator"
REGISTRATION = "registration"
SIGNALLING = "signalling"
ALPHATANGO = "alphatango"
NOT_OPEN = "not_open"

#: Subcategory possible near residential areas, by class marking.
SUBCATEGORY_A1, SUBCATEGORY_A2, SUBCATEGORY_A3 = "A1", "A2", "A3"
_SUBCATEGORY = {
    "C0": SUBCATEGORY_A1,
    "C1": SUBCATEGORY_A1,
    "C2": SUBCATEGORY_A2,
    "C3": SUBCATEGORY_A3,
    "C4": SUBCATEGORY_A3,
    drone.NO_CLASS: SUBCATEGORY_A3,
}

#: Distance to uninvolved people in A2, and in its low speed mode (m).
A2_DISTANCE_M = 30
A2_LOW_SPEED_M = 5

#: Notice of a ZICAD derogation and of a night derogation (days).
ZICAD_NOTICE_DAYS = 60
NIGHT_NOTICE_DAYS = 30


@dataclass(frozen=True)
class Procedure:
    """One thing to plan.

    :ivar code: one of the codes above (the page writes its sentence).
    :ivar status: what it follows from (core/checks.py statuses), for the
        mark.
    :ivar facts: names, distances, codes of the sentence.
    :ivar link: the official page to open ("" if none).
    :ivar source: key of :data:`SOURCES`.
    """

    code: str
    status: str
    facts: dict[str, Any] = field(default_factory=dict)
    link: str = ""
    source: str = ""


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def procedures(
    report: verification.Report, aircraft: drone.Drone | None = None
) -> list[Procedure]:
    """What to plan, from the findings of ``report`` and the drone chosen
    (``None``: general reminders)."""
    found = {result.check: result.finding for result in report.results}
    out: list[Procedure] = []

    zicad = found.get(verification.ZICAD)
    if zicad is not None and zicad.items:
        sites = [_text(z.get("site")) for z in zicad.items if z.get("site")]
        out.append(
            Procedure(
                ZICAD,
                checks.FORBIDDEN,
                {"sites": sites, "days": ZICAD_NOTICE_DAYS},
                SOURCES["zicad"][1],
                "zicad",
            )
        )

    protected = found.get(verification.PROTECTED)
    for area in protected.items if protected is not None else ():
        core = area.get("kind") == "pn" and _text(area.get("code")).startswith("FR33")
        out.append(
            Procedure(
                PARK_CORE if core else PROTECTED,
                checks.LIMITED if core else checks.NOTE,
                {"name": area.get("name", ""), "kind": area.get("kind", "")},
                _text(area.get("url")),
                "park" if core else "inpn",
            )
        )

    zones = found.get(verification.SIA)
    for zone in zones.items if zones is not None else ():
        if zone.get("status") in (checks.FORBIDDEN, checks.LIMITED):
            out.append(
                Procedure(
                    SIA_ZONE,
                    zone["status"],
                    {
                        "name": zone.get("name", ""),
                        "restriction": zone.get("restriction", ""),
                        "authority": zone.get("authority", ""),
                        "message": zone.get("message", ""),
                        "conditions": zone.get("conditions", ""),
                    },
                    _text(zone.get("authority_site")),
                    "sia",
                )
            )

    restrictions = found.get(verification.RESTRICTIONS)
    if restrictions is not None:
        if restrictions.status == checks.FORBIDDEN:
            out.append(
                Procedure(
                    OPEN_FORBIDDEN,
                    checks.FORBIDDEN,
                    {},
                    SOURCES["specific"][1],
                    "specific",
                )
            )
        if any(
            "agglom" in _text(item.get("remark")).lower() for item in restrictions.items
        ):
            out.append(
                Procedure(AGGLOMERATION, checks.LIMITED, {}, SOURCES["faq"][1], "faq")
            )

    residential = found.get(verification.RESIDENTIAL)
    if residential is not None and residential.status == checks.LIMITED:
        mark = aircraft.class_mark if aircraft is not None else ""
        out.append(
            Procedure(
                A3_DISTANCE,
                checks.LIMITED,
                {
                    "distance_m": residential.facts.get("distance_m"),
                    "subcategory": _SUBCATEGORY.get(mark, ""),
                    "class_mark": mark,
                    "a2_m": A2_DISTANCE_M,
                    "a2_low_speed_m": A2_LOW_SPEED_M,
                },
                SOURCES["open"][1],
                "open",
            )
        )

    out.append(
        Procedure(
            NIGHT,
            checks.NOTE,
            {"days": NIGHT_NOTICE_DAYS},
            SOURCES["open_sheet"][1],
            "open_sheet",
        )
    )

    out.extend(_drone_procedures(aircraft))
    return out


def _drone_procedures(aircraft: drone.Drone | None) -> list[Procedure]:
    link = SOURCES["alphatango"][1]
    if aircraft is None:
        return [
            Procedure(
                ALPHATANGO,
                checks.NOTE,
                {
                    "operator_g": drone.OPERATOR_THRESHOLD_G,
                    "aircraft_g": drone.FRENCH_THRESHOLD_G,
                },
                link,
                "open",
            )
        ]
    out = []
    if aircraft.class_mark in ("C5", "C6"):
        out.append(
            Procedure(
                NOT_OPEN,
                checks.LIMITED,
                {"class_mark": aircraft.class_mark},
                SOURCES["specific"][1],
                "specific",
            )
        )
    codes = drone.reminders(aircraft)
    facts = {"name": aircraft.name, "mass_g": aircraft.mass_g}
    for code, procedure in (
        (drone.REMIND_OPERATOR, OPERATOR),
        (drone.REMIND_REGISTRATION, REGISTRATION),
        (drone.REMIND_SIGNALLING, SIGNALLING),
    ):
        if code in codes:
            out.append(Procedure(procedure, checks.LIMITED, facts, link, "open"))
    return out
