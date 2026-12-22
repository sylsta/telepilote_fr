# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What crosses the perimeter kept free of uninvolved persons around a
flight zone (core/exclusion.py): the roads and paths, the railways and the
buildings of the BD TOPO that meet it.

They are where uninvolved persons may come in, to be marked or closed
(tape, cones, barriers, people), and where occupying public space needs
the agreement of the commune (DSAC guide of the specific category,
§ 22.3). :func:`find` asks the Géoplateforme WFS for the three feature
types in the box of the outer edge of the perimeter (Web Mercator, as the
checks: core/verification.py), keeps the objects that meet its polygon,
and sums them up:

* **roads and paths** (``BDTOPO_V3:troncon_de_route``), in service, not
  in a tunnel, by name (the BAN name of the street, else its
  collaborative name, else its number such as D17) and nature, the paths
  (*Chemin*, *Sentier*…) apart;
* **railways** (``BDTOPO_V3:troncon_de_voie_ferree``), in service, not in
  a tunnel, by nature;
* **buildings** (``BDTOPO_V3:batiment``), in service, by their main use
  (*Résidentiel*, *Agricole*…), with the dwellings counted.

The result (:class:`Crossing`) is kept with the perimeter of the zone,
with its date: the BD TOPO is updated every quarter, and a site changes.
A feature type whose answer reached the maximum of objects is said
(``truncated``): some may be missing. Pure Python, unit tested.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from Telepilot_FR.core import verification

ROADS_TYPE = "BDTOPO_V3:troncon_de_route"
RAILWAYS_TYPE = "BDTOPO_V3:troncon_de_voie_ferree"
BUILDINGS_TYPE = "BDTOPO_V3:batiment"
TYPES = (ROADS_TYPE, RAILWAYS_TYPE, BUILDINGS_TYPE)

#: Natures of the BD TOPO road sections that are paths, not roads.
PATH_NATURES = ("Chemin", "Sentier", "Escalier", "Piste cyclable")

#: State of the objects kept.
IN_SERVICE = "En service"

#: Where the data come from (About window, PDF sheet).
SOURCE = "BD TOPO® (IGN), Géoplateforme WFS"


@dataclass
class Crossing:
    """What crosses a perimeter.

    :ivar roads: ``{"name", "number", "nature", "count"}`` of the roads,
        by name and nature (count: the sections met).
    :ivar paths: the same for the paths.
    :ivar railways: ``{"nature", "count"}``.
    :ivar buildings: number of buildings by main use.
    :ivar dwellings: dwellings counted in those buildings.
    :ivar truncated: feature types whose answer reached the maximum.
    :ivar errors: feature types that could not be read, with the error.
    :ivar date: when it was searched (ISO).
    """

    roads: list[dict[str, Any]] = field(default_factory=list)
    paths: list[dict[str, Any]] = field(default_factory=list)
    railways: list[dict[str, Any]] = field(default_factory=list)
    buildings: dict[str, int] = field(default_factory=dict)
    dwellings: int = 0
    truncated: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    date: str = ""

    @property
    def building_count(self) -> int:
        return sum(self.buildings.values())

    @property
    def empty(self) -> bool:
        return not (self.roads or self.paths or self.railways or self.buildings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "roads": [dict(r) for r in self.roads],
            "paths": [dict(p) for p in self.paths],
            "railways": [dict(r) for r in self.railways],
            "buildings": dict(self.buildings),
            "dwellings": self.dwellings,
            "truncated": list(self.truncated),
            "errors": list(self.errors),
            "date": self.date,
        }

    @classmethod
    def from_dict(cls, data: Any) -> Crossing | None:
        """Lenient reading: None for something that is not a crossing."""
        if not isinstance(data, dict):
            return None

        def rows(key: str) -> list[dict[str, Any]]:
            value = data.get(key)
            return (
                [dict(r) for r in value if isinstance(r, dict)]
                if isinstance(value, list)
                else []
            )

        buildings = data.get("buildings")
        return cls(
            roads=rows("roads"),
            paths=rows("paths"),
            railways=rows("railways"),
            buildings={
                str(k): int(v)
                for k, v in (buildings or {}).items()
                if isinstance(v, int) and not isinstance(v, bool)
            }
            if isinstance(buildings, dict)
            else {},
            dwellings=_int(data.get("dwellings")),
            truncated=[str(t) for t in data.get("truncated") or [] if t],
            errors=[str(e) for e in data.get("errors") or [] if e],
            date=str(data.get("date") or ""),
        )


def _int(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def bounds(outline: Iterable[tuple[float, float]]) -> tuple[float, float, float, float]:
    """``(xmin, ymin, xmax, ymax)`` of the vertices of ``outline``."""
    xs, ys = zip(*outline)
    return min(xs), min(ys), max(xs), max(ys)


def urls(outline) -> dict[str, str]:
    """The requests of the three feature types in the box of ``outline``
    (Web Mercator vertices, not closed)."""
    box = bounds(outline)
    return {kind: verification.wfs_box_url(kind, box) for kind in TYPES}


def _kept(properties: Mapping[str, Any], underground_too: bool = False) -> bool:
    """In service (or state not given), not fictive, not in a tunnel."""
    state = _text(properties.get("etat_de_l_objet"))
    if state and state != IN_SERVICE:
        return False
    if properties.get("fictif") in (True, "true", "1"):
        return False
    if underground_too:
        return True
    try:
        return int(properties.get("position_par_rapport_au_sol") or 0) >= 0
    except (TypeError, ValueError):
        return True


def road_name(properties: Mapping[str, Any]) -> str:
    """The name of a road section: its BAN name, its collaborative name,
    or the name of the named road it belongs to ("" if none)."""
    for key in (
        "nom_voie_ban_gauche",
        "nom_voie_ban_droite",
        "nom_collaboratif_gauche",
        "nom_collaboratif_droite",
        "cpx_toponyme_route_nommee",
    ):
        name = _text(properties.get(key))
        if name:
            return name
    return ""


def _grouped(rows: list[tuple[str, str, str]]) -> list[dict[str, Any]]:
    """``(name, number, nature)`` counted, the most frequent first."""
    counts: dict[tuple[str, str, str], int] = {}
    for row in rows:
        counts[row] = counts.get(row, 0) + 1
    found = [
        {"name": name, "number": number, "nature": nature, "count": count}
        for (name, number, nature), count in counts.items()
    ]
    found.sort(key=lambda r: (-r["count"], r["name"], r["number"], r["nature"]))
    return found


def summarise(found: Mapping[str, list[dict[str, Any]]], outline) -> Crossing:
    """The objects of each feature type (GeoJSON features, Web Mercator)
    that meet ``outline``, summed up."""
    roads, paths, railways = [], [], []
    buildings: dict[str, int] = {}
    dwellings = 0
    for feature in found.get(ROADS_TYPE, []):
        properties = feature.get("properties") or {}
        if not _kept(properties) or not verification.meets_outline(
            feature.get("geometry"), outline
        ):
            continue
        nature = _text(properties.get("nature"))
        row = (road_name(properties), _text(properties.get("cpx_numero")), nature)
        (paths if nature in PATH_NATURES else roads).append(row)
    for feature in found.get(RAILWAYS_TYPE, []):
        properties = feature.get("properties") or {}
        if _kept(properties) and verification.meets_outline(
            feature.get("geometry"), outline
        ):
            railways.append(
                (
                    _text(properties.get("cpx_toponyme")),
                    "",
                    _text(properties.get("nature")),
                )
            )
    for feature in found.get(BUILDINGS_TYPE, []):
        properties = feature.get("properties") or {}
        if not _kept(properties, underground_too=True) or not (
            verification.meets_outline(feature.get("geometry"), outline)
        ):
            continue
        use = _text(properties.get("usage_1")) or _text(properties.get("nature"))
        buildings[use] = buildings.get(use, 0) + 1
        dwellings += _int(properties.get("nombre_de_logements"))
    return Crossing(
        roads=_grouped(roads),
        paths=_grouped(paths),
        railways=[
            {"nature": r["nature"], "name": r["name"], "count": r["count"]}
            for r in _grouped(railways)
        ],
        buildings=dict(sorted(buildings.items(), key=lambda kv: (-kv[1], kv[0]))),
        dwellings=dwellings,
    )


def find(outline, fetch: Callable[[str], bytes]) -> Crossing:
    """Ask the WFS (``fetch(url) -> bytes``) and sum up what meets
    ``outline`` (Web Mercator vertices of the outer edge of the
    perimeter). A feature type that cannot be read is said in ``errors``;
    the others are kept."""
    found: dict[str, list[dict[str, Any]]] = {}
    truncated, errors = [], []
    for kind, url in urls(outline).items():
        try:
            features = verification.features(fetch(url))
        except (OSError, ValueError) as exc:
            errors.append(f"{kind}: {exc}")
            continue
        if len(features) >= verification.MAX_OBJECTS:
            truncated.append(kind)
        found[kind] = features
    result = summarise(found, outline)
    result.truncated = truncated
    result.errors = errors
    return result
