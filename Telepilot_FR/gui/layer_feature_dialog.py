# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Choose an object of a layer, to make it a flight zone (Flight zones tab,
New zone > From a layer…).

::

    Layer    [Parcelles cadastrales ▾]   polygons and points of the project
    Names    [idu ▾]                     the field naming the objects
    Object   [34172000AB0123      ▾]     typed to search; 1 254 objects
    A polygon gives the outline of the zone (its largest part), a point a
    take-off point.

The active layer is chosen at first, and the object selected in it if
there is exactly one. The objects are listed by name, 5 000 at most for
one layer (zone_map.MAX_FEATURES): beyond, the help says to select the
object on the map and use *From the object selected*.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QVBoxLayout,
)

from Telepilot_FR.gui import messages, style, zone_map
from Telepilot_FR.toolbelt.compat import qenum


class LayerFeatureDialog(QDialog):
    """A layer, the field naming its objects, and one object."""

    def __init__(self, layers, active=None, parent=None):
        """
        :param layers: the layers offered (zone_map.zone_layers).
        :param active: the layer chosen at first (the active layer), if it
            is one of them.
        """
        super().__init__(parent)
        self.setWindowTitle(self.tr("New zone from a layer"))
        self.setMinimumWidth(380)
        self._layers = list(layers)
        self.layer_combo = QComboBox()
        for layer in self._layers:
            self.layer_combo.addItem(layer.name(), layer.id())
        self.field_combo = QComboBox()
        self.field_combo.setToolTip(
            self.tr("The field giving the names of the objects")
        )
        # Editable, so that the object can be found by typing a part of its
        # name among thousands.
        self.feature_combo = QComboBox()
        self.feature_combo.setEditable(True)
        self.feature_combo.setInsertPolicy(qenum(QComboBox, "InsertPolicy.NoInsert"))
        completer = self.feature_combo.completer()
        completer.setFilterMode(qenum(Qt, "MatchFlag.MatchContains"))
        completer.setCompletionMode(qenum(QCompleter, "CompletionMode.PopupCompletion"))
        self.count_label = style.help_label("")
        form = QFormLayout()
        form.addRow(self.tr("Layer"), self.layer_combo)
        form.addRow(self.tr("Names"), self.field_combo)
        form.addRow(self.tr("Object"), self.feature_combo)
        self.buttons = QDialogButtonBox(
            qenum(QDialogButtonBox, "StandardButton.Ok")
            | qenum(QDialogButtonBox, "StandardButton.Cancel")
        )
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.count_label)
        layout.addWidget(
            style.help_label(
                self.tr(
                    "A polygon gives the outline of the zone (its largest part), a "
                    "point a take-off point."
                )
            )
        )
        layout.addWidget(self.buttons)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.layer_combo.currentIndexChanged.connect(lambda *_: self._layer_changed())
        self.field_combo.currentIndexChanged.connect(lambda *_: self._fill_features())
        self.feature_combo.currentIndexChanged.connect(lambda *_: self._update_ok())
        self.feature_combo.editTextChanged.connect(lambda *_: self._update_ok())
        if active is not None and self.layer_combo.findData(active.id()) >= 0:
            self.layer_combo.setCurrentIndex(self.layer_combo.findData(active.id()))
        self._layer_changed()

    # ------------------------------------------------------------------
    def layer(self):
        layer_id = self.layer_combo.currentData()
        return next((lay for lay in self._layers if lay.id() == layer_id), None)

    def _layer_changed(self) -> None:
        layer = self.layer()
        self.field_combo.blockSignals(True)
        self.field_combo.clear()
        if layer is not None:
            for field in layer.fields():
                self.field_combo.addItem(field.name())
            guess = zone_map.guess_name_field(layer)
            self.field_combo.setCurrentIndex(max(0, self.field_combo.findText(guess)))
        self.field_combo.blockSignals(False)
        self._fill_features()

    def _fill_features(self) -> None:
        layer = self.layer()
        self.feature_combo.blockSignals(True)
        self.feature_combo.clear()
        total = 0
        if layer is not None:
            labels, total = zone_map.feature_labels(
                layer, self.field_combo.currentText()
            )
            for fid, label in labels:
                self.feature_combo.addItem(label, fid)
            # The object selected in the layer, if there is exactly one.
            selected = layer.selectedFeatureIds()
            index = (
                self.feature_combo.findData(selected[0]) if len(selected) == 1 else -1
            )
            self.feature_combo.setCurrentIndex(max(0, index))
        self.feature_combo.blockSignals(False)
        if total > zone_map.MAX_FEATURES:
            self.count_label.setText(
                self.tr(
                    "{} objects: the first {} are listed. For another one, select "
                    "it on the map and use From the object selected."
                ).format(total, zone_map.MAX_FEATURES)
            )
        else:
            self.count_label.setText(messages.counted(self.tr("{} object[|s]"), total))
        self._update_ok()

    def feature_id(self):
        """The identifier of the object chosen, or None (the text typed
        names no object of the list)."""
        index = self.feature_combo.findText(self.feature_combo.currentText())
        return self.feature_combo.itemData(index) if index >= 0 else None

    def label(self) -> str:
        """The name of the object chosen."""
        return self.feature_combo.currentText().strip()

    def _update_ok(self) -> None:
        self.buttons.button(qenum(QDialogButtonBox, "StandardButton.Ok")).setEnabled(
            self.feature_id() is not None
        )
