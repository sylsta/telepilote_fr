# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Guard rails for the release process.

CHANGELOG.md, metadata.txt and CITATION.cff all carry the version number.
These tests fail as soon as they disagree, which in practice means
"you forgot to run ``make changelog``".
"""

import sync_changelog as sc


def _latest():
    return sc.parse_changelog(sc.CHANGELOG.read_text(encoding="utf-8"))[0]


def test_changelog_has_at_least_one_release():
    releases = sc.parse_changelog(sc.CHANGELOG.read_text(encoding="utf-8"))
    assert releases, "CHANGELOG.md must contain a '## X.Y.Z - YYYY-MM-DD' section"
    # Every entry must start with one of the agreed prefixes.
    for release in releases:
        for line in release.lines:
            prefix = line.split(":", 1)[0]
            assert prefix in {"Added", "Changed", "Fixed", "Removed"}, line


def test_metadata_matches_changelog():
    metadata = sc.METADATA.read_text(encoding="utf-8")
    latest = _latest()
    assert sc.read_metadata_value(metadata, "version") == latest.version
    releases = sc.parse_changelog(sc.CHANGELOG.read_text(encoding="utf-8"))
    expected = sc.render_metadata_changelog(releases)
    stored = sc.read_metadata_value(metadata, "changelog")
    assert stored == expected, "metadata.txt changelog is stale: run 'make changelog'"


def test_citation_matches_changelog():
    citation = sc.CITATION.read_text(encoding="utf-8")
    latest = _latest()
    assert sc.read_citation_value(citation, "version") == latest.version
    assert sc.read_citation_value(citation, "date-released") == latest.date


def test_about_reads_metadata():
    # __about__ must expose the same version as metadata.txt.
    from Telepilot_FR import __about__

    assert __about__.__version__ == _latest().version
    assert __about__.__title__ == "Télépilote FR"


def test_parse_changelog_ignores_introduction():
    text = "# Changelog\n\nIntro text\n\n## 1.0.0 - 2026-01-02\n\nAdded: a\nFixed: b\n"
    releases = sc.parse_changelog(text)
    assert [(r.version, r.date, r.lines) for r in releases] == [
        ("1.0.0", "2026-01-02", ["Added: a", "Fixed: b"])
    ]


def test_metadata_has_french_description_and_about():
    # QGIS's plugin manager shows description[fr] and about[fr] to French
    # users of the installed plugin: both exist, with the same warning.
    import configparser

    parser = configparser.ConfigParser(interpolation=None)
    parser.read(sc.METADATA, encoding="utf-8")
    general = parser["general"]
    assert general["description[fr]"].startswith("Préparer des vols de drone")
    assert "Outil non officiel" in general["about[fr]"]
    assert "Unofficial tool" in general["about"]


def test_metadata_layout_keeps_texts_apart():
    # Layout of metadata.txt, as in the other plugins of the author: the
    # general fields first, then the tags, the English texts, their French
    # translation and the changelog, each group after a blank line so that
    # the multi-paragraph "about" values are easy to tell apart.
    lines = sc.METADATA.read_text(encoding="utf-8").splitlines()
    keys = [
        line.split("=", 1)[0]
        for line in lines
        if line and not line[0].isspace() and "=" in line
    ]
    for later, earlier in (
        ("tags", "category"),
        ("description", "tags"),
        ("description[fr]", "about"),
        ("changelog", "about[fr]"),
    ):
        assert keys.index(earlier) < keys.index(later), (
            f"{earlier} must come before {later}"
        )
    for key in ("tags", "description", "description[fr]", "changelog"):
        index = next(i for i, line in enumerate(lines) if line.startswith(f"{key}="))
        assert lines[index - 1] == "", f"a blank line must precede {key}="


def test_metadata_changelog_is_nested_by_release_and_prefix():
    # Same layout as the other plugins of the author: an empty "changelog=",
    # releases indented with four spaces, prefixes and entries with eight.
    releases = sc.parse_changelog(
        "## 0.2.0 - 2026-12-20\n\nAdded: a\nFixed: b\nAdded: c\n\n"
        "## 0.1.0 - 2026-12-12\n\nAdded: d\n"
    )
    assert sc.render_metadata_changelog(releases).split("\n") == [
        "",
        "    0.2.0 (2026-12-20)",
        "        Added:",
        "        - a",
        "        - c",
        "        Fixed:",
        "        - b",
        "    0.1.0 (2026-12-12)",
        "        Added:",
        "        - d",
    ]


def test_readme_experimental_badge_follows_metadata():
    # The "status: experimental" badge of README.md goes with
    # experimental=True in metadata.txt: it is removed when the plugin
    # stops being experimental, and comes back if it becomes so again.
    import configparser

    parser = configparser.ConfigParser(interpolation=None)
    parser.read(sc.METADATA, encoding="utf-8")
    experimental = parser["general"].getboolean("experimental")
    readme = (sc.ROOT / "README.md").read_text(encoding="utf-8")
    assert ("badge/status-experimental" in readme) == experimental
