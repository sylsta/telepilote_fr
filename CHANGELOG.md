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
Added: personal library in the QGIS profile and team libraries (shared folders, typically synchronised by Nextcloud), with a shared identity file `telepilote-library.json` (same name for the whole team, discovery, moved folders recognised)
Added: settings page in the QGIS options (Settings > Options > Télépilote FR, also in the plugin menu): libraries with their sharing status, folders of the Nextcloud desktop client, default library, user name
Added: message at QGIS start-up for team libraries found in the Nextcloud folders or whose folder moved
Added: other plugins can keep their own items in the same libraries (registered item folders, signal emitted when the libraries change)
Added: "Drones" page: the team's drone inventory (manufacturer, model, class C0 to C6, take-off mass, serial number, operator number, AlphaTango registration, electronic signalling device and its identifier, notes), in the personal or team libraries, with duplicate, copy to another library, import, export without identifiers, delete and conflict resolution
Added: FlyPath's drone models offered for the model of a drone when FlyPath is loaded
Added: indicative reminders of the French rules on each drone card (operator number, AlphaTango registration, electronic signalling, class and mass)
Added: public interface `telepilote_fr.api` for other plugins: libraries (read, and settings handed over by another plugin), drones, signals, information shown on each drone (annotators)
Changed: GitLab CI: the plugin zip and the GitLab release are only built for a version tag (X.Y.Z), not for every push to main

<!-- --8<-- [end:changes] -->
