# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the drone model, its store and the reminders."""

import json

import pytest

from telepilote_fr.core import drone as rules
from telepilote_fr.core.drone import (
    Drone,
    DroneFormatError,
    normalise_class,
    parse_mass,
    public_dict,
    reminders,
)
from telepilote_fr.core.library import Library


def _full():
    return Drone(
        name="Mavic 3E n°2",
        manufacturer="DJI",
        model="Mavic 3 Enterprise",
        class_mark="C2",
        mass_g=915,
        serial="1581F5FHD23",
        operator_number="FRAabcdef1234567",
        registration="UAS-FR-123456",
        signalling=rules.SIGNALLING_BUILTIN,
        signalling_id="1581F5FHD23",
        notes="Cabinet B",
        modified_by="Sylvain",
        extra={"other_plugin": {"x": 1}},
    )


def test_roundtrip_keeps_everything():
    drone = _full()
    data = json.loads(json.dumps(drone.to_dict()))
    assert data["format"] == "telepilote-drone"
    again = Drone.from_dict(data)
    assert again.to_dict() == drone.to_dict()
    assert again.extra == {"other_plugin": {"x": 1}}


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ([], "Not a JSON object"),
        ({"format": "flypath-plus-drone", "format_version": 1}, "Not a Télépilote"),
        ({"format": "telepilote-drone", "format_version": True}, "Invalid format"),
        ({"format": "telepilote-drone", "format_version": 9, "name": "x"}, "newer"),
        ({"format": "telepilote-drone", "format_version": 1, "name": " "}, "name"),
    ],
)
def test_invalid_drones(data, message):
    with pytest.raises(DroneFormatError, match=message):
        Drone.from_dict(data)


def test_missing_fields_are_empty():
    drone = Drone.from_dict(
        {"format": "telepilote-drone", "format_version": 1, "name": "X"}
    )
    assert (drone.class_mark, drone.mass_g, drone.signalling, drone.serial) == (
        "",
        None,
        "",
        "",
    )


def test_unexpected_values_are_kept_until_set():
    data = {
        "format": "telepilote-drone",
        "format_version": 1,
        "name": "Odd",
        "class_mark": "C9",
        "mass_g": "heavy",
        "signalling": "pigeon",
    }
    drone = Drone.from_dict(data)
    assert (drone.class_mark, drone.mass_g, drone.signalling) == ("", None, "")
    written = drone.to_dict()
    assert (written["class_mark"], written["mass_g"], written["signalling"]) == (
        "C9",
        "heavy",
        "pigeon",
    )
    drone.set_values({"class_mark": "C1", "mass_g": 500})
    written = drone.to_dict()
    assert (written["class_mark"], written["mass_g"], written["signalling"]) == (
        "C1",
        500,
        "pigeon",
    )


def test_class_and_mass_parsing():
    assert normalise_class(" c2 ") == "C2"
    assert normalise_class("") == ""
    assert normalise_class("aucune") == rules.NO_CLASS
    assert normalise_class("C7") is None
    assert parse_mass(915.4) == 915
    for bad in (True, 0, -5, "900", rules.MAX_MASS_G + 1, None):
        assert parse_mass(bad) is None


def test_full_model():
    assert Drone(name="a", manufacturer="DJI", model="Mavic 3").full_model == (
        "DJI Mavic 3"
    )
    assert Drone(name="a", manufacturer="DJI", model="DJI Mini 4").full_model == (
        "DJI Mini 4"
    )
    assert Drone(name="a", model="Anafi").full_model == "Anafi"


def test_public_dict_removes_identifiers():
    data = public_dict(_full().to_dict())
    for key in ("serial", "operator_number", "registration", "signalling_id"):
        assert key not in data
    assert data["model"] == "Mavic 3 Enterprise"


def test_copies():
    drone = _full()
    same = drone.as_new()
    assert same.id != drone.id and same.serial == drone.serial
    other = drone.another_aircraft()
    assert (other.serial, other.registration, other.signalling_id) == ("", "", "")
    assert (other.operator_number, other.model) == (drone.operator_number, drone.model)


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({}, []),  # nothing known: nothing assumed
        ({"mass_g": 200}, []),
        ({"mass_g": 249, "class_mark": "C0"}, []),
        ({"mass_g": 260, "class_mark": "C0"}, [rules.REMIND_OPERATOR, "class_mass"]),
        (
            {"mass_g": 900, "class_mark": "C1", "operator_number": "FRA1234567890123"},
            [rules.REMIND_REGISTRATION, rules.REMIND_CLASS_MASS],
        ),
        (
            {"mass_g": 249, "signalling": "builtin", "operator_number": "FRA12"},
            [rules.REMIND_OPERATOR_FORMAT, rules.REMIND_REGISTRATION],
        ),
        (
            {
                "mass_g": 1200,
                "operator_number": "FRA1234567890ABC-x1z",
                "registration": "uas-fr-42",
                "signalling": "none",
            },
            [rules.REMIND_SIGNALLING],
        ),
        (
            {
                "mass_g": 1200,
                "operator_number": "FRA1234567890ABC",
                "registration": "UAS-42",
                "signalling": "module",
            },
            [rules.REMIND_REGISTRATION_FORMAT, rules.REMIND_SIGNALLING_ID],
        ),
        (
            {"class_mark": rules.NO_CLASS, "mass_g": 30000},
            [rules.REMIND_OPERATOR, rules.REMIND_REGISTRATION],
        ),
    ],
)
def test_reminders(fields, expected):
    drone = Drone(name="x")
    drone.set_values(fields)
    assert reminders(drone) == expected


def test_full_card_has_no_reminder():
    assert reminders(_full()) == []


def test_store_and_library(tmp_path):
    library = Library(name="Lab", root=tmp_path)
    store = library.drone_store()
    path = store.save(_full())
    assert path.parent == tmp_path / "drones"
    copy_path = store.duplicate(path, "Mavic 3E n°3")
    copy = store.load(copy_path)
    assert copy.name == "Mavic 3E n°3" and copy.serial == ""
    assert store.names() == ["Mavic 3E n°2", "Mavic 3E n°3"]


def test_file_without_id_keeps_a_stable_one(tmp_path):
    folder = tmp_path / "drones"
    folder.mkdir()
    (folder / "hand.json").write_text(
        json.dumps({"format": "telepilote-drone", "format_version": 1, "name": "H"}),
        encoding="utf-8",
    )
    store = Library(name="", root=tmp_path).drone_store()
    first = store.list_items()[0].item.id
    assert first == store.list_items()[0].item.id
