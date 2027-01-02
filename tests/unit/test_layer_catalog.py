# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tests of the layer catalogue and of the QGIS data source strings."""

from urllib.parse import unquote

import pytest

from Telepilot_FR.core import layer_catalog as catalog


def test_entries_are_consistent():
    ids = [source.id for source in catalog.CATALOG]
    assert len(ids) == len(set(ids))
    themes = {key for key, _ in catalog.THEMES}
    for source in catalog.CATALOG:
        assert source.theme in themes, source.id
        assert source.title and source.description and source.licence
        if source.kind == catalog.WMTS:
            assert source.layer and source.tile_matrix_set, source.id
        if source.kind == catalog.WFS:
            assert ":" in source.layer or source.url in (
                catalog.CENTIPEDE_WFS,
                catalog.CENTIPEDE_CONTROL_WFS,
            )
            assert source.vector_style, source.id
        assert 0 < source.opacity <= 1
    # Every theme has layers.
    assert all(sources for _, _, sources in catalog.by_theme())


def test_default_base_map():
    # The default one, unless the user unticked it for others.
    assert catalog.default_base_map() == "osm"
    assert catalog.default_base_map(["zicad"]) == "osm"
    assert catalog.default_base_map(["plan_ign", "osm"]) == "osm"
    assert catalog.default_base_map(["zicad", "plan_ign"]) == "plan_ign"


def test_flight_preparation_set():
    # The layers ticked the first time (and by "Select the default layers").
    assert catalog.flight_prep_ids() == [
        "sia_uas_zones",
        "zicad",
        "drone_restrictions_objects",
        "protected_pn",
        "protected_rnn",
        "protected_zps",
        "power_lines",
        "point_structures",
        "centipede",
        "centipede_control",
        "geodesy_map",
        "cadastre_parcels",
        "shading",
        "osm",
    ]


def test_draw_order_by_theme_then_vectors_first():
    order = catalog.draw_order(["plan_ign", "zicad", "power_lines", "sia_uas_zones"])
    assert order == ["sia_uas_zones", "zicad", "power_lines", "plan_ign"]
    # The page lists the themes in the order of the sub-groups in the tree.
    assert tuple(key for key, _ in catalog.THEMES) == catalog.GROUP_ORDER
    assert catalog.GROUP_ORDER == (
        "regulation",
        "protected",
        "population",
        "obstacles",
        "geodesy",
        "cadastre",
        "relief",
        "base",
    )
    assert [key for key, _, _ in catalog.by_theme()][:1] == ["regulation"]
    assert catalog.draw_order(["unknown", "plan_ign"]) == ["plan_ign"]


def test_catalogue_in_page_order():
    # Grouped by theme in THEMES order: CATALOG order is the page order.
    page = [s.id for _key, _title, sources in catalog.by_theme() for s in sources]
    assert page == [s.id for s in catalog.CATALOG]


def test_default_layers_head_their_theme():
    # The layers ticked by default come first in their section of the page.
    for key, _title, sources in catalog.by_theme():
        # Except the RGP stations, placed right after the Centipède layers.
        flags = [s.flight_prep for s in sources if s.id != "rgp"]
        assert flags == sorted(flags, reverse=True), key
    regulation = [s.id for s in catalog.by_theme()[0][2]]
    assert regulation == [
        "sia_uas_zones",
        "zicad",
        "drone_restrictions_objects",
        "drone_restrictions_map",
    ]


def test_rtk_and_geodesy_order():
    # The Centipède layers first, the RGP stations right after them.
    titles = dict(catalog.THEMES)
    assert titles["geodesy"] == "RTK and geodesy"
    geodesy = [s.id for s in catalog.CATALOG if s.theme == "geodesy"]
    assert geodesy == [
        "centipede",
        "centipede_control",
        "rgp",
        "geodesy_map",
        "geodesy_rdf",
        "geodesy_rbf",
        "levelling",
    ]


def test_zicad_and_contour_objects():
    # The ZICAD and the contour lines as objects of the Géoplateforme WFS,
    # asked in Lambert-93.
    for layer_id, typename in (
        ("zicad", "ORTHOIMAGERY.ORTHOPHOS.RESTRICTEDAREAS:arrete"),
        ("contour_lines", "ELEVATION.CONTOUR.LINE:courbe"),
    ):
        uri, provider = catalog.qgis_uri(catalog.BY_ID[layer_id])
        assert provider == "WFS"
        assert f"typename='{typename}'" in uri
        assert "srsname='EPSG:2154'" in uri
        assert f"url='{catalog.GEOPF_WFS}'" in uri
    assert catalog.BY_ID["zicad"].flight_prep
    assert not catalog.BY_ID["contour_lines"].flight_prep


def test_administrative_boundaries():
    # Admin Express of the Géoplateforme, with the cadastre, none ticked.
    titles = dict(catalog.THEMES)
    assert titles["cadastre"] == "Cadastre and administrative boundaries"
    theme = [s for s in catalog.CATALOG if s.theme == "cadastre"]
    assert [s.id for s in theme] == [
        "cadastre_parcels",
        "cadastre_map",
        "public_forests",
        "admin_regions",
        "admin_departements",
        "admin_epci",
        "admin_communes",
        "rpg",
    ]
    for source in theme[3:7]:
        assert not source.flight_prep
        uri, provider = catalog.qgis_uri(source)
        assert provider == "WFS"
        assert "typename='LIMITES_ADMINISTRATIVES_EXPRESS.LATEST:" in uri
        assert "srsname='EPSG:2154'" in uri


def test_corine_land_cover():
    # Last of the base maps, not ticked; a real legend (folded when loaded).
    source = catalog.BY_ID["clc18"]
    assert [s.id for s in catalog.by_theme()[-1][2]][-1] == "clc18"
    assert not source.flight_prep and source.legend
    uri, provider = catalog.qgis_uri(source)
    pairs = dict(pair.split("=", 1) for pair in uri.split("&"))
    assert provider == "wms"
    assert pairs["layers"] == "LANDCOVER.CLC18"
    assert pairs["styles"] == "CORINE Land Cover"
    assert pairs["tileMatrixSet"] == "PM_0_16"


def test_new_geoplateforme_layers():
    # The "Population and sensitive sites" theme, runways, agricultural
    # parcels.
    assert dict(catalog.THEMES)["population"] == "Population and sensitive sites"
    assert [s.id for s in catalog.CATALOG if s.theme == "population"] == [
        "residential_areas",
        "sensitive_sites",
    ]
    assert catalog.BY_ID["runways"].theme == "obstacles"
    rpg = catalog.BY_ID["rpg"]
    assert rpg.layer == "RPG.LATEST:parcelles_graphiques"
    assert rpg.title == "Agricultural parcel register"  # no year: LATEST
    new = ("residential_areas", "sensitive_sites", "runways", "rpg")
    assert not any(catalog.BY_ID[i].flight_prep for i in new)


def test_no_easements_layer():
    # The Géoportail de l'urbanisme publishes the orders of the aeronautical
    # (T5, T7) and radio (PT2) easements, not their outlines (checked in
    # January 2027): an empty layer would suggest that there is none.
    assert "easements" not in catalog.BY_ID


def test_openstreetmap_xyz():
    # The default base map, first of its theme; the only base map ticked by
    # default (base maps are opaque: a second one would only be hidden).
    source = catalog.BY_ID["osm"]
    assert [s.id for s in catalog.by_theme()[-1][2]][0] == "osm"
    assert source.flight_prep and not source.legend
    assert [s.id for s in catalog.by_theme()[-1][2] if s.flight_prep] == ["osm"]
    assert source.attribution == "© OpenStreetMap contributors"
    uri, provider = catalog.qgis_uri(source)
    assert provider == "wms"
    assert uri == (
        "type=xyz&url=https://tile.openstreetmap.org/%7Bz%7D/%7Bx%7D/%7By%7D.png"
        "&zmin=0&zmax=19"
    )


def test_wmts_uri():
    uri, provider = catalog.qgis_uri(catalog.BY_ID["plan_ign"])
    assert provider == "wms"
    pairs = dict(pair.split("=", 1) for pair in uri.split("&"))
    assert pairs["layers"] == "GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2"
    assert pairs["tileMatrixSet"] == "PM_0_19"
    assert pairs["styles"] == "normal"
    # The GetCapabilities address is encoded: its own "&" do not split the URI.
    assert unquote(pairs["url"]) == (
        "https://data.geopf.fr/wmts?SERVICE=WMTS&VERSION=1.0.0&REQUEST=GetCapabilities"
    )


def test_geodesy_map_uri():
    # The public geodetic data, drawn by the vector WMS of the Géoplateforme.
    uri, provider = catalog.qgis_uri(catalog.BY_ID["geodesy_map"])
    assert provider == "wms"
    pairs = dict(pair.split("=", 1) for pair in uri.split("&"))
    assert pairs == {
        "crs": "EPSG:3857",
        "dpiMode": "7",
        "format": "image/png",
        "layers": "GEODESIE_DATA",
        "styles": "",
        "url": "https://data.geopf.fr/wms-v/wms",
    }


def test_wfs_uri():
    uri, provider = catalog.qgis_uri(catalog.BY_ID["centipede_control"])
    assert provider == "WFS"
    assert "typename='antenna_position_control_2'" in uri
    assert "version='1.0.0'" in uri
    assert "restrictToRequestBBOX='1'" in uri
    assert f"url='{catalog.CENTIPEDE_CONTROL_WFS}'" in uri


def test_wfs_layers_with_z_take_their_type_from_an_object():
    # QGIS 4 warns when the objects have Z values that the schema of the
    # feature type does not announce; the setting does nothing in QGIS 3.
    with_z = {"zicad", "power_lines", "point_structures", "linear_structures"}
    with_z |= {"buildings", "runways"}
    for source in catalog.BY_ID.values():
        if source.kind != catalog.WFS or source.geometry_type:
            continue
        uri, _provider = catalog.qgis_uri(source)
        assert ("forceInitialGetFeature='true'" in uri) == (source.id in with_z)


def test_centipede_bases_downloaded_whole():
    # One GeoJSON of all the bases (WFS 1.0.0: TYPENAME, not TYPENAMES), so
    # that a base outside the map still has its range circle drawn on it.
    for layer_id in ("centipede",):
        uri, provider = catalog.qgis_uri(catalog.BY_ID[layer_id])
        assert provider == "ogr"
        address, option = uri.split("|")
        assert option == "geometrytype=Point"
        base, query = address.split("?")
        assert base == catalog.CENTIPEDE_WFS
        params = dict(pair.split("=", 1) for pair in query.split("&"))
        assert params == {
            "SERVICE": "WFS",
            "VERSION": "1.0.0",
            "REQUEST": "GetFeature",
            "TYPENAME": "basesrtk",
            "SRSNAME": "EPSG:4326",
            "OUTPUTFORMAT": "application/json",
        }


def test_wfs_downloaded_whole_as_geojson():
    # The RGP stations are declared with a generic geometry: they are read
    # by OGR from one GeoJSON GetFeature, forced to points.
    uri, provider = catalog.qgis_uri(catalog.BY_ID["rgp"])
    assert provider == "ogr"
    address, option = uri.split("|")
    assert option == "geometrytype=Point"
    base, query = address.split("?")
    assert base == catalog.GEOPF_WFS
    params = dict(pair.split("=", 1) for pair in query.split("&"))
    assert params == {
        "SERVICE": "WFS",
        "VERSION": "2.0.0",
        "REQUEST": "GetFeature",
        "TYPENAMES": "IGNF_GEODESIE:rgp",
        "SRSNAME": "EPSG:4326",
        "OUTPUTFORMAT": "application/json",
    }


def test_layers_downloaded_whole():
    # Only small feature types: everything is downloaded, whatever the extent.
    whole = sorted(
        s.id for s in catalog.CATALOG if s.geometry_type and s.download_whole
    )
    assert whole == ["centipede", "geodesy_rbf", "rgp"]
    assert all(catalog.BY_ID[i].kind == catalog.WFS for i in whole)


def test_large_generic_layers_read_by_gdal_wfs():
    # Too large to download whole: GDAL's WFS driver, type forced, extent
    # of the map only (spatial filter turned into a BBOX by GDAL).
    large = sorted(
        s.id for s in catalog.CATALOG if s.geometry_type and not s.download_whole
    )
    assert large == ["geodesy_rdf", "levelling"]
    uri, provider = catalog.qgis_uri(catalog.BY_ID["geodesy_rdf"])
    assert provider == "ogr"
    address, *options = uri.split("|")
    assert address == (
        "WFS:https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0"
        "&TYPENAME=IGNF_GEODESIE:point-rdf"
    )
    assert options == ["geometrytype=Point", "uniqueGeometryType=yes"]


def test_wms_uri():
    source = catalog.LayerSource(
        id="x",
        theme="base",
        title="X",
        description="X",
        kind=catalog.WMS,
        url=catalog.GEOPF_WMS,
        layer="SOME.LAYER",
    )
    uri, provider = catalog.qgis_uri(source)
    assert provider == "wms" and "styles=&" in uri and "layers=SOME.LAYER" in uri


def test_lidar_height_model():
    # The LiDAR HD height model, in the raster WMS of the Géoplateforme.
    uri, provider = catalog.qgis_uri(catalog.BY_ID["lidar_chm"])
    assert provider == "wms"
    pairs = dict(pair.split("=", 1) for pair in uri.split("&"))
    assert pairs == {
        "crs": "EPSG:2154",
        "dpiMode": "7",
        "format": "image/png",
        "layers": "IGNF_LIDAR-HD_MNH_ELEVATION.ELEVATIONGRIDCOVERAGE.SHADOW",
        "styles": "",
        "url": "https://data.geopf.fr/wms-r/wms",
    }
    assert not catalog.BY_ID["lidar_chm"].flight_prep


def test_sia_has_no_online_uri():
    with pytest.raises(ValueError):
        catalog.qgis_uri(catalog.BY_ID["sia_uas_zones"])


def test_layers_without_real_legend():
    # Their LegendURL is a generic placeholder (LEGEND.jpg) on the Géoplateforme.
    assert sorted(s.id for s in catalog.CATALOG if not s.legend) == sorted(
        ["lidar_chm", "lidar_dsm", "lidar_dtm", "osm", "shading"]
    )


def test_protected_areas():
    # PatriNat feature types of the Géoplateforme WFS, the ones that matter
    # for a remote pilot; national parks, national nature reserves and
    # Natura 2000 bird areas ticked by default.
    sources = [s for s in catalog.CATALOG if s.theme == "protected"]
    assert [s.layer for s in sources] == [
        "patrinat_pn2:pn",
        "patrinat_rnn:rnn",
        "patrinat_zps:zps",
        "patrinat_ripn:ripn",
        "patrinat_rnr:rnr",
        "patrinat_rnc:pnm",
        "patrinat_apb:apb",
        "patrinat_rncfs:rncfs",
        "patrinat_pnr:pnr",
    ]
    for s in sources:
        assert s.kind == catalog.WFS and s.url == catalog.GEOPF_WFS
        assert s.attribution == catalog.PATRINAT
        assert s.licence == catalog.LICENCE_INPN
        assert s.legend and s.opacity == 1
        assert s.vector_style == "protected_" + s.id.split("_")[1]
        assert catalog.qgis_uri(s)[1] == "WFS"
    # One style each.
    assert len({s.vector_style for s in sources}) == len(sources)
    assert [s.id for s in sources if s.flight_prep] == [
        "protected_pn",
        "protected_rnn",
        "protected_zps",
    ]
    # Right below the regulation, in the tree and page.
    assert catalog.GROUP_ORDER[:2] == ("regulation", "protected")


def test_national_parks_without_their_integral_reserves():
    """The core (FR33...) and the area of adhesion (FR34...) only: the
    integral reserves (FR35...) are in their own layer."""
    pn = catalog.BY_ID["protected_pn"]
    assert pn.subset == catalog.PN_SUBSET
    assert "FR33" in catalog.PN_CORE_FILTER
    assert "FR34" in catalog.PN_ADHESION_FILTER
    assert "FR35" not in pn.subset
    assert [s.subset for s in catalog.CATALOG if s.subset] == [pn.subset]


def test_reference_points_have_their_own_style():
    styles = [
        s.vector_style
        for s in catalog.CATALOG
        if s.theme == "geodesy" and s.kind == catalog.WFS
    ]
    assert len(styles) == len(set(styles)) == 6


def test_visibility_scales_of_base_maps_and_relief():
    scales = {
        s.id: s.min_scale for s in catalog.CATALOG if s.theme in ("base", "relief")
    }
    assert scales == {
        "osm": 0,
        "plan_ign": 0,
        "orthophotos": 0,
        "clc18": 0,
        "shading": 5_000_000,
        "contours": 100_000,
        "contour_lines": 25_000,
        "lidar_dtm": 50_000,
        "lidar_dsm": 25_000,
        "lidar_chm": 25_000,
    }


def test_visibility_scales_of_the_other_layers():
    scales = {
        s.id: s.min_scale for s in catalog.CATALOG if s.theme not in ("base", "relief")
    }
    assert scales == {
        "sia_uas_zones": 0,
        "drone_restrictions_map": 0,
        "drone_restrictions_objects": 250_000,
        "zicad": 5_000_000,
        "protected_pn": 0,
        "protected_rnn": 1_000_000,
        "protected_ripn": 0,
        "protected_rnr": 1_000_000,
        "protected_rnc": 0,
        "protected_apb": 1_000_000,
        "protected_rncfs": 1_000_000,
        "protected_zps": 1_000_000,
        "protected_pnr": 1_000_000,
        "power_lines": 50_000,
        "point_structures": 25_000,
        "linear_structures": 25_000,
        "buildings": 10_000,
        "aerodromes": 1_000_000,
        "runways": 1_000_000,
        "residential_areas": 250_000,
        "sensitive_sites": 100_000,
        "rpg": 25_000,
        "geodesy_rdf": 100_000,
        "geodesy_rbf": 0,
        "levelling": 50_000,
        "rgp": 0,
        "centipede": 0,
        "centipede_control": 0,
        "geodesy_map": 0,
        "cadastre_map": 25_000,
        "cadastre_parcels": 5_000,
        "public_forests": 250_000,
        "admin_regions": 0,
        "admin_departements": 0,
        "admin_epci": 1_000_000,
        "admin_communes": 250_000,
    }


def test_public_forests():
    # The ONF layer of the Géoplateforme: its own producer and page.
    forests = catalog.BY_ID["public_forests"]
    assert forests.layer == "ONF.FORETS_PUBLIQUES:ONF_FORETS_PUBLIQUES"
    assert forests.attribution == catalog.ONF
    assert forests.licence == catalog.LICENCE_OUVERTE
    assert catalog.info_url(forests) == catalog.PAGE_PUBLIC_FORESTS
    assert not forests.flight_prep


def test_labels():
    # The cadastral parcels (objects) with their number, the Centipède
    # bases with their mount point.
    labelled = {s.id: s.label_field for s in catalog.CATALOG if s.label_field}
    assert labelled == {
        "centipede": "mp",
        "centipede_control": "mount_point",
        "cadastre_parcels": "numero",
        "public_forests": "llib_frt",
        "admin_regions": "nom_officiel",
        "admin_departements": "nom_officiel",
        "admin_epci": "nom_officiel",
        "admin_communes": "nom_officiel",
        "sensitive_sites": "nature",
        "contour_lines": "altitude",
        # The protected areas with the name of the site.
        **{s.id: "nom_site" for s in catalog.CATALOG if s.theme == "protected"},
    }


def test_pages_of_the_sources():
    # Every page is a checked https address of a catalogue layer; the
    # layers without a reliable page of their own have none.
    assert set(catalog.INFO_URLS) <= set(catalog.BY_ID)
    assert all(url.startswith("https://") for url in catalog.INFO_URLS.values())
    without = [s.id for s in catalog.CATALOG if not catalog.info_url(s)]
    assert without == ["shading", "contours", "contour_lines"]
    assert catalog.info_url(catalog.BY_ID["buildings"]) == catalog.PAGE_BD_TOPO
    # The About page: one entry per page, its layers in catalogue order.
    pages = dict(catalog.sources())
    assert len(pages) == len(set(catalog.INFO_URLS.values()))
    assert [s.id for s in pages[catalog.PAGE_CENTIPEDE]] == [
        "centipede",
        "centipede_control",
    ]
