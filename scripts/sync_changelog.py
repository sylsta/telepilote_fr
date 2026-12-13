#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Propagate CHANGELOG.md into metadata.txt and CITATION.cff.

``CHANGELOG.md`` is the one file edited by hand at release time. This script
(run with ``make changelog``) reads its newest ``## X.Y.Z - YYYY-MM-DD``
section and:

* sets ``version=`` in ``telepilote_fr/metadata.txt``;
* rewrites the ``changelog=`` block of ``metadata.txt``, which the QGIS plugin
  manager displays to users, from every section of ``CHANGELOG.md``;
* sets ``version`` and ``date-released`` in ``CITATION.cff``.

``tests/unit/test_release_consistency.py`` imports the parsing functions
below and fails if the three files disagree, so a forgotten
``make changelog`` is caught by the CI before a tag is pushed.

Only the standard library is used, so the script runs anywhere.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "CHANGELOG.md"
METADATA = ROOT / "telepilote_fr" / "metadata.txt"
CITATION = ROOT / "CITATION.cff"

#: ``## 1.2.3 - 2026-12-10`` (the dash may be a hyphen or an en dash).
_SECTION_RE = re.compile(r"^##\s+(\d+\.\d+\.\d+)\s+[-–]\s+(\d{4}-\d{2}-\d{2})\s*$")


@dataclass
class Release:
    """One ``## X.Y.Z - date`` section of CHANGELOG.md."""

    version: str
    date: str
    lines: list[str] = field(default_factory=list)


def parse_changelog(text: str) -> list[Release]:
    """Return the releases of ``CHANGELOG.md``, newest first.

    Every non-empty line below a section heading is kept as one change entry
    (``Added: ...``, ``Fixed: ...``). Text before the first heading (the
    introduction of the file) is ignored, and so are HTML comments, such as
    the markers delimiting the part included in the documentation.
    """
    releases: list[Release] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("<!--"):
            continue
        match = _SECTION_RE.match(line)
        if match:
            releases.append(Release(match.group(1), match.group(2)))
        elif releases and line:
            releases[-1].lines.append(line)
    return releases


def render_metadata_changelog(releases: list[Release]) -> str:
    """Build the value of the ``changelog=`` key of ``metadata.txt``.

    The layout is the one of the other plugins of the author::

        changelog=
            0.2.0 (2026-12-20)
                Added:
                - first added entry
                Fixed:
                - first fixed entry

    ``changelog=`` itself is left empty; each release is on a line indented
    with four spaces, and its entries are grouped under their prefix
    (``Added``, ``Changed``, ``Fixed``, ``Removed``, in the order they first
    appear in CHANGELOG.md), indented with eight spaces. Continuation lines
    of a value in an INI file only need to be indented: the plugin manager
    shows them as they are written.
    """
    out: list[str] = [""]
    for release in releases:
        out.append(f"    {release.version} ({release.date})")
        groups: dict[str, list[str]] = {}
        for line in release.lines:
            prefix, _, entry = line.partition(":")
            if not entry:
                # A line without a prefix is kept under "Changed".
                prefix, entry = "Changed", line
            groups.setdefault(prefix.strip(), []).append(entry.strip())
        for prefix, entries in groups.items():
            out.append(f"        {prefix}:")
            out.extend(f"        - {entry}" for entry in entries)
    return "\n".join(out)


def read_metadata_value(text: str, key: str) -> str:
    """Return the (possibly multi-line) value of ``key`` in metadata.txt.

    A value continues on the following lines as long as they are indented.
    The continuation lines are returned with their indentation, joined by
    newlines, exactly as they appear in the file.
    """
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(f"{key}="):
            value = [line[len(key) + 1 :]]
            for follower in lines[index + 1 :]:
                if follower.startswith((" ", "\t")):
                    value.append(follower)
                else:
                    break
            return "\n".join(value).rstrip()
    raise KeyError(key)


def replace_metadata_value(text: str, key: str, value: str) -> str:
    """Return ``text`` with the whole value of ``key`` replaced by ``value``."""
    old = read_metadata_value(text, key)
    return text.replace(f"{key}={old}", f"{key}={value}", 1)


def read_citation_value(text: str, key: str) -> str:
    """Return a top-level scalar of CITATION.cff, without its quotes."""
    match = re.search(rf'^{re.escape(key)}:\s*"?([^"\n]*)"?\s*$', text, re.MULTILINE)
    if not match:
        raise KeyError(key)
    return match.group(1)


def replace_citation_value(text: str, key: str, value: str) -> str:
    """Return CITATION.cff ``text`` with a top-level scalar replaced."""
    return re.sub(
        rf"^{re.escape(key)}:.*$",
        f'{key}: "{value}"',
        text,
        count=1,
        flags=re.MULTILINE,
    )


def main() -> int:
    """Synchronise the files; return a process exit code."""
    releases = parse_changelog(CHANGELOG.read_text(encoding="utf-8"))
    if not releases:
        print("CHANGELOG.md has no '## X.Y.Z - YYYY-MM-DD' section", file=sys.stderr)
        return 1
    latest = releases[0]

    metadata = METADATA.read_text(encoding="utf-8")
    metadata = replace_metadata_value(metadata, "version", latest.version)
    metadata = replace_metadata_value(
        metadata, "changelog", render_metadata_changelog(releases)
    )
    METADATA.write_text(metadata, encoding="utf-8")

    citation = CITATION.read_text(encoding="utf-8")
    citation = replace_citation_value(citation, "version", latest.version)
    citation = replace_citation_value(citation, "date-released", latest.date)
    CITATION.write_text(citation, encoding="utf-8")

    print(f"metadata.txt and CITATION.cff synchronised to {latest.version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
