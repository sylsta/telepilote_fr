# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The catalogue of the layers offered by the Layers tab.

Each entry describes one layer of an online service (WMTS, WMS, WFS or XYZ
tiles) or
the UAS geographical zones of the SIA imported from a file: where it comes
from, how to ask the service for it, its licence and how it is shown.
The Layers tab lists the entries by theme and adds the chosen ones to the
project; :func:`qgis_uri` builds the data source string QGIS needs.

Sources (checked in December 2026, see the documentation for details)
--------------------------------------------------------------------
* **Géoplateforme of the IGN** (``data.geopf.fr``): WMTS tiles for the base
  maps, the relief, the drone restriction map, the ZICAD and the cadastre;
  WFS objects for the drone restrictions, BD TOPO obstacles, cadastral
  parcels and geodetic marks. Open access, no key; the WFS is limited to
  30 requests per second per IP address, so every WFS layer is restricted
  to the extent of the map, and the heavy ones are shown only from a
  given scale;
* **PatriNat** (OFB, MNHN, CNRS, IRD), on the Géoplateforme WFS: the
  protected natural areas (national parks, nature reserves, biotope
  protection orders, Natura 2000 bird areas...), the reference data of
  the INPN. The INPN's own WMS (inpn.mnhn.fr, ws.carmencarto.fr) is not
  used: it was unreliable (server errors in December 2026, after a cyber
  attack on the MNHN servers earlier in 2026), while the Géoplateforme serves the
  same data with the other layers;
* **Centipède RTK** (``map.centipede-rtk.org``, Lizmap): WFS of the GNSS
  base stations, Open Database License;
* **OpenStreetMap** (``tile.openstreetmap.org``): the standard map, as XYZ
  tiles, © OpenStreetMap contributors (data under the ODbL). Its tile
  usage policy (https://operations.osmfoundation.org/policies/tiles/)
  allows viewing in QGIS with the attribution, but forbids bulk
  downloading: it is never taken into the offline areas
  (core/offline.py);
* **SIA** (French aeronautical information service): the UAS geographical
  zones, published every 28 days (AIRAC cycle) as a ZIP file to download
  from its shop; imported by :mod:`Telepilot_FR.core.sia`.

The data is shown as published: Télépilote FR adds no information, and the
regulatory layers are for geo-awareness only (see the documentation).

Pure Python, unit tested. Titles and descriptions are marked with
:func:`QT_TRANSLATE_NOOP` and translated by the GUI.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote


def QT_TRANSLATE_NOOP(context: str, text: str) -> str:  # noqa: N802 - Qt name
    """Mark ``text`` for translation without translating it here.

    The translation tools collect the literal strings of these calls; the
    GUI translates them with ``QCoreApplication.translate(CONTEXT, text)``.
    """
    return text


#: Translation context of the titles, descriptions and themes below.
CONTEXT = "Layers"

#: Kinds of sources.
WMTS, WMS, WFS, SIA, XYZ = "wmts", "wms", "wfs", "sia", "xyz"

#: Services.
GEOPF_WMTS = "https://data.geopf.fr/wmts"
GEOPF_WMS = "https://data.geopf.fr/wms-r/wms"
#: WMS of the Géoplateforme drawn from vector data ("wms-v"), distinct from
#: the raster one above. QGIS adds the request parameters itself.
GEOPF_WMS_VECTOR = "https://data.geopf.fr/wms-v/wms"
GEOPF_WFS = "https://data.geopf.fr/wfs/ows"
CENTIPEDE_WFS = "https://map.centipede-rtk.org/index.php/lizmap/service/cent/centipede"
#: Lizmap project "centipede_control" of Centipède: control of the declared
#: position of the bases against the position they broadcast (RTCM3).
CENTIPEDE_CONTROL_WFS = (
    "https://map.centipede-rtk.org/index.php/lizmap/service/cent/centipede_control"
)

#: Licences and attributions.
LICENCE_OUVERTE = "Licence Ouverte / Open Licence 2.0 (Etalab)"
ODBL = "Open Database License (ODbL) 1.0"
IGN = "IGN – Géoplateforme"
OSM = "© OpenStreetMap contributors"
#: Address of the standard OpenStreetMap tiles.
OSM_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
PATRINAT = "PatriNat (OFB, MNHN) – IGN Géoplateforme"
#: Public forests: delimited by the Office national des forêts.
ONF = "ONF – IGN Géoplateforme"
#: The INPN data are open data, free of charge, with no named licence on
#: data.gouv.fr ("Other (Open)"): the source must be cited.
LICENCE_INPN = QT_TRANSLATE_NOOP("Layers", "Open data of the INPN (source to be cited)")

#: Themes, in one single order used everywhere: the sections of the Layers
#: page from top to bottom, and the theme sub-groups of the project from the
#: top of the layer tree to the bottom. What must stay visible on the map
#: (regulation, obstacles) comes first, so that it is drawn above the rest;
#: the base maps come last, at the bottom. The page thus shows the themes
#: in the order in which the user finds them in the layer tree.
THEMES: tuple[tuple[str, str], ...] = (
    ("regulation", QT_TRANSLATE_NOOP("Layers", "Regulation")),
    ("protected", QT_TRANSLATE_NOOP("Layers", "Protected areas")),
    ("population", QT_TRANSLATE_NOOP("Layers", "Population and sensitive sites")),
    ("obstacles", QT_TRANSLATE_NOOP("Layers", "Obstacles and buildings")),
    ("geodesy", QT_TRANSLATE_NOOP("Layers", "RTK and geodesy")),
    ("cadastre", QT_TRANSLATE_NOOP("Layers", "Cadastre and administrative boundaries")),
    ("relief", QT_TRANSLATE_NOOP("Layers", "Relief")),
    ("base", QT_TRANSLATE_NOOP("Layers", "Base maps")),
)

#: Order of the theme sub-groups in the project, from the top of the layer
#: tree to the bottom. Derived from THEMES, so that the page and the layer
#: tree can never disagree.
GROUP_ORDER: tuple[str, ...] = tuple(key for key, _ in THEMES)

#: Vector styles applied by the GUI (see gui/layer_styles.py).
STYLE_DRONE_RESTRICTIONS = "drone_restrictions"
STYLE_UAS_ZONES = "uas_zones"
STYLE_OBSTACLE_LINE = "obstacle_line"
STYLE_OBSTACLE_POINT = "obstacle_point"
STYLE_OUTLINE = "outline"
# One symbol per kind of reference point, so that they can be told apart
# when shown together (shape and colour both differ).
STYLE_GEODESY_RDF = "geodesy_rdf"
STYLE_GEODESY_RBF = "geodesy_rbf"
STYLE_LEVELLING = "levelling"
STYLE_ZICAD = "zicad"
STYLE_CONTOUR = "contour"
STYLE_ADMIN_REGION = "admin_region"
STYLE_ADMIN_DEPARTEMENT = "admin_departement"
STYLE_ADMIN_EPCI = "admin_epci"
STYLE_ADMIN_COMMUNE = "admin_commune"
STYLE_RESIDENTIAL = "residential"
STYLE_SENSITIVE_SITES = "sensitive_sites"
STYLE_RUNWAY = "runway"
STYLE_RPG = "rpg"
STYLE_PUBLIC_FORESTS = "public_forests"

STYLE_RGP = "rgp"
STYLE_RTK_BASE = "rtk_base"
STYLE_ANTENNA_CONTROL = "antenna_control"
# Protected areas: one style per kind, so that they can be told apart
# when shown together.
STYLE_PROTECTED_PN = "protected_pn"
STYLE_PROTECTED_RNN = "protected_rnn"
STYLE_PROTECTED_ZPS = "protected_zps"
STYLE_PROTECTED_RIPN = "protected_ripn"
STYLE_PROTECTED_RNR = "protected_rnr"
STYLE_PROTECTED_RNC = "protected_rnc"
STYLE_PROTECTED_APB = "protected_apb"
STYLE_PROTECTED_RNCFS = "protected_rncfs"
STYLE_PROTECTED_PNR = "protected_pnr"

#: Field of the protected areas (INPN schema, common to the PatriNat
#: feature types) written as their label: the name of the site.
PROTECTED_LABEL_FIELD = "nom_site"

#: Protected areas with many or detailed polygons are drawn from this scale
#: denominator, so that the whole of France is not asked to the WFS.
PROTECTED_MIN_SCALE = 1_000_000

#: National parks: the INPN code ("id_mnhn") tells the core (FR33...) from
#: the area of adhesion (FR34...); the integral reserves (FR35...), also in
#: the feature type, have their own layer.
PN_CORE_FILTER = "\"id_mnhn\" LIKE 'FR33%'"
PN_ADHESION_FILTER = "\"id_mnhn\" LIKE 'FR34%'"
PN_SUBSET = f"{PN_CORE_FILTER} OR {PN_ADHESION_FILTER}"

#: Categories of the activity or interest areas of the BD TOPO (field
#: "categorie"), the most useful to a remote pilot first. The eight values
#: of the feature type, read on the WFS of the Géoplateforme on 21 December
#: 2026 (no object without a category). Each one is a rule of the style of
#: the layer, with its own check box in the legend: the stadiums, swimming
#: pools or water works that clutter the map are hidden there, without
#: changing what the checks look at (core/verification.py keeps them all).
ACTIVITY_FIELD = "categorie"
ACTIVITY_CATEGORIES = (
    "Administratif ou militaire",
    "Santé",
    "Science et enseignement",
    "Sport",
    "Culture et loisirs",
    "Industriel et commercial",
    "Religieux",
    "Gestion des eaux",
)

#: Public forests (ONF, Géoplateforme WFS): name, code and "domaniale"
#: flag (``cdom_frt``: OUI for the forests of the State, NON for the other
#: public forests: communal, departmental, of public bodies). Read on
#: 21 December 2026.
PUBLIC_FORESTS_NAME_FIELD = "llib_frt"
PUBLIC_FORESTS_CODE_FIELD = "iidtn_frt"
PUBLIC_FORESTS_STATE_FIELD = "cdom_frt"
PUBLIC_FORESTS_STATE_FILTER = "\"cdom_frt\" = 'OUI'"

#: Range drawn around each Centipède base, in km, by default (the "Buffer
#: 50km" of the Centipède map); set in the settings.
DEFAULT_RTK_RANGE_KM = 50
#: QGIS global expression variable holding the range in km: the style of
#: the bases reads it, so that a new value is drawn at once, without
#: touching the layer (preferences.set_rtk_range_km).
RTK_RANGE_VARIABLE = "telepilote_fr_rtk_range_km"

#: Scale denominator from which the contour lines (objects) are drawn, by
#: default; set in the settings (preferences.contour_min_scale).
DEFAULT_CONTOUR_MIN_SCALE = 25_000

#: Scale denominator from which the range circles of the Centipède bases
#: are drawn, by default (a rule of the layer's style, see
#: gui/layer_styles.py); set in the settings (preferences.range_min_scale).
#: At 1:3,000,000 a circle of 50 km is about 33 mm across on screen, with
#: metropolitan France on screen; beyond, the 2,000 or so circles overlap
#: into an unreadable patch. No limit when zooming in: even when the
#: circle is larger than the screen, its tint still tells whether the
#: place is within the range of a base.
DEFAULT_RANGE_MIN_SCALE = 3_000_000


@dataclass(frozen=True)
class LayerSource:
    """One entry of the catalogue.

    :ivar id: stable identifier (remembered in the settings and written in
        the project as a layer property, to recognise the layer later).
    :ivar theme: key of :data:`THEMES`.
    :ivar title: name of the layer in the page and in the project.
    :ivar description: one sentence shown as tooltip.
    :ivar kind: :data:`WMTS`, :data:`WMS`, :data:`WFS` or :data:`SIA`.
    :ivar url: service address (without parameters).
    :ivar layer: layer name (WMTS, WMS) or feature type (WFS).
    :ivar fmt: image format (WMTS, WMS).
    :ivar tile_matrix_set: tile matrix set (WMTS).
    :ivar style: style name (WMTS, WMS).
    :ivar crs: CRS asked to the service.
    :ivar wfs_version: WFS version spoken by the service.
    :ivar min_scale: scale denominator from which the layer is drawn (0:
        always); used for the heavy WFS layers.
    :ivar opacity: layer opacity, 0 to 1.
    :ivar vector_style: key of the vector style (WFS, SIA).
    :ivar licence: licence of the data.
    :ivar attribution: producer, shown in the layer metadata.
    :ivar flight_prep: part of the "flight preparation" set.
    :ivar legend: the service publishes a real legend for the layer. When
        False (its LegendURL is a generic placeholder image), the layer is
        added without legend, so that the layer tree shows no empty "no
        legend available" box under it.
    :ivar geometry_type: WFS only. When set (``"Point"``…), the whole
        feature type is downloaded at once as GeoJSON and read by the OGR
        provider, restricted to that geometry type, instead of being asked
        page by page to the QGIS WFS provider. For small feature types
        whose schema declares a generic geometry (``gml:GeometryPropertyType``):
        the WFS provider then guesses the geometry type from a sample
        feature, and when the guess fails the layer is added as a table
        without geometry (no check box in the layer tree, nothing drawn).
        The Géoplateforme does not offer the ``IsPoint`` filter functions
        that would let QGIS ask for one geometry type only, hence the
        GeoJSON route. Keep it for layers of a few thousand objects at most.
    :ivar download_whole: with ``geometry_type``: False for large feature
        types (more than a few thousand objects), which cannot be
        downloaded whole. They are read by the WFS driver of GDAL through
        the OGR provider instead: the objects are still requested for the
        extent of the map only (GDAL turns the spatial filter of QGIS into
        a BBOX, in pages), and the geometry type is forced by the OGR
        provider (``geometrytype``), so it no longer depends on a sample
        object. ``uniqueGeometryType=yes`` tells the OGR provider that every
        object has that type, so that it does not read the whole feature
        type to count the objects.
    :ivar has_z: WFS layers read by the QGIS WFS provider: True when the
        objects have Z values while the schema of the feature type does not
        say so (ZICAD, most BD TOPO layers, read on the Géoplateforme WFS on
        22 December 2026). QGIS 4 then warns "Received feature geometry has Z
        values but the layer type does not"; ``forceInitialGetFeature`` makes
        it take the geometry type from a first object instead. QGIS 3 has
        neither the warning nor the setting, and ignores it.
    :ivar label_field: vector layers: the field written as a label on each
        object ("": no label). The labels follow the visibility scale of the
        layer.
    :ivar subset: vector layers: a QGIS expression keeping only some of the
        objects (the layer's subset string). The WFS provider turns it into
        an OGC filter, so that only those objects are asked from the
        service.
    """

    id: str
    theme: str
    title: str
    description: str
    kind: str
    url: str = ""
    layer: str = ""
    fmt: str = "image/png"
    tile_matrix_set: str = ""
    style: str = "normal"
    crs: str = "EPSG:3857"
    wfs_version: str = "2.0.0"
    min_scale: int = 0
    opacity: float = 1.0
    vector_style: str = ""
    licence: str = LICENCE_OUVERTE
    attribution: str = IGN
    flight_prep: bool = False
    legend: bool = True
    geometry_type: str = ""
    download_whole: bool = True
    has_z: bool = False
    label_field: str = ""
    subset: str = ""


#: The entries are grouped by theme, in THEMES order, and inside each theme
#: the layers of the "flight preparation" set (ticked by default) come
#: first, so that they head their section of the page: the order of the
#: entries is the order of the page (and of flight_prep_ids()). One
#: exception, asked for: in "RTK and geodesy", the RGP stations come right
#: after the two Centipède layers, before the public geodetic data.
CATALOG: tuple[LayerSource, ...] = (
    # --- Regulation ------------------------------------------------------
    LayerSource(
        id="sia_uas_zones",
        theme="regulation",
        title=QT_TRANSLATE_NOOP("Layers", "UAS geographical zones (SIA)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Official UAS geographical zones of the SIA (ED-269), with their "
            "restriction, reasons and vertical limits. Imported from the ZIP "
            "file published every 28 days by the SIA.",
        ),
        kind=SIA,
        opacity=0.6,
        vector_style=STYLE_UAS_ZONES,
        licence=QT_TRANSLATE_NOOP("Layers", "Free download from the SIA"),
        attribution="SIA – DGAC",
        flight_prep=True,
    ),
    LayerSource(
        id="zicad",
        theme="regulation",
        title=QT_TRANSLATE_NOOP("Layers", "No aerial data capture zones"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Zones where capturing data from an aircraft (photos, video, "
            "sensors) is forbidden without a derogation, even where flying is "
            "allowed.",
        ),
        # The zones as objects (the decree of each zone in the attributes),
        # instead of the WMTS image of the same name.
        kind=WFS,
        has_z=True,
        url=GEOPF_WFS,
        layer="ORTHOIMAGERY.ORTHOPHOS.RESTRICTEDAREAS:arrete",
        crs="EPSG:2154",
        attribution="SGDSN – IGN",
        vector_style=STYLE_ZICAD,
        min_scale=5_000_000,
        flight_prep=True,
    ),
    LayerSource(
        id="drone_restrictions_objects",
        theme="regulation",
        title=QT_TRANSLATE_NOOP("Layers", "Drone restrictions (objects)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "The same restrictions as objects, with the maximum height as text "
            '("limite") and remarks; drawn from 1:250,000.',
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="TRANSPORTS.DRONES.RESTRICTIONS:carte_restriction_drones_lf",
        crs="EPSG:4326",
        min_scale=250_000,
        opacity=0.5,
        vector_style=STYLE_DRONE_RESTRICTIONS,
        attribution="DGAC – IGN",
        flight_prep=True,
    ),
    LayerSource(
        id="drone_restrictions_map",
        theme="regulation",
        title=QT_TRANSLATE_NOOP("Layers", "Drone restrictions (map)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Restrictions for the open category and model aircraft (DGAC), as "
            "shown on the Géoportail.",
        ),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="TRANSPORTS.DRONES.RESTRICTIONS",
        tile_matrix_set="PM_3_15",
        opacity=0.7,
        attribution="DGAC – IGN",
    ),
    # --- Protected areas (PatriNat, Géoplateforme WFS) -----------------
    # Each one has its own rules, which may restrict or forbid flying
    # (overflight, disturbance of the wildlife): they are shown to check
    # the rules of the area, not as no-fly zones. National parks, national
    # nature reserves and Natura 2000 bird areas are ticked by default.
    # Objects (WFS) rather than the image tiles of the WMTS: they can be
    # queried (name, INPN page in the attributes, "url_fiche"), have a
    # real legend, and the checks read the same feature types.
    # All share the schema of the INPN ("nom_site", "id_mnhn",
    # "url_fiche"...). The feature types with many or detailed polygons
    # are drawn from 1:1,000,000 only, so that the whole of France is not
    # downloaded; the few national parks and reserves of Corsica are
    # drawn at every scale.
    LayerSource(
        id="protected_pn",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "National parks"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "National parks, core and area of adhesion: in the core, flying "
            "is often forbidden or subject to an authorisation of the park.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="patrinat_pn2:pn",
        crs="EPSG:4326",
        vector_style=STYLE_PROTECTED_PN,
        label_field=PROTECTED_LABEL_FIELD,
        # The feature type also holds the integral reserves (FR35...),
        # which have their own layer: only the cores (FR33...) and the
        # areas of adhesion (FR34...) are asked.
        subset=PN_SUBSET,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
        flight_prep=True,
    ),
    LayerSource(
        id="protected_rnn",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "National nature reserves"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "National nature reserves: each one has its own rules, often "
            "restrictive for drones (overflight, disturbance); drawn from "
            "1:1,000,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="patrinat_rnn:rnn",
        crs="EPSG:4326",
        min_scale=PROTECTED_MIN_SCALE,
        vector_style=STYLE_PROTECTED_RNN,
        label_field=PROTECTED_LABEL_FIELD,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
        flight_prep=True,
    ),
    LayerSource(
        id="protected_zps",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "Natura 2000 – bird areas (SPA)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Natura 2000 special protection areas (Birds directive): avoid "
            "disturbing the birds; an impact assessment may be required; "
            "drawn from 1:1,000,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="patrinat_zps:zps",
        crs="EPSG:4326",
        min_scale=PROTECTED_MIN_SCALE,
        vector_style=STYLE_PROTECTED_ZPS,
        label_field=PROTECTED_LABEL_FIELD,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
        flight_prep=True,
    ),
    LayerSource(
        id="protected_ripn",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "Integral reserves of national parks"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Integral reserves inside the core of the national parks: the "
            "strictest protection.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="patrinat_ripn:ripn",
        crs="EPSG:4326",
        vector_style=STYLE_PROTECTED_RIPN,
        label_field=PROTECTED_LABEL_FIELD,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
    ),
    LayerSource(
        id="protected_rnr",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "Regional nature reserves"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Regional nature reserves: each one has its own rules; drawn "
            "from 1:1,000,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="patrinat_rnr:rnr",
        crs="EPSG:4326",
        min_scale=PROTECTED_MIN_SCALE,
        vector_style=STYLE_PROTECTED_RNR,
        label_field=PROTECTED_LABEL_FIELD,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
    ),
    LayerSource(
        id="protected_rnc",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "Nature reserves of Corsica"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Nature reserves of Corsica: each one has its own rules.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        # Sic: the feature type of the reserves of Corsica is named "pnm".
        layer="patrinat_rnc:pnm",
        crs="EPSG:4326",
        vector_style=STYLE_PROTECTED_RNC,
        label_field=PROTECTED_LABEL_FIELD,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
    ),
    LayerSource(
        id="protected_apb",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "Biotope protection orders"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Biotope protection orders (prefectoral): they may forbid "
            "overflight or the disturbance of the species; drawn from "
            "1:1,000,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="patrinat_apb:apb",
        crs="EPSG:4326",
        min_scale=PROTECTED_MIN_SCALE,
        vector_style=STYLE_PROTECTED_APB,
        label_field=PROTECTED_LABEL_FIELD,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
    ),
    LayerSource(
        id="protected_rncfs",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "National hunting and wildlife reserves"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "National hunting and wildlife reserves: avoid disturbing the "
            "wildlife; drawn from 1:1,000,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="patrinat_rncfs:rncfs",
        crs="EPSG:4326",
        min_scale=PROTECTED_MIN_SCALE,
        vector_style=STYLE_PROTECTED_RNCFS,
        label_field=PROTECTED_LABEL_FIELD,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
    ),
    LayerSource(
        id="protected_pnr",
        theme="protected",
        title=QT_TRANSLATE_NOOP("Layers", "Regional nature parks"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Regional nature parks: for information, the charter of the park "
            "may set local rules; drawn from 1:1,000,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="patrinat_pnr:pnr",
        crs="EPSG:4326",
        min_scale=PROTECTED_MIN_SCALE,
        vector_style=STYLE_PROTECTED_PNR,
        label_field=PROTECTED_LABEL_FIELD,
        licence=LICENCE_INPN,
        attribution=PATRINAT,
    ),
    # --- Population and sensitive sites (BD TOPO) -----------------------
    LayerSource(
        id="residential_areas",
        theme="population",
        title=QT_TRANSLATE_NOOP("Layers", "Residential areas"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Residential areas of the BD TOPO (towns, villages, hamlets): the "
            "open category keeps its distances from them; drawn from "
            "1:250,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="BDTOPO_V3:zone_d_habitation",
        crs="EPSG:4326",
        min_scale=250_000,
        vector_style=STYLE_RESIDENTIAL,
    ),
    LayerSource(
        id="sensitive_sites",
        theme="population",
        title=QT_TRANSLATE_NOOP("Layers", "Activity or interest areas"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Areas of the BD TOPO such as hospitals, prisons, military sites, "
            "schools or industrial sites, with their kind as label; drawn "
            "from 1:100,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="BDTOPO_V3:zone_d_activite_ou_d_interet",
        crs="EPSG:4326",
        min_scale=100_000,
        vector_style=STYLE_SENSITIVE_SITES,
        label_field="nature",
    ),
    # --- Obstacles and buildings (BD TOPO) ------------------------------
    LayerSource(
        id="power_lines",
        theme="obstacles",
        title=QT_TRANSLATE_NOOP("Layers", "Power lines"),
        description=QT_TRANSLATE_NOOP(
            "Layers", "Power lines of the BD TOPO; drawn from 1:50,000."
        ),
        kind=WFS,
        has_z=True,
        url=GEOPF_WFS,
        layer="BDTOPO_V3:ligne_electrique",
        crs="EPSG:4326",
        min_scale=50_000,
        vector_style=STYLE_OBSTACLE_LINE,
        flight_prep=True,
    ),
    LayerSource(
        id="point_structures",
        theme="obstacles",
        title=QT_TRANSLATE_NOOP(
            "Layers", "Point structures (antennas, pylons, wind turbines…)"
        ),
        description=QT_TRANSLATE_NOOP(
            "Layers", "Point structures of the BD TOPO; drawn from 1:25,000."
        ),
        kind=WFS,
        has_z=True,
        url=GEOPF_WFS,
        layer="BDTOPO_V3:construction_ponctuelle",
        crs="EPSG:4326",
        min_scale=25_000,
        vector_style=STYLE_OBSTACLE_POINT,
        flight_prep=True,
    ),
    LayerSource(
        id="linear_structures",
        theme="obstacles",
        title=QT_TRANSLATE_NOOP("Layers", "Linear structures"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Linear structures of the BD TOPO (walls, dams, ski lifts…); drawn "
            "from 1:25,000.",
        ),
        kind=WFS,
        has_z=True,
        url=GEOPF_WFS,
        layer="BDTOPO_V3:construction_lineaire",
        crs="EPSG:4326",
        min_scale=25_000,
        vector_style=STYLE_OBSTACLE_LINE,
    ),
    LayerSource(
        id="buildings",
        theme="obstacles",
        title=QT_TRANSLATE_NOOP("Layers", "Buildings"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Buildings of the BD TOPO, with their height; drawn from 1:10,000.",
        ),
        kind=WFS,
        has_z=True,
        url=GEOPF_WFS,
        layer="BDTOPO_V3:batiment",
        crs="EPSG:4326",
        min_scale=10_000,
        vector_style=STYLE_OUTLINE,
    ),
    LayerSource(
        id="aerodromes",
        theme="obstacles",
        title=QT_TRANSLATE_NOOP("Layers", "Aerodromes"),
        description=QT_TRANSLATE_NOOP(
            "Layers", "Aerodromes of the BD TOPO; drawn from 1:1,000,000."
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="BDTOPO_V3:aerodrome",
        crs="EPSG:4326",
        min_scale=1_000_000,
        vector_style=STYLE_OUTLINE,
    ),
    LayerSource(
        id="runways",
        theme="obstacles",
        title=QT_TRANSLATE_NOOP("Layers", "Aerodrome runways"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Runways of the BD TOPO, which give the approach axis of the "
            "aircraft; drawn from 1:1,000,000.",
        ),
        kind=WFS,
        has_z=True,
        url=GEOPF_WFS,
        layer="BDTOPO_V3:piste_d_aerodrome",
        crs="EPSG:4326",
        min_scale=1_000_000,
        vector_style=STYLE_RUNWAY,
    ),
    # --- RTK and geodesy -------------------------------------------------
    LayerSource(
        id="centipede",
        theme="geodesy",
        title=QT_TRANSLATE_NOOP("Layers", "Centipède RTK bases"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "GNSS base stations of the collaborative Centipède RTK network, "
            "with their mount point (caster.centipede.fr:2101), and the "
            "circle of their range (50 km by default, set in the settings), "
            "drawn from 1:3,000,000 by default; the circles can be hidden in the "
            "legend.",
        ),
        kind=WFS,
        url=CENTIPEDE_WFS,
        layer="basesrtk",
        # GeoJSON has no CRS: asked (and read) in WGS 84.
        crs="EPSG:4326",
        wfs_version="1.0.0",
        vector_style=STYLE_RTK_BASE,
        # The mount point, as on the Centipède map.
        label_field="mp",
        licence=ODBL,
        attribution="Centipède RTK",
        flight_prep=True,
        # About 2,000 bases worldwide, one GeoJSON of about 1 MB: downloaded
        # whole, so that the range of a base just outside the map is still
        # drawn on it. The circles of the range are drawn by the style (a
        # rule with its own check box in the legend, see layer_styles):
        # nothing is computed in advance, a new range is drawn at once.
        geometry_type="Point",
    ),
    LayerSource(
        id="centipede_control",
        theme="geodesy",
        title=QT_TRANSLATE_NOOP("Layers", "Centipède RTK bases: position control"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Gap between the declared position of each Centipède base and the "
            "position it broadcasts, horizontally and in height.",
        ),
        kind=WFS,
        url=CENTIPEDE_CONTROL_WFS,
        layer="antenna_position_control_2",
        crs="EPSG:3857",
        wfs_version="1.0.0",
        vector_style=STYLE_ANTENNA_CONTROL,
        # The mount point; the gaps are added around it (layer_styles).
        label_field="mount_point",
        licence=ODBL,
        attribution="Centipède RTK",
        flight_prep=True,
    ),
    LayerSource(
        id="rgp",
        theme="geodesy",
        title=QT_TRANSLATE_NOOP("Layers", "Permanent GNSS stations (RGP)"),
        description=QT_TRANSLATE_NOOP(
            "Layers", "Permanent GNSS stations of the IGN's RGP network."
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="IGNF_GEODESIE:rgp",
        crs="EPSG:4326",
        vector_style=STYLE_RGP,
        # 512 stations (metropolitan France and overseas), all points, but
        # declared with a generic geometry that the WFS provider failed to
        # recognise (the layer came in as a table): downloaded whole.
        geometry_type="Point",
    ),
    # --- Cadastre and administrative boundaries --------------------------
    LayerSource(
        id="geodesy_map",
        theme="geodesy",
        title=QT_TRANSLATE_NOOP("Layers", "Public geodetic data (map)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Public geodetic data of the IGN, drawn as an image by the "
            "Géoplateforme (WMS); the marks one by one are in the layers below.",
        ),
        kind=WMS,
        url=GEOPF_WMS_VECTOR,
        # Its only style is "default-style-GEODESIE_DATA": no STYLES value
        # asks for it (see qgis_uri).
        layer="GEODESIE_DATA",
        crs="EPSG:3857",
        flight_prep=True,
    ),
    LayerSource(
        id="geodesy_rdf",
        theme="geodesy",
        title=QT_TRANSLATE_NOOP("Layers", "Geodetic marks (detail network)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Marks of the French geodetic detail network (RDF) of the IGN; "
            "drawn from 1:100,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="IGNF_GEODESIE:point-rdf",
        crs="EPSG:4326",
        min_scale=100_000,
        vector_style=STYLE_GEODESY_RDF,
        # About 130,000 marks, all points, with a generic geometry: the
        # WFS provider sometimes failed to guess the type (a table, no
        # check box). Too many to download whole: GDAL's WFS reader, type
        # forced to points, extent of the map only.
        geometry_type="Point",
        download_whole=False,
    ),
    LayerSource(
        id="geodesy_rbf",
        theme="geodesy",
        title=QT_TRANSLATE_NOOP("Layers", "Geodetic marks (base network)"),
        description=QT_TRANSLATE_NOOP(
            "Layers", "Marks of the French geodetic base network (RBF) of the IGN."
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="IGNF_GEODESIE:point-rbf",
        crs="EPSG:4326",
        vector_style=STYLE_GEODESY_RBF,
        # 2,996 marks, all points, declared with a generic geometry that
        # the WFS provider took for a table (no check box in the layer
        # tree): downloaded whole, as the RGP stations.
        geometry_type="Point",
    ),
    LayerSource(
        id="levelling",
        theme="geodesy",
        title=QT_TRANSLATE_NOOP("Layers", "Levelling benchmarks (NGF)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Levelling benchmarks of the IGN, with a precisely known altitude; "
            "drawn from 1:50,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="IGNF_GEODESIE:rn",
        crs="EPSG:4326",
        min_scale=50_000,
        vector_style=STYLE_LEVELLING,
        # About 390,000 benchmarks, same generic geometry as the detail
        # network: same reading.
        geometry_type="Point",
        download_whole=False,
    ),
    LayerSource(
        id="cadastre_parcels",
        theme="cadastre",
        title=QT_TRANSLATE_NOOP("Layers", "Cadastral parcels (objects)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "The parcels as objects, with their section and number; drawn from "
            "1:5,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="CADASTRALPARCELS.PARCELLAIRE_EXPRESS:parcelle",
        crs="EPSG:4326",
        min_scale=5_000,
        vector_style=STYLE_OUTLINE,
        # The parcel number, inside each parcel (the section is in the
        # attributes).
        label_field="numero",
        flight_prep=True,
    ),
    LayerSource(
        id="cadastre_map",
        theme="cadastre",
        title=QT_TRANSLATE_NOOP("Layers", "Cadastral parcels (map)"),
        description=QT_TRANSLATE_NOOP(
            "Layers", "Cadastral parcels of the Parcellaire Express (PCI), as tiles."
        ),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="CADASTRALPARCELS.PARCELLAIRE_EXPRESS",
        tile_matrix_set="PM_0_19",
        min_scale=25_000,
    ),
    LayerSource(
        id="public_forests",
        theme="cadastre",
        title=QT_TRANSLATE_NOOP("Layers", "Public forests"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Forests of the State (domaniales) and other public forests "
            "managed by the ONF (communal, departmental...), with their name "
            "as label: aerial shots for broadcast or commercial use need the "
            "written agreement of the ONF there; drawn from 1:250,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="ONF.FORETS_PUBLIQUES:ONF_FORETS_PUBLIQUES",
        crs="EPSG:4326",
        min_scale=250_000,
        vector_style=STYLE_PUBLIC_FORESTS,
        label_field=PUBLIC_FORESTS_NAME_FIELD,
        attribution=ONF,
    ),
    LayerSource(
        id="admin_regions",
        theme="cadastre",
        title=QT_TRANSLATE_NOOP("Layers", "Regions"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Regions of France (Admin Express), with their name.",
        ),
        # Admin Express of the IGN, latest edition: boundaries drawn as
        # lines of decreasing weight from regions to municipalities, the
        # name written inside. None ticked by default.
        kind=WFS,
        url=GEOPF_WFS,
        layer="LIMITES_ADMINISTRATIVES_EXPRESS.LATEST:region",
        crs="EPSG:2154",
        min_scale=0,
        vector_style=STYLE_ADMIN_REGION,
        label_field="nom_officiel",
    ),
    LayerSource(
        id="admin_departements",
        theme="cadastre",
        title=QT_TRANSLATE_NOOP("Layers", "Departments"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Departments (Admin Express), with their name.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="LIMITES_ADMINISTRATIVES_EXPRESS.LATEST:departement",
        crs="EPSG:2154",
        min_scale=0,
        vector_style=STYLE_ADMIN_DEPARTEMENT,
        label_field="nom_officiel",
    ),
    LayerSource(
        id="admin_epci",
        theme="cadastre",
        title=QT_TRANSLATE_NOOP("Layers", "Intermunicipalities (EPCI)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Intermunicipal bodies (EPCI: metropolises, urban and community "
            "councils…), with their name; drawn from 1:1,000,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="LIMITES_ADMINISTRATIVES_EXPRESS.LATEST:epci",
        crs="EPSG:2154",
        min_scale=1_000_000,
        vector_style=STYLE_ADMIN_EPCI,
        label_field="nom_officiel",
    ),
    LayerSource(
        id="admin_communes",
        theme="cadastre",
        title=QT_TRANSLATE_NOOP("Layers", "Municipalities"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Municipalities (Admin Express), with their name; drawn from 1:250,000.",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="LIMITES_ADMINISTRATIVES_EXPRESS.LATEST:commune",
        crs="EPSG:2154",
        min_scale=250_000,
        vector_style=STYLE_ADMIN_COMMUNE,
        label_field="nom_officiel",
    ),
    LayerSource(
        id="rpg",
        theme="cadastre",
        title=QT_TRANSLATE_NOOP("Layers", "Agricultural parcel register"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Agricultural parcels declared for the CAP, latest edition, with "
            "their crop: whom to ask before taking off from a field; drawn "
            "from 1:25,000.",
        ),
        # The latest edition: no year in the title (asked for), as the
        # LATEST address follows the new editions.
        kind=WFS,
        url=GEOPF_WFS,
        layer="RPG.LATEST:parcelles_graphiques",
        crs="EPSG:2154",
        min_scale=25_000,
        vector_style=STYLE_RPG,
        attribution="ASP – IGN",
    ),
    # --- Relief ----------------------------------------------------------
    LayerSource(
        id="shading",
        theme="relief",
        title=QT_TRANSLATE_NOOP("Layers", "Hillshade"),
        description=QT_TRANSLATE_NOOP(
            "Layers", "High-resolution hillshade computed from the IGN's DTM."
        ),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="IGNF_ELEVATION.ELEVATIONGRIDCOVERAGE.SHADOW",
        tile_matrix_set="PM_6_17",
        opacity=0.5,
        legend=False,
        min_scale=5_000_000,
        flight_prep=True,
    ),
    LayerSource(
        id="contours",
        theme="relief",
        title=QT_TRANSLATE_NOOP("Layers", "Contour lines (map)"),
        description=QT_TRANSLATE_NOOP("Layers", "Contour lines of the IGN."),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="ELEVATION.CONTOUR.LINE",
        tile_matrix_set="PM_6_18",
        min_scale=100_000,
    ),
    LayerSource(
        id="contour_lines",
        theme="relief",
        title=QT_TRANSLATE_NOOP("Layers", "Contour lines (objects)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Contour lines of the IGN as objects, with their altitude written "
            "along them; drawn from 1:25,000 by default (settings).",
        ),
        kind=WFS,
        url=GEOPF_WFS,
        layer="ELEVATION.CONTOUR.LINE:courbe",
        crs="EPSG:2154",
        # Dense in the mountains: requested for the extent of the map only,
        # and from a scale where they can be read. The default; the scale
        # is set in the settings (layer_loader.min_scale_of).
        min_scale=DEFAULT_CONTOUR_MIN_SCALE,
        vector_style=STYLE_CONTOUR,
        label_field="altitude",
    ),
    LayerSource(
        id="lidar_dtm",
        theme="relief",
        title=QT_TRANSLATE_NOOP("Layers", "Terrain relief HD (LiDAR HD DTM)"),
        description=QT_TRANSLATE_NOOP(
            "Layers", "Hillshade of the LiDAR HD terrain model, where available."
        ),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.SHADOW",
        tile_matrix_set="PM_0_18",
        opacity=0.6,
        legend=False,
        min_scale=50_000,
    ),
    LayerSource(
        id="lidar_dsm",
        theme="relief",
        title=QT_TRANSLATE_NOOP("Layers", "Above-ground relief HD (LiDAR HD DSM)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Hillshade of the LiDAR HD surface model: buildings, trees and "
            "other things above the ground, where available.",
        ),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="IGNF_LIDAR-HD_MNS_ELEVATION.ELEVATIONGRIDCOVERAGE.SHADOW",
        tile_matrix_set="PM_0_18",
        opacity=0.6,
        legend=False,
        min_scale=25_000,
    ),
    LayerSource(
        id="lidar_chm",
        theme="relief",
        title=QT_TRANSLATE_NOOP("Layers", "Height model from LiDAR HD (CHM)"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Hillshade of the LiDAR HD height model (surface minus terrain): "
            "the height of buildings, hedges and trees above the ground, where "
            "available; drawn from 1:25,000.",
        ),
        # Only in the raster WMS of the Géoplateforme, asked in Lambert-93.
        kind=WMS,
        url=GEOPF_WMS,
        layer="IGNF_LIDAR-HD_MNH_ELEVATION.ELEVATIONGRIDCOVERAGE.SHADOW",
        crs="EPSG:2154",
        opacity=0.6,
        # A hillshade, like the other LiDAR HD layers: no useful legend.
        legend=False,
        min_scale=25_000,
    ),
    # --- Base maps -------------------------------------------------------
    LayerSource(
        id="osm",
        theme="base",
        title=QT_TRANSLATE_NOOP("Layers", "OpenStreetMap"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "The standard map of OpenStreetMap: paths, tracks, buildings and "
            "names often more detailed than elsewhere. Not taken offline (tile "
            "usage policy of OpenStreetMap).",
        ),
        kind=XYZ,
        url=OSM_TILES,
        crs="EPSG:3857",
        licence=ODBL,
        attribution=OSM,
        legend=False,
        flight_prep=True,
    ),
    LayerSource(
        id="plan_ign",
        theme="base",
        title=QT_TRANSLATE_NOOP("Layers", "Plan IGN"),
        description=QT_TRANSLATE_NOOP("Layers", "The IGN's general base map."),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2",
        tile_matrix_set="PM_0_19",
    ),
    LayerSource(
        id="orthophotos",
        theme="base",
        title=QT_TRANSLATE_NOOP("Layers", "Aerial photographs"),
        description=QT_TRANSLATE_NOOP(
            "Layers", "The latest orthophotos of the IGN (BD ORTHO)."
        ),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="ORTHOIMAGERY.ORTHOPHOTOS",
        fmt="image/jpeg",
        tile_matrix_set="PM_0_19",
    ),
    LayerSource(
        id="clc18",
        theme="base",
        title=QT_TRANSLATE_NOOP("Layers", "CORINE Land Cover - 2018"),
        description=QT_TRANSLATE_NOOP(
            "Layers",
            "Land cover in 2018 (CORINE Land Cover: artificial, agricultural, "
            "forest and natural areas, wetlands, water), as tiles.",
        ),
        kind=WMTS,
        url=GEOPF_WMTS,
        layer="LANDCOVER.CLC18",
        # The style name of the service, with its spaces (encoded in the
        # tile addresses of the offline download, see offline.tile_url).
        style="CORINE Land Cover",
        tile_matrix_set="PM_0_16",
        # Free use, the source named in these words (data policy of the
        # service, https://land.copernicus.eu/en/data-policy, read on
        # 22 December 2026); French part produced by the SDES.
        attribution=(
            "European Union's Copernicus Land Monitoring Service information – "
            "SDES – IGN Géoplateforme"
        ),
        # Not ticked by default; its legend (the classes) is folded, as for
        # every image layer (layer_loader).
    ),
)

#: Entries by identifier.
BY_ID: dict[str, LayerSource] = {source.id: source for source in CATALOG}

# ----------------------------------------------------------------------
# Pages of the sources
# ----------------------------------------------------------------------
#: Pages describing the data, opened from the info icon of a layer (Layers
#: page, QGIS layer tree) and listed in the About page. Every address was
#: checked by hand; a layer whose producer has no reliable page of its own
#: (the hillshade, the contour lines) has none rather than a wrong one.
#: The IGN products: their dataset page on cartes.gouv.fr, where the old
#: geoservices.ign.fr product pages redirect.
CARTES_GOUV = "https://cartes.gouv.fr/rechercher-une-donnee/dataset/"
PAGE_SIA = (
    "https://www.sia.aviation-civile.gouv.fr/produits-numeriques-en-libre-"
    "disposition/donnees-zones-geographiques-uas.html"
)
PAGE_DRONE_RESTRICTIONS = (
    "https://www.geoportail.gouv.fr/donnees/"
    "restrictions-uas-categorie-ouverte-et-aeromodelisme"
)
PAGE_ZICAD = (
    "https://www.data.gouv.fr/datasets/"
    "zones-interdites-a-la-captation-aerienne-des-donnees-zicad"
)
PAGE_INPN = "https://inpn.mnhn.fr/"
PAGE_BD_TOPO = CARTES_GOUV + "IGNF_BD-TOPO"
PAGE_CENTIPEDE = "https://centipede-rtk.org/"
PAGE_RGP = "https://rgp.ign.fr/"
PAGE_GEODESY = "https://geodesie.ign.fr/"
PAGE_PARCELLAIRE = CARTES_GOUV + "IGNF_PARCELLAIRE-EXPRESS-PCI"
PAGE_ADMIN_EXPRESS = CARTES_GOUV + "IGNF_ADMIN-EXPRESS"
PAGE_RPG = CARTES_GOUV + "IGNF_RPG"
PAGE_MNT_LIDAR = CARTES_GOUV + "IGNF_MNT-LIDAR-HD"
PAGE_MNS_LIDAR = CARTES_GOUV + "IGNF_MNS-LIDAR-HD"
PAGE_MNH_LIDAR = CARTES_GOUV + "IGNF_MNH-LIDAR-HD"
PAGE_OSM = "https://www.openstreetmap.org/copyright"
PAGE_PLAN_IGN = CARTES_GOUV + "IGNF_PLAN-IGN"
PAGE_BD_ORTHO = CARTES_GOUV + "IGNF_BD-ORTHO"
PAGE_CLC = "https://land.copernicus.eu/en/products/corine-land-cover"
PAGE_PUBLIC_FORESTS = "https://www.geoportail.gouv.fr/donnees/forets-publiques"

#: Page of the source, by catalogue id.
INFO_URLS: dict[str, str] = {
    "sia_uas_zones": PAGE_SIA,
    "zicad": PAGE_ZICAD,
    "drone_restrictions_objects": PAGE_DRONE_RESTRICTIONS,
    "drone_restrictions_map": PAGE_DRONE_RESTRICTIONS,
    **{s.id: PAGE_INPN for s in CATALOG if s.theme == "protected"},
    **{s.id: PAGE_BD_TOPO for s in CATALOG if s.layer.startswith("BDTOPO_V3:")},
    "centipede": PAGE_CENTIPEDE,
    "centipede_control": PAGE_CENTIPEDE,
    "rgp": PAGE_RGP,
    "geodesy_map": PAGE_GEODESY,
    "geodesy_rdf": PAGE_GEODESY,
    "geodesy_rbf": PAGE_GEODESY,
    "levelling": PAGE_GEODESY,
    "cadastre_parcels": PAGE_PARCELLAIRE,
    "cadastre_map": PAGE_PARCELLAIRE,
    "public_forests": PAGE_PUBLIC_FORESTS,
    **{s.id: PAGE_ADMIN_EXPRESS for s in CATALOG if s.id.startswith("admin_")},
    "rpg": PAGE_RPG,
    "lidar_dtm": PAGE_MNT_LIDAR,
    "lidar_dsm": PAGE_MNS_LIDAR,
    "lidar_chm": PAGE_MNH_LIDAR,
    "osm": PAGE_OSM,
    "plan_ign": PAGE_PLAN_IGN,
    "orthophotos": PAGE_BD_ORTHO,
    "clc18": PAGE_CLC,
}


def info_url(source: LayerSource) -> str:
    """Page of the source of ``source`` ("" when there is none)."""
    return INFO_URLS.get(source.id, "")


def sources() -> list[tuple[str, list[LayerSource]]]:
    """``[(page, [entries]), ...]``: the pages of the sources, each with the
    catalogue entries it describes, in catalogue order (About page)."""
    pages: dict[str, list[LayerSource]] = {}
    for source in CATALOG:
        url = info_url(source)
        if url:
            pages.setdefault(url, []).append(source)
    return list(pages.items())


def by_theme() -> list[tuple[str, str, list[LayerSource]]]:
    """``[(theme key, theme title, [entries]), ...]`` in page order."""
    return [
        (key, title, [s for s in CATALOG if s.theme == key]) for key, title in THEMES
    ]


def flight_prep_ids() -> list[str]:
    """Identifiers of the "flight preparation" set, in catalogue order."""
    return [source.id for source in CATALOG if source.flight_prep]


def default_base_map(ticked=()) -> str:
    """Identifier of the base map to open a map with: the default one
    (OpenStreetMap), unless the user unticked it for others."""
    base_maps = [source for source in CATALOG if source.theme == "base"]
    default = next(source.id for source in base_maps if source.flight_prep)
    chosen = [source.id for source in base_maps if source.id in set(ticked)]
    return default if default in chosen or not chosen else chosen[0]


def draw_order(ids) -> list[str]:
    """``ids`` sorted from the top of the layer tree to the bottom.

    By theme sub-group first (:data:`GROUP_ORDER`), then, inside a theme,
    vectors above images, then the catalogue order.
    """
    rank = {source.id: index for index, source in enumerate(CATALOG)}

    def key(layer_id):
        source = BY_ID[layer_id]
        image = source.kind in (WMTS, WMS, XYZ)
        return (GROUP_ORDER.index(source.theme), image, rank[layer_id])

    return sorted((i for i in ids if i in BY_ID), key=key)


# ----------------------------------------------------------------------
# QGIS data source strings
# ----------------------------------------------------------------------
def _capabilities_url(source: LayerSource) -> str:
    """The WMTS GetCapabilities address, encoded for a QGIS ``url=`` value."""
    return quote(
        f"{source.url}?SERVICE=WMTS&VERSION=1.0.0&REQUEST=GetCapabilities", safe=":/"
    )


def qgis_uri(source: LayerSource) -> tuple[str, str]:
    """``(data source, provider)`` to create the QGIS layer of ``source``.

    * XYZ tiles go to the ``wms`` provider too (``type=xyz``), zoom 0 to 19;
    * WMTS and WMS go to the ``wms`` provider, as ``key=value`` pairs joined
      by ``&`` (the ``url`` value of a WMTS layer is the GetCapabilities
      address, percent-encoded because it holds ``&`` itself);
    * WFS goes to the ``WFS`` provider, as ``key='value'`` pairs; the
      features are only requested for the extent of the map
      (``restrictToRequestBBOX``), in pages; the geometry type of the layers
      with :attr:`LayerSource.has_z` is taken from a first object;
    * WFS with a :attr:`LayerSource.geometry_type` goes to the ``ogr``
      provider: one GetFeature request for the whole feature type in
      GeoJSON (GDAL reads an ``http(s)`` address whose response is JSON),
      followed by the ``|geometrytype=`` option of the OGR provider so
      that the layer has that geometry type whatever GDAL detects;
    * WFS with a ``geometry_type`` but not ``download_whole`` goes to the
      ``ogr`` provider through GDAL's WFS driver (``WFS:`` address,
      restricted to the feature type), with the ``geometrytype`` and
      ``uniqueGeometryType`` options: objects of the map extent only.

    :raises ValueError: for the SIA entry (a local file, see core/sia.py).
    """
    if source.kind == XYZ:
        # The address of the tiles holds {z}, {x} and {y}: percent-encoded,
        # as QGIS writes it itself (the provider decodes it).
        pairs = [
            ("type", "xyz"),
            ("url", quote(source.url, safe=":/")),
            ("zmin", "0"),
            ("zmax", "19"),
        ]
        return "&".join(f"{k}={v}" for k, v in pairs), "wms"
    if source.kind == WMTS:
        pairs = [
            ("crs", source.crs),
            ("dpiMode", "7"),
            ("format", source.fmt),
            ("layers", source.layer),
            ("styles", source.style),
            ("tileMatrixSet", source.tile_matrix_set),
            ("url", _capabilities_url(source)),
        ]
        return "&".join(f"{k}={v}" for k, v in pairs), "wms"
    if source.kind == WMS:
        pairs = [
            ("crs", source.crs),
            ("dpiMode", "7"),
            ("format", source.fmt),
            ("layers", source.layer),
            ("styles", "" if source.style == "normal" else source.style),
            ("url", source.url),
        ]
        return "&".join(f"{k}={v}" for k, v in pairs), "wms"
    if source.kind == WFS and source.geometry_type and not source.download_whole:
        params = [
            ("SERVICE", "WFS"),
            ("VERSION", source.wfs_version),
            ("TYPENAME", source.layer),
        ]
        query = "&".join(f"{k}={v}" for k, v in params)
        options = f"|geometrytype={source.geometry_type}|uniqueGeometryType=yes"
        return f"WFS:{source.url}?{query}{options}", "ogr"
    if source.kind == WFS and source.geometry_type:
        # WFS 2.0 names the feature type TYPENAMES, WFS 1.x TYPENAME.
        typename = "TYPENAME" if source.wfs_version.startswith("1.") else "TYPENAMES"
        params = [
            ("SERVICE", "WFS"),
            ("VERSION", source.wfs_version),
            ("REQUEST", "GetFeature"),
            (typename, source.layer),
            ("SRSNAME", source.crs),
            ("OUTPUTFORMAT", "application/json"),
        ]
        # Plain characters only (letters, ":", "/", "."), nothing to encode;
        # the word "json" in the address is what lets GDAL's GeoJSON driver
        # take a WFS request.
        query = "&".join(f"{k}={v}" for k, v in params)
        return f"{source.url}?{query}|geometrytype={source.geometry_type}", "ogr"
    if source.kind == WFS:
        pairs = [
            ("pagingEnabled", "true"),
            ("restrictToRequestBBOX", "1"),
            ("srsname", source.crs),
            ("typename", source.layer),
            ("url", source.url),
            ("version", source.wfs_version),
        ]
        if source.has_z:
            pairs.append(("forceInitialGetFeature", "true"))
        return " ".join(f"{k}='{v}'" for k, v in pairs), "WFS"
    raise ValueError(f"No online source for {source.id}")
