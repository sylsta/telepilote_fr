# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Info icons in the QGIS layer tree, next to the catalogue layers.

QGIS lets a plugin show small icons ("indicators") at the right of a layer
in the layer tree, as it does itself for a filtered or embedded layer. Each
layer added from the catalogue gets one: clicked, it opens the page of the
source of the data (core/layer_catalog.INFO_URLS) in the web browser; its
tooltip names the producer and the licence.

The indicators are not saved in the project: they are set again whenever
the layer tree changes (layers added, project opened) and removed when the
plugin is unloaded. A layer is recognised by its catalogue id, a custom
property written when it was added (layer_loader.LAYER_ID_PROPERTY), so a
layer renamed or moved keeps its icon.
"""

from __future__ import annotations

import contextlib

from qgis.core import QgsApplication, QgsLayerTreeLayer, QgsProject
from qgis.gui import QgsLayerTreeViewIndicator
from qgis.PyQt.QtCore import QCoreApplication, QObject, QUrl
from qgis.PyQt.QtGui import QDesktopServices

from telepilote_fr.core import layer_catalog as catalog
from telepilote_fr.gui import layer_loader

#: QGIS theme icon of the indicators (the "information" icon of QGIS).
ICON = "/mIconInfo.svg"


def open_url(url: str) -> bool:
    """Open ``url`` in the web browser."""
    return QDesktopServices.openUrl(QUrl(url))


def source_tooltip(source: catalog.LayerSource) -> str:
    """Tooltip of an info icon: producer, licence, what a click does."""
    licence = QCoreApplication.translate(catalog.CONTEXT, source.licence)
    return "\n".join(
        [
            QCoreApplication.translate("SourceIndicators", "Source: {}").format(
                source.attribution
            ),
            QCoreApplication.translate("SourceIndicators", "Licence: {}").format(
                licence
            ),
            QCoreApplication.translate(
                "SourceIndicators", "Click to open the page of the source."
            ),
        ]
    )


class SourceIndicators(QObject):
    """Keep an info icon on every catalogue layer of a layer tree view."""

    def __init__(self, view, project: QgsProject | None = None, parent=None):
        """
        :param view: the QGIS layer tree view (``iface.layerTreeView()``).
        :param project: the project shown by the view (the current one by
            default).
        """
        super().__init__(parent)
        self._view = view
        self._project = project or QgsProject.instance()
        #: Indicators set, as (layer tree node, indicator) pairs.
        self._set: list[tuple[QgsLayerTreeLayer, QgsLayerTreeViewIndicator]] = []
        root = self._project.layerTreeRoot()
        root.addedChildren.connect(self._on_tree_changed)
        root.removedChildren.connect(self._on_tree_changed)
        self._project.readProject.connect(self._on_tree_changed)
        self.refresh()

    def _on_tree_changed(self, *_args) -> None:
        self.refresh()

    def refresh(self) -> None:
        """Give an icon to the catalogue layers that have none yet, and
        forget the nodes that left the tree."""
        root = self._project.layerTreeRoot()
        nodes = root.findLayers()
        self._set = [(node, ind) for node, ind in self._set if node in nodes]
        done = {id(node) for node, _ in self._set}
        for node in nodes:
            if id(node) in done or node.layer() is None:
                continue
            layer_id = node.layer().customProperty(layer_loader.LAYER_ID_PROPERTY)
            source = catalog.BY_ID.get(str(layer_id)) if layer_id else None
            url = catalog.info_url(source) if source else ""
            if not url:
                continue
            indicator = QgsLayerTreeViewIndicator(self._view)
            indicator.setIcon(QgsApplication.getThemeIcon(ICON))
            indicator.setToolTip(source_tooltip(source))
            # The page is bound now: the slot keeps no reference to the node.
            indicator.clicked.connect(lambda _index, page=url: open_url(page))
            self._view.addIndicator(node, indicator)
            self._set.append((node, indicator))

    def indicator_count(self) -> int:
        """Number of icons set (tests)."""
        return len(self._set)

    def unload(self) -> None:
        """Remove every icon and stop following the project."""
        root = self._project.layerTreeRoot()
        # TypeError/RuntimeError: already disconnected, or object deleted.
        with contextlib.suppress(TypeError, RuntimeError):
            root.addedChildren.disconnect(self._on_tree_changed)
            root.removedChildren.disconnect(self._on_tree_changed)
            self._project.readProject.disconnect(self._on_tree_changed)
        for node, indicator in self._set:
            with contextlib.suppress(RuntimeError):
                self._view.removeIndicator(node, indicator)
        self._set = []
