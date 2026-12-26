# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What the checks find at a take-off point or over an area, check by
check.

Pure Python (no QGIS): core/verification.py asks the services (in a QGIS
task of gui/verification_page.py), keeps the objects at the point or
meeting the area, measures their distances, and hands their attributes
here.
Each function returns a :class:`Finding`: a status and the facts the page
turns into sentences (translated there, with the numbers).

The statuses never say that a flight is allowed. ``CLEAR`` only means
that nothing was found in the data asked, at the date of the data; the
regulations in force, and the responsibility for the flight, stay with
the remote pilot.

Statuses, from the most to the least serious:

* ``FORBIDDEN``: the data say so (flight forbidden, ZICAD);
* ``LIMITED``: a constraint applies (height limit, conditions, 150 m of
  the A3 subcategory not kept);
* ``NOTE``: something to read (protected area, sensitive site nearby,
  Centipède base far away);
* ``CLEAR``: nothing found;
* ``UNKNOWN``: the data could not be read (service down, no SIA data).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

FORBIDDEN = "forbidden"
LIMITED = "limited"
NOTE = "note"
CLEAR = "clear"
UNKNOWN = "unknown"

#: Statuses from the most to the least serious (the worst of several).
SEVERITY = (FORBIDDEN, LIMITED, UNKNOWN, NOTE, CLEAR)

#: Horizontal distance to residential, commercial, industrial or
#: recreational areas in the A3 subcategory of the open category
#: (Regulation (EU) 2019/947, UAS.OPEN.040).
A3_DISTANCE_M = 150

#: Radius around the point in which residential areas are looked for: the
#: nearest one is given if it is closer.
RESIDENTIAL_SEARCH_M = 1000

#: Radius around the point in which sensitive sites and obstacles are
#: listed.
NEARBY_M = 500

#: A Centipède base farther than this gives a NOTE: the RTK precision drops
#: with the distance (about 1 cm per 10 km), the Centipède map shows 50 km.
CENTIPEDE_FAR_KM = 30

#: SIA restriction codes (ED-269 ``restriction``).
SIA_PROHIBITED = "PROHIBITED"
SIA_AUTHORISATION = "REQ_AUTHORISATION"
SIA_CONDITIONAL = "CONDITIONAL"
SIA_NO_RESTRICTION = "NO_RESTRICTION"

_HEIGHT = re.compile(r"(\d+)\s*m", re.IGNORECASE)

#: Reference altitude of an aerodrome, in the remark of a zone of the drone
#: restriction map ("Altitude de référence de la plateforme : 275 m",
#: checked on the WFS on 22 December 2026). The height limits of such a
#: zone are counted from that altitude, not from the ground (arrêté
#: « espace » of 3 December 2020, articles 7.1 and 8.1; DSAC guides of the
#: open category, annex 4, and of the specific category, § 18.1 b and
#: annex 4): over a ground 35 m above it, a limit of 60 m leaves 25 m above
#: the ground. The zones without it (the 50 m of a civil control zone,
#: the low flying areas of the military) count from the ground.
_REFERENCE = re.compile(
    r"altitude\s+de\s+r[ée]f[ée]rence[^:0-9]*:?\s*(-?\d+(?:[.,]\d+)?)\s*m\b",
    re.IGNORECASE,
)


def reference_altitude(remark: Any) -> float | None:
    """The reference altitude of the aerodrome written in the remark of a
    zone of the drone restriction map, in metres, or None."""
    match = _REFERENCE.search(_text(remark))
    return float(match.group(1).replace(",", ".")) if match else None


@dataclass(frozen=True)
class Finding:
    """The result of one check.

    :ivar status: one of :data:`SEVERITY`.
    :ivar items: the objects found, as plain dicts of the facts the page
        shows (names, limits, distances...), most serious first.
    :ivar facts: values about the whole check (a distance, a height...).
    """

    status: str
    items: tuple[dict[str, Any], ...] = ()
    facts: dict[str, Any] = field(default_factory=dict)


def worst(statuses: Iterable[str]) -> str:
    """The most serious of ``statuses`` (``CLEAR`` if there is none)."""
    found = set(statuses)
    for status in SEVERITY:
        if status in found:
            return status
    return CLEAR


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


# ----------------------------------------------------------------------
# Regulations
# ----------------------------------------------------------------------
def sia_zones(properties: Iterable[Mapping[str, Any]] | None) -> Finding:
    """UAS geographical zones of the SIA containing the point.

    :param properties: the properties of the volumes found (see
        core/sia.py, ``to_geojson``), or ``None`` when no SIA data were
        imported.
    """
    if properties is None:
        return Finding(UNKNOWN)
    status_of = {
        SIA_PROHIBITED: FORBIDDEN,
        SIA_AUTHORISATION: LIMITED,
        SIA_CONDITIONAL: LIMITED,
        SIA_NO_RESTRICTION: NOTE,
    }
    items, seen = [], set()
    for zone in properties:
        key = (_text(zone.get("identifier")), zone.get("volume"))
        if key in seen:
            continue
        seen.add(key)
        restriction = _text(zone.get("restriction")).upper()
        items.append(
            {
                "status": status_of.get(restriction, LIMITED),
                "name": _text(zone.get("name")) or _text(zone.get("identifier")),
                "restriction": restriction,
                "limits": _text(zone.get("limits")),
                "lower_m": zone.get("lower_m"),
                "upper_m": zone.get("upper_m"),
                "message": _text(zone.get("message")),
                "conditions": _text(zone.get("conditions")),
                "authority": _text(zone.get("authority")),
                "authority_site": _text(zone.get("authority_site")),
            }
        )
    items.sort(key=lambda item: SEVERITY.index(item["status"]))
    return Finding(worst(i["status"] for i in items), tuple(items))


def drone_restrictions(properties: Iterable[Mapping[str, Any]] | None) -> Finding:
    """Restrictions for the open category and model aircraft (Géoportail map:
    ``limite`` such as "Vol interdit *" or "Hauteur maximale de vol de 50 m *",
    ``remarque`` such as the reference altitude of the aerodrome, from which
    the height of such a zone is counted: :func:`reference_altitude`).

    Facts, when height limits are found:

    * ``max_height_m``: the lowest height written on the map, whatever it
      is counted from (the sentence of the page);
    * ``ground_height_m``: the lowest of the heights counted from the
      ground (zones without a reference altitude);
    * ``ceiling_m``: the lowest altitude the drone may reach in a zone of
      an aerodrome (its reference altitude plus its height), with
      ``ceiling_height_m`` and ``ceiling_reference_m`` of that zone. Over a
      ground higher than the aerodrome, it leaves less than the height
      written above the ground.
    """
    if properties is None:
        return Finding(UNKNOWN)
    items, heights = [], []
    for zone in properties:
        limit = _text(zone.get("limite"))
        remark = _text(zone.get("remarque"))
        height = None
        if "interdit" in limit.lower():
            status = FORBIDDEN
        else:
            status = LIMITED
            match = _HEIGHT.search(limit)
            if match:
                height = int(match.group(1))
                heights.append(height)
        items.append(
            {
                "status": status,
                "limit": limit,
                "remark": remark,
                "height_m": height,
                "reference_m": reference_altitude(remark),
            }
        )
    items.sort(key=lambda item: (SEVERITY.index(item["status"]), item["height_m"] or 0))
    facts: dict[str, Any] = {}
    if heights:
        facts["max_height_m"] = min(heights)
    ground = [
        i["height_m"]
        for i in items
        if i["height_m"] is not None and i["reference_m"] is None
    ]
    if ground:
        facts["ground_height_m"] = min(ground)
    ceilings = [
        (i["reference_m"] + i["height_m"], i)
        for i in items
        if i["height_m"] is not None and i["reference_m"] is not None
    ]
    if ceilings:
        altitude, zone = min(ceilings, key=lambda pair: pair[0])
        facts["ceiling_m"] = altitude
        facts["ceiling_height_m"] = zone["height_m"]
        facts["ceiling_reference_m"] = zone["reference_m"]
    return Finding(worst(i["status"] for i in items), tuple(items), facts)


def zicad(properties: Iterable[Mapping[str, Any]] | None) -> Finding:
    """ZICAD containing the point: aerial capture of data forbidden there
    without a derogation."""
    if properties is None:
        return Finding(UNKNOWN)
    items = tuple(
        {
            "status": FORBIDDEN,
            "site": _text(zone.get("site")),
            "commune": _text(zone.get("comm")),
            "ministry": _text(zone.get("ministere")),
            "since": _text(zone.get("dateeffet")),
            "area": _text(zone.get("area")),
        }
        for zone in properties
    )
    return Finding(FORBIDDEN if items else CLEAR, items)


def protected_areas(found: Mapping[str, Iterable[Mapping[str, Any]] | None]) -> Finding:
    """Protected areas containing the point, by kind (``pn``, ``rnn``,
    ``zps``, ``apb``...): each has its own rules, to read on its page.
    Attributes of the INPN schema, common to the PatriNat feature types:
    ``nom_site``, ``id_mnhn``, ``url_fiche``.

    A kind whose service did not answer (``None``) makes the check
    ``UNKNOWN`` if nothing else was found.
    """
    items, unknown = [], False
    for kind, areas in found.items():
        if areas is None:
            unknown = True
            continue
        for area in areas:
            items.append(
                {
                    "status": NOTE,
                    "kind": kind,
                    "name": _text(area.get("nom_site")) or _text(area.get("id_mnhn")),
                    "url": _text(area.get("url_fiche")),
                    "code": _text(area.get("id_mnhn")),
                }
            )
    if items:
        return Finding(NOTE, tuple(items))
    return Finding(UNKNOWN if unknown else CLEAR)


def public_forests(forests: Iterable[Mapping[str, Any]]) -> Finding:
    """Public forests (ONF) containing the point, or meeting the area:
    taking pictures there for broadcast or for a commercial use needs the
    written agreement of the ONF (core/procedures.py). Attributes of the
    ONF layer: ``llib_frt`` (name), ``iidtn_frt`` (code), ``cdom_frt``
    (``OUI`` for a forest of the State), ``cinse_dep`` (department).
    """
    items = [
        {
            "status": NOTE,
            "name": _text(forest.get("llib_frt")) or _text(forest.get("iidtn_frt")),
            "code": _text(forest.get("iidtn_frt")),
            "state": _text(forest.get("cdom_frt")).upper() == "OUI",
            "department": _text(forest.get("cinse_dep")),
        }
        for forest in forests
    ]
    # One line per forest (a forest may be cut in several objects): the
    # first object read gives it.
    unique: dict[str, dict] = {}
    for item in items:
        unique.setdefault(item["code"] or item["name"], item)
    return Finding(NOTE, tuple(unique.values())) if unique else Finding(CLEAR)


# ----------------------------------------------------------------------
# Distances
# ----------------------------------------------------------------------
def residential(distance_m: float | None, searched: bool = True) -> Finding:
    """Distance to the nearest residential area (BD TOPO).

    :param distance_m: the distance, ``None`` if none is within
        :data:`RESIDENTIAL_SEARCH_M`.
    :param searched: False if the service could not be read.
    """
    if not searched:
        return Finding(UNKNOWN)
    if distance_m is None:
        return Finding(CLEAR, facts={"beyond_m": RESIDENTIAL_SEARCH_M})
    status = LIMITED if distance_m < A3_DISTANCE_M else CLEAR
    return Finding(status, facts={"distance_m": round(distance_m)})


def nearby(
    objects: Iterable[Mapping[str, Any]] | None, count: int | None = None
) -> Finding:
    """Sensitive sites or obstacles within :data:`NEARBY_M`, nearest first.

    :param objects: dicts with ``label`` and ``distance_m`` (and anything
        else to show), or ``None`` if the service could not be read.
    :param count: how many were found, when only the nearest are given.
    """
    if objects is None:
        return Finding(UNKNOWN)
    items = sorted(
        ({**obj, "status": NOTE} for obj in objects),
        key=lambda item: item.get("distance_m") or 0,
    )
    return Finding(
        NOTE if items else CLEAR,
        tuple(items),
        {"count": max(count or 0, len(items))},
    )


# ----------------------------------------------------------------------
# Centipède
# ----------------------------------------------------------------------
def centipede(
    bases: Iterable[Mapping[str, Any]] | None,
    controls: Mapping[str, Mapping[str, Any]] | None = None,
) -> Finding:
    """The nearest active Centipède base.

    :param bases: dicts with the attributes of the bases (``mp``,
        ``ping``...) and ``distance_km``, or ``None`` if the service could
        not be read.
    :param controls: position control by mount point (``dif_planimetry``,
        ``dif_elev``, in metres), if read.
    """
    if bases is None:
        return Finding(UNKNOWN)
    active = sorted(
        (b for b in bases if _text(b.get("ping")).lower() == "active"),
        key=lambda b: b.get("distance_km", float("inf")),
    )
    if not active:
        return Finding(NOTE, facts={"none_active": True})
    base = active[0]
    mount_point = _text(base.get("mp"))
    item = {
        "status": CLEAR,
        "mount_point": mount_point,
        "distance_km": base["distance_km"],
    }
    control = (controls or {}).get(mount_point)
    if control:
        item["horizontal_gap_m"] = control.get("dif_planimetry")
        item["height_gap_m"] = control.get("dif_elev")
    status = NOTE if base["distance_km"] > CENTIPEDE_FAR_KM else CLEAR
    item["status"] = status
    return Finding(status, (item,))
