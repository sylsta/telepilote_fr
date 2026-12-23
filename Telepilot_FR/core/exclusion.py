# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The perimeter kept free of uninvolved persons around a flight zone.

From the category of the flights, the drone (class marking, mass, the
distance it still covers after a flight termination) and the height,
:func:`plan` gives the rings drawn around the outline of a flight zone
(its *flight geography*), from the inside out, each with its width, the
rule it comes from and its source:

====================  ==================================================
Category              Rings around the flight zone
====================  ==================================================
A1 (C0, C1)           none: no distance is set; never over gatherings
A2 (C2)               30 m from uninvolved persons, 5 m with the low
                      speed mode active (UAS.OPEN.030); with the 1:1
                      rule, at least the height (EASA)
A3                    150 m from residential, commercial, industrial or
                      recreational areas (UAS.OPEN.040): a distance to
                      keep, not an area to clear
STS-01 (C5)           intervention zone of 10 m, then the buffer of
                      table A of the DSAC guide (annex 5): by the maximum
                      height (30, 60, 90, 120 m) and the mass (up to
                      10 kg: 10, 15, 20, 25 m; more: 20, 30, 45, 60 m)
STS-02 (C6)           intervention zone of 10 m, then the most probable
                      distance covered after the flight termination,
                      given by the manufacturer (table B)
PDRA, authorisation   ground risk buffer at least the height of the
                      operational volume (1:1 principle of the SORA, DSAC
                      guide of 26 February 2026), the contingency volume
                      and the buffer being those of the authorisation
====================  ==================================================

An extra **margin** typed by the remote pilot (wind, failures, return to
home, latencies: DSAC guide of the specific category, § 22.3) is the last
ring. These are the regulatory minimums, **indicative**: they do not
replace the method of the operations manual (MANEX).

The plan is kept in the zone (core/zone.py ``exclusion``,
:meth:`Plan.to_dict`): the rings follow the outline when it changes. What
crosses the perimeter (roads, paths, railways, buildings of the BD TOPO,
core/crossing.py) is kept with it, with its date.

Pure Python, unit tested.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core.crossing import Crossing
from Telepilot_FR.core.drone import Drone

# Kinds of ring, from the inside out.
FLIGHT = "flight"  # the flight geography: the outline of the zone
INTERVENTION = "intervention"  # STS: the contingency, intervention procedures
BUFFER = "buffer"  # free of uninvolved persons
KEEP_AWAY = "keep_away"  # A3: no residential... area within it
MARGIN = "margin"  # typed by the remote pilot
KINDS = (FLIGHT, INTERVENTION, BUFFER, KEEP_AWAY, MARGIN)

# Rules a ring comes from.
RULE_ZONE = "zone"
RULE_A2 = "a2_30m"
RULE_A2_LOW_SPEED = "a2_low_speed"
RULE_ONE_TO_ONE = "one_to_one"
RULE_A3 = "a3_150m"
RULE_STS_INTERVENTION = "sts_intervention"
RULE_STS01 = "sts01_table_a"
RULE_STS02 = "sts02_termination"
RULE_SORA = "sora_one_to_one"
RULE_MARGIN = "margin"

# Scenarios of the plan.
OPEN_A1, OPEN_A2, OPEN_A3 = "A1", "A2", "A3"
STS01, STS02 = "STS-01", "STS-02"
SORA = "SORA"

#: Distances of the open category (Regulation (EU) 2019/947 as amended by
#: 2020/639, UAS.OPEN.030 and 040), in metres.
A2_DISTANCE_M = 30
A2_LOW_SPEED_M = 5
A3_DISTANCE_M = 150

#: Width of the intervention zone of the standard scenarios, at least
#: (DSAC guide of the specific category, annex 5).
INTERVENTION_M = 10

#: Table A of the DSAC guide (annex 5): buffer of STS-01 by the maximum
#: height above the ground, for a maximum take-off mass up to
#: STS01_MASS_LIMIT_G and above it.
STS01_TABLE = (
    (30, 10, 20),
    (60, 15, 30),
    (90, 20, 45),
    (120, 25, 60),
)
STS01_MASS_LIMIT_G = 10_000

#: Highest height of the standard scenarios and of the open category (m).
MAX_HEIGHT_M = 120

# Issues of a plan (what the page says next to the rings).
A1_NO_DISTANCE = "a1_no_distance"  # A1: nothing to draw
MASS_UNKNOWN = "mass_unknown"  # STS-01: the heavier column is used
HEIGHT_ABOVE = "height_above"  # above 120 m: not a standard scenario
NO_TERMINATION_DISTANCE = "no_termination_distance"  # STS-02 without it
CLASS_UNKNOWN = "class_unknown"  # STS: neither C5 nor C6, STS-01 assumed
SORA_OWN = "sora_own"  # PDRA: the authorisation decides

#: Where the rules were read (title, address), on 22 December 2026.
SOURCES = {
    "open": (
        "Règlement d'exécution (UE) 2019/947 modifié (règlement 2020/639), "
        "UAS.OPEN.030 et UAS.OPEN.040 ; AMC1 et GM1 UAS.OPEN.030(1)",
        "https://eur-lex.europa.eu/eli/reg_impl/2019/947/oj",
    ),
    "specific": (
        "Guide « Usages des aéronefs sans équipage à bord : Catégorie "
        "Spécifique » (DGAC / DSAC), édition 2 version 1.1 du 9 mars 2026, "
        "annexe 5 (zone contrôlée au sol) et § 22.3",
        "https://www.ecologie.gouv.fr/sites/default/files/documents/"
        "Guide_categorie_Specifique_0.pdf",
    ),
    "sora": (
        "Guide DSAC de mise en œuvre de la méthode SORA, édition 3 version 1 "
        "du 26 février 2026 (zone tampon de risque au sol, principe 1:1)",
        "https://www.ecologie.gouv.fr/sites/default/files/documents/Guide_SORA.pdf",
    ),
}


@dataclass(frozen=True)
class Ring:
    """One ring around the flight zone.

    :ivar kind: :data:`KINDS`.
    :ivar width_m: its width beyond the ring inside it (0 for the flight
        zone itself).
    :ivar rule: the rule it comes from (``RULE_*``).
    :ivar source: key of :data:`SOURCES` ("" for the zone or the margin).
    """

    kind: str
    width_m: float
    rule: str
    source: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "width_m": self.width_m,
            "rule": self.rule,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: Any) -> Ring | None:
        if not isinstance(data, dict) or data.get("kind") not in KINDS:
            return None
        width = _number(data.get("width_m"))
        if width is None or width < 0:
            return None
        return cls(
            data["kind"],
            width,
            str(data.get("rule") or ""),
            str(data.get("source") or ""),
        )


@dataclass
class Plan:
    """The rings of a flight zone and what they were computed from.

    :ivar category: category of the flights (core/flight.py CATEGORIES).
    :ivar scenario: :data:`OPEN_A1`... :data:`SORA`.
    :ivar height_m: the height the widths were computed for.
    :ivar drone_id: the drone of the inventory, and its name.
    :ivar low_speed: A2 with the low speed mode active.
    :ivar one_to_one: A2 with the 1:1 rule (at least the height).
    :ivar margin_m: the extra margin typed by the remote pilot.
    :ivar issues: what the page says next to the rings (``A1_NO_DISTANCE``...).
    :ivar date: when it was computed (ISO).
    :ivar crossing: what crosses the perimeter (core/crossing.py), or None
        when it was not searched for these rings.
    """

    category: str
    scenario: str
    height_m: float
    rings: list[Ring] = field(default_factory=list)
    drone_id: str = ""
    drone_name: str = ""
    low_speed: bool = False
    one_to_one: bool = False
    margin_m: float = 0.0
    issues: list[str] = field(default_factory=list)
    date: str = ""
    crossing: Crossing | None = None

    def total_m(self) -> float:
        """Distance from the edge of the flight zone to the outer edge."""
        return sum(ring.width_m for ring in self.rings)

    def outer_edges(self) -> list[tuple[Ring, float]]:
        """Each ring beyond the flight zone with the distance of its outer
        edge from the flight zone."""
        found, total = [], 0.0
        for ring in self.rings:
            if ring.kind == FLIGHT:
                continue
            total += ring.width_m
            found.append((ring, total))
        return found

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "scenario": self.scenario,
            "height_m": self.height_m,
            "drone_id": self.drone_id,
            "drone_name": self.drone_name,
            "low_speed": self.low_speed,
            "one_to_one": self.one_to_one,
            "margin_m": self.margin_m,
            "rings": [ring.to_dict() for ring in self.rings],
            "issues": list(self.issues),
            "date": self.date,
            **({"crossing": self.crossing.to_dict()} if self.crossing else {}),
        }

    @classmethod
    def from_dict(cls, data: Any) -> Plan | None:
        """Lenient reading: None for something that is not a plan."""
        if not isinstance(data, dict):
            return None
        height = _number(data.get("height_m"))
        rings = [Ring.from_dict(r) for r in data.get("rings") or []]
        rings = [r for r in rings if r is not None]
        if height is None or not rings:
            return None
        return cls(
            category=str(data.get("category") or ""),
            scenario=str(data.get("scenario") or ""),
            height_m=height,
            rings=rings,
            drone_id=str(data.get("drone_id") or ""),
            drone_name=str(data.get("drone_name") or ""),
            low_speed=bool(data.get("low_speed")),
            one_to_one=bool(data.get("one_to_one")),
            margin_m=_number(data.get("margin_m")) or 0.0,
            issues=[str(i) for i in data.get("issues") or [] if i],
            date=str(data.get("date") or ""),
            crossing=Crossing.from_dict(data.get("crossing")),
        )

    def same_rings(self, other: Plan | None) -> bool:
        """True if ``other`` draws the same rings (what crosses them is then
        the same)."""
        return other is not None and [(r.kind, r.width_m) for r in self.rings] == [
            (r.kind, r.width_m) for r in other.rings
        ]


#: Lambert-93, the projection of metropolitan France and Corsica, and the
#: box (west, south, east, north, degrees) where it is used.
LAMBERT93 = "EPSG:2154"
METROPOLE = (-5.5, 41.0, 10.0, 51.5)


def metric_crs(lon: float, lat: float) -> str:
    """A projection in metres for drawing the rings around a zone at
    ``(lon, lat)``: Lambert-93 in metropolitan France, the UTM zone of
    WGS 84 elsewhere (overseas). Distances are true to a few centimetres
    over a site of a few kilometres, which Web Mercator is not."""
    west, south, east, north = METROPOLE
    if west <= lon <= east and south <= lat <= north:
        return LAMBERT93
    zone = int((lon + 180) // 6) % 60 + 1
    return f"EPSG:{(32600 if lat >= 0 else 32700) + zone}"


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def scenario_of(category: str, drone: Drone | None) -> str:
    """The scenario of flights of ``category`` with ``drone``: A1, A2, A3,
    STS-01, STS-02 (by the class: C6 for STS-02, anything else STS-01),
    or SORA (PDRA, authorisation)."""
    if category in (OPEN_A1, OPEN_A2, OPEN_A3):
        return category
    if category == "STS":
        mark = drone.class_mark if drone is not None else ""
        return STS02 if deadlines.sts_scenario(mark) == STS02 else STS01
    return SORA


def sts01_buffer(height_m: float, mass_g: int | None) -> float:
    """The buffer of table A for ``height_m`` (the row at or above it; the
    last row above 120 m) and the mass (the heavier column when the mass
    is not known)."""
    heavy = mass_g is None or mass_g > STS01_MASS_LIMIT_G
    for top, light_m, heavy_m in STS01_TABLE:
        if height_m <= top:
            return float(heavy_m if heavy else light_m)
    top, light_m, heavy_m = STS01_TABLE[-1]
    return float(heavy_m if heavy else light_m)


def plan(
    category: str,
    drone: Drone | None,
    height_m: float,
    low_speed: bool = False,
    one_to_one: bool = False,
    margin_m: float = 0.0,
) -> Plan:
    """The rings around a flight zone for flights of ``category`` with
    ``drone`` up to ``height_m`` above the ground (see the module
    docstring)."""
    height = max(0.0, float(height_m or 0))
    scenario = scenario_of(category, drone)
    rings = [Ring(FLIGHT, 0.0, RULE_ZONE)]
    issues: list[str] = []
    mass = drone.mass_g if drone is not None else None
    if scenario == OPEN_A1:
        issues.append(A1_NO_DISTANCE)
    elif scenario == OPEN_A2:
        width = float(A2_LOW_SPEED_M if low_speed else A2_DISTANCE_M)
        rule = RULE_A2_LOW_SPEED if low_speed else RULE_A2
        if one_to_one and height > width:
            width, rule = height, RULE_ONE_TO_ONE
        rings.append(Ring(BUFFER, width, rule, "open"))
    elif scenario == OPEN_A3:
        rings.append(Ring(KEEP_AWAY, float(A3_DISTANCE_M), RULE_A3, "open"))
    elif scenario in (STS01, STS02):
        rings.append(
            Ring(INTERVENTION, float(INTERVENTION_M), RULE_STS_INTERVENTION, "specific")
        )
        if height > MAX_HEIGHT_M:
            issues.append(HEIGHT_ABOVE)
        if scenario == STS02:
            distance = drone.fts_distance_m if drone is not None else None
            if distance:
                rings.append(Ring(BUFFER, float(distance), RULE_STS02, "specific"))
            else:
                issues.append(NO_TERMINATION_DISTANCE)
        else:
            if drone is None or deadlines.sts_scenario(drone.class_mark) != STS01:
                issues.append(CLASS_UNKNOWN)
            if mass is None:
                issues.append(MASS_UNKNOWN)
            rings.append(
                Ring(BUFFER, sts01_buffer(height, mass), RULE_STS01, "specific")
            )
    else:
        issues.append(SORA_OWN)
        if height > 0:
            rings.append(Ring(BUFFER, height, RULE_SORA, "sora"))
    margin = max(0.0, float(margin_m or 0))
    if margin:
        rings.append(Ring(MARGIN, margin, RULE_MARGIN))
    return Plan(
        category=category,
        scenario=scenario,
        height_m=height,
        rings=rings,
        drone_id=drone.id if drone is not None else "",
        drone_name=drone.name if drone is not None else "",
        low_speed=low_speed and scenario == OPEN_A2,
        one_to_one=one_to_one and scenario == OPEN_A2,
        margin_m=margin,
        issues=issues,
    )
