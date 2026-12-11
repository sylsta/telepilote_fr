#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Print the CHANGELOG.md section of one version, as Markdown release notes.

Usage: ``python3 scripts/release_notes.py 0.1.0 > release_notes.md``

Used by the GitLab ``package`` job to fill the description of the GitLab
release, so that the notes are written once, in CHANGELOG.md.
"""

import sys

from sync_changelog import CHANGELOG, parse_changelog


def notes(version: str) -> str:
    """Return the release notes of ``version`` as a Markdown list."""
    for release in parse_changelog(CHANGELOG.read_text(encoding="utf-8")):
        if release.version == version:
            lines = [f"Télépilote FR {release.version} ({release.date})", ""]
            lines += [f"- {line}" for line in release.lines]
            return "\n".join(lines) + "\n"
    raise SystemExit(f"Version {version} not found in CHANGELOG.md")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.stdout.write(notes(sys.argv[1]))
