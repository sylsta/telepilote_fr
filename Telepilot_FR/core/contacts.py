# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Contacts of the town halls, gendarmerie and police of the communes at a
take-off point or over a mission area.

Pure Python (no QGIS), given a ``fetch(url) -> bytes`` function like the
checks (core/verification.py):

1. the communes containing the point or meeting the area: Admin Express
   on the Géoplateforme WFS (``code_insee``, ``nom_officiel``);
2. for each commune, the local services of the *Annuaire de
   l'administration* of Service-Public.gouv.fr (DILA, Licence Ouverte
   2.0) whose ``pivot`` names it: the services competent for the commune,
   with their type (``type_service_local``) and the communes they cover.
   The town hall (``mairie``, and the delegated town halls of a new
   commune), the municipal police, the gendarmerie brigade and the police
   station competent for the commune are kept.

The fields of the directory hold JSON written as text (``telephone``:
``[{"valeur": "04 67 …", "description": ""}]``, ``adresse``,
``site_internet``...): they are read whether they come as text or as
JSON, and an unexpected shape gives an empty field rather than an error.

The contacts are for information: the plugin asks nothing of these
services.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.core import verification

#: The directory (Opendatasoft Explore API 2.1).
ANNUAIRE_URL = (
    "https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/"
    "datasets/api-lannuaire-administration/records"
)

#: Page of the dataset, for the source and the attribution.
ANNUAIRE_PAGE = (
    "https://www.data.gouv.fr/datasets/"
    "service-public-gouv-fr-annuaire-de-ladministration-base-de-donnees-locales"
)
ATTRIBUTION = "Service-Public.gouv.fr / DILA"

#: Communes of Admin Express (Géoplateforme WFS).
COMMUNES_TYPE = catalog.BY_ID["admin_communes"].layer

#: Kinds of services kept, in the order shown.
TOWN_HALL = "mairie"
MUNICIPAL_POLICE = "police_municipale"
GENDARMERIE = "gendarmerie"
POLICE_STATION = "commissariat_police"
KINDS = (TOWN_HALL, MUNICIPAL_POLICE, GENDARMERIE, POLICE_STATION)

#: Most communes asked for an area (one request each).
MAX_COMMUNES = 20

#: Records asked per commune (the most the API gives in one page).
RECORDS_PER_COMMUNE = 100

_FIELDS = (
    "nom",
    "pivot",
    "telephone",
    "adresse_courriel",
    "site_internet",
    "adresse",
    "url_service_public",
    "code_insee_commune",
)


@dataclass(frozen=True)
class Contact:
    """One service and its contact details.

    :ivar kind: one of :data:`KINDS`.
    :ivar name: name of the service ("Mairie - Montpellier").
    :ivar commune: name of the commune it was found for.
    :ivar phones: phone numbers, as written in the directory.
    :ivar emails: e-mail addresses.
    :ivar website: website ("" if none).
    :ivar address: postal address on one line.
    :ivar page: page of the service on service-public.gouv.fr.
    """

    kind: str
    name: str
    commune: str = ""
    phones: tuple[str, ...] = ()
    emails: tuple[str, ...] = ()
    website: str = ""
    address: str = ""
    page: str = ""


@dataclass(frozen=True)
class Contacts:
    """The contacts found, and what could not be read."""

    contacts: tuple[Contact, ...] = ()
    communes: tuple[tuple[str, str], ...] = ()  # (code, name)
    error: str = ""
    truncated: bool = False


def annuaire_url(code: str) -> str:
    """Records of the directory whose ``pivot`` names the commune ``code``
    (or located in it)."""
    params = {
        "where": f'pivot LIKE "{code}" OR code_insee_commune = "{code}"',
        "select": ",".join(_FIELDS),
        "limit": str(RECORDS_PER_COMMUNE),
    }
    return f"{ANNUAIRE_URL}?{urlencode(params)}"


def _json(value: Any) -> Any:
    """A field holding JSON as text, or already decoded."""
    if isinstance(value, str):
        text = value.strip()
        if text[:1] in "[{":
            try:
                return json.loads(text)
            except ValueError:
                return value
    return value


def _values(value: Any) -> list[str]:
    """``[{"valeur": ...}, ...]`` (or a list of texts, or a text) → texts."""
    value = _json(value)
    if value is None:
        return []
    if isinstance(value, dict):
        value = [value]
    if isinstance(value, str):
        return [part.strip() for part in re.split(r"[;,]", value) if part.strip()]
    texts = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, dict):
            text = str(item.get("valeur") or "").strip()
        else:
            text = str(item or "").strip()
        if text:
            texts.append(text)
    return texts


def _address(value: Any) -> str:
    value = _json(value)
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list) or not value or not isinstance(value[0], dict):
        return str(value).strip() if isinstance(value, str) else ""
    first = value[0]
    street = " ".join(
        str(first.get(key) or "").strip()
        for key in ("complement1", "complement2", "numero_voie")
        if first.get(key)
    )
    town = " ".join(
        str(first.get(key) or "").strip()
        for key in ("code_postal", "nom_commune")
        if first.get(key)
    )
    return ", ".join(part for part in (street, town) if part)


def _kind(type_service: str) -> str:
    """The kind kept for a ``type_service_local``, or ""."""
    if type_service.startswith(TOWN_HALL):
        return TOWN_HALL  # town hall, or delegated town hall
    return type_service if type_service in KINDS else ""


def parse_records(records: Iterable[dict], code: str, commune: str) -> list[Contact]:
    """The services competent for the commune ``code`` among ``records``."""
    found = []
    for record in records:
        pivots = _json(record.get("pivot"))
        if isinstance(pivots, dict):
            pivots = [pivots]
        kind = ""
        for pivot in pivots if isinstance(pivots, list) else []:
            if not isinstance(pivot, dict):
                continue
            codes = pivot.get("code_insee_commune") or []
            if isinstance(codes, str):
                codes = [codes]
            located = str(record.get("code_insee_commune") or "") == code
            if code in codes or (not codes and located):
                kind = _kind(str(pivot.get("type_service_local") or ""))
                if kind:
                    break
        if not kind:
            continue
        found.append(
            Contact(
                kind=kind,
                name=str(record.get("nom") or "").strip(),
                commune=commune,
                phones=tuple(_values(record.get("telephone"))),
                emails=tuple(_values(record.get("adresse_courriel"))),
                website=next(iter(_values(record.get("site_internet"))), ""),
                address=_address(record.get("adresse")),
                page=str(record.get("url_service_public") or "").strip(),
            )
        )
    return found


def find(area: verification.Area, fetch: Callable[[str], bytes]) -> Contacts:
    """The contacts of the communes at the point or meeting the area.

    Never raises: what could not be read is in ``error``.
    """
    asker = verification.Asker(fetch, area)
    try:
        found, _cut = asker.touching(COMMUNES_TYPE)
    except Exception as exc:  # noqa: BLE001 - said in the result
        return Contacts(error=f"{COMMUNES_TYPE}: {exc}")
    communes = []
    for properties in found:
        code = str(properties.get("code_insee") or "").strip()
        name = str(properties.get("nom_officiel") or "").strip()
        if code and (code, name) not in communes:
            communes.append((code, name))
    communes.sort(key=lambda c: c[1])
    truncated = len(communes) > MAX_COMMUNES
    communes = communes[:MAX_COMMUNES]
    contacts, errors = [], []
    for code, name in communes:
        try:
            data = json.loads(fetch(annuaire_url(code)).decode("utf-8"))
            records = data.get("results") if isinstance(data, dict) else None
            if not isinstance(records, list):
                raise ValueError(str(data)[:120])
            contacts.extend(parse_records(records, code, name))
        except Exception as exc:  # noqa: BLE001 - said in the result
            errors.append(f"{name or code}: {exc}")
    # One card per service, even if it covers several communes of the area.
    unique, seen = [], set()
    for contact in sorted(contacts, key=lambda c: (KINDS.index(c.kind), c.commune)):
        key = (contact.kind, contact.name, contact.page)
        if key not in seen:
            seen.add(key)
            unique.append(contact)
    return Contacts(tuple(unique), tuple(communes), "; ".join(errors), truncated)
