# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The "About" window of the panel (the "?" button of the tab bar, and the
Plugins menu): what the plugin does, and its limits.

The limits matter as much as the features: Télépilote FR shows official
open data to help prepare a flight, but it is not an official tool and
grants no authorisation. The page says so in plain words, and links to the
documentation (in the language of QGIS) and to the source code.

It also lists the sources of the data, made from the catalogue
(core/layer_catalog.sources): each page of a producer, with the layers it
describes, so the list never lags behind the catalogue.
"""

from __future__ import annotations

import html

from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.__about__ import (
    __title__,
    __uri_documentation__,
    __uri_repository__,
    __version__,
)
from Telepilot_FR.core import contacts, geocoding, profile
from Telepilot_FR.core import layer_catalog as catalog
from Telepilot_FR.gui import layer_loader
from Telepilot_FR.toolbelt.compat import qenum


class AboutPage(QWidget):
    """Read-only page; the links open in the web browser."""

    def __init__(self, documentation_url: str = __uri_documentation__, parent=None):
        """:param documentation_url: documentation in the user's language."""
        super().__init__(parent)
        self.browser = QTextBrowser(self)
        self.browser.setOpenExternalLinks(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.browser)
        self.browser.setHtml(self.html(documentation_url))

    def html(self, documentation_url: str) -> str:
        """The page content (escaped: translations may contain "<" or "&")."""
        esc = html.escape
        return "".join(
            [
                f"<h3>{esc(__title__)} {esc(__version__)}</h3>",
                "<p>{}</p>".format(
                    esc(
                        self.tr(
                            "Prepare drone flights in France with QGIS: the layers "
                            "useful to prepare a flight; the flight zones of the "
                            "team, with their procedures and the perimeter free of "
                            "uninvolved persons; the missions, checked against the "
                            "data, with the weather and the profile of the flight; "
                            "data and offline layers for the field; the drones, "
                            "the remote pilots and the flight log of the team, "
                            "shared with Nextcloud."
                        )
                    )
                ),
                "<p><b>{}</b> {}</p>".format(
                    esc(self.tr("Unofficial tool.")),
                    esc(
                        self.tr(
                            "It shows official open data but grants no "
                            "authorisation. Checking the regulations in force, "
                            "including the UAS geographical zones, remains the "
                            "remote pilot's responsibility."
                        )
                    ),
                ),
                '<p><a href="{}">{}</a> · <a href="{}">{}</a></p>'.format(
                    esc(documentation_url),
                    esc(self.tr("Documentation")),
                    esc(__uri_repository__),
                    esc(self.tr("Source code")),
                ),
                self.sources_html(),
                "<p><small>{}</small></p>".format(
                    esc(
                        self.tr(
                            "Free software under the GNU GPL v3 or later. "
                            "Sylvain Théry - CNRS - UMR 5281 ART-Dev."
                        )
                    )
                ),
            ]
        )

    def sources_html(self) -> str:
        """ "Sources of the data": each page with the layers it describes."""
        esc = html.escape
        items = []
        for url, sources in catalog.sources():
            titles = ", ".join(layer_loader.title_of(s) for s in sources)
            producer = QCoreApplication.translate(
                catalog.CONTEXT, sources[0].attribution
            )
            items.append(
                f'<li><a href="{esc(url)}">{esc(producer)}</a>: {esc(titles)}</li>'
            )
        # Not a layer: the directory read by the checks for the contacts.
        items.append(
            '<li><a href="{}">{}</a>: {}</li>'.format(
                esc(contacts.ANNUAIRE_PAGE),
                esc(contacts.ATTRIBUTION),
                esc(
                    self.tr(
                        "contacts of the town halls, gendarmerie and police in the "
                        "checks (Annuaire de l'administration, Licence Ouverte 2.0)"
                    )
                ),
            )
        )
        # Nor this one: the addresses and places searched.
        items.append(
            '<li><a href="{}">{}</a>: {}</li>'.format(
                esc(geocoding.PAGE),
                esc(geocoding.ATTRIBUTION),
                esc(
                    self.tr(
                        "search of an address or a place, address nearest to a "
                        "point checked (Géoplateforme, Licence Ouverte 2.0)"
                    )
                ),
            )
        )
        # Not a layer either: the elevation service of the mission profile.
        items.append(
            '<li><a href="{}">{}</a>: {}</li>'.format(
                esc(profile.ALTI_PAGE),
                esc(profile.ALTI_ATTRIBUTION),
                esc(
                    self.tr(
                        "ground along the flight path in the mission profile "
                        "(elevation service, RGE ALTI, Licence Ouverte 2.0)"
                    )
                ),
            )
        )
        return "<h4>{}</h4><ul>{}</ul>".format(
            esc(self.tr("Sources of the data")), "".join(items)
        )


class AboutDialog(QDialog):
    """The :class:`AboutPage` in a window, closed with Close."""

    def __init__(self, documentation_url: str = __uri_documentation__, parent=None):
        super().__init__(parent)
        self.setWindowTitle(
            QCoreApplication.translate("AboutPage", "About {}").format(__title__)
        )
        self.page = AboutPage(documentation_url, self)
        buttons = QDialogButtonBox(qenum(QDialogButtonBox, "StandardButton.Close"))
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.page)
        layout.addWidget(buttons)
        self.resize(520, 600)
