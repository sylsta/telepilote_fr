# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""GeoJSON and KML files of flight zones, for people and tools without the
plugin ("Export the zones" of the Flight zones tab; the GeoPackage is written
by gui/map_layers.py).

A file holds the outlines, the take-off points and the rings of the
third-party exclusion, as :class:`Item` objects whose geometries are GeoJSON
dictionaries in WGS 84 (GeoJSON's and KML's own reference system).

Pure Python, unit tested.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from xml.sax.saxutils import escape, quoteattr

OUTLINE, TAKEOFF, EXCLUSION = "outline", "takeoff", "exclusion"
LAYERS = (OUTLINE, TAKEOFF, EXCLUSION)


@dataclass
class Item:
    """One object of an export.

    :ivar layer: :data:`OUTLINE`, :data:`TAKEOFF` or :data:`EXCLUSION`.
    :ivar geometry: GeoJSON geometry: ``Point``, ``Polygon`` or
        ``MultiPolygon``.
    :ivar name: the name shown (KML) and written as property (GeoJSON).
    :ivar properties: the other attributes.
    :ivar colour: ``"r,g,b"`` of the KML style.
    """

    layer: str
    geometry: dict
    name: str
    properties: dict = field(default_factory=dict)
    colour: str = "0,120,90"


def to_geojson(items) -> str:
    """One FeatureCollection; the property ``layer`` tells outlines, take-off
    points and rings apart."""
    features = [
        {
            "type": "Feature",
            "properties": {"layer": item.layer, "name": item.name, **item.properties},
            "geometry": item.geometry,
        }
        for item in items
    ]
    return json.dumps(
        {"type": "FeatureCollection", "features": features},
        ensure_ascii=False,
        indent=1,
    )


# ----------------------------------------------------------------------
# KML
# ----------------------------------------------------------------------
def _kml_colour(colour: str, alpha: int) -> str:
    """``"r,g,b"`` as KML writes it: ``aabbggrr`` in hexadecimal."""
    red, green, blue = (int(part) for part in colour.split(","))
    return f"{alpha:02x}{blue:02x}{green:02x}{red:02x}"


def _coordinates(points) -> str:
    return " ".join(f"{point[0]:.7f},{point[1]:.7f}" for point in points)


def _kml_polygon(rings) -> str:
    """A polygon from its GeoJSON rings: the first outside, the others holes."""
    parts = ["<Polygon>"]
    for index, ring in enumerate(rings):
        tag = "outerBoundaryIs" if index == 0 else "innerBoundaryIs"
        parts.append(
            f"<{tag}><LinearRing><coordinates>{_coordinates(ring)}"
            f"</coordinates></LinearRing></{tag}>"
        )
    parts.append("</Polygon>")
    return "".join(parts)


def _kml_geometry(geometry: dict) -> str:
    kind, coordinates = geometry["type"], geometry["coordinates"]
    if kind == "Point":
        return (
            f"<Point><coordinates>{_coordinates([coordinates])}</coordinates></Point>"
        )
    if kind == "Polygon":
        return _kml_polygon(coordinates)
    if kind == "MultiPolygon":
        polygons = "".join(_kml_polygon(rings) for rings in coordinates)
        return f"<MultiGeometry>{polygons}</MultiGeometry>"
    raise ValueError(f"Geometry not handled: {kind}")


def to_kml(items, title: str, folders: dict[str, str]) -> str:
    """A KML document (Google Earth, most drone applications) with one folder
    per kind of object.

    :param folders: name of the folder of each of :data:`LAYERS`.
    """
    items = list(items)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<kml xmlns="http://www.opengis.net/kml/2.2">',
        f"<Document><name>{escape(title)}</name>",
    ]
    styles: dict[tuple, str] = {}
    for item in items:
        key = (item.layer, item.colour)
        if key in styles:
            continue
        styles[key] = identifier = f"s{len(styles)}"
        fill = 0x22 if item.layer == OUTLINE else 0x44
        lines.append(
            f'<Style id="{identifier}">'
            f"<LineStyle><color>{_kml_colour(item.colour, 0xFF)}</color>"
            f"<width>{2 if item.layer == OUTLINE else 1}</width></LineStyle>"
            f"<PolyStyle><color>{_kml_colour(item.colour, fill)}</color></PolyStyle>"
            f"<IconStyle><color>{_kml_colour(item.colour, 0xFF)}</color></IconStyle>"
            "</Style>"
        )
    for layer in LAYERS:
        chosen = [item for item in items if item.layer == layer]
        if not chosen:
            continue
        lines.append(f"<Folder><name>{escape(folders.get(layer, layer))}</name>")
        for item in chosen:
            data = "".join(
                f"<Data name={quoteattr(str(key))}>"
                f"<value>{escape(str(value))}</value></Data>"
                for key, value in item.properties.items()
                if value not in (None, "")
            )
            lines.append(
                f"<Placemark><name>{escape(item.name)}</name>"
                f"<styleUrl>#{styles[(item.layer, item.colour)]}</styleUrl>"
                + (f"<ExtendedData>{data}</ExtendedData>" if data else "")
                + _kml_geometry(item.geometry)
                + "</Placemark>"
            )
        lines.append("</Folder>")
    lines.append("</Document></kml>")
    return "\n".join(lines) + "\n"
