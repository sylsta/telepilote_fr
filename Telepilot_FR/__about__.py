# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Plugin metadata, read once from ``metadata.txt``.

``metadata.txt`` is the single source of truth for everything QGIS (and the
official plugin repository) needs to know about the plugin: its name, its
version, the supported QGIS range, and so on. Rather than repeating those
values in Python code, where they would inevitably drift apart, this module
parses the file once at import time and exposes the values as module-level
constants (``__title__``, ``__version__``...).

This module deliberately imports nothing from QGIS or Qt, so it can be used
by the pure-Python unit tests and by the helper scripts in ``scripts/``.
"""

from configparser import ConfigParser
from pathlib import Path

#: Folder of the plugin package (the one that ends up in the zip file).
DIR_PLUGIN_ROOT: Path = Path(__file__).parent

#: Path of the metadata file parsed below.
PATH_METADATA: Path = DIR_PLUGIN_ROOT / "metadata.txt"


def plugin_metadata_as_dict() -> dict:
    """Read ``metadata.txt`` and return its sections as nested dictionaries.

    ``interpolation=None`` matters: the ``about`` and ``changelog`` values may
    legitimately contain ``%`` characters, which the default ConfigParser
    interpolation would try (and fail) to expand.

    :return: ``{"general": {"name": ..., "version": ..., ...}}``
    :rtype: dict
    :raises OSError: if the metadata file cannot be read.
    """
    config = ConfigParser(interpolation=None)
    # Explicit UTF-8: the author's name contains a non-ASCII character and
    # the default encoding on Windows would not be UTF-8.
    with PATH_METADATA.open(encoding="utf-8") as handle:
        config.read_file(handle)
    return {section: dict(config.items(section)) for section in config.sections()}


_METADATA = plugin_metadata_as_dict()["general"]

__title__: str = _METADATA["name"]
__version__: str = _METADATA["version"]
__author__: str = _METADATA["author"]
__email__: str = _METADATA["email"]
__summary__: str = _METADATA["description"]
__uri_homepage__: str = _METADATA["homepage"]
__uri_repository__: str = _METADATA["repository"]
__uri_tracker__: str = _METADATA["tracker"]
__qgis_min__: str = _METADATA["qgisminimumversion"]
__qgis_max__: str = _METADATA["qgismaximumversion"]

#: Online documentation (Read the Docs). The French version is under "fr/".
__uri_documentation__: str = "https://telepilote-fr.readthedocs.io/"

#: About the author: the page of the plugins on plugins.qgis.org, the personal
#: page, and the one of the laboratory (end of the PDF sheet, home page of the
#: documentation).
__uri_plugins__: str = "https://plugins.qgis.org/plugins/user/sylther/"
__uri_author__: str = "https://www.linkedin.com/in/sylvain-th%C3%A9ry/"
__uri_laboratory__: str = "https://art-dev.cnrs.fr/"

#: Short, filesystem- and settings-friendly identifier of the plugin. It is
#: used as the QgsSettings group, as the name of the folder created in the
#: QGIS profile, and as the prefix of the translation files. It is not the
#: name of the plugin folder (``Telepilot_FR``, the identifier of the plugin
#: for QGIS and plugins.qgis.org): it stayed ``telepilote_fr`` when the folder
#: was renamed, so that the settings, the personal library and the projects
#: made before keep working.
__slug__: str = "telepilote_fr"
