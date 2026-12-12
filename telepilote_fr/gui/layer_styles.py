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
    QgsGeometryGeneratorSymbolLayer,
    QgsLineSymbol,
    QgsMapLayerLegendUtils,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsRendererCategory,
    QgsRuleBasedLabeling,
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


#: Administrative boundaries: (colour, width in mm, dashed), heavier from
#: the municipalities up to the regions, in a violet grey distinct from the
#: cadastre (grey) and the regulation (warm colours). No fill: the layers
#: are stacked, and a fill would hide the map.
_ADMIN_BOUNDARIES = {
    catalog.STYLE_ADMIN_REGION: ("90,60,120,255", "1.2", False),
    catalog.STYLE_ADMIN_DEPARTEMENT: ("90,60,120,230", "0.8", False),
    catalog.STYLE_ADMIN_EPCI: ("90,60,120,200", "0.5", True),
    catalog.STYLE_ADMIN_COMMUNE: ("90,60,120,180", "0.3", False),
}


def easement_label(code: str) -> str:
    """Legend text of a public utility easement type."""
    return {
        "t5": QCoreApplication.translate("LayerStyles", "T5 – aeronautical clearance"),
        "t7": QCoreApplication.translate(
            "LayerStyles", "T7 – aeronautical, outside clearance"
        ),
        "pt2": QCoreApplication.translate(
            "LayerStyles", "PT2 – radio stations, obstacles"
        ),
    }.get(code, code)


#: Colours (fill, outline) by easement type: orange for the aeronautical
#: easements (height limits, as the drone restrictions), blue for the radio
#: ones.
_EASEMENT_COLOURS = {
    "t5": ("253,141,60,50", "230,85,13,255"),
    "t7": ("254,217,118,40", "204,153,0,255"),
    "pt2": ("116,169,207,40", "33,113,181,255"),
}


def _easements_renderer():
    categories = [
        QgsRendererCategory(code, _fill(*colours), easement_label(code))
        for code, colours in _EASEMENT_COLOURS.items()
    ]
    return QgsCategorizedSymbolRenderer("suptype", categories)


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


#: Position control of the Centipède bases, as on the Centipède map
#: (Lizmap project "centipede_control", layer antenna_position_control_2,
#: read with GetStyles): circles coloured by the horizontal gap between the
#: declared and the broadcast position ("dif_planimetry", in metres).
#: (legend, filter, fill, outline). Same sizes as the bases (7 px -> 2.2 mm,
#: outlines of 0.5 px -> 0.15 mm).
_ANTENNA_CONTROL_CLASSES = (
    (
        "< 0.001 m",
        '"dif_planimetry" >= 0 AND "dif_planimetry" <= 0.001',
        "84,186,43,255",
        "35,35,35,115",
    ),
    (
        "0.001 – 0.01 m",
        '"dif_planimetry" > 0.001 AND "dif_planimetry" <= 0.01',
        "110,218,28,255",
        "35,35,35,115",
    ),
    (
        "0.01 – 0.1 m",
        '"dif_planimetry" > 0.01 AND "dif_planimetry" <= 0.1',
        "255,255,191,255",
        "253,184,35,255",
    ),
    (
        "0.1 – 1 m",
        '"dif_planimetry" > 0.1 AND "dif_planimetry" <= 1',
        "253,174,97,255",
        "255,35,35,255",
    ),
    # Catch-all, as on the Centipède map (also a base without a value).
    ("> 1 m", "ELSE", "215,25,28,255", "255,131,1,255"),
)


def _antenna_control_renderer():
    """One rule per class of horizontal gap, as on the Centipède map."""
    root = QgsRuleBasedRenderer.Rule(None)
    for label, expression, fill, outline in _ANTENNA_CONTROL_CLASSES:
        symbol = QgsMarkerSymbol.createSimple(
            {
                "name": "circle",
                "color": fill,
                "outline_color": outline,
                "outline_width": "0.15",
                "size": "2.2",
            }
        )
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, label))
    return QgsRuleBasedRenderer(root)


#: Circle of the range around a Centipède base, in the layer's CRS. The
#: buffer is made in Web Mercator, where a distance on the ground is
#: stretched by 1 / cos(latitude): the radius is divided by that cosine, so
#: that the circle has the range on the ground (about 1 % off over 50 km),
#: in metropolitan France as overseas. The range comes from the global
#: variable set by the settings, 50 km when missing.
RANGE_EXPRESSION = (
    f"with_variable('r', coalesce(@{catalog.RTK_RANGE_VARIABLE}, "
    f"{catalog.DEFAULT_RTK_RANGE_KM}) * 1000, "
    "with_variable('lat', y(transform($geometry, @layer_crs, 'EPSG:4326')), "
    "transform(buffer(transform($geometry, @layer_crs, 'EPSG:3857'), "
    "@r / cos(radians(@lat)), 36), 'EPSG:3857', @layer_crs)))"
)

#: Range circles, as the "Buffer 50km" of the Centipède map (GetStyles):
#: (filter, fill, outline, outline width in mm). Very light fills, so that
#: overlapping circles stay readable; active bases in green, bases off in
#: ochre with an orange outline.
_RTK_RANGE_STATES = (
    ("\"ping\" = 'active'", "102,214,21,26", "35,35,35,26", "0.26"),
    ("\"ping\" = 'eteinte'", "202,177,16,7", "255,128,9,38", "0.53"),
)


def _rtk_range_renderer():
    """The range circle of each base, active or off (no point drawn)."""
    root = QgsRuleBasedRenderer.Rule(None)
    labels = rtk_base_state_labels()
    for (expression, fill, outline, width), label in zip(
        _RTK_RANGE_STATES, (labels[1], labels[0]), strict=True
    ):
        circle = QgsGeometryGeneratorSymbolLayer.create(
            {"geometryModifier": RANGE_EXPRESSION}
        )
        circle.setSymbolType(Qgis.SymbolType.Fill)
        circle.setSubSymbol(_fill(fill, outline, width))
        # A marker symbol (the layer has points) whose only layer draws
        # the circle instead of the point.
        symbol = QgsMarkerSymbol([circle])
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, label))
    return QgsRuleBasedRenderer(root)


#: Legend symbols of the range circles: a small circle each, in the colours
#: of the map but stronger (the map circles are very light). Without them
#: the layer tree draws the preview of the geometry generator, a large
#: filled square. (fill, outline), same order as _RTK_RANGE_STATES.
_RTK_RANGE_LEGEND = (
    ("102,214,21,70", "104,156,0,255"),
    ("202,177,16,40", "255,128,9,255"),
)


def apply_legend_symbols(node, style: str) -> None:
    """Give the legend entries of the layer tree node ``node`` a symbol of
    their own, for the styles whose map symbol makes a poor legend icon
    (the range circles). Kept in the project, like a legend symbol
    customised by hand ("Customize symbol" of the layer tree).
    """
    if style != catalog.STYLE_RTK_RANGE:
        return
    for index, (fill, outline) in enumerate(_RTK_RANGE_LEGEND):
        symbol = QgsMarkerSymbol.createSimple(
            {
                "name": "circle",
                "color": fill,
                "outline_color": outline,
                "outline_width": "0.3",
                "size": "3",
            }
        )
        QgsMapLayerLegendUtils.setLegendNodeCustomSymbol(node, index, symbol)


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
    if style == catalog.STYLE_ZICAD:
        # No aerial data capture: purple, a colour of its own among the
        # regulation layers (red, orange, yellow are flight restrictions).
        return _single(_fill("150,40,150,60", "150,40,150,255", "0.5"))
    if style == catalog.STYLE_EASEMENTS:
        return _easements_renderer()
    if style == catalog.STYLE_RESIDENTIAL:
        # Light brown, the colour of built-up areas on maps.
        return _single(_fill("200,140,90,45", "170,100,50,200", "0.3"))
    if style == catalog.STYLE_SENSITIVE_SITES:
        # Magenta-red outline: places to keep away from or to warn.
        return _single(_fill("200,30,90,30", "200,30,90,230", "0.5"))
    if style == catalog.STYLE_RUNWAY:
        # Dark grey, as runways on aeronautical charts.
        return _single(_fill("70,70,70,200", "40,40,40,255", "0.2"))
    if style == catalog.STYLE_RPG:
        # Light green parcels.
        return _single(_fill("110,170,60,25", "90,140,40,200", "0.25"))
    boundary = _ADMIN_BOUNDARIES.get(style)
    if boundary is not None:
        colour, width, dashed = boundary
        symbol = QgsFillSymbol.createSimple(
            {
                "style": "no",
                "outline_color": colour,
                "outline_width": width,
                "outline_width_unit": "MM",
                "outline_style": "dash" if dashed else "solid",
            }
        )
        return _single(symbol)
    if style == catalog.STYLE_CONTOUR:
        # Thin brown lines, the usual colour of contours on maps.
        return _single(
            QgsLineSymbol.createSimple(
                {"line_color": "160,100,50,200", "line_width": "0.2"}
            )
        )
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
    if style == catalog.STYLE_ANTENNA_CONTROL:
        return _antenna_control_renderer()
    if style == catalog.STYLE_RTK_RANGE:
        return _rtk_range_renderer()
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

#: Labels of the position control, as on the Centipède map: the mount
#: point up to 1:2,500,000, the gaps up to 1:6,000,000.
CONTROL_NAME_MIN_SCALE = 2_500_000

#: Labels of the range circles (mount point along the circle), as on the
#: Centipède map.
RANGE_LABEL_MIN_SCALE = 2_500_000
CONTROL_GAP_MIN_SCALE = 6_000_000

#: Gap labels of the position control: (expression, colour, quadrant).
#: Horizontal gap in red above the point, height gap in blue below, in
#: metres with three decimals (millimetres).
_CONTROL_GAPS = (
    (
        "'↔ ' || format_number(\"dif_planimetry\", 3) || ' m'",
        (255, 50, 50),
        "AboveLeft",
    ),
    ("'↕ ' || format_number(\"dif_elev\", 3) || ' m'", (50, 50, 185), "BelowLeft"),
)


def _control_labeling(field: str):
    """Three labels around each base of the position control, as on the
    Centipède map: the mount point to the right, the horizontal gap above,
    the height gap below."""
    root = QgsRuleBasedLabeling.Rule(None)
    name = QgsPalLayerSettings()
    name.fieldName = field
    name.placement = Qgis.LabelPlacement.OverPoint
    name.quadOffset = Qgis.LabelQuadrantPosition.Right
    name.xOffset = 1.5
    text = QgsTextFormat()
    text.setSize(8)
    text.setColor(QColor(50, 50, 50))
    _halo(text)
    name.setFormat(text)
    root.appendChild(
        QgsRuleBasedLabeling.Rule(name, 0, CONTROL_NAME_MIN_SCALE, "", "mount point")
    )
    for expression, colour, quadrant in _CONTROL_GAPS:
        gap = QgsPalLayerSettings()
        gap.fieldName = expression
        gap.isExpression = True
        gap.placement = Qgis.LabelPlacement.OverPoint
        gap.quadOffset = getattr(Qgis.LabelQuadrantPosition, quadrant)
        text = QgsTextFormat()
        text.setSize(7)
        text.setColor(QColor(*colour))
        _halo(text)
        gap.setFormat(text)
        # Positional arguments: settings, maximum scale, minimum scale,
        # filter, description. No filter: also where the value is missing
        # (the expression then gives nothing to draw).
        root.appendChild(
            QgsRuleBasedLabeling.Rule(gap, 0, CONTROL_GAP_MIN_SCALE, "", "gap")
        )
    return QgsRuleBasedLabeling(root)


def _contour_labeling(field: str):
    """The altitude written along the contour lines, in metres without
    decimals, in brown with a white halo, as on topographic maps."""
    text = QgsTextFormat()
    text.setSize(7)
    text.setColor(QColor(140, 85, 40))
    _halo(text)
    settings = QgsPalLayerSettings()
    settings.fieldName = f'format_number(round("{field}"), 0)'
    settings.isExpression = True
    settings.placement = Qgis.LabelPlacement.Curved
    settings.setFormat(text)
    return QgsVectorLayerSimpleLabeling(settings)


def _range_labeling(field: str):
    """The mount point written along the range circle, as on the Centipède
    map: the label geometry is the circle of the style (same expression)."""
    text = QgsTextFormat()
    text.setSize(8)
    text.setColor(QColor(45, 45, 45, 180))
    settings = QgsPalLayerSettings()
    settings.fieldName = field
    settings.geometryGeneratorEnabled = True
    settings.geometryGenerator = RANGE_EXPRESSION
    settings.geometryGeneratorType = Qgis.GeometryType.Polygon
    settings.placement = Qgis.LabelPlacement.PerimeterCurved
    settings.scaleVisibility = True
    settings.minimumScale = RANGE_LABEL_MIN_SCALE
    settings.maximumScale = 0
    settings.setFormat(text)
    return QgsVectorLayerSimpleLabeling(settings)


def _halo(text) -> None:
    """A white halo around ``text``, readable on any map."""
    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(0.8)
    buffer.setColor(QColor(255, 255, 255, 200))
    text.setBuffer(buffer)


def labeling_for(field: str, style: str = ""):
    """Simple labelling of ``field``.

    By default (cadastral parcels): small dark grey text with a white halo,
    readable on the Plan IGN as on the aerial photographs, over the centre
    of each object. For the Centipède bases (``style`` is
    :data:`~telepilote_fr.core.layer_catalog.STYLE_RTK_BASE`), as on the
    Centipède map: dark grey text on a half-transparent white box with a
    grey outline, to the right of the point, up to
    :data:`RTK_BASE_LABEL_MIN_SCALE`. For the position control of the
    bases (:data:`~telepilote_fr.core.layer_catalog.STYLE_ANTENNA_CONTROL`):
    :func:`_control_labeling`.
    """
    if style == catalog.STYLE_ANTENNA_CONTROL:
        return _control_labeling(field)
    if style == catalog.STYLE_RTK_RANGE:
        return _range_labeling(field)
    if style == catalog.STYLE_CONTOUR:
        return _contour_labeling(field)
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
        _halo(text)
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
