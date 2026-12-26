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
* **agglomeration** (read on 22 December 2026): in the open category, a
  flight in an agglomeration, or less than 50 m from it, is only for a
  professional activity (open category reflex sheet), declared to the
  prefect beforehand: since 1 January 2026 (arrêté of 23 December 2025
  amending the arrêté « espace »), the flights in a populated area or an
  agglomeration are declared for a first day of flights at least 10 and
  at most 30 working days after the declaration (Sundays and public
  holidays not counted), with the CERFA 15476 form in the open category
  or on AlphaTango in the specific category; without an answer the flight
  may take place, but the prefect may forbid or restrict it (DSAC guide
  of the specific category, § 19.5; page of the prefecture of the
  Alpes-Maritimes). For leisure, never in public space there;
* **150 m of residential areas** (A3): with a C0 or C1 drone, the A1
  subcategory (no overflight of gatherings; overflight of people
  tolerated in C0, accidental only in C1); with a C2 drone and the A2
  certificate, the A2 subcategory (30 m from uninvolved people, 5 m in
  low speed mode); otherwise, the A3 subcategory needs the 150 m;
* **night**: flying at night is forbidden in the open category; a
  derogation of the prefect is asked at least 30 days before;
* **public forest** (ONF): taking pictures for broadcast or commercial
  use needs the written agreement of the ONF, obtained before any other
  request (prefecture...); asked at least two months before (online
  procedure of the forests of eastern Île-de-France; elsewhere, the ONF
  agency of the forest); private pictures are exempt;
* **orders of the prefect**: some departments make take-off and flight in
  natural areas subject to authorisation (for example the order of the
  Ariège of 28 July 2026: massifs above 1,000 m, reserves, Natura 2000),
  and temporary bans are taken (prisons, events): they are published in
  the collection of administrative acts of the prefecture, in no
  dataset; always reminded;
* **military low flying areas** (read on 22 December 2026): where the
  remark of the restriction map asks for a prior notification of the
  drones of more than 900 g, the flight is notified to the armed forces on
  AlphaTango, at the earliest two days before at 4:00 and at the latest on
  the day at 4:00 (Paris time), one notification covering 12 hours at
  most; the areas are active Monday to Friday; other restrictions still
  apply (DSAC guide of the specific category, § 18.1 c and § 19.6);
* **gatherings of people**: never flown over in the open category; always
  reminded;
* **private property**: overflight allowed if it does not hinder the
  owner (code des transports, L. 6211-3); the agreement of the owner is
  asked to take off from a property and to fly low over it; always
  reminded;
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
    "populated": (
        "Déclaration préalable au vol en zone peuplée (CERFA 15476, "
        "Service-Public.fr) ; guide DSAC catégorie spécifique du 9 mars 2026, "
        "§ 19.5 ; arrêté du 23 décembre 2025 modifiant l'arrêté « espace », "
        "lu le 22 décembre 2026",
        "https://entreprendre.service-public.fr/vosdroits/R42699",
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
    "onf": (
        "ONF : organiser un événement (manifestation ou tournage) dans les "
        "forêts domaniales de l'Est francilien (démarche numérique)",
        "https://demarche.numerique.gouv.fr/commencer/gestiondesautorisationsenforet",
    ),
    "military": (
        "Guide DSAC catégorie spécifique du 9 mars 2026, § 18.1 c et 19.6 "
        "(notification préalable au ministère des Armées sur AlphaTango), "
        "lu le 22 décembre 2026",
        "https://alphatango.aviation-civile.gouv.fr",
    ),
    "prefectures": (
        "Les préfectures (ministère de l'Intérieur) ; exemple : arrêté "
        "préfectoral de l'Ariège du 28 juillet 2026 portant réglementation de "
        "survol d'aéronefs sans pilotes en espaces naturels",
        "https://www.interieur.gouv.fr/prefectures",
    ),
    "training": (
        "Formation catégorie Ouverte UAS (ministère chargé des transports)",
        "https://www.ecologie.gouv.fr/politiques-publiques/formation-categorie-ouverte-uas",
    ),
    "private": (
        "Notice aéronef sans équipage à bord (préfecture d'Indre-et-Loire) ; "
        "code des transports, article L. 6211-3",
        "https://www.indre-et-loire.gouv.fr/index.php/contenu/telechargement/"
        "40881/288412/file/Notice_Aeronef_Sans_Equipage_a_Bord.pdf",
    ),
}

#: Order of the prefect of the Ariège given as example (PDF published by
#: the Parc naturel régional des Pyrénées ariégeoises).
ARIEGE_ORDER = (
    "https://www.parc-pyrenees-ariegeoises.fr/wp-content/uploads/2026/08/"
    "2026_AP_ARIEGE_reglementation-survol-drones-espaces-nat.pdf"
)

# Codes of the procedures, in the order of the page.
ZICAD = "zicad"
PARK_CORE = "park_core"
PROTECTED = "protected"
SIA_ZONE = "sia_zone"
OPEN_FORBIDDEN = "open_forbidden"
AGGLOMERATION = "agglomeration"
MILITARY_NOTICE = "military_notice"
A3_DISTANCE = "a3_distance"
NIGHT = "night"
OPERATOR = "operator"
REGISTRATION = "registration"
SIGNALLING = "signalling"
ALPHATANGO = "alphatango"
NOT_OPEN = "not_open"
PUBLIC_FOREST = "public_forest"
PREFECTURE = "prefecture"
GATHERINGS = "gatherings"
PRIVATE_PROPERTY = "private_property"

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
#: Notice of a request to the ONF (days).
ONF_NOTICE_DAYS = 60
#: Declaration to the prefect of the flights in a populated area or an
#: agglomeration: the first day of the flights comes at least
#: PREFECT_NOTICE_WORKING_DAYS and at most PREFECT_NOTICE_MAX_WORKING_DAYS
#: working days after the declaration (Sundays and public holidays not
#: counted).
PREFECT_NOTICE_WORKING_DAYS = 10
PREFECT_NOTICE_MAX_WORKING_DAYS = 30
#: Notification to the armed forces in a military low flying area: drones
#: of more than MILITARY_MASS_G; from MILITARY_NOTICE_DAYS before the day
#: of the flight, at MILITARY_NOTICE_HOUR (Paris time), to that day at the
#: same hour; MILITARY_NOTICE_HOURS covered by one notification at most.
MILITARY_MASS_G = 900
MILITARY_NOTICE_DAYS = 2
MILITARY_NOTICE_HOUR = 4
MILITARY_NOTICE_HOURS = 12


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

    forests = found.get(verification.FOREST)
    for forest in forests.items if forests is not None else ():
        out.append(
            Procedure(
                PUBLIC_FOREST,
                checks.NOTE,
                {
                    "name": forest.get("name", ""),
                    "state": bool(forest.get("state")),
                    "days": ONF_NOTICE_DAYS,
                },
                SOURCES["onf"][1],
                "onf",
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
        # An agglomeration is "Vol interdit *" on the map too, but the open
        # category remains possible there under the conditions of its own
        # card: saying "outside the open category" as well contradicted it.
        forbidden = any(
            item.get("status") == checks.FORBIDDEN and not _is_agglomeration(item)
            for item in restrictions.items
        )
        if forbidden:
            out.append(
                Procedure(
                    OPEN_FORBIDDEN,
                    checks.FORBIDDEN,
                    {},
                    SOURCES["specific"][1],
                    "specific",
                )
            )
        if any(_is_agglomeration(item) for item in restrictions.items):
            out.append(
                Procedure(
                    AGGLOMERATION,
                    checks.LIMITED,
                    {
                        "days_min": PREFECT_NOTICE_WORKING_DAYS,
                        "days_max": PREFECT_NOTICE_MAX_WORKING_DAYS,
                    },
                    SOURCES["populated"][1],
                    "populated",
                )
            )

        military = _military_notice(
            restrictions.items,
            aircraft,
            forbidden=forbidden,
        )
        if military is not None:
            out.append(military)

    residential = found.get(verification.RESIDENTIAL)
    if residential is not None and residential.status == checks.LIMITED:
        mark = aircraft.class_mark if aircraft is not None else ""
        out.append(
            Procedure(
                A3_DISTANCE,
                checks.LIMITED,
                {
                    "distance_m": residential.facts.get("distance_m"),
                    "subcategory": _SUBCATEGORY.get(drone.rule_class(aircraft), ""),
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

    # Always: what no dataset holds.
    out.append(
        Procedure(
            PREFECTURE,
            checks.NOTE,
            {"departments": departments(report)},
            SOURCES["prefectures"][1],
            "prefectures",
        )
    )
    out.append(
        Procedure(GATHERINGS, checks.NOTE, {}, SOURCES["training"][1], "training")
    )
    out.append(
        Procedure(PRIVATE_PROPERTY, checks.NOTE, {}, SOURCES["private"][1], "private")
    )

    out.extend(_drone_procedures(aircraft))
    return out


def _is_agglomeration(item) -> bool:
    """The zone of the restriction map is there for an agglomeration."""
    return "agglom" in _text(item.get("remark")).lower()


def _military_notice(
    items, aircraft: drone.Drone | None, forbidden: bool = False
) -> Procedure | None:
    """The notification to the armed forces, when a restriction of the map
    asks for it (its remark) and the drone is heavier than
    :data:`MILITARY_MASS_G` or not known.

    The map is one layer of polygons, each with one limit and one remark: a
    place forbidden for another reason (aerodrome, sensitive site, low
    altitude network) may also lie in a military low flying area, so this
    procedure and :data:`OPEN_FORBIDDEN` can both be listed. ``forbidden``
    (the flight is prohibited here, or over a part of the area) makes the
    page say that the notification does not lift the prohibition.
    """
    if not any(
        "notification préalable" in _text(item.get("remark")).lower() for item in items
    ):
        return None
    mass = aircraft.mass_g if aircraft is not None else None
    if mass is not None and mass <= MILITARY_MASS_G:
        return None
    return Procedure(
        MILITARY_NOTICE,
        checks.LIMITED,
        {
            "mass_g": MILITARY_MASS_G,
            "days": MILITARY_NOTICE_DAYS,
            "hour": MILITARY_NOTICE_HOUR,
            "hours": MILITARY_NOTICE_HOURS,
            "forbidden": forbidden,
        },
        SOURCES["military"][1],
        "military",
    )


def department(insee: str) -> str:
    """Department of a commune code: 2 characters (2A, 2B for Corsica), 3
    for the overseas departments (97x)."""
    code = _text(insee).upper()
    return code[:3] if code.startswith("97") else code[:2]


def departments(report: verification.Report) -> list[str]:
    """Departments of the communes of the contacts (core/contacts.py) and
    of the public forests found, sorted, without repeats."""
    found = set()
    communes = getattr(report.contacts, "communes", ()) or ()
    for code, _name in communes:
        if code:
            found.add(department(code))
    forests = next(
        (r.finding for r in report.results if r.check == verification.FOREST), None
    )
    for forest in forests.items if forests is not None else ():
        if forest.get("department"):
            found.add(_text(forest["department"]))
    return sorted(found)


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
