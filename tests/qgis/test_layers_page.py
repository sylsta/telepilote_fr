# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Layers tab: ticks, adding to the project, info icons, the import of
the UAS zones of the SIA; the info icons of the QGIS layer tree.

The online layers are replaced by memory layers (``fake_factory``): these
tests never use the network. tests/qgis/test_layer_services.py checks the
real services, on demand.
"""

import json
import types
import zipfile

import pytest
from qgis.core import QgsProject, QgsSettings, QgsVectorLayer
from qgis.gui import QgsLayerTreeMapCanvasBridge, QgsMapCanvas
from qgis.PyQt.QtCore import QCoreApplication, Qt
from qt_helpers import destroy
from sia_data import NAME, raw_dataset

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.gui import layer_loader, layer_tree, sia_files
from Telepilot_FR.gui import layers_page as page_module
from Telepilot_FR.gui.layers_page import KEY_CHECKED, LayersPage, sia_folder
from Telepilot_FR.toolbelt.compat import qenum


def fake_factory(source, folder):
    """A valid memory layer instead of the online one (the SIA stays real)."""
    if source.kind == catalog.SIA:
        return layer_loader.make_layer(source, folder)
    return QgsVectorLayer("Polygon?crs=EPSG:4326", source.title, "memory"), None


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


@pytest.fixture
def page(personal_root, project):
    QgsSettings().remove(KEY_CHECKED)
    widget = LayersPage(project=project, factory=fake_factory)
    yield widget
    QgsSettings().remove(KEY_CHECKED)
    destroy(widget)


def _zip(tmp_path):
    path = tmp_path / "UASZones.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(NAME, raw_dataset())
    return path


def _tree(project):
    """``[(theme, [layer ids]), ...]`` of the project, top first."""
    return [
        (
            subgroup.customProperty(layer_tree.THEME_PROPERTY),
            [
                child.layer().customProperty(layer_loader.LAYER_ID_PROPERTY)
                for child in subgroup.children()
            ],
        )
        for subgroup in project.layerTreeRoot().findGroups(True)
        if subgroup.customProperty(layer_tree.THEME_PROPERTY)
    ]


def test_first_use_ticks_the_flight_preparation_set(page):
    assert page.checked_ids() == catalog.flight_prep_ids()
    # The themes are folded; their box shows that some layers are ticked.
    themes = [page.tree.topLevelItem(i) for i in range(page.tree.topLevelItemCount())]
    assert themes and not any(theme.isExpanded() for theme in themes)
    partly = qenum(Qt, "CheckState.PartiallyChecked")
    assert any(theme.checkState(0) == partly for theme in themes)
    # How many layers of the theme are ticked.
    theme = themes[0]
    page.set_checked([])
    assert theme.text(0).endswith(f"(0/{theme.childCount()})")
    theme.child(0).setCheckState(0, qenum(Qt, "CheckState.Checked"))
    assert theme.text(0).endswith(f"(1/{theme.childCount()})")
    page.set_checked([])
    again = LayersPage(factory=fake_factory)
    assert again.checked_ids() == []  # the user's choice, even empty
    destroy(again)


def test_page_lists_themes_in_layer_tree_order(page):
    # Same order as the sub-groups added to the project (GROUP_ORDER).
    titles = [
        page.tree.topLevelItem(i).text(0).rpartition(" (")[0]
        for i in range(page.tree.topLevelItemCount())
    ]
    assert titles == [
        "Regulation",
        "Protected areas",
        "Population and sensitive sites",
        "Obstacles and buildings",
        "RTK and geodesy",
        "Cadastre and administrative boundaries",
        "Relief",
        "Base maps",
    ]


def test_add_layers_in_theme_subgroups(page, project):
    page.set_checked(["plan_ign", "power_lines", "buildings"])
    report = page.add_checked()
    assert len(report.added) == 3
    assert _tree(project) == [
        ("obstacles", ["power_lines", "buildings"]),
        ("base", ["plan_ign"]),
    ]
    # The data at the top, what covers the map at the bottom.
    root = project.layerTreeRoot()
    assert [g.name() for g in root.children()] == [
        "Télépilote FR – Data",
        "Télépilote FR – Background",
    ]
    group = layer_tree.find(project, layer_tree.DATA)
    assert [g.name() for g in group.children()] == ["Obstacles and buildings"]
    buildings = layer_loader.layer_ids_in(project)["buildings"]
    assert buildings.hasScaleBasedVisibility()
    assert buildings.minimumScale() == 10_000
    assert buildings.metadata().licenses() == [catalog.LICENCE_OUVERTE]

    # Added again: recognised, not duplicated; a new one goes in its place.
    # The sub-group is found by its property, even renamed by the user.
    group.children()[0].setName("My obstacles")
    page.set_checked(["plan_ign", "zicad", "point_structures"])
    report = page.add_checked()
    assert report.present and len(report.added) == 2
    assert _tree(project) == [
        ("regulation", ["zicad"]),
        ("obstacles", ["power_lines", "point_structures", "buildings"]),
        ("base", ["plan_ign"]),
    ]


def test_sia_missing_then_imported(page, project, tmp_path):
    # Imported in the Layers tab, next to the cycle in force.
    imported = []
    page.siaImported.connect(lambda: imported.append(True))
    page.set_checked(["sia_uas_zones"])
    report = page.add_checked()
    assert report.sia_missing and not report.added
    assert "none imported" in page.sia_label.text()

    target = page.import_sia(str(_zip(tmp_path)))
    assert target.parent == sia_folder()
    assert imported == [True]
    assert "2026-11-26" in page.sia_label.text()
    report = page.add_checked()
    layer = layer_loader.layer_ids_in(project)["sia_uas_zones"]
    assert layer.isValid() and layer.featureCount() == 2
    assert "2026-11-26" in layer.name()
    assert report.sia_status in ("current", "outdated", "future")

    # A newer cycle replaces the source of the layer already in the project.
    newer = json.loads(raw_dataset().decode("utf-8-sig"))
    newer["title"] = "UASZoneVersion 2099-01-01"
    path = tmp_path / "UASZones_2099-01-01_209901011200.json"
    path.write_text(json.dumps(newer), encoding="utf-8")
    page.import_sia(str(path))
    # 2099 is in the future: the cycle in force stays the 2026 one.
    assert "2026-11-26" in layer.name()


def test_invalid_import_is_reported(page, tmp_path, monkeypatch):
    logged = []
    monkeypatch.setattr(
        sia_files.PlgLogger,
        "log",
        staticmethod(lambda message, *a, **k: logged.append(message)),
    )
    bad = tmp_path / "bad.zip"
    bad.write_text("x", encoding="utf-8")
    assert page.import_sia(str(bad)) is None
    assert "none imported" in page.sia_label.text()
    assert any("Could not import" in message for message in logged)


def test_failed_layer_is_reported(page, project):
    def broken(source, folder):
        return QgsVectorLayer("not a layer", "x", "ogr"), None

    page._factory = broken
    page.set_checked(["plan_ign"])
    report = page.add_checked()
    assert report.failed and not report.added
    assert not project.layerTreeRoot().children()


def test_selection_buttons(page, project):
    page.set_checked(["buildings"])
    page.select_all_button.click()
    assert page.checked_ids() == [s.id for s in catalog.CATALOG]
    page.select_none_button.click()
    assert page.checked_ids() == []
    # Only ticks: nothing is added to the project.
    assert not project.layerTreeRoot().children()
    # The empty selection is remembered.
    again = LayersPage(factory=fake_factory)
    assert again.checked_ids() == []
    destroy(again)
    page.select_default_button.click()
    assert page.checked_ids() == catalog.flight_prep_ids()
    assert not project.layerTreeRoot().children()
    assert page.select_all_button.toolTip() == "Select all"
    for button in (
        page.select_all_button,
        page.select_none_button,
        page.select_default_button,
    ):
        assert not button.icon().isNull()


def test_filter_shows_less_and_keeps_the_ticks(page):
    shown = page._shown_ids
    page.select_none()
    first, second = (theme for theme, _ in page._themes[:2])
    second.setExpanded(True)
    page.set_checked(["osm"])
    page.filter_edit.setText("nature  RÉSERVE")  # every word, any order
    found = shown()
    assert found and "osm" not in found and len(found) < len(page._items)
    for layer_id in found:
        source = catalog.BY_ID[layer_id]
        text = f"{source.title} {source.description}".lower()
        assert "nature" in text and "reserve" in text, layer_id
    # The layers out of sight keep their ticks.
    page.select_all()
    assert set(page.checked_ids()) == found | {"osm"}
    page.select_none()
    assert page.checked_ids() == ["osm"]
    # The box of a theme shown in part does not reach the hidden ones.
    partial = [
        theme
        for theme, _ in page._themes
        if not theme.isHidden()
        and any(theme.child(i).isHidden() for i in range(theme.childCount()))
    ]
    checkable = qenum(Qt, "ItemFlag.ItemIsUserCheckable")
    assert partial and not any(t.flags() & checkable for t in partial)
    page.filter_edit.setText("zzz")
    assert shown() == set()
    page.filter_edit.clear()
    assert len(shown()) == len(page._items)
    assert all(t.flags() & checkable for t, _ in page._themes)
    assert second.isExpanded() and not first.isExpanded()


def test_empty_project_gets_lambert93_and_france(personal_root, project):
    canvas = QgsMapCanvas()
    page = LayersPage(project=project, factory=fake_factory, canvas=canvas)
    try:
        page.set_checked(["plan_ign"])
        report = page.add_checked()
        assert report.framed_france
        assert project.crs().authid() == "EPSG:2154"
        assert canvas.mapSettings().destinationCrs().authid() == "EPSG:2154"
        assert canvas.extent().contains(layer_loader.france_extent().center())
        assert canvas.extent().width() >= 1_000_000

        # The project is no longer empty: the view stays as it is.
        canvas.setExtent(
            layer_loader.QgsRectangle(650_000, 6_860_000, 660_000, 6_870_000)
        )
        page.set_checked(["zicad"])
        assert not page.add_checked().framed_france
        assert canvas.extent().width() < 100_000
    finally:
        destroy(page)
        destroy(canvas)


def test_empty_project_framed_before_qgis_first_layer_setup(personal_root, project):
    # With QGIS's bridge, as in QGIS: its own setup for the first layers
    # (CRS of the first layer, zoom on all layers) would undo the framing.
    canvas = QgsMapCanvas()
    bridge = QgsLayerTreeMapCanvasBridge(project.layerTreeRoot(), canvas)
    page = LayersPage(
        project=project, factory=fake_factory, canvas=canvas, bridge=bridge
    )
    try:
        assert bridge.autoSetupOnFirstLayer()
        page.set_checked(["plan_ign", "power_lines"])
        assert page.add_checked().framed_france
        # Let the bridge put the layers on the canvas (queued call).
        for _ in range(5):
            QCoreApplication.processEvents()
        assert project.crs().authid() == "EPSG:2154"
        assert canvas.mapSettings().destinationCrs().authid() == "EPSG:2154"
        assert canvas.extent().contains(layer_loader.france_extent().center())
        assert canvas.extent().width() < 3_000_000  # not the whole world
        # Switched on again for the next empty project.
        assert bridge.autoSetupOnFirstLayer()
    finally:
        destroy(page)
        destroy(bridge)
        destroy(canvas)


def test_open_the_map_of_an_empty_project(personal_root, project):
    canvas = QgsMapCanvas()
    bridge = QgsLayerTreeMapCanvasBridge(project.layerTreeRoot(), canvas)
    page = LayersPage(
        project=project, factory=fake_factory, canvas=canvas, bridge=bridge
    )
    try:
        page.set_checked(["plan_ign", "zicad"])
        assert page.open_map(3.81, 43.78)
        # On the map at once: the caller goes to the place right after.
        assert [layer.name() for layer in canvas.layers()] == ["Plan IGN"]
        # The base map only, not the other layers ticked.
        assert list(layer_loader.layer_ids_in(project)) == ["plan_ign"]
        assert project.crs().authid() == "EPSG:2154"
        # A project with a layer is left as it is.
        assert not page.open_map(3.81, 43.78) and len(project.mapLayers()) == 1
        # Overseas: metres there, not Lambert-93.
        project.clear()
        page.set_checked([])
        assert page.open_map(55.45, -21.11)
        assert list(layer_loader.layer_ids_in(project)) == ["osm"]
        assert project.crs().authid() == "EPSG:32740"
        assert canvas.mapSettings().destinationCrs().authid() == "EPSG:32740"
        for _ in range(5):
            QCoreApplication.processEvents()
        assert project.crs().authid() == "EPSG:32740"
        assert bridge.autoSetupOnFirstLayer()
    finally:
        destroy(page)
        destroy(bridge)
        destroy(canvas)


def test_nothing_added_resumes_qgis_first_layer_setup(personal_root, project):
    canvas = QgsMapCanvas()
    bridge = QgsLayerTreeMapCanvasBridge(project.layerTreeRoot(), canvas)
    page = LayersPage(
        project=project, factory=lambda s, f: (None, None), canvas=canvas, bridge=bridge
    )
    try:
        page.set_checked(["plan_ign"])
        assert not page.add_checked().added
        assert bridge.autoSetupOnFirstLayer()
    finally:
        destroy(page)
        destroy(bridge)
        destroy(canvas)


def test_project_with_layers_keeps_its_crs(page, project):
    own = QgsVectorLayer("Point?crs=EPSG:4326", "mine", "memory")
    project.addMapLayer(own)
    project.setCrs(own.crs())
    page.set_checked(["plan_ign"])
    assert not page.add_checked().framed_france
    assert project.crs().authid() == "EPSG:4326"


def test_layers_without_legend(page, project):
    page.set_checked(["shading", "contours"])
    page.add_checked()
    layers = layer_loader.layer_ids_in(project)
    assert layers["shading"].legend() is None
    assert layers["contours"].legend() is not None


def test_reference_point_symbols_differ():
    from Telepilot_FR.gui.layer_styles import renderer_for

    seen = set()
    for source in catalog.CATALOG:
        if source.theme != "geodesy" or source.kind != catalog.WFS:
            continue  # the public geodetic data (map) is an image
        if source.vector_style in (
            catalog.STYLE_RTK_BASE,
            catalog.STYLE_ANTENNA_CONTROL,
        ):
            continue  # one symbol per class: see the two tests below
        # Keep the renderer in a variable: it owns the symbol, and a
        # temporary renderer would be deleted (with its symbol) before
        # symbolLayer() is called, which crashes QGIS.
        renderer = renderer_for(source.vector_style)
        layer = renderer.symbol().symbolLayer(0)
        seen.add((layer.shape(), layer.color().name()))
    assert len(seen) == 4


def test_image_legends_are_folded(page, project):
    page.set_checked(["contours", "clc18", "power_lines"])
    page.add_checked()
    root = project.layerTreeRoot()
    layers = layer_loader.layer_ids_in(project)
    assert not root.findLayer(layers["contours"].id()).isExpanded()
    assert not root.findLayer(layers["clc18"].id()).isExpanded()
    assert root.findLayer(layers["power_lines"].id()).isExpanded()


def test_cadastral_parcels_are_labelled_with_their_number(qgis_app):
    from qgis.core import QgsVectorLayer

    from Telepilot_FR.gui import layer_styles

    layer = QgsVectorLayer("Polygon?crs=EPSG:4326&field=numero:string", "p", "memory")
    layer_styles.apply_labels(layer, catalog.BY_ID["cadastre_parcels"].label_field)
    assert layer.labelsEnabled()
    assert layer.labeling().settings().fieldName == "numero"


def test_rtk_bases_by_state(qgis_app):
    from qgis.core import QgsVectorLayer

    from Telepilot_FR.gui import layer_styles

    renderer = layer_styles.renderer_for(catalog.STYLE_RTK_BASE)
    # The rule of the range circles first (drawn under the bases), then one
    # rule per state of the base.
    range_rule, *rules = renderer.rootRule().children()
    assert range_rule.ruleKey() == layer_styles.RANGE_RULE_KEY
    assert [rule.label() for rule in rules] == layer_styles.rtk_base_state_labels()
    assert [rule.filterExpression() for rule in rules][0] == "\"ping\" = 'eteinte'"
    assert renderer.orderByEnabled()
    # The mount point as label, to the right of the point, up to 1:5,000,000.
    layer = QgsVectorLayer("Point?crs=EPSG:4326&field=mp:string", "b", "memory")
    layer_styles.apply_labels(layer, "mp", catalog.STYLE_RTK_BASE)
    settings = layer.labeling().settings()
    assert settings.fieldName == "mp"
    assert settings.format().background().enabled()
    assert settings.minimumScale == layer_styles.RTK_BASE_LABEL_MIN_SCALE


def test_position_control_by_horizontal_gap(qgis_app):
    from qgis.core import QgsVectorLayer

    from Telepilot_FR.gui import layer_styles

    renderer = layer_styles.renderer_for(catalog.STYLE_ANTENNA_CONTROL)
    rules = renderer.rootRule().children()
    assert len(rules) == 5
    assert rules[-1].isElse()
    # Three labels: mount point, horizontal gap, height gap.
    layer = QgsVectorLayer(
        "Point?crs=EPSG:4326&field=mount_point:string"
        "&field=dif_planimetry:double&field=dif_elev:double",
        "c",
        "memory",
    )
    layer_styles.apply_labels(layer, "mount_point", catalog.STYLE_ANTENNA_CONTROL)
    children = layer.labeling().rootRule().children()
    assert [rule.settings().fieldName for rule in children][0] == "mount_point"
    assert len(children) == 3
    assert all(rule.settings().isExpression for rule in children[1:])


def test_range_circles_of_the_bases(qgis_app):
    import math

    from qgis.core import (
        QgsCoordinateReferenceSystem,
        QgsExpression,
        QgsExpressionContext,
        QgsExpressionContextUtils,
        QgsFeature,
        QgsGeometry,
        QgsMapSettings,
        QgsPointXY,
        QgsRectangle,
        QgsVectorLayer,
    )
    from qgis.PyQt.QtCore import QSize

    from Telepilot_FR.gui import layer_styles

    renderer = layer_styles.renderer_for(catalog.STYLE_RTK_BASE)
    assert renderer.usingSymbolLevels()
    range_rule = layer_styles.range_rule_of(
        types.SimpleNamespace(renderer=lambda: renderer)
    )
    assert range_rule.label() == layer_styles.range_label()
    assert range_rule.minimumScale() == catalog.DEFAULT_RANGE_MIN_SCALE
    assert range_rule.symbol() is None  # a check box in the legend, no icon
    circles = range_rule.children()
    assert len(circles) == 2  # active, off
    circle = circles[0].symbol().symbolLayer(0)
    assert circle.layerType() == "SimpleMarker"
    assert circle.size() == float(layer_styles.RANGE_LEGEND_SIZE)
    size = circle.dataDefinedProperties().property(layer_styles._property_key("Size"))
    assert size.expressionString() == layer_styles.RANGE_SIZE_EXPRESSION

    # The circle has the range on the ground (the global variable, 30 km)
    # on the screen, in a Lambert-93, a Web Mercator and a WGS 84 map, at
    # Montpellier. 30 km on the ground, in map units: about 30,000 m in
    # Lambert-93, stretched by 1 / cos(latitude) in Web Mercator, and
    # 30 km / (6378137 m x pi / 180) degrees of latitude.
    QgsExpressionContextUtils.setGlobalVariable(catalog.RTK_RANGE_VARIABLE, 30)
    try:
        layer = QgsVectorLayer("Point?crs=EPSG:4326&field=mp:string", "b", "memory")
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(3.88, 43.61)))
        for crs, extent, radius in (
            ("EPSG:2154", QgsRectangle(700_000, 6_250_000, 830_000, 6_330_000), 30_000),
            (
                "EPSG:3857",
                QgsRectangle(360_000, 5_340_000, 500_000, 5_460_000),
                30_000 / math.cos(math.radians(43.61)),
            ),
            ("EPSG:4326", QgsRectangle(3.0, 43.2, 4.8, 44.0), 30_000 / 111_319.49),
        ):
            settings = QgsMapSettings()
            settings.setDestinationCrs(QgsCoordinateReferenceSystem(crs))
            settings.setExtent(extent)
            settings.setOutputSize(QSize(800, 600))
            context = QgsExpressionContext(
                QgsExpressionContextUtils.globalProjectLayerScopes(layer)
            )
            context.appendScope(QgsExpressionContextUtils.mapSettingsScope(settings))
            context.setFeature(feature)
            diameter = QgsExpression(layer_styles.RANGE_SIZE_EXPRESSION).evaluate(
                context
            )
            # Size on the screen: map units over map units per pixel, then
            # millimetres at the resolution of the map.
            pixels = 2 * radius / settings.mapUnitsPerPixel()
            expected = pixels * 25.4 / settings.outputDpi()
            assert diameter == pytest.approx(expected, rel=0.02), crs

        # No feature (the legend): nothing, so the fixed size of the symbol.
        empty = QgsExpressionContext(
            QgsExpressionContextUtils.globalProjectLayerScopes(layer)
        )
        assert QgsExpression(layer_styles.RANGE_SIZE_EXPRESSION).evaluate(empty) is None
    finally:
        QgsExpressionContextUtils.removeGlobalVariable(catalog.RTK_RANGE_VARIABLE)


def test_contour_lines_scale_is_a_setting(page, project):
    from Telepilot_FR.toolbelt import preferences

    try:
        preferences.set_contour_min_scale(50_000)
        page.set_checked(["contour_lines"])
        page.add_checked()
        layer = layer_loader.layer_ids_in(project)["contour_lines"]
        assert layer.hasScaleBasedVisibility()
        assert layer.minimumScale() == 50_000
        # A new value in the settings: the layer of the project follows.
        preferences.set_contour_min_scale(10_000)
        layer_loader.apply_min_scales(project)
        assert layer.minimumScale() == 10_000
    finally:
        QgsSettings().remove(preferences.KEY_CONTOUR_MIN_SCALE)
    assert preferences.contour_min_scale() == catalog.DEFAULT_CONTOUR_MIN_SCALE


def test_range_circles_scale_is_a_setting(page, project):
    from Telepilot_FR.gui import layer_styles
    from Telepilot_FR.toolbelt import preferences

    try:
        page.set_checked(["centipede"])
        page.add_checked()
        layer = layer_loader.layer_ids_in(project)["centipede"]
        # The "Range" entry of the legend is unfolded: its circles are seen.
        node = project.layerTreeRoot().findLayer(layer.id())
        assert layer_styles.RANGE_RULE_KEY in node.customProperty(
            layer_styles.EXPANDED_LEGEND_NODES
        )
        layer_styles.unfold_range_legend(node)  # twice: listed once
        assert (
            node.customProperty(layer_styles.EXPANDED_LEGEND_NODES).count(
                layer_styles.RANGE_RULE_KEY
            )
            == 1
        )
        # The circles, not the bases, follow the scale of the settings.
        assert not layer.hasScaleBasedVisibility()
        rule = layer_styles.range_rule_of(layer)
        assert rule.minimumScale() == catalog.DEFAULT_RANGE_MIN_SCALE
        assert rule.maximumScale() == 0  # no limit when zooming in
        preferences.set_range_min_scale(5_000_000)
        layer_loader.apply_min_scales(project)
        assert layer_styles.range_rule_of(layer).minimumScale() == 5_000_000
    finally:
        QgsSettings().remove(preferences.KEY_RANGE_MIN_SCALE)


def test_administrative_boundaries_have_no_fill():

    from Telepilot_FR.gui import layer_styles

    widths = []
    for style in (
        catalog.STYLE_ADMIN_REGION,
        catalog.STYLE_ADMIN_DEPARTEMENT,
        catalog.STYLE_ADMIN_EPCI,
        catalog.STYLE_ADMIN_COMMUNE,
    ):
        renderer = layer_styles.renderer_for(style)
        fill = renderer.symbol().symbolLayer(0)
        assert fill.brushStyle() == Qt.BrushStyle.NoBrush
        widths.append(fill.strokeWidth())
    # Heavier from the municipalities up to the regions.
    assert widths == sorted(widths, reverse=True)


def test_protected_areas_have_their_own_colours(qgis_app):
    from Telepilot_FR.gui import layer_styles

    seen = set()
    for source in catalog.CATALOG:
        if source.theme != "protected" or source.id == "protected_pn":
            continue
        renderer = layer_styles.renderer_for(source.vector_style)
        fill = renderer.symbol().symbolLayer(0)
        seen.add(fill.strokeColor().name())
        # Half-transparent at most: the map shows through.
        assert fill.fillColor().alpha() <= 128
    assert len(seen) == 8


def test_national_parks_core_and_area_of_adhesion(qgis_app):
    from qgis.core import QgsFeature, QgsRenderContext, QgsVectorLayer

    from Telepilot_FR.gui import layer_styles

    layer = QgsVectorLayer(
        "MultiPolygon?crs=EPSG:4326&field=id_mnhn:string", "pn", "memory"
    )
    renderer = layer_styles.renderer_for(catalog.STYLE_PROTECTED_PN)
    rules = renderer.rootRule().children()
    assert [rule.label() for rule in rules] == list(layer_styles.national_park_labels())
    context = QgsRenderContext()
    renderer.startRender(context, layer.fields())
    try:
        matched = []
        for code in ("FR3300004", "FR3400004"):
            feature = QgsFeature(layer.fields())
            feature.setAttribute("id_mnhn", code)
            matched.append(
                [rule.label() for rule in rules if rule.isFilterOK(feature, context)]
            )
    finally:
        renderer.stopRender(context)
    assert matched == [[rules[0].label()], [rules[1].label()]]
    # The area of adhesion is dashed, the core is not.
    styles = [rule.symbol().symbolLayer(0).strokeStyle() for rule in rules]
    assert styles[0] != styles[1]


def test_activity_areas_one_rule_per_category(qgis_app):
    from qgis.core import QgsFeature, QgsRenderContext, QgsVectorLayer

    from Telepilot_FR.gui import layer_styles

    layer = QgsVectorLayer(
        "MultiPolygon?crs=EPSG:4326&field=categorie:string", "zai", "memory"
    )
    renderer = layer_styles.renderer_for(catalog.STYLE_SENSITIVE_SITES)
    rules = renderer.rootRule().children()
    labels = layer_styles.activity_category_labels()
    # One rule per category of the BD TOPO, in the order of the catalogue,
    # then one for a category unknown to the plugin.
    assert [rule.label() for rule in rules] == [
        labels[value] for value in (*catalog.ACTIVITY_CATEGORIES, "")
    ]
    assert rules[-1].isElse()
    # Each one has its own check box in the legend.
    keys = {item.ruleKey() for item in renderer.legendSymbolItems()}
    assert len(keys) == len(rules)
    context = QgsRenderContext()
    renderer.startRender(context, layer.fields())
    try:
        matched = []
        for value in ("Santé", "Sport", "Something new"):
            feature = QgsFeature(layer.fields())
            feature.setAttribute("categorie", value)
            # The filters of the ordinary rules; the ELSE rule (whose own
            # filter accepts anything: QGIS applies "else" when drawing)
            # when none of them matches.
            found = [
                rule.label() for rule in rules[:-1] if rule.isFilterOK(feature, context)
            ]
            matched.append(found or [rules[-1].label()])
    finally:
        renderer.stopRender(context)
    assert matched == [[labels["Santé"]], [labels["Sport"]], [labels[""]]]


def test_info_icons_of_the_page(page, monkeypatch):
    # Each layer with a page of its source has an info icon; a click on
    # it opens that page, a click on the name does not.
    opened = []
    monkeypatch.setattr(
        page_module.source_indicators, "open_url", lambda url: opened.append(url)
    )
    item = page._items["power_lines"]
    assert not item.icon(page_module.INFO_COLUMN).isNull()
    assert page._items["shading"].icon(page_module.INFO_COLUMN).isNull()
    page._on_item_clicked(item, 0)
    assert opened == []
    page._on_item_clicked(item, page_module.INFO_COLUMN)
    assert opened == [catalog.PAGE_BD_TOPO]


def test_source_page_in_the_layer_metadata(page, project):
    page.set_checked(["power_lines"])
    page.add_checked()
    layer = layer_loader.layer_ids_in(project)["power_lines"]
    assert [link.url for link in layer.metadata().links()] == [catalog.PAGE_BD_TOPO]


def test_info_icons_in_the_qgis_layer_tree(page, project):
    from qgis.core import QgsLayerTreeModel
    from qgis.gui import QgsLayerTreeView

    from Telepilot_FR.gui.source_indicators import SourceIndicators

    view = QgsLayerTreeView()
    model = QgsLayerTreeModel(project.layerTreeRoot())
    view.setModel(model)
    indicators = SourceIndicators(view, project)
    try:
        page.set_checked(["power_lines", "shading"])
        page.add_checked()
        # Only the layer with a page of its source has an icon.
        assert indicators.indicator_count() == 1
        node = project.layerTreeRoot().findLayer(
            layer_loader.layer_ids_in(project)["power_lines"].id()
        )
        assert len(view.indicators(node)) == 1
        # A layer of the user (not from the catalogue): no icon.
        project.addMapLayer(QgsVectorLayer("Point?crs=EPSG:4326", "mine", "memory"))
        assert indicators.indicator_count() == 1
        indicators.unload()
        assert view.indicators(node) == []
    finally:
        destroy(view)


def test_about_page_lists_the_sources():
    from Telepilot_FR.gui.about_page import AboutPage

    about = AboutPage()
    try:
        text = about.browser.toHtml()
        assert catalog.PAGE_BD_TOPO in text and catalog.PAGE_SIA in text
        assert "Sources of the data" in text
    finally:
        destroy(about)
