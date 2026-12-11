# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The "About" page of the panel: what the plugin does, and its limits.

The limits matter as much as the features: Télépilote FR shows official
open data to help prepare a flight, but it is not an official tool and
grants no authorisation. The page says so in plain words, and links to the
documentation (in the language of QGIS) and to the source code.
"""

from __future__ import annotations

import html

from qgis.PyQt.QtWidgets import QTextBrowser, QVBoxLayout, QWidget

from telepilote_fr.__about__ import (
    __title__,
    __uri_documentation__,
    __uri_repository__,
    __version__,
)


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
                            "useful to prepare a flight, offline areas for the "
                            "field, and the team's drone inventory, shared with "
                            "Nextcloud."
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
