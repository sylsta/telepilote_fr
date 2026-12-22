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
    QgsProperty,
    QgsRendererCategory,
    QgsRuleBasedLabeling,
    QgsRuleBasedRenderer,
    QgsSimpleMarkerSymbolLayer,
    QgsSingleSymbolRenderer,
    QgsSymbolLayer,
    QgsTextBackgroundSettings,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QCoreApplication, QSizeF
from qgis.PyQt.QtGui import QColor

from Telepilot_FR.core import layer_catalog as catalog

#: Colours (fill, outline) by UAS zone restriction.
RESTRICTION_COLOURS = {
    "PROHIBITED": ("215,25,28,110", "215,25,28,255"),
    "REQ_AUTHORISATION": ("253,141,60,100", "230,85,13,255"),
    "CONDITIONAL": ("254,217,118,100", "204,153,0,255"),
}


def fill_symbol(fill: str, outline: str, width: str = "0.4") -> QgsFillSymbol:
    """A simple fill symbol: fill and outline colours, outline width (mm)."""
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
        QgsRendererCategory(value, fill_symbol(*colours), restriction_label(value))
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
        fill_symbol("215,25,28,110", "215,25,28,255"),
        0,
        0,
        "\"limite\" ILIKE '%interdit%'",
        QCoreApplication.translate("LayerStyles", "Flight prohibited"),
    )
    limited = QgsRuleBasedRenderer.Rule(
        fill_symbol("253,141,60,90", "230,85,13,255"),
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


def _single(symbol):
    return QgsSingleSymbolRenderer(symbol)


#: Protected areas: (fill, outline, outline width in mm, dashed outline).
#: Greens for the nature protections, from the darkest (integral reserves,
#: the strictest) to the lightest; blue for the Natura 2000 bird areas,
#: olive for the biotope protection orders, brown for the hunting and
#: wildlife reserves; the regional nature parks, for information only,
#: with a dashed outline and a very light tint (a tinted legend square
#: rather than an empty one, easily taken for an unticked check box). All
#: half-transparent at most, so that the map shows through and the other
#: layers stay readable. The national parks have two symbols
#: (:func:`_national_parks_renderer`).
_PROTECTED_AREAS = {
    catalog.STYLE_PROTECTED_RIPN: ("0,77,20,120", "0,60,15,255", "0.6", False),
    catalog.STYLE_PROTECTED_RNN: ("0,137,123,60", "0,105,92,255", "0.5", False),
    catalog.STYLE_PROTECTED_RNR: ("129,199,132,60", "56,142,60,255", "0.4", False),
    catalog.STYLE_PROTECTED_RNC: ("77,182,172,60", "0,121,107,255", "0.4", False),
    catalog.STYLE_PROTECTED_APB: ("175,180,43,60", "130,119,23,255", "0.4", False),
    catalog.STYLE_PROTECTED_RNCFS: ("141,110,99,50", "93,64,55,255", "0.4", False),
    catalog.STYLE_PROTECTED_ZPS: ("66,133,244,40", "21,101,192,255", "0.4", False),
    catalog.STYLE_PROTECTED_PNR: ("104,159,56,20", "104,159,56,230", "0.6", True),
}


def _area(fill: str, outline: str, width: str, dashed: bool) -> QgsFillSymbol:
    """Fill symbol of a protected area (:data:`_PROTECTED_AREAS`)."""
    return QgsFillSymbol.createSimple(
        {
            "color": fill,
            "outline_color": outline,
            "outline_width": width,
            "outline_width_unit": "MM",
            "outline_style": "dash" if dashed else "solid",
        }
    )


def national_park_labels() -> tuple[str, str]:
    """Legend texts of the core and of the area of adhesion of the national
    parks."""
    return (
        QCoreApplication.translate("LayerStyles", "Core"),
        QCoreApplication.translate("LayerStyles", "Area of adhesion"),
    )


def _national_parks_renderer():
    """National parks: the core in solid green, the area of adhesion (where
    the charter of the park applies, not the rules of the core) with a
    dashed outline and a light tint. Told apart by the INPN code of the
    site (:data:`~Telepilot_FR.core.layer_catalog.PN_CORE_FILTER`)."""
    core_label, adhesion_label = national_park_labels()
    root = QgsRuleBasedRenderer.Rule(None)
    # Positional arguments: symbol, maximum scale, minimum scale, filter,
    # label.
    root.appendChild(
        QgsRuleBasedRenderer.Rule(
            _area("46,125,50,70", "27,94,32,255", "0.6", False),
            0,
            0,
            catalog.PN_CORE_FILTER,
            core_label,
        )
    )
    root.appendChild(
        QgsRuleBasedRenderer.Rule(
            _area("46,125,50,20", "46,125,50,220", "0.5", True),
            0,
            0,
            catalog.PN_ADHESION_FILTER,
            adhesion_label,
        )
    )
    return QgsRuleBasedRenderer(root)


def activity_category_labels() -> dict[str, str]:
    """Legend texts of the categories of the activity or interest areas
    (:data:`~Telepilot_FR.core.layer_catalog.ACTIVITY_CATEGORIES`), keyed
    by the value of the field, plus ``""`` for a category unknown to the
    plugin (one added to the BD TOPO later)."""
    return {
        "Administratif ou militaire": QCoreApplication.translate(
            "LayerStyles", "Administrative or military"
        ),
        "Santé": QCoreApplication.translate("LayerStyles", "Health"),
        "Science et enseignement": QCoreApplication.translate(
            "LayerStyles", "Science and education"
        ),
        "Sport": QCoreApplication.translate("LayerStyles", "Sport"),
        "Culture et loisirs": QCoreApplication.translate(
            "LayerStyles", "Culture and leisure"
        ),
        "Industriel et commercial": QCoreApplication.translate(
            "LayerStyles", "Industry and trade"
        ),
        "Religieux": QCoreApplication.translate("LayerStyles", "Religious"),
        "Gestion des eaux": QCoreApplication.translate(
            "LayerStyles", "Water management"
        ),
        "": QCoreApplication.translate("LayerStyles", "Other"),
    }


#: Activity or interest areas: outline colour of each category (fill: the
#: same colour, nearly transparent). Reds for the places a remote pilot
#: keeps the furthest from (administrative and military sites, among which
#: prisons; hospitals and their helicopters), orange for the schools, the
#: magenta red of the former single style for the sport grounds (crowds),
#: then quieter colours. Grey for a category unknown to the plugin.
_ACTIVITY_COLOURS = {
    "Administratif ou militaire": "150,20,40",
    "Santé": "215,40,40",
    "Science et enseignement": "230,120,0",
    "Sport": "200,30,90",
    "Culture et loisirs": "140,70,170",
    "Industriel et commercial": "120,90,60",
    "Religieux": "70,90,150",
    "Gestion des eaux": "0,120,140",
    "": "110,110,110",
}


def _activity_areas_renderer():
    """Activity or interest areas: one rule per category (field
    :data:`~Telepilot_FR.core.layer_catalog.ACTIVITY_FIELD`), each with its
    check box in the legend, so that the categories of no use for a flight
    (sport grounds, water works...) can be hidden; a last rule (ELSE) draws
    the objects of a category the plugin does not know yet."""
    labels = activity_category_labels()
    root = QgsRuleBasedRenderer.Rule(None)
    for value in (*catalog.ACTIVITY_CATEGORIES, ""):
        colour = _ACTIVITY_COLOURS[value]
        symbol = fill_symbol(f"{colour},30", f"{colour},230", "0.5")
        if value:
            # Quotes doubled: a value with an apostrophe stays an SQL string.
            quoted = value.replace("'", "''")
            expression = f"\"{catalog.ACTIVITY_FIELD}\" = '{quoted}'"
            rule = QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, labels[value])
        else:
            rule = QgsRuleBasedRenderer.Rule(symbol, 0, 0, "", labels[value])
            rule.setIsElse(True)
        root.appendChild(rule)
    return QgsRuleBasedRenderer(root)


def public_forest_labels() -> tuple[str, str]:
    """Legend texts of the forests of the State and of the other public
    forests."""
    return (
        QCoreApplication.translate("LayerStyles", "State forest (domaniale)"),
        QCoreApplication.translate("LayerStyles", "Other public forest"),
    )


def _public_forests_renderer():
    """Public forests: a dark green outline over a light tint for the
    forests of the State, a dashed one for the other public forests (both
    managed by the ONF). The ELSE rule draws the other ones, whatever the
    value of the flag."""
    state_label, other_label = public_forest_labels()
    root = QgsRuleBasedRenderer.Rule(None)
    root.appendChild(
        QgsRuleBasedRenderer.Rule(
            _area("56,118,29,35", "39,89,19,240", "0.6", False),
            0,
            0,
            catalog.PUBLIC_FORESTS_STATE_FILTER,
            state_label,
        )
    )
    other = QgsRuleBasedRenderer.Rule(
        _area("56,118,29,15", "56,118,29,220", "0.5", True), 0, 0, "", other_label
    )
    other.setIsElse(True)
    root.appendChild(other)
    return QgsRuleBasedRenderer(root)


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


#: Key of the rule of the range circles in the renderer of the Centipède
#: bases (:func:`set_range_min_scale` finds it by this key).
RANGE_RULE_KEY = "telepilote_fr_rtk_range"

#: Diameter, in millimetres on the map, of the circle of the range around
#: a Centipède base: the range on the ground, whatever the CRS of the map.
#: The base is taken to Web Mercator, where a distance on the ground is
#: stretched by 1 / cos(latitude), moved north by the range so stretched,
#: and both points are taken to the CRS of the map: their distance is the
#: radius in map units (about 1 % off over 50 km). Map units are turned
#: into millimetres with the scale: directly for a projected CRS in metres;
#: for a CRS in degrees (told by the radius itself: a range of at least
#: 5 km is more than 5,000 metres but less than 2 degrees; @map_units would
#: depend on the language), with the metres per degree that QGIS itself
#: uses to compute the scale of such a map (QgsScaleCalculator, default
#: method: east-west distance at the middle latitude, WGS 84 ellipsoid,
#: radius of curvature times pi - 2 |latitude|, over 180 degrees), not the
#: true length of a degree: only this one gives the size on the screen. The
#: range comes from the global variable set by the settings, 50 km when
#: missing. Without a feature (the icon of the legend) the expression gives
#: nothing and QGIS uses the fixed size of the symbol: a small circle.
RANGE_SIZE_EXPRESSION = (
    f"with_variable('r', coalesce(@{catalog.RTK_RANGE_VARIABLE}, "
    f"{catalog.DEFAULT_RTK_RANGE_KM}) * 1000, "
    "with_variable('p', transform($geometry, @layer_crs, 'EPSG:3857'), "
    "with_variable('lat', y(transform($geometry, @layer_crs, 'EPSG:4326')), "
    "with_variable('d', distance("
    "transform(@p, 'EPSG:3857', @map_crs), "
    "transform(translate(@p, 0, @r / cos(radians(@lat))), 'EPSG:3857', @map_crs)"
    "), "
    "2 * @d * 1000 / @map_scale * if(@d < 100, "
    "with_variable('c', radians(y(@map_extent_center)), "
    "6378137 * (1 - 0.00669438) / (1 - 0.00669438 * sin(@c) ^ 2) ^ 1.5 "
    "* (pi() - 2 * abs(@c)) / 180), 1)))))"
)

#: Size of the circle in the legend, in millimetres (fixed size of the
#: symbol, used when :data:`RANGE_SIZE_EXPRESSION` gives nothing).
RANGE_LEGEND_SIZE = "3"

#: Range circles, as the "Buffer 50km" of the Centipède map (GetStyles):
#: (filter, fill, outline, outline width in mm), then the fill and outline
#: of the legend icon. Very light on the map, so that overlapping circles
#: stay readable; stronger in the legend, where a circle that light would
#: not be seen. Active bases in green, bases off in ochre with an orange
#: outline.
_RTK_RANGE_STATES = (
    (
        "\"ping\" = 'active'",
        "102,214,21,26",
        "35,35,35,26",
        "0.26",
        "102,214,21,90",
        "60,120,20,255",
    ),
    (
        "\"ping\" = 'eteinte'",
        "202,177,16,7",
        "255,128,9,38",
        "0.53",
        "202,177,16,60",
        "255,128,9,255",
    ),
)

#: How far around the map the bases are read, so that the circle of a base
#: just outside it is drawn: the largest range of the settings (100 km),
#: with the stretch of Web Mercator in metropolitan France (QGIS 3.36 and
#: later; earlier versions read the bases on the map only).
RANGE_EXTENT_BUFFER_M = 150_000


def _property_key(name: str):
    """Key of a data-defined property of a symbol layer (QGIS 3.34 to 4)."""
    scoped = getattr(QgsSymbolLayer, "Property", None)
    if scoped is not None and hasattr(scoped, name):
        return getattr(scoped, name)
    return getattr(QgsSymbolLayer, f"Property{name}")


def _when_feature(map_value: str, legend_value: str) -> QgsProperty:
    """``map_value`` when a feature is drawn, ``legend_value`` for the icon
    of the legend (no feature)."""
    return QgsProperty.fromExpression(
        f"if($geometry IS NULL, '{legend_value}', '{map_value}')"
    )


def _range_symbol(fill, outline, width, legend_fill, legend_outline):
    """The circle of the range of a base (see :data:`RANGE_SIZE_EXPRESSION`)."""
    circle = QgsSimpleMarkerSymbolLayer.create(
        {
            "name": "circle",
            "color": legend_fill,
            "outline_color": legend_outline,
            "outline_width": width,
            "size": RANGE_LEGEND_SIZE,
        }
    )
    properties = circle.dataDefinedProperties()
    properties.setProperty(
        _property_key("Size"), QgsProperty.fromExpression(RANGE_SIZE_EXPRESSION)
    )
    properties.setProperty(_property_key("FillColor"), _when_feature(fill, legend_fill))
    properties.setProperty(
        _property_key("StrokeColor"), _when_feature(outline, legend_outline)
    )
    circle.setDataDefinedProperties(properties)
    # Drawn first, under the points of the bases (symbol levels).
    circle.setRenderingPass(0)
    symbol = QgsMarkerSymbol([circle])
    if hasattr(symbol, "setExtentBuffer"):
        symbol.setExtentBuffer(RANGE_EXTENT_BUFFER_M)
        symbol.setExtentBufferSizeUnit(Qgis.RenderUnit.MetersInMapUnits)
    return symbol


def range_label() -> str:
    """Legend text of the range circles."""
    return QCoreApplication.translate("LayerStyles", "Range")


def _range_rule(min_scale: int):
    """The rule of the range circles: one child per state of the base.

    It has its own check box in the legend, to hide the circles and keep
    the bases, and is drawn from ``min_scale`` (the settings).
    """
    rule = QgsRuleBasedRenderer.Rule(None, 0, min_scale, "", range_label())
    rule.setRuleKey(RANGE_RULE_KEY)
    labels = rtk_base_state_labels()
    # Active, then off (the labels of rtk_base_state_labels: off first).
    for state, label in zip(_RTK_RANGE_STATES, (labels[1], labels[0])):
        expression, *colours = state
        rule.appendChild(
            QgsRuleBasedRenderer.Rule(_range_symbol(*colours), 0, 0, expression, label)
        )
    return rule


#: Custom property of a layer tree node listing the keys of its unfolded
#: legend nodes (read by QGIS's layer tree view).
EXPANDED_LEGEND_NODES = "expandedLegendNodes"


def unfold_range_legend(node) -> None:
    """Unfold the "Range" entry in the legend of the Centipède bases, so
    that its two circles (active, off bases) are seen at once.

    :param node: the QgsLayerTreeLayer of the layer. QGIS keeps the keys
        of the unfolded legend entries in a custom property of the node
        (saved with the project); the key of the range rule is added to it.
    """
    if node is None:
        return
    keys = node.customProperty(EXPANDED_LEGEND_NODES) or []
    if isinstance(keys, str):
        keys = [keys]
    keys = list(keys)
    if RANGE_RULE_KEY not in keys:
        node.setCustomProperty(EXPANDED_LEGEND_NODES, [*keys, RANGE_RULE_KEY])


def range_rule_of(layer):
    """The rule of the range circles of a layer of the Centipède bases, or
    ``None`` (another renderer, or a layer of an earlier version)."""
    renderer = layer.renderer() if layer is not None else None
    if not isinstance(renderer, QgsRuleBasedRenderer):
        return None
    return renderer.rootRule().findRuleByKey(RANGE_RULE_KEY)


def set_range_min_scale(layer, scale: int) -> bool:
    """Draw the range circles of ``layer`` from the scale ``scale``.

    :return: True if the layer has range circles.
    """
    rule = range_rule_of(layer)
    if rule is None:
        return False
    rule.setMinimumScale(scale)
    layer.triggerRepaint()
    return True


def _rtk_base_renderer(range_min_scale: int = catalog.DEFAULT_RANGE_MIN_SCALE):
    """One rule per state of the base, as on the Centipède map, after the
    rule of the range circles (:func:`_range_rule`), drawn under them.

    A base with a fault reported ("bug") may also match another rule: its
    black circle is drawn last, on top (feature order on "bug", see
    :func:`apply_style`).
    """
    root = QgsRuleBasedRenderer.Rule(None)
    root.appendChild(_range_rule(range_min_scale))
    # No zip(strict=): new in Python 3.10 (QGIS on macOS bundles 3.9); the
    # QGIS test of this style checks that every state has its label.
    for (expression, fill, outline, width, size), label in zip(
        _RTK_BASE_STATES, rtk_base_state_labels()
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
        # Drawn after every circle (symbol levels).
        symbol.symbolLayer(0).setRenderingPass(1)
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, label))
    renderer = QgsRuleBasedRenderer(root)
    renderer.setUsingSymbolLevels(True)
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
        return _single(fill_symbol("150,40,150,60", "150,40,150,255", "0.5"))
    if style == catalog.STYLE_RESIDENTIAL:
        # Light brown, the colour of built-up areas on maps.
        return _single(fill_symbol("200,140,90,45", "170,100,50,200", "0.3"))
    if style == catalog.STYLE_SENSITIVE_SITES:
        # Places to keep away from or to warn: one colour and one legend
        # check box per category.
        return _activity_areas_renderer()
    if style == catalog.STYLE_RUNWAY:
        # Dark grey, as runways on aeronautical charts.
        return _single(fill_symbol("70,70,70,200", "40,40,40,255", "0.2"))
    if style == catalog.STYLE_PUBLIC_FORESTS:
        return _public_forests_renderer()
    if style == catalog.STYLE_RPG:
        # Light green parcels.
        return _single(fill_symbol("110,170,60,25", "90,140,40,200", "0.25"))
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
    if style == catalog.STYLE_OUTLINE:
        # A very light tint (10 %) rather than no fill: on the map the
        # objects stay see-through, and their legend symbol in the layer
        # tree is a tinted square, not an empty one easily taken for an
        # unticked check box.
        return _single(fill_symbol("90,90,90,26", "90,90,90,255", "0.3"))
    if style == catalog.STYLE_PROTECTED_PN:
        return _national_parks_renderer()
    area = _PROTECTED_AREAS.get(style)
    if area is not None:
        return _single(_area(*area))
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
    halo(text)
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
        halo(text)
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
    halo(text)
    settings = QgsPalLayerSettings()
    settings.fieldName = f'format_number(round("{field}"), 0)'
    settings.isExpression = True
    settings.placement = Qgis.LabelPlacement.Curved
    settings.setFormat(text)
    return QgsVectorLayerSimpleLabeling(settings)


def halo(text) -> None:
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
    :data:`~Telepilot_FR.core.layer_catalog.STYLE_RTK_BASE`), as on the
    Centipède map: dark grey text on a half-transparent white box with a
    grey outline, to the right of the point, up to
    :data:`RTK_BASE_LABEL_MIN_SCALE`. For the position control of the
    bases (:data:`~Telepilot_FR.core.layer_catalog.STYLE_ANTENNA_CONTROL`):
    :func:`_control_labeling`.
    """
    if style == catalog.STYLE_ANTENNA_CONTROL:
        return _control_labeling(field)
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
        halo(text)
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
