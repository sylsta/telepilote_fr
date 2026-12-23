# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Flight zones: the sites where the team flies, kept in the libraries.

A flight zone is a site used again and again (a field, a structure
inspected regularly, a training ground): its outline, its take-off
points, its height limit, the procedures it needs and where they stand,
the last checks made there. It is kept like a drone card (core/drone.py):
one small JSON file in the ``zones`` sub-folder of a library, personal or
of a team, with the protections of the item stores (core/item_store.py).
The flights of the log point at their zone (core/flight.py ``zone_id``).

File format (``format`` = ``telepilote-zone``, ``format_version`` = 1)::

    {
      "format": "telepilote-zone",
      "format_version": 1,
      "id": "5d1e…",
      "name": "Vignes du Pic Saint-Loup",
      "description": "",
      "outline": [[3.80, 43.77], [3.82, 43.77], [3.81, 43.79]],
                                  polygon, WGS 84 (lon, lat), not closed;
                                  [] for a zone made of take-off points
      "takeoffs": [{"name": "Chemin", "lon": 3.81, "lat": 43.775}],
      "max_height_m": 120,
      "category": "A3",           planned (core/flight.py CATEGORIES)
      "origin": "drawn",          drawn, flypath, layer, ""
      "planned": {"from": "2027-03-10", "to": "2027-03-12"},
                                  days of the next flights ("" unknown;
                                  "to" empty for one day); the deadlines
                                  of the procedures follow from them
                                  (core/zone_plan.py)
      "procedures": [
        {"code": "public_forest", "label": "Forêt domaniale de …",
         "status": "requested", "requested": "2026-11-02",
         "obtained": "", "valid_until": "", "reference": "", "note": ""}
      ],
      "last_checks": {"date": "…", "status": "limited", "sheet": "…"},
      "exclusion": {"category": "STS", "scenario": "STS-01",
                    "height_m": 60, "rings": [{"kind": "intervention",
                    "width_m": 10, "rule": "…", "source": "specific"}, …],
                    …},           the perimeter kept free of uninvolved
                                  persons around the outline
                                  (core/exclusion.py Plan), only written
                                  when there is one
      "notes": "",
      "copy_of": "5d1e…",         the zone it was copied from, for another
                                  library (core/links.py), if any
      "created": "…", "modified": "…", "modified_by": "…"
    }

Keys this version does not know are kept (``extra``) and written back
(``planned``, ``exclusion`` and ``copy_of`` were added without changing the
version: an older version keeps them).

:meth:`FlightZone.area` gives the zone to the checks
(core/verification.py): its polygon, or its first take-off point when it
has no outline.

Pure Python, unit tested.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from Telepilot_FR.core import exclusion as exclusion_rules
from Telepilot_FR.core import verification
from Telepilot_FR.core.item import (
    ItemFormatError,
    new_id,
    now_iso,
    stable_id,
    valid_id,
)
from Telepilot_FR.core.item_store import ItemStore

FORMAT_ID = "telepilote-zone"
FORMAT_VERSION = 1
ID_NAMESPACE = "telepilote-zone"

#: Default height limit of a zone (open category), in metres.
DEFAULT_MAX_HEIGHT_M = 120

#: Where the outline comes from.
ORIGIN_DRAWN, ORIGIN_FLYPATH, ORIGIN_LAYER = "drawn", "flypath", "layer"

#: Where a procedure stands.
TODO, REQUESTED, OBTAINED, NOT_NEEDED = "todo", "requested", "obtained", "not_needed"
STATUSES = (TODO, REQUESTED, OBTAINED, NOT_NEEDED)

_KNOWN_KEYS = {
    "format",
    "format_version",
    "id",
    "name",
    "description",
    "outline",
    "takeoffs",
    "max_height_m",
    "category",
    "origin",
    "planned",
    "procedures",
    "last_checks",
    "exclusion",
    "copy_of",
    "notes",
    "created",
    "modified",
    "modified_by",
}


class ZoneFormatError(ItemFormatError):
    """Raised when a dictionary (or a file) is not a valid flight zone."""


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _iso_day(value: Any) -> str:
    """A ``YYYY-MM-DD`` date, or "" for anything else."""
    text = _text(value)[:10]
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return ""


def _float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass
class Takeoff:
    """A take-off point of a zone (WGS 84 degrees)."""

    lon: float
    lat: float
    name: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "lon": self.lon, "lat": self.lat}

    @classmethod
    def from_dict(cls, data: Any) -> Takeoff | None:
        if not isinstance(data, dict):
            return None
        lon, lat = _float(data.get("lon")), _float(data.get("lat"))
        if lon is None or lat is None:
            return None
        return cls(lon, lat, _text(data.get("name")))


@dataclass
class ProcedureState:
    """Where a procedure of the zone stands (dates: ISO ``YYYY-MM-DD``).

    :ivar code: a code of core/procedures.py (``zicad``, ``park_core``,
        ``public_forest``...), or ``other`` for one typed by hand.
    :ivar label: what it is about (the site, the forest...).
    :ivar valid_until: end of validity of an authorisation, if any.

    When it must be asked, from the days planned for the flights of the
    zone, is computed by core/zone_plan.py.
    """

    code: str
    label: str = ""
    status: str = TODO
    requested: str = ""
    obtained: str = ""
    valid_until: str = ""
    reference: str = ""
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "label": self.label,
            "status": self.status,
            "requested": self.requested,
            "obtained": self.obtained,
            "valid_until": self.valid_until,
            "reference": self.reference,
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, data: Any) -> ProcedureState | None:
        if not isinstance(data, dict) or not _text(data.get("code")):
            return None
        status = _text(data.get("status"))
        return cls(
            code=_text(data.get("code")),
            label=_text(data.get("label")),
            status=status if status in STATUSES else TODO,
            requested=_text(data.get("requested")),
            obtained=_text(data.get("obtained")),
            valid_until=_text(data.get("valid_until")),
            reference=_text(data.get("reference")),
            note=_text(data.get("note")),
        )


@dataclass
class FlightZone:
    """A flight zone (see the module docstring)."""

    #: Kind of item, used in user messages.
    KIND = "zone"

    name: str
    description: str = ""
    outline: list[tuple[float, float]] = field(default_factory=list)
    takeoffs: list[Takeoff] = field(default_factory=list)
    max_height_m: float | None = DEFAULT_MAX_HEIGHT_M
    category: str = ""
    origin: str = ""
    #: First and last day of the next flights (ISO dates, "" unknown; the
    #: last empty for one day).
    planned_from: str = ""
    planned_to: str = ""
    procedures: list[ProcedureState] = field(default_factory=list)
    last_checks: dict[str, Any] = field(default_factory=dict)
    #: The perimeter kept free of uninvolved persons (core/exclusion.py),
    #: or None.
    exclusion: exclusion_rules.Plan | None = None
    notes: str = ""
    #: The first zone this one was copied from, for another library
    #: (core/links.py); "" if it is not such a copy.
    copy_of: str = ""
    id: str = field(default_factory=new_id)
    created: str = field(default_factory=now_iso)
    modified: str = field(default_factory=now_iso)
    modified_by: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None
    source_hash: str = ""

    # ------------------------------------------------------------------
    # Geometry
    # ------------------------------------------------------------------
    @property
    def has_outline(self) -> bool:
        return len({tuple(v) for v in self.outline}) >= 3

    def area(self) -> verification.Area | None:
        """The zone for the checks: its polygon, or its first take-off
        point; None if it has neither."""
        if self.has_outline:
            return verification.Area.polygon(self.outline)
        if self.takeoffs:
            return verification.Area.point(self.takeoffs[0].lon, self.takeoffs[0].lat)
        return None

    def takeoff(self) -> tuple[float, float] | None:
        """The take-off point of the zone: its first one, or the centre of
        its outline."""
        if self.takeoffs:
            return self.takeoffs[0].lon, self.takeoffs[0].lat
        area = self.area()
        return area.centre() if area is not None else None

    def bounds(self) -> tuple[float, float, float, float] | None:
        """``(west, south, east, north)`` of the outline and take-off points."""
        points = list(self.outline) + [(t.lon, t.lat) for t in self.takeoffs]
        if not points:
            return None
        lons, lats = zip(*points)
        return min(lons), min(lats), max(lons), max(lats)

    def area_ha(self) -> float | None:
        """Surface of the outline in hectares (None without outline): the
        shoelace formula in Web Mercator, scaled to the ground by the
        cosine of the latitude (exact enough for a site of a few km)."""
        area = self.area()
        if area is None or not area.is_polygon:
            return None
        ring = area.outline
        twice = sum(
            x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1])
        )
        scale = verification.ground_scale(area.centre()[1])
        return abs(twice) / 2 * scale * scale / 10_000

    def perimeter_m(self) -> float | None:
        """Length of the outline in metres on the ground (None without
        outline)."""
        area = self.area()
        if area is None or not area.is_polygon:
            return None
        ring = area.outline
        scale = verification.ground_scale(area.centre()[1])
        return (
            sum(
                ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
                for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1])
            )
            * scale
        )

    # ------------------------------------------------------------------
    # Procedures
    # ------------------------------------------------------------------
    def procedure(self, code: str, label: str = "") -> ProcedureState | None:
        return next(
            (p for p in self.procedures if p.code == code and p.label == label), None
        )

    def clear_exclusion(self) -> None:
        """Remove the perimeter kept free of uninvolved persons (and one
        this version could not read)."""
        self.exclusion = None
        self.extra.pop("exclusion", None)

    def add_procedure(self, code: str, label: str = "") -> ProcedureState:
        """The procedure ``code`` for ``label``, added (to do) if absent."""
        found = self.procedure(code, label)
        if found is None:
            found = ProcedureState(code, label)
            self.procedures.append(found)
        return found

    # ------------------------------------------------------------------
    # Item
    # ------------------------------------------------------------------
    def touch(self, modified_by: str | None = None) -> None:
        self.modified = now_iso()
        if modified_by is not None:
            self.modified_by = modified_by

    def copy(self) -> FlightZone:
        return copy.deepcopy(self)

    def redraw(self, outline) -> None:
        """Another outline: what was found over the former one (the checks of
        the area, what crosses the third-party exclusion) is forgotten, unless
        it is the same to about a centimetre."""
        outline = [(float(lon), float(lat)) for lon, lat in outline]
        same = len(outline) == len(self.outline) and all(
            abs(a[0] - b[0]) < 1e-7 and abs(a[1] - b[1]) < 1e-7
            for a, b in zip(outline, self.outline)
        )
        self.outline = outline
        if same:
            return
        if self.last_checks.get("kind") != "point":
            self.last_checks = {}
        if self.exclusion is not None:
            self.exclusion.crossing = None

    def as_new(self) -> FlightZone:
        clone = self.copy()
        clone.id = new_id()
        clone.copy_of = ""
        clone.created = clone.modified = now_iso()
        clone.path = None
        clone.source_hash = ""
        return clone

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = dict(self.extra)
        data.update(
            {
                "format": FORMAT_ID,
                "format_version": FORMAT_VERSION,
                "id": self.id,
                "name": self.name,
                "description": self.description,
                "outline": [[lon, lat] for lon, lat in self.outline],
                "takeoffs": [t.to_dict() for t in self.takeoffs],
                "max_height_m": self.max_height_m,
                "category": self.category,
                "origin": self.origin,
                "planned": {"from": self.planned_from, "to": self.planned_to},
                "procedures": [p.to_dict() for p in self.procedures],
                "last_checks": dict(self.last_checks),
                "notes": self.notes,
                "created": self.created,
                "modified": self.modified,
                "modified_by": self.modified_by,
            }
        )
        if self.exclusion is not None:
            data["exclusion"] = self.exclusion.to_dict()
        if self.copy_of:
            data["copy_of"] = self.copy_of
        return data

    @classmethod
    def from_dict(cls, data: Any, path: Path | None = None) -> FlightZone:
        """Build a zone from a dictionary read from JSON, validating it.

        Vertices, take-off points or procedures that do not fit are left
        out.

        :raises ZoneFormatError: not a zone this version can read.
        """
        where = f" ({path.name})" if path else ""
        if not isinstance(data, dict):
            raise ZoneFormatError(f"Not a JSON object{where}")
        if data.get("format") != FORMAT_ID:
            raise ZoneFormatError(f"Not a Télépilote FR flight zone{where}")
        version = data.get("format_version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise ZoneFormatError(f"Invalid format version{where}")
        if version > FORMAT_VERSION:
            raise ZoneFormatError(
                f"Zone written by a newer Télépilote FR (format {version}, "
                f"this version reads up to {FORMAT_VERSION}){where}"
            )
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ZoneFormatError(f"Zone without a name{where}")
        item_id = data.get("id")
        if not valid_id(item_id):
            item_id = stable_id(path.name, ID_NAMESPACE) if path else new_id()
        outline = []
        for vertex in data.get("outline") or []:
            if isinstance(vertex, (list, tuple)) and len(vertex) >= 2:
                lon, lat = _float(vertex[0]), _float(vertex[1])
                if lon is not None and lat is not None:
                    outline.append((lon, lat))
        takeoffs = [Takeoff.from_dict(t) for t in data.get("takeoffs") or []]
        procedures = [ProcedureState.from_dict(p) for p in data.get("procedures") or []]
        last = data.get("last_checks")
        height = data.get("max_height_m")
        planned = data.get("planned") if isinstance(data.get("planned"), dict) else {}
        extra = {k: v for k, v in data.items() if k not in _KNOWN_KEYS}
        plan = exclusion_rules.Plan.from_dict(data.get("exclusion"))
        if plan is None and data.get("exclusion") is not None:
            # Not readable here (a newer version?): kept as it is.
            extra["exclusion"] = data["exclusion"]
        return cls(
            name=name.strip(),
            description=_text(data.get("description")),
            outline=outline,
            takeoffs=[t for t in takeoffs if t is not None],
            max_height_m=_float(height) if height is not None else None,
            category=_text(data.get("category")),
            origin=_text(data.get("origin")),
            planned_from=_iso_day(planned.get("from")),
            planned_to=_iso_day(planned.get("to")),
            procedures=[p for p in procedures if p is not None],
            last_checks=dict(last) if isinstance(last, dict) else {},
            exclusion=plan,
            notes=_text(data.get("notes")),
            copy_of=(
                _text(data.get("copy_of"))
                if valid_id(_text(data.get("copy_of")))
                else ""
            ),
            id=item_id,
            created=_text(data.get("created")) or now_iso(),
            modified=_text(data.get("modified"))
            or _text(data.get("created"))
            or now_iso(),
            modified_by=_text(data.get("modified_by")),
            extra=extra,
            path=path,
        )


class ZoneStore(ItemStore):
    """Access to the flight zones of one folder."""

    def __init__(self, directory: Path):
        super().__init__(directory, FlightZone, slug_fallback="zone")
