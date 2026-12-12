# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Styles of the vector layers added by the Layers page.

Each vector entry of the catalogue (core/layer_catalog.py) names a style;
:func:`apply_style` builds it with the plain QGIS symbol API, so that it
works the same in QGIS 3 and QGIS 4. The styles follow a few rules:

* **regulation** in warm colours that read as "careful": red for
  prohibited, orange for authorisation required or height-limited, yellow
  for conditional, always semi-transparent so that the map below stays
  readable, and always with an outline (the colour is not the only sign:
  the category is also in the legend and in the attributes);
* **obstacles** in magenta, a colour no base map uses, thick enough to be
  seen on the aerial photographs;
* **reference points** (geodetic marks, levelling benchmarks, GNSS
  stations, RTK bases) as small symbols that do not hide the map, each
  kind with its own shape and colour.

The user can change any style afterwards, like any QGIS layer.
"""

from __future__ import annotations

from qgis.core import (
    Qgis,
    QgsCategorizedSymbolRenderer,
    QgsFeatureRequest,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsRendererCategory,
    QgsRuleBasedRenderer,
    QgsSimpleMarkerSymbolLayer,
    QgsSingleSymbolRenderer,
    QgsTextBackgroundSettings,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QCoreApplication, QSizeF
from qgis.PyQt.QtGui import QColor

from telepilote_fr.core import layer_catalog as catalog

#: Colours (fill, outline) by UAS zone restriction.
RESTRICTION_COLOURS = {
    "PROHIBITED": ("215,25,28,110", "215,25,28,255"),
    "REQ_AUTHORISATION": ("253,141,60,100", "230,85,13,255"),
    "CONDITIONAL": ("254,217,118,100", "204,153,0,255"),
}


def _fill(fill: str, outline: str, width: str = "0.4") -> QgsFillSymbol:
    return QgsFillSymbol.createSimple(
        {
            "color": fill,
            "outline_color": outline,
            "outline_width": width,
            "outline_width_unit": "MM",
        }
    )


def restriction_label(value: str) -> str:
    """Legend text of a UAS zone restriction."""
    return {
        "PROHIBITED": QCoreApplication.translate("LayerStyles", "Prohibited"),
        "REQ_AUTHORISATION": QCoreApplication.translate(
            "LayerStyles", "Authorisation required"
        ),
        "CONDITIONAL": QCoreApplication.translate("LayerStyles", "Conditional"),
    }.get(value, value or QCoreApplication.translate("LayerStyles", "Other"))


def _uas_zones_renderer():
    categories = [
        QgsRendererCategory(value, _fill(*colours), restriction_label(value))
        for value, colours in RESTRICTION_COLOURS.items()
    ]
    return QgsCategorizedSymbolRenderer("restriction", categories)


def _drone_restrictions_renderer():
    """Prohibited flights in red, height limits in orange.

    The ``limite`` attribute of the Géoportail layer is a text such as "Vol
    interdit" or "Hauteur maximale de vol de 30 m".
    """
    root = QgsRuleBasedRenderer.Rule(None)
    # Positional arguments: symbol, maximum scale, minimum scale, filter,
    # label. A filter "ELSE" makes the catch-all rule.
    forbidden = QgsRuleBasedRenderer.Rule(
        _fill("215,25,28,110", "215,25,28,255"),
        0,
        0,
        "\"limite\" ILIKE '%interdit%'",
        QCoreApplication.translate("LayerStyles", "Flight prohibited"),
    )
    limited = QgsRuleBasedRenderer.Rule(
        _fill("253,141,60,90", "230,85,13,255"),
        0,
        0,
        "ELSE",
        QCoreApplication.translate("LayerStyles", 'Maximum height (see "limite")'),
    )
    root.appendChild(forbidden)
    root.appendChild(limited)
    return QgsRuleBasedRenderer(root)


def _single(symbol):
    return QgsSingleSymbolRenderer(symbol)


#: Reference points: (shape, colour, size in mm, white dot in the centre).
#: Each kind has its own shape and colour, so that they can be told apart
#: when shown together; the geodetic marks keep the triangle of the maps.
_REFERENCE_POINTS = {
    # Detail network (RDF): the many ordinary marks, small blue triangles.
    catalog.STYLE_GEODESY_RDF: ("triangle", "31,120,180,255", "2.4", False),
    # Base network (RBF): fewer, more precise marks, larger dark purple
    # triangles with a white dot.
    catalog.STYLE_GEODESY_RBF: ("triangle", "84,39,143,255", "3.6", True),
    # Levelling benchmarks (NGF altitude): brown diamonds.
    catalog.STYLE_LEVELLING: ("diamond", "166,86,40,255", "2.8", False),
    # Permanent GNSS stations of the IGN (RGP): red stars.
    catalog.STYLE_RGP: ("star", "215,25,28,255", "4.2", False),
}

#: Centipède RTK bases, as on the Centipède map (Lizmap project "centipede",
#: layer basesrtk, style "défaut", read with GetStyles): circles coloured by
#: the state of the base. (filter, fill, outline, outline width in mm, size
#: in mm). The service gives the sizes in pixels (7 and 5 px, outlines of
#: 0.5, 1 and 2 px), converted at 0.28 mm a pixel and rounded up a little
#: so that the bases stay visible next to the other reference points.
_RTK_BASE_STATES = (
    ("\"ping\" = 'eteinte'", "255,1,9,255", "104,104,104,255", "0.15", "1.6"),
    (
        '"ping" = \'active\' AND "validation" IS TRUE',
        "102,214,21,255",
        "104,156,0,255",
        "0.3",
        "2.2",
    ),
    (
        '"ping" = \'active\' AND "validation" IS FALSE',
        "242,242,21,255",
        "218,198,0,255",
        "0.55",
        "1.6",
    ),
    ('"bug" IS TRUE', "17,0,1,255", "104,104,104,255", "0.15", "1.6"),
)


def rtk_base_state_labels() -> list[str]:
    """Legend texts of the states of a Centipède base, in rule order."""
    return [
        QCoreApplication.translate("LayerStyles", "Off"),
        QCoreApplication.translate("LayerStyles", "Active"),
        QCoreApplication.translate("LayerStyles", "Being checked"),
        QCoreApplication.translate("LayerStyles", "Fault reported"),
    ]


def _rtk_base_renderer():
    """One rule per state of the base, as on the Centipède map.

    A base with a fault reported ("bug") may also match another rule: its
    black circle is drawn last, on top (feature order on "bug", see
    :func:`apply_style`).
    """
    root = QgsRuleBasedRenderer.Rule(None)
    for (expression, fill, outline, width, size), label in zip(
        _RTK_BASE_STATES, rtk_base_state_labels(), strict=True
    ):
        symbol = QgsMarkerSymbol.createSimple(
            {
                "name": "circle",
                "color": fill,
                "outline_color": outline,
                "outline_width": width,
                "size": size,
            }
        )
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, label))
    renderer = QgsRuleBasedRenderer(root)
    # Bases with a fault last, so on top: false (and NULL) before true.
    renderer.setOrderBy(
        QgsFeatureRequest.OrderBy(
            [QgsFeatureRequest.OrderByClause('coalesce("bug", false)', True)]
        )
    )
    renderer.setOrderByEnabled(True)
    return renderer


def _reference_point(shape: str, colour: str, size: str, dot: bool):
    """Marker of a reference point (white outline to stand out on photos)."""
    symbol = QgsMarkerSymbol.createSimple(
        {
            "name": shape,
            "color": colour,
            "outline_color": "255,255,255,255",
            "outline_width": "0.3",
            "size": size,
        }
    )
    if dot:
        symbol.appendSymbolLayer(
            QgsSimpleMarkerSymbolLayer.create(
                {
                    "name": "circle",
                    "color": "255,255,255,255",
                    "outline_style": "no",
                    "size": str(round(float(size) / 3.5, 2)),
                }
            )
        )
    return symbol


def renderer_for(style: str):
    """The renderer of a style key of the catalogue (``None``: default)."""
    if style == catalog.STYLE_UAS_ZONES:
        return _uas_zones_renderer()
    if style == catalog.STYLE_DRONE_RESTRICTIONS:
        return _drone_restrictions_renderer()
    if style == catalog.STYLE_OBSTACLE_LINE:
        return _single(
            QgsLineSymbol.createSimple(
                {"line_color": "200,0,160,255", "line_width": "0.8"}
            )
        )
    if style == catalog.STYLE_OBSTACLE_POINT:
        return _single(
            QgsMarkerSymbol.createSimple(
                {
                    "name": "triangle",
                    "color": "200,0,160,255",
                    "outline_color": "255,255,255,255",
                    "size": "3",
                }
            )
        )
    if style == catalog.STYLE_RTK_BASE:
        return _rtk_base_renderer()
    if style == catalog.STYLE_OUTLINE:
        # A very light tint (10 %) rather than no fill: on the map the
        # objects stay see-through, and their legend symbol in the layer
        # tree is a tinted square, not an empty one easily taken for an
        # unticked check box.
        return _single(_fill("90,90,90,26", "90,90,90,255", "0.3"))
    marker = _REFERENCE_POINTS.get(style)
    if marker is not None:
        return _single(_reference_point(*marker))
    return None


#: Labels of the Centipède bases (their mount point) drawn up to this
#: scale denominator, as on the Centipède map.
RTK_BASE_LABEL_MIN_SCALE = 5_000_000


def labeling_for(field: str, style: str = ""):
    """Simple labelling of ``field``.

    By default (cadastral parcels): small dark grey text with a white halo,
    readable on the Plan IGN as on the aerial photographs, over the centre
    of each object. For the Centipède bases (``style`` is
    :data:`~telepilote_fr.core.layer_catalog.STYLE_RTK_BASE`), as on the
    Centipède map: dark grey text on a half-transparent white box with a
    grey outline, to the right of the point, up to
    :data:`RTK_BASE_LABEL_MIN_SCALE`.
    """
    text = QgsTextFormat()
    text.setSize(8)
    settings = QgsPalLayerSettings()
    settings.fieldName = field
    settings.placement = Qgis.LabelPlacement.OverPoint
    if style == catalog.STYLE_RTK_BASE:
        text.setColor(QColor(59, 59, 59))
        box = QgsTextBackgroundSettings()
        box.setEnabled(True)
        box.setType(QgsTextBackgroundSettings.ShapeType.ShapeRectangle)
        box.setSizeType(QgsTextBackgroundSettings.SizeType.SizeBuffer)
        box.setSize(QSizeF(0.6, 0.3))
        box.setFillColor(QColor(255, 255, 255, 120))
        box.setStrokeColor(QColor(128, 128, 128, 120))
        box.setStrokeWidth(0.15)
        text.setBackground(box)
        # To the right of the point, a little away from the circle (mm).
        settings.quadOffset = Qgis.LabelQuadrantPosition.Right
        settings.xOffset = 1.5
        settings.scaleVisibility = True
        settings.minimumScale = RTK_BASE_LABEL_MIN_SCALE
        settings.maximumScale = 0
    else:
        text.setColor(QColor(60, 60, 60))
        buffer = QgsTextBufferSettings()
        buffer.setEnabled(True)
        buffer.setSize(0.8)
        buffer.setColor(QColor(255, 255, 255, 200))
        text.setBuffer(buffer)
    settings.setFormat(text)
    return QgsVectorLayerSimpleLabeling(settings)


def apply_labels(layer, field: str, style: str = "") -> None:
    """Write ``field`` as a label on the objects of ``layer``
    (:func:`labeling_for`)."""
    layer.setLabeling(labeling_for(field, style))
    layer.setLabelsEnabled(True)


def apply_style(layer, style: str) -> None:
    """Give ``layer`` the style ``style`` (nothing for an unknown key)."""
    renderer = renderer_for(style)
    if renderer is not None:
        layer.setRenderer(renderer)
