# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The drone model: one aircraft of the team's inventory.

The inventory describes the team's real aircraft with what a remote pilot
needs in France: the usual name, the manufacturer and model, the class
marking, the maximum take-off mass, the serial number, the operator
registration number, the AlphaTango registration of the aircraft and its
electronic signalling device. A team shares this list through a team
library; other plugins can link their own data to a drone by its
identifier (see :mod:`Telepilot_FR.api`).

Identifiers used in France (December 2026)
------------------------------------------
* **operator registration number** (*numéro d'exploitant UAS*): given by
  the AlphaTango portal when the operator (a person or an organisation)
  registers, as ``FRA`` followed by 13 characters. It is written on every
  aircraft of that operator; with the three private characters given
  with it, it is also entered in the drone for the direct remote
  identification;
* **registration of the aircraft** (*numéro d'enregistrement*): given by
  AlphaTango to a drone of 800 g or more, or fitted with an electronic
  signalling device, as ``UAS-FR-`` followed by digits, and written on it;
* **electronic signalling device** (*dispositif de signalement
  électronique*): the French signal required from 800 g, built into the
  drone or added as a beacon, declared on AlphaTango with its identifier;
* **class marking** C0 to C6 (EU regulation 2019/945): C0 to C4 for the
  open category, C5 and C6 for the standard scenarios of the specific
  category. Drones bought before 2024 or built privately have none.

These rules are summarised by :func:`reminders`, as *indicative*
reminders: the regulations change and only the official texts count.

JSON layout of a drone file (format version 1)
----------------------------------------------
.. code-block:: json

    {
      "format": "telepilote-drone",
      "format_version": 1,
      "id": "0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e",
      "name": "Mavic 3E n°2",
      "manufacturer": "DJI",
      "model": "Mavic 3 Enterprise",
      "class_mark": "C2",
      "mass_g": 915,
      "serial": "1581F5FHD23...",
      "operator_number": "FRAabcdef1234567",
      "registration": "UAS-FR-123456",
      "signalling": "builtin",
      "signalling_id": "1581F5FHD23...",
      "notes": "Lab drone, kept in cabinet B",
      "deadlines": [{"kind": "insurance", "until": "2027-06-30", "number": "",
                     "obtained": "", "note": "Contract 1234"}],
      "fts_distance_m": 35,
      "created": "2026-12-10T18:20:00+00:00",
      "modified": "2026-12-10T18:20:00+00:00",
      "modified_by": "Sylvain"
    }

Empty texts are written as ``""`` and an unknown mass as ``null``.
``deadlines`` (insurance, AlphaTango registration, maintenance… with their
ends of validity, see :mod:`Telepilot_FR.core.deadline`) is only written
when the drone has some. ``fts_distance_m``, the most probable distance
the drone still covers after its flight termination is activated, given
by the manufacturer of a C6 drone (the buffer of the STS-02, see
:mod:`Telepilot_FR.core.exclusion`), is only written when it is known.
``serial``, ``operator_number``, ``registration`` and ``signalling_id``
identify an aircraft or its operator: they are :data:`SENSITIVE_KEYS`,
removed by :func:`public_dict` when a drone is exported for people
outside the team.

Compatibility rules: unknown keys are kept when the file is rewritten (a
file written by a newer version, or by another plugin adding its own keys,
is not stripped); a file of a newer format version is refused with an
explicit message rather than half read; a field holding an unexpected
value (a class marking that does not exist, a negative mass) is read as
"not set" and its original value kept in :attr:`Drone.extra`, so that
nothing typed by hand is lost.

Pure Python, unit tested.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from Telepilot_FR.core.deadline import Deadline
from Telepilot_FR.core.deadline import read_list as read_deadlines
from Telepilot_FR.core.item import (
    ItemFormatError,
    new_id,
    now_iso,
    stable_id,
    valid_id,
)

FORMAT_ID = "telepilote-drone"
FORMAT_VERSION = 1

#: Namespace of the identifiers derived from file names (see stable_id).
ID_NAMESPACE = "telepilote-drone"

#: Class markings (EU regulation 2019/945), in order, and the value of a
#: drone without class marking (bought before 2024, or privately built).
CLASS_MARKS = ("C0", "C1", "C2", "C3", "C4", "C5", "C6")
NO_CLASS = "none"

#: Electronic signalling device: built into the drone, added beacon, or
#: declared absent. "" means "not filled in".
SIGNALLING_BUILTIN = "builtin"
SIGNALLING_MODULE = "module"
SIGNALLING_NONE = "none"
SIGNALLING_VALUES = (SIGNALLING_BUILTIN, SIGNALLING_MODULE, SIGNALLING_NONE)

#: Highest mass accepted, in grams. Drones of 25 kg and more are outside the
#: open category and registered differently (immatriculation); the limit
#: only rejects typing mistakes.
MAX_MASS_G = 1_000_000

#: Keys that identify an aircraft or its operator.
SENSITIVE_KEYS = ("serial", "operator_number", "registration", "signalling_id")

#: Text fields, in the order of the edit dialog (used for comparisons).
TEXT_FIELDS = (
    "name",
    "manufacturer",
    "model",
    "serial",
    "operator_number",
    "registration",
    "signalling_id",
    "notes",
)

_KNOWN_KEYS = {
    "format",
    "format_version",
    "id",
    "name",
    "manufacturer",
    "model",
    "class_mark",
    "mass_g",
    "serial",
    "operator_number",
    "registration",
    "signalling",
    "signalling_id",
    "notes",
    "deadlines",
    "fts_distance_m",
    "copy_of",
    "plugins",
    "created",
    "modified",
    "modified_by",
}

#: Fields whose unreadable original value is kept in Drone.extra.
_KEPT_WHEN_UNSET = ("class_mark", "mass_g", "signalling")

#: Operator registration number: FRA and 13 characters, optionally followed
#: by the three private characters (``-xxx``) given with it.
OPERATOR_PATTERN = re.compile(r"FRA[0-9A-Z]{13}(-[0-9A-Z]{3})?", re.IGNORECASE)

#: AlphaTango registration of an aircraft: UAS-FR- followed by digits.
REGISTRATION_PATTERN = re.compile(r"UAS-FR-[0-9]+", re.IGNORECASE)

#: Upper mass limit of each class marking, in grams (the mass must be
#: *below* it). C5 and C6 are C3 drones adapted to the standard scenarios.
CLASS_MAX_MASS_G = {
    "C0": 250,
    "C1": 900,
    "C2": 4000,
    "C3": 25000,
    "C4": 25000,
    "C5": 25000,
    "C6": 25000,
}

#: Mass from which France requires the registration of the aircraft and
#: an electronic signalling device, in grams.
FRENCH_THRESHOLD_G = 800

#: Mass from which an operator registration number is always required, in
#: grams (below, it also is as soon as the drone carries a camera).
OPERATOR_THRESHOLD_G = 250


class DroneFormatError(ItemFormatError):
    """Raised when a dictionary (or a file) is not a valid drone."""


@dataclass
class Drone:
    """One aircraft of the inventory (see the module docstring)."""

    #: Kind of item, used in user messages.
    KIND = "drone"

    name: str
    manufacturer: str = ""
    model: str = ""
    class_mark: str = ""
    mass_g: int | None = None
    serial: str = ""
    operator_number: str = ""
    registration: str = ""
    signalling: str = ""
    signalling_id: str = ""
    notes: str = ""
    #: Dated papers of the aircraft (core/deadline.py DRONE_KINDS).
    deadlines: list[Deadline] = field(default_factory=list)
    #: Most probable distance covered after the flight termination, given
    #: by the manufacturer (C6 drones, STS-02), in metres; None unknown.
    fts_distance_m: float | None = None
    #: The first card this one was copied from, for another library
    #: (core/links.py); "" if it is not such a copy.
    copy_of: str = ""
    #: What other plugins keep with this drone (api ``save_drone_data``), by
    #: key: the name FlyPath gives to its model…
    plugins: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=new_id)
    created: str = field(default_factory=now_iso)
    modified: str = field(default_factory=now_iso)
    modified_by: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    path: Path | None = None
    source_hash: str = ""

    @property
    def full_model(self) -> str:
        """Manufacturer and model, as shown in the lists ("DJI Mavic 3E")."""
        if self.manufacturer and self.model.casefold().startswith(
            self.manufacturer.casefold()
        ):
            return self.model  # the model already starts with the brand
        return " ".join(part for part in (self.manufacturer, self.model) if part)

    def touch(self, modified_by: str | None = None) -> None:
        """Update the modification time (and author) before re-saving."""
        self.modified = now_iso()
        if modified_by is not None:
            self.modified_by = modified_by

    def copy(self) -> Drone:
        """Deep copy."""
        return copy.deepcopy(self)

    def as_new(self) -> Drone:
        """Copy that is a *different* card: new id, dates, no file yet.

        Every field is kept: copying a card to another library describes
        the same aircraft (core/links.py ``library_copy``, which remembers
        this card). :meth:`another_aircraft` is for a second drone of the
        same model.
        """
        clone = self.copy()
        clone.id = new_id()
        clone.copy_of = ""
        clone.created = clone.modified = now_iso()
        clone.path = None
        clone.source_hash = ""
        return clone

    def another_aircraft(self) -> Drone:
        """New card for another drone of the same model (duplicate action).

        Another aircraft has its own serial number, registration and
        signalling device: they are left empty. The manufacturer, model,
        class, mass and operator number are kept, as for a second drone of
        the same fleet.
        """
        clone = self.as_new()
        clone.serial = clone.registration = clone.signalling_id = ""
        return clone

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-ready dictionary (see the module docstring)."""
        data: dict[str, Any] = dict(self.extra)
        data.update(
            {
                "format": FORMAT_ID,
                "format_version": FORMAT_VERSION,
                "id": self.id,
                "name": self.name,
                "manufacturer": self.manufacturer,
                "model": self.model,
                "class_mark": self.class_mark,
                "mass_g": self.mass_g,
                "serial": self.serial,
                "operator_number": self.operator_number,
                "registration": self.registration,
                "signalling": self.signalling,
                "signalling_id": self.signalling_id,
                "notes": self.notes,
                "created": self.created,
                "modified": self.modified,
                "modified_by": self.modified_by,
            }
        )
        if self.deadlines:
            data["deadlines"] = [d.to_dict() for d in self.deadlines]
        if self.fts_distance_m:
            data["fts_distance_m"] = self.fts_distance_m
        if self.copy_of:
            data["copy_of"] = self.copy_of
        if self.plugins:
            data["plugins"] = copy.deepcopy(self.plugins)
        # An unreadable original value (see from_dict) is written back as
        # long as the user did not set the field.
        for key in _KEPT_WHEN_UNSET:
            if key in self.extra and getattr(self, key) in ("", None):
                data[key] = self.extra[key]
        return data

    @classmethod
    def from_dict(cls, data: Any, path: Path | None = None) -> Drone:
        """Build a drone from a dictionary read from JSON, validating it.

        :raises DroneFormatError: not a drone this version can read.
        """
        where = f" ({path.name})" if path else ""
        if not isinstance(data, dict):
            raise DroneFormatError(f"Not a JSON object{where}")
        if data.get("format") != FORMAT_ID:
            raise DroneFormatError(f"Not a Télépilote FR drone{where}")
        version = data.get("format_version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise DroneFormatError(f"Invalid format version{where}")
        if version > FORMAT_VERSION:
            raise DroneFormatError(
                f"Drone written by a newer Télépilote FR (format {version}, "
                f"this version reads up to {FORMAT_VERSION}){where}"
            )
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise DroneFormatError(f"Drone without a name{where}")

        item_id = data.get("id")
        if not valid_id(item_id):
            item_id = stable_id(path.name, ID_NAMESPACE) if path else new_id()

        def text(key: str) -> str:
            value = data.get(key)
            return "" if value is None else str(value).strip()

        extra = {k: v for k, v in data.items() if k not in _KNOWN_KEYS}

        # Values that do not fit are read as "not set"; the original value
        # is kept under its own key in extra, written back on save (see the
        # module docstring), except when the user sets the field again.
        class_mark = normalise_class(text("class_mark"))
        if class_mark is None:
            extra["class_mark"] = data.get("class_mark")
            class_mark = ""
        mass_g = parse_mass(data.get("mass_g"))
        if mass_g is None and data.get("mass_g") not in (None, ""):
            extra["mass_g"] = data.get("mass_g")
        signalling = text("signalling").lower()
        if signalling and signalling not in SIGNALLING_VALUES:
            extra["signalling"] = data.get("signalling")
            signalling = ""

        return cls(
            name=name.strip(),
            manufacturer=text("manufacturer"),
            model=text("model"),
            class_mark=class_mark,
            mass_g=mass_g,
            serial=text("serial"),
            operator_number=text("operator_number"),
            registration=text("registration"),
            signalling=signalling,
            signalling_id=text("signalling_id"),
            notes=text("notes"),
            deadlines=read_deadlines(data.get("deadlines")),
            fts_distance_m=_positive(data.get("fts_distance_m")),
            copy_of=text("copy_of") if valid_id(text("copy_of")) else "",
            plugins=(
                dict(data["plugins"]) if isinstance(data.get("plugins"), dict) else {}
            ),
            id=item_id,
            created=text("created") or now_iso(),
            modified=text("modified") or text("created") or now_iso(),
            modified_by=text("modified_by"),
            extra=extra,
            path=path,
        )

    def set_values(self, values: dict[str, Any]) -> None:
        """Apply values typed in the edit dialog.

        A field set here replaces any unreadable original value kept in
        :attr:`extra` for it (the user chose a new value).
        """
        for key, value in values.items():
            setattr(self, key, value)
            if key in _KEPT_WHEN_UNSET and value not in ("", None):
                self.extra.pop(key, None)


def _positive(value: Any) -> float | None:
    """A positive number, or None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def normalise_class(value: str) -> str | None:
    """Canonical class marking: "c2" → "C2", "" → "", unknown → ``None``."""
    value = (value or "").strip()
    if not value:
        return ""
    if value.lower() in (NO_CLASS, "-", "aucune", "sans"):
        return NO_CLASS
    upper = value.upper()
    return upper if upper in CLASS_MARKS else None


def parse_mass(value: Any) -> int | None:
    """Mass in grams from JSON: a positive number, else ``None``.

    Booleans (``true`` is an ``int`` in Python) and numbers above
    :data:`MAX_MASS_G` are rejected; decimals are rounded.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not 0 < value <= MAX_MASS_G:
        return None
    return round(value)


def public_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Copy of a drone dictionary without :data:`SENSITIVE_KEYS`.

    Used as the ``transform`` of :meth:`ItemStore.export_file` when the
    user exports a drone for people outside the team.
    """
    return {key: value for key, value in data.items() if key not in SENSITIVE_KEYS}


# ----------------------------------------------------------------------
# Reminders
# ----------------------------------------------------------------------

#: Codes returned by :func:`reminders` (the GUI turns them into sentences).
REMIND_OPERATOR = "operator_missing"
REMIND_OPERATOR_FORMAT = "operator_format"
REMIND_REGISTRATION = "registration_missing"
REMIND_REGISTRATION_FORMAT = "registration_format"
REMIND_SIGNALLING = "signalling_missing"
REMIND_SIGNALLING_ID = "signalling_id_missing"
REMIND_CLASS_MASS = "class_mass"


def rule_class(drone: Drone | None) -> str:
    """The class whose rules of the open category apply to ``drone``.

    Its own, except for a drone without a class mark lighter than 250 g: it
    flies in the A1 subcategory like a C0 (Regulation (EU) 2019/947, article
    20 and UAS.OPEN.020; page of the ministry on the open category, read on
    26 December 2026). Heavier, or of unknown mass, it stays in A3.
    """
    if drone is None:
        return ""
    light = drone.mass_g is not None and drone.mass_g < CLASS_MAX_MASS_G["C0"]
    return "C0" if drone.class_mark == NO_CLASS and light else drone.class_mark


def reminders(drone: Drone) -> list[str]:
    """Indicative reminders about a drone card, as codes.

    Only what can be checked from the card itself, and only when the
    information needed is filled in (nothing is assumed about a drone
    whose mass is unknown):

    * :data:`REMIND_OPERATOR`: no operator registration number, for a
      drone of 250 g or more;
    * :data:`REMIND_OPERATOR_FORMAT`: an operator number not shaped as
      ``FRA`` and 13 characters;
    * :data:`REMIND_REGISTRATION`: no AlphaTango registration, for a drone
      of 800 g or more or fitted with an electronic signalling device;
    * :data:`REMIND_REGISTRATION_FORMAT`: a registration not shaped as
      ``UAS-FR-`` and digits;
    * :data:`REMIND_SIGNALLING`: a drone of 800 g or more declared
      without electronic signalling device;
    * :data:`REMIND_SIGNALLING_ID`: an added beacon without its
      identifier (it is declared on AlphaTango);
    * :data:`REMIND_CLASS_MASS`: a mass at or above the limit of the
      class marking (a typing mistake, or the wrong class).
    """
    codes = []
    mass = drone.mass_g
    if drone.operator_number:
        if not OPERATOR_PATTERN.fullmatch(drone.operator_number.replace(" ", "")):
            codes.append(REMIND_OPERATOR_FORMAT)
    elif mass is not None and mass >= OPERATOR_THRESHOLD_G:
        codes.append(REMIND_OPERATOR)

    signalled = drone.signalling in (SIGNALLING_BUILTIN, SIGNALLING_MODULE)
    if drone.registration:
        if not REGISTRATION_PATTERN.fullmatch(drone.registration.replace(" ", "")):
            codes.append(REMIND_REGISTRATION_FORMAT)
    elif signalled or (mass is not None and mass >= FRENCH_THRESHOLD_G):
        codes.append(REMIND_REGISTRATION)

    if (
        drone.signalling == SIGNALLING_NONE
        and mass is not None
        and mass >= FRENCH_THRESHOLD_G
    ):
        codes.append(REMIND_SIGNALLING)
    if drone.signalling == SIGNALLING_MODULE and not drone.signalling_id:
        codes.append(REMIND_SIGNALLING_ID)

    limit = CLASS_MAX_MASS_G.get(drone.class_mark)
    if limit is not None and mass is not None and mass >= limit:
        codes.append(REMIND_CLASS_MASS)
    return codes
