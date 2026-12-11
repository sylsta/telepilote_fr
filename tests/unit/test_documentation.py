# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Keep the Read the Docs documentation in step with the code.

The documentation is updated in the same commit as the code (see
CONTRIBUTING.md). These tests catch the usual ways it falls behind: a page
without its French translation, a page missing from the navigation, a
navigation title without French translation, an included file that moved.
"""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
HELP = ROOT / "help"

#: Sections written in English only (for developers).
ENGLISH_ONLY = {"development"}


def _pages(lang):
    """Pages of one language, as paths relative to help/ without suffix."""
    return {
        p.relative_to(HELP).with_name(p.name.removesuffix(f".{lang}.md") + ".md")
        for p in HELP.rglob(f"*.{lang}.md")
    }


def _nav_pages(nav):
    for item in nav:
        for value in item.values():
            if isinstance(value, list):
                yield from _nav_pages(value)
            else:
                yield Path(value)


def _mkdocs_config():
    # The config uses no custom YAML tags, so safe_load is enough.
    return yaml.safe_load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"))


def test_every_user_page_is_translated():
    english, french = _pages("en"), _pages("fr")
    missing = {p for p in english - french if p.parts[0] not in ENGLISH_ONLY}
    assert not missing, f"pages without French translation: {sorted(missing)}"
    assert not french - english, "French pages without English original"


def test_navigation_matches_pages():
    nav = set(_nav_pages(_mkdocs_config()["nav"]))
    pages = _pages("en")
    assert nav - pages == set(), "navigation entries without a page"
    assert pages - nav == set(), "pages missing from the navigation"


def test_french_navigation_is_translated():
    config = _mkdocs_config()
    i18n = next(p["i18n"] for p in config["plugins"] if isinstance(p, dict))
    french = next(lang for lang in i18n["languages"] if lang["locale"] == "fr")
    titles = set()

    def collect(nav):
        for item in nav:
            for title, value in item.items():
                titles.add(title)
                if isinstance(value, list):
                    collect(value)

    collect(config["nav"])
    assert titles <= set(french["nav_translations"])


def test_included_files_and_markers_exist():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "--8<-- [start:changes]" in changelog
    assert "--8<-- [end:changes]" in changelog
    for page in HELP.rglob("*.md"):
        for line in page.read_text(encoding="utf-8").splitlines():
            if line.startswith('--8<-- "'):
                target = line.split('"')[1].split(":")[0]
                assert (ROOT / target).exists(), f"{page.name} includes {target}"
