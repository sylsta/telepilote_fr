# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Plugins > Télépilote FR > Layers: a tick is a layer of the project."""

import pytest
from qgis.core import QgsSettings, QgsVectorLayer
from qgis.PyQt.QtCore import QPoint, Qt
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QApplication

from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.gui import layer_loader, layer_tree
from Telepilot_FR.gui.layers_menu import LayersMenu
from Telepilot_FR.gui.layers_page import KEY_CHECKED
from Telepilot_FR.Telepilot_FR_main import TelepiloteFrPlugin


def fake_factory(source, _folder):
    """A memory layer instead of the online one; no SIA dataset."""
    if source.kind == catalog.SIA:
        return None, None
    return QgsVectorLayer("Polygon?crs=EPSG:4326", source.title, "memory"), None


@pytest.fixture
def plugin(iface):
    QgsSettings().remove(KEY_CHECKED)
    running = TelepiloteFrPlugin(iface)
    running.initGui()
    running.layers_page._factory = fake_factory
    menu = running.main_menu.layers_menu
    yield running
    menu._project.clear()
    running.unload()
    QgsSettings().remove(KEY_CHECKED)


@pytest.fixture
def menu(plugin) -> LayersMenu:
    return plugin.main_menu.layers_menu


def _present(menu) -> set:
    return set(layer_loader.layer_ids_in(menu._project))


def _first(theme: str, count: int = 1) -> list[str]:
    return [s.id for s in catalog.CATALOG if s.theme == theme][:count]


def test_themes_and_entries(menu):
    titles = [entry.text() for entry in menu.actions()]
    assert titles[:2] == ["Regulation (0/4)", "Protected areas (0/9)"]
    assert titles[-3:] == [
        "Add the default layers",
        "Import the UAS zones of the SIA…",
        "Tidy up the layers",
    ]
    assert set(menu.ticks) == set(catalog.BY_ID)


def test_each_theme_has_its_icon(plugin, menu):
    """The same in the menu and in the tab, drawn whole at 16 pixels."""
    tree = plugin.layers_page.tree
    drawn = []
    for index, (theme, _title, _ids) in enumerate(menu.themes):
        picture = theme.icon().pixmap(16, 16).toImage()
        assert picture == tree.topLevelItem(index).icon(0).pixmap(16, 16).toImage()
        seen = [
            picture.pixelColor(x, y).alpha() > 0
            for x in range(picture.width())
            for y in range(picture.height())
        ]
        assert sum(seen) > len(seen) / 4, theme.title()
        drawn.append(picture)
    assert all(a != b for i, a in enumerate(drawn) for b in drawn[:i])


def test_tick_adds_and_untick_removes(plugin, menu):
    parks, reserves = _first("protected", 2)
    chosen = plugin.layers_page.checked_ids()
    menu.ticks[parks].trigger()
    menu.ticks[reserves].trigger()
    assert _present(menu) == {parks, reserves}
    assert menu.ticks[parks].isChecked()
    assert menu.actions()[1].text() == "Protected areas (2/9)"
    menu.ticks[reserves].trigger()
    assert _present(menu) == {parks}
    assert not menu.ticks[reserves].isChecked()
    # The last layer gone, no empty group is left.
    menu.ticks[parks].trigger()
    assert layer_tree.find(menu._project, "protected") is None
    assert layer_tree.find(menu._project, layer_tree.DATA) is None
    # The selection of the tab is another thing.
    assert plugin.layers_page.checked_ids() == chosen


def test_put_back_as_it_was(menu, iface):
    (parks,) = _first("protected")
    menu.ticks[parks].trigger()
    layer = layer_loader.layer_ids_in(menu._project)[parks]
    layer.setName("My parks")
    layer.setOpacity(0.3)
    menu._project.layerTreeRoot().findLayer(layer.id()).setItemVisibilityChecked(False)
    menu.ticks[parks].trigger()
    assert iface.message_bar.currentItem() is menu._notice
    assert menu.put_back()
    again = layer_loader.layer_ids_in(menu._project)[parks]
    assert (again.name(), again.opacity()) == ("My parks", 0.3)
    node = menu._project.layerTreeRoot().findLayer(again.id())
    assert not node.itemVisibilityChecked()
    assert node.parent().customProperty(layer_tree.THEME_PROPERTY) == "protected"
    assert menu.ticks[parks].isChecked()
    assert not menu.put_back()


def test_another_base_map_takes_the_place_of_the_one_removed(menu):
    first, second = _first("base", 2)
    root = menu._project.layerTreeRoot()

    def shown() -> list[str]:
        found = layer_loader.layer_ids_in(menu._project).items()
        return [i for i, lay in found if root.findLayer(lay).itemVisibilityChecked()]

    menu.ticks[first].trigger()
    menu.ticks[second].trigger()
    assert shown() == [second]
    menu.ticks[second].trigger()
    assert shown() == [first]
    assert menu.put_back() and shown() == [second]


def test_nothing_to_put_back_in_another_project(menu):
    (parks,) = _first("protected")
    menu.ticks[parks].trigger()
    menu.ticks[parks].trigger()
    menu._project.clear()
    assert not menu.put_back() and _present(menu) == set()


def test_message_of_a_layer_closed_after_another_removal(menu):
    first, second = _first("protected", 2)
    for layer_id in (first, second):
        menu.ticks[layer_id].trigger()
    for layer_id in (first, second):
        menu.ticks[layer_id].trigger()
    QApplication.sendPostedEvents(None, 0)  # the first message is destroyed
    QApplication.processEvents()
    assert menu.put_back()
    assert _present(menu) == {second}


def test_ticks_follow_the_project(plugin, menu):
    """Layers added by the tab, removed in the tree of QGIS."""
    plugin.layers_page.set_checked(_first("relief", 2))
    plugin.layers_page.add_checked()
    first, second = _first("relief", 2)
    assert menu.ticks[first].isChecked() and menu.ticks[second].isChecked()
    layer = layer_loader.layer_ids_in(menu._project)[first]
    menu._project.removeMapLayer(layer.id())
    assert not menu.ticks[first].isChecked() and menu.ticks[second].isChecked()


def test_service_without_answer_leaves_no_tick(plugin, menu):
    plugin.layers_page._factory = lambda *_: (QgsVectorLayer("x", "x", "ogr"), None)
    (parks,) = _first("protected")
    menu.ticks[parks].trigger()
    assert not menu.ticks[parks].isChecked() and _present(menu) == set()


def test_uas_zones_ask_for_the_file(plugin, menu, monkeypatch):
    asked = []
    monkeypatch.setattr(
        plugin.layers_page, "import_sia", lambda: asked.append("file") and None
    )
    (zones,) = (s.id for s in catalog.CATALOG if s.kind == catalog.SIA)
    assert menu._asks_a_file(menu.ticks[zones])
    menu.ticks[zones].trigger()
    assert asked == ["file"] and not menu.ticks[zones].isChecked()


def test_default_layers(plugin, menu):
    menu.default_action.trigger()
    wanted = set(catalog.flight_prep_ids())
    missing = {i for i in wanted if catalog.BY_ID[i].kind == catalog.SIA}
    assert _present(menu) == wanted - missing


def test_menu_stays_open_on_a_tick(menu):
    theme = menu.themes[1][0]
    theme.popup(QPoint(0, 0))
    QApplication.processEvents()
    for action in theme.actions()[:2]:
        where = theme.actionGeometry(action).center()
        QTest.mouseMove(theme, where)
        QTest.mouseClick(theme, Qt.MouseButton.LeftButton, pos=where)
    assert theme.isVisible()
    assert _present(menu) == set(_first("protected", 2))
    theme.close()
