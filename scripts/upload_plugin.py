#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Upload a plugin zip to the official QGIS plugin repository.

Usage::

    export OSGEO_USER=... OSGEO_PASSWORD=...
    python3 scripts/upload_plugin.py dist/telepilote_fr-0.1.0.zip

plugins.qgis.org exposes an XML-RPC endpoint whose ``plugin.upload`` method
takes the zip file, base64-encoded, and authenticates with the OSGeo user
id. This is the mechanism documented by QGIS (``plugin_upload.py``) and used
by qgis-plugin-ci; doing it with the standard library avoids an extra tool
in the publishing workflow, and lets us upload exactly the zip built (and
tested) by ``make zip``, compiled translations included.

The credentials are read from the environment, never from the command line,
so that they do not appear in CI logs or in the shell history.
"""

import os
import sys
import xmlrpc.client
from pathlib import Path
from urllib.parse import quote

ENDPOINT = "plugins.qgis.org:443/plugins/RPC2/"


def upload(zip_path: Path, user: str, password: str) -> None:
    """Send ``zip_path`` to plugins.qgis.org and print the server answer."""
    url = f"https://{quote(user, safe='')}:{quote(password, safe='')}@{ENDPOINT}"
    server = xmlrpc.client.ServerProxy(url, verbose=False)
    try:
        plugin_id, version_id = server.plugin.upload(
            xmlrpc.client.Binary(zip_path.read_bytes())
        )
    except xmlrpc.client.ProtocolError as exc:
        # Never print exc.url: it contains the password.
        raise SystemExit(f"Upload refused: HTTP {exc.errcode} {exc.errmsg}") from None
    except xmlrpc.client.Fault as exc:
        raise SystemExit(f"Upload refused: {exc.faultString}") from None
    print(f"Uploaded {zip_path.name}: plugin id {plugin_id}, version id {version_id}")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    user = os.environ.get("OSGEO_USER")
    password = os.environ.get("OSGEO_PASSWORD")
    if not user or not password:
        raise SystemExit("OSGEO_USER and OSGEO_PASSWORD must be set")
    upload(Path(sys.argv[1]), user, password)


if __name__ == "__main__":
    main()
