# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The dialog creating or editing a drone card.

It only collects information: saving is done by the caller (the Drones
page). The fields follow the order of a drone's papers:

* **identification**: name used by the team, manufacturer, model (FlyPath's
  list of models is offered when FlyPath is loaded), class marking,
  maximum take-off mass and, for a C6 drone, the distance covered after
  the flight termination given by the manufacturer (buffer of the STS-02,
  core/exclusion.py);
* **registrations**: serial number, operator registration number,
  AlphaTango registration, electronic signalling device and its
  identifier;
* **deadlines**: insurance, AlphaTango registration, maintenance… with
  their ends of validity (gui/deadlines_editor.py);
* free **notes**.

Reminders (:func:`Telepilot_FR.core.drone.reminders`) are shown live
below the form, so that a missing registration is noticed while the card
is filled in; they never prevent saving: the card may be completed later.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
)

from Telepilot_FR.core import deadline as deadlines
from Telepilot_FR.core import drone as drone_rules
from Telepilot_FR.core.drone import Drone
from Telepilot_FR.gui import messages, style
from Telepilot_FR.gui.deadlines_editor import DeadlinesEditor
from Telepilot_FR.toolbelt.compat import qenum


class DroneDialog(QDialog):
    """Create or edit a drone card."""

    def __init__(
        self,
        drone: Drone | None = None,
        models=(),
        default_model: str = "",
        flypath_models: bool = False,
        operator_numbers=(),
        existing_names=None,
        libraries=None,
        default_library=None,
        parent=None,
    ):
        """
        :param drone: the drone to edit, or ``None`` to create one.
        :param models: model names offered in the model list (FlyPath's
            drone models when FlyPath is loaded, plus the models already
            used in the inventory); any other text can be typed.
        :param default_model: model proposed for a new drone (typically the
            drone currently chosen in FlyPath).
        :param flypath_models: True when ``models`` includes FlyPath's list
            (only changes the tooltip).
        :param operator_numbers: operator numbers already used in the
            inventory, offered as completions; the most used one comes
            first and is proposed for a new drone (a team usually flies
            under one operator number).
        :param existing_names: ``{library key: [names]}`` of the drones
            already in each library, to refuse duplicates.
        :param libraries: ``[(key, label), ...]`` offered for a new drone
            (the choice is hidden when editing or with a single library).
        :param default_library: key of the library selected at first.
        :param parent: parent widget.
        """
        super().__init__(parent)
        self._editing = drone is not None
        self._original_name = drone.name.casefold() if drone else None
        self._existing = {
            key: {n.casefold() for n in names}
            for key, names in (existing_names or {}).items()
        }
        self.setWindowTitle(self.tr("Edit drone") if drone else self.tr("New drone"))
        self.setMinimumWidth(720)
        operator_numbers = [n for n in operator_numbers if n]

        # --- Identification ---------------------------------------------
        self.name_edit = QLineEdit(drone.name if drone else "")
        self.name_edit.setPlaceholderText(self.tr("e.g. Mavic 3E n°2 (lab)"))
        self.manufacturer_edit = QLineEdit(drone.manufacturer if drone else "")
        self.manufacturer_edit.setPlaceholderText(self.tr("e.g. DJI"))

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems(sorted({m for m in models if m}, key=str.casefold))
        self.model_combo.setEditText(drone.model if drone else default_model)
        self.model_combo.setToolTip(
            self.tr(
                "The models of FlyPath's drone list are offered: choose one to "
                "write the model exactly as FlyPath names it, or type another."
            )
            if flypath_models
            else self.tr("Type the model, e.g. Mavic 3 Enterprise")
        )

        self.class_combo = QComboBox()
        for value, label in messages.class_choices():
            self.class_combo.addItem(label, value)
        self.class_combo.setCurrentIndex(
            max(self.class_combo.findData(drone.class_mark if drone else ""), 0)
        )
        self.class_combo.setToolTip(
            self.tr("Class marking on the drone (CE label), C0 to C6")
        )

        # 0 is shown as "Not specified": an unknown mass is not a 0 g drone.
        self.mass_spin = QSpinBox()
        self.mass_spin.setRange(0, drone_rules.MAX_MASS_G)
        self.mass_spin.setSingleStep(10)
        self.mass_spin.setSuffix(" g")
        self.mass_spin.setSpecialValueText(self.tr("Not specified"))
        self.mass_spin.setValue((drone.mass_g or 0) if drone else 0)
        self.mass_spin.setToolTip(
            self.tr("Maximum take-off mass, in grams, as declared by the maker")
        )

        # 0 is "Not specified" too.
        self.fts_spin = QSpinBox()
        self.fts_spin.setRange(0, 5000)
        self.fts_spin.setSuffix(" m")
        self.fts_spin.setSpecialValueText(self.tr("Not specified"))
        self.fts_spin.setValue(int(round((drone.fts_distance_m or 0) if drone else 0)))
        self.fts_spin.setToolTip(
            self.tr(
                "Most probable distance the drone still covers after its flight "
                "termination is activated, given by the manufacturer of a C6 "
                "drone: the buffer of the STS-02"
            )
        )

        identification = QFormLayout()
        identification.addRow(self.tr("Name"), self.name_edit)
        identification.addRow(self.tr("Manufacturer"), self.manufacturer_edit)
        identification.addRow(self.tr("Model"), self.model_combo)
        identification.addRow(self.tr("Class"), self.class_combo)
        identification.addRow(self.tr("Take-off mass"), self.mass_spin)
        identification.addRow(self.tr("Distance after termination"), self.fts_spin)

        # --- Registrations ----------------------------------------------
        self.serial_edit = QLineEdit(drone.serial if drone else "")
        self.operator_edit = QLineEdit(
            drone.operator_number
            if drone
            else (operator_numbers[0] if operator_numbers else "")
        )
        self.operator_edit.setPlaceholderText(self.tr("FRA…"))
        self.operator_edit.setToolTip(
            self.tr(
                "Operator registration number given by AlphaTango (FRA and 13 "
                "characters), written on every drone of the operator"
            )
        )
        if operator_numbers:
            completer = QCompleter(operator_numbers, self.operator_edit)
            completer.setCaseSensitivity(qenum(Qt, "CaseSensitivity.CaseInsensitive"))
            self.operator_edit.setCompleter(completer)
        self.registration_edit = QLineEdit(drone.registration if drone else "")
        self.registration_edit.setPlaceholderText(self.tr("UAS-FR-…"))
        self.registration_edit.setToolTip(
            self.tr(
                "Registration of the drone on AlphaTango, from 800 g or with an "
                "electronic signalling device"
            )
        )
        self.signalling_combo = QComboBox()
        for value, label in messages.signalling_choices():
            self.signalling_combo.addItem(label, value)
        self.signalling_combo.setCurrentIndex(
            max(self.signalling_combo.findData(drone.signalling if drone else ""), 0)
        )
        self.signalling_combo.setToolTip(
            self.tr("French electronic signalling device, required from 800 g")
        )
        self.signalling_id_edit = QLineEdit(drone.signalling_id if drone else "")
        self.signalling_id_edit.setToolTip(
            self.tr("Identifier of the signalling device, as declared on AlphaTango")
        )

        registrations = QFormLayout()
        registrations.addRow(self.tr("Serial number"), self.serial_edit)
        registrations.addRow(self.tr("Operator number"), self.operator_edit)
        registrations.addRow(self.tr("AlphaTango registration"), self.registration_edit)
        registrations.addRow(self.tr("Signalling device"), self.signalling_combo)
        registrations.addRow(self.tr("Device identifier"), self.signalling_id_edit)
        registrations_box = QGroupBox(self.tr("Registrations"))
        registrations_layout = QVBoxLayout(registrations_box)
        registrations_layout.addLayout(registrations)
        registrations_layout.addWidget(
            style.help_label(
                self.tr(
                    "These numbers can be left out when exporting the card for "
                    "people outside the team."
                )
            )
        )

        # --- Deadlines ---------------------------------------------------
        self.deadlines_editor = DeadlinesEditor(
            deadlines.DRONE_KINDS, drone.deadlines if drone else ()
        )
        deadlines_box = QGroupBox(self.tr("Deadlines"))
        deadlines_layout = QVBoxLayout(deadlines_box)
        deadlines_layout.addWidget(self.deadlines_editor)

        # --- Notes, library ---------------------------------------------
        self.notes_edit = QPlainTextEdit(drone.notes if drone else "")
        self.notes_edit.setMaximumHeight(80)
        self.library_combo = QComboBox()
        for key, label in libraries or []:
            self.library_combo.addItem(label, key)
        if default_library is not None:
            self.library_combo.setCurrentIndex(
                max(self.library_combo.findData(default_library), 0)
            )
        others = QFormLayout()
        others.addRow(self.tr("Notes"), self.notes_edit)
        if not self._editing and self.library_combo.count() > 1:
            others.addRow(self.tr("Library"), self.library_combo)

        # --- Feedback -----------------------------------------------------
        self.reminders_label = style.help_label("")
        self.reminders_label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.clash_label = QLabel(
            "⚠ " + self.tr("A drone with this name already exists in this library.")
        )
        # Red of the palette (readable on dark and light themes), plus a
        # warning sign so that the colour is not the only signal.
        palette = self.clash_label.palette()
        palette.setColor(style.palette_role("WindowText"), style.error_color(self))
        self.clash_label.setPalette(palette)
        self.clash_label.setWordWrap(True)
        self.clash_label.hide()

        self.buttons = QDialogButtonBox(
            qenum(QDialogButtonBox, "StandardButton.Ok")
            | qenum(QDialogButtonBox, "StandardButton.Cancel")
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(identification)
        layout.addWidget(registrations_box)
        layout.addWidget(deadlines_box)
        layout.addLayout(others)
        layout.addWidget(self.reminders_label)
        layout.addWidget(self.clash_label)
        layout.addWidget(self.buttons)

        self.name_edit.textChanged.connect(self._update_state)
        self.library_combo.currentIndexChanged.connect(self._update_state)
        for widget in (
            self.operator_edit,
            self.registration_edit,
            self.signalling_id_edit,
        ):
            widget.textChanged.connect(self._update_reminders)
        for combo in (self.class_combo, self.signalling_combo):
            combo.currentIndexChanged.connect(self._update_reminders)
        self.mass_spin.valueChanged.connect(self._update_reminders)
        self._update_state()
        self._update_reminders()

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------
    def _update_state(self, *_):
        """Require a name; refuse a name used by another drone of the library."""
        name = self.name_edit.text().strip().casefold()
        taken = self._existing.get(self.library_key(), set())
        clash = bool(name) and name in taken and name != self._original_name
        self.clash_label.setVisible(clash)
        ok_button = self.buttons.button(qenum(QDialogButtonBox, "StandardButton.Ok"))
        ok_button.setEnabled(bool(name) and not clash)

    def _update_reminders(self, *_):
        """Show the reminders of the card as typed (never blocking)."""
        values = self.values()
        self.signalling_id_edit.setEnabled(
            values["signalling"]
            in (drone_rules.SIGNALLING_BUILTIN, drone_rules.SIGNALLING_MODULE)
            or bool(values["signalling_id"])
        )
        codes = self.reminder_codes()
        self.reminders_label.setText(
            "\n".join("⚠ " + messages.reminder_text(code) for code in codes)
        )
        self.reminders_label.setVisible(bool(codes))

    def reminder_codes(self) -> list[str]:
        """Reminder codes of the card as currently typed."""
        draft = Drone(name="-")
        draft.set_values(self.values())
        return drone_rules.reminders(draft)

    # ------------------------------------------------------------------
    # Results
    # ------------------------------------------------------------------
    def values(self) -> dict:
        """The fields typed by the user, stripped, as Drone attributes."""
        mass = self.mass_spin.value()
        return {
            "name": self.name_edit.text().strip(),
            "manufacturer": self.manufacturer_edit.text().strip(),
            "model": self.model_combo.currentText().strip(),
            "class_mark": self.class_combo.currentData() or "",
            "mass_g": mass or None,
            "serial": self.serial_edit.text().strip(),
            "operator_number": self.operator_edit.text().strip(),
            "registration": self.registration_edit.text().strip().upper(),
            "signalling": self.signalling_combo.currentData() or "",
            "signalling_id": self.signalling_id_edit.text().strip(),
            "notes": self.notes_edit.toPlainText().strip(),
            "deadlines": self.deadlines_editor.deadlines(),
            "fts_distance_m": float(self.fts_spin.value()) or None,
        }

    def library_key(self):
        """Key of the chosen library (``None`` without library choice)."""
        return self.library_combo.currentData() if self.library_combo.count() else None
