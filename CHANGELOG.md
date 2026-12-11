# Changelog

All notable changes to Télépilote FR are documented in this file.

Format: one `## X.Y.Z - YYYY-MM-DD` section per release, newest first, each
change on its own line starting with `Added:`, `Changed:`, `Fixed:` or
`Removed:` (no `###` sub-headings). `make changelog` copies the latest
section into `metadata.txt` and updates `CITATION.cff`; a unit test fails if
the three files disagree on the version.

<!-- --8<-- [start:changes] -->

## 0.1.0 - 2026-12-11

Added: project scaffolding based on the Oslandia QGIS plugin template: metadata, toolbelt, Makefile, ruff (one pinned version for pre-commit, development and CI), pytest, release consistency test
Added: "Télépilote FR" panel, opened as a tab next to the FlyPath panel when FlyPath is installed, on the right otherwise; "About" page with the purpose of the plugin and its limits
Added: Plugins menu entries and toolbar button showing the panel, help link to the documentation
Added: French translation, following the language of QGIS
Added: GitLab CI (lint, unit tests, QGIS 3.44 and QGIS 4.2 tests, documentation, zip, GitLab release, GitHub mirror) and GitHub workflow publishing to plugins.qgis.org
Added: documentation in English and French for Read the Docs

<!-- --8<-- [end:changes] -->
