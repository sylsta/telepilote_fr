# Contributing to Télépilote FR

Bug reports, ideas and merge requests are welcome. When reporting a bug,
please attach the content of the *Télépilote FR* tab of the QGIS
*Log Messages* panel, and the QGIS version.

The main repository is on [GitLab Huma-Num](https://gitlab.huma-num.fr/sthery/telepilote_fr).
The CI mirrors `main` and the tags to [GitHub](https://github.com/sylsta/telepilote_fr):
commit to GitLab only.

## Repository layout

The layout follows the Oslandia QGIS plugin template, as in
[OsmAnd bridge](https://gitlab.huma-num.fr/sthery/OsmAnd_bridge).

| Path | Content |
| --- | --- |
| `Telepilot_FR/__init__.py` | `classFactory`, the entry point called by QGIS |
| `Telepilot_FR/__about__.py` | metadata read from `metadata.txt` |
| `Telepilot_FR/Telepilot_FR_main.py` | menus, toolbar, the panel and its placement next to FlyPath |
| `Telepilot_FR/core/` | logic without Qt widgets (pure Python, unit tested) |
| `Telepilot_FR/gui/` | the panel, its pages and dialogs |
| `Telepilot_FR/toolbelt/` | logger, preferences (`QgsSettings`), Qt5/Qt6 compatibility |
| `Telepilot_FR/resources/` | icons (`images/icon.svg`: plugin manager; `images/icon-small.svg`: toolbar, menus, panel) and translations (`i18n/*.ts`) |
| `tests/unit/` | tests that run without QGIS |
| `tests/qgis/` | tests that need QGIS (real Qt widgets) |
| `help/` | documentation sources (MkDocs) |
| `scripts/` | release helpers, test profile (`qgis_profile.py`), screenshots (`screenshots.py`) |
| `requirements/` | Python requirements of the tooling |

## Development setup

1. Create a virtual environment that can see PyQGIS, then install the tools:

   ```bash
   python3 -m venv --system-site-packages .venv
   source .venv/bin/activate
   make install-dev
   ```

2. Link the plugin into your QGIS profile and compile its translations:

   ```bash
   make dev
   # another profile, or QGIS 4:
   make dev QGIS_PLUGINS=~/.local/share/QGIS/QGIS3/profiles/dev/python/plugins
   ```

   `make dev` compiles the `.qm` files (they are not versioned: without
   them the plugin stays in English whatever the QGIS language) and creates
   a symbolic link to the working tree. Run `make i18n-compile` again after
   changing a translation.

3. Enable the plugin (and FlyPath, to check the placement of the panel
   next to it), and use the *Plugin Reloader* plugin to reload Télépilote
   FR after each change.

   Alternatively, `make profile` creates a lean QGIS profile named
   `telepilote`, with the working tree already linked and enabled (see
   *Development > Test profile* in the documentation).

## Code conventions

- `ruff` (configured in `ruff.toml`) lints and formats the code; it runs via
  pre-commit on every commit. Run `make lint` by hand when needed.
- Comments and docstrings are in English and deliberately verbose: explain
  *why*, not only *what*.
- Support both Qt5 (QGIS 3) and Qt6 (QGIS 4): import Qt through `qgis.PyQt`
  only, use the scoped enum form first (see `toolbelt/compat.py`).
- Keep everything that does not need QGIS in `core/`, so it can be unit
  tested without QGIS.
- One ruff version everywhere: `requirements/development.txt`,
  `.pre-commit-config.yaml` and the CI lint job pin the same release, so
  that a new ruff never breaks the pipeline by itself. Upgrade the three
  together.
- Télépilote FR works without FlyPath: it may *use* FlyPath when it is
  installed, never require it.
- Data sources (layers, datasets) are checked before being added: address,
  layer name, licence and attribution are recorded with them.

## Tests

- `make test`: unit tests, no QGIS needed.
- `make test-qgis`: QGIS tests, run from a QGIS Python environment.
- The GitLab CI runs both, the QGIS tests in QGIS 3 and QGIS 4 Docker images.
- Python 3.9 is the oldest interpreter the plugin meets (QGIS on macOS):
  ruff checks the syntax against it (`target-version = "py39"`, FA102), and
  the CI job `test:python39` runs the unit tests and
  `scripts/check_imports.py` with it. That script imports every module
  with stand-ins of QGIS and Qt, which runs class bodies, signatures and
  decorators: an annotation such as `int | None` in a module without
  `from __future__ import annotations` fails there. The unit test
  `tests/unit/test_imports.py` runs it with the usual Python.
- `TELEPILOTE_NETWORK_TESTS=1 make test-qgis` also checks every online layer
  of the catalogue against the real services (valid, and with geometry for
  the objects), and the answers of the other services the plugin reads
  (checks with the fields of the ONF forests, town halls, Open-Meteo for
  a point and for the wind map grid, elevation of the profile). Run it
  after changing the catalogue or a service; GitHub runs it once a
  week (`.github/workflows/services.yml`, *Online services*; a failure is
  e-mailed by GitHub, and the check can be started by hand from the
  *Actions* tab).

## Translations

- Plugin interface: Qt Linguist `.ts` files in `Telepilot_FR/resources/i18n/`.
  1. `make i18n-update` refreshes the `.ts` files from the code.
  2. Translate them with Qt Linguist.
  3. `make i18n-compile` produces the `.qm` files (not committed; the
     packaging job compiles them).
- The `.ts` files are committed, and changed by the commits that add texts.
  `make i18n-update` rewrites them in its own way (line numbers, order):
  commit the result, or `git am` will refuse the next patch touching them
  ("does not match index"). `make i18n-reset` puts them back as committed;
  `make dev` warns when they carry uncommitted changes.
- Inside a Qt class use `self.tr("...")`; outside a class use
  `QCoreApplication.translate("Context", "...")`.
- Never pass an f-string to `tr()`: use `"{}".format()` placeholders and keep
  them unchanged in translations.
- A text that agrees with a number holds both forms, `{} flight[|s]`
  (`[singular|plural]`, for verbs too), and is written by
  `messages.counted(self.tr("{} flight[|s]"), count)` (`core/plural.py`). A
  translation uses as many pairs as its language needs: `{} vol[|s]`. Never
  "flight(s)".

## Documentation

The user and developer documentation lives in `help/` and is published on
Read the Docs (<https://telepilote-fr.readthedocs.io/>). **It is updated in
the same commit as the code it describes**: a change visible to users
(new option, new message, changed behaviour) comes with the update of the
pages concerned, in English *and* French.

- Each page exists as `page.en.md` and `page.fr.md`
  (`mkdocs-static-i18n`, suffix structure). Pages of the *Development*
  section are in English only; MkDocs shows them in English in the French
  site too.
- `CHANGELOG.md`, `ROADMAP.md`, `CONTRIBUTING.md`, `PUBLISH.md` and
  `PUBLISHING.md` are included in the site as they are (`pymdownx.snippets`): edit the files
  at the root.
- `ROADMAP.md` lists what may come next, for users: it is updated in the
  same commit as the code, a feature leaving it for the changelog when it
  is done. Development notes do not belong there.
- `tests/unit/test_documentation.py` fails if a page lacks its translation,
  if a page is missing from the navigation or if a navigation title has no
  French translation.
- `make docs` builds the site into `site/` and fails on any warning (broken
  link, missing page); `make docs-serve` previews it at
  <http://127.0.0.1:8000> with live reload.

## Release process

The step-by-step checklist for a new version is in
[PUBLISHING.md](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/blob/main/PUBLISHING.md); the summary:

1. Add a `## X.Y.Z - YYYY-MM-DD` section to `CHANGELOG.md` with `Added:`,
   `Changed:`, `Fixed:` or `Removed:` lines, then run `make changelog`, which
   updates `metadata.txt` and `CITATION.cff`. A unit test fails if they
   disagree. `description` and `about` exist three times in `metadata.txt`:
   the plain keys, in French then English, shown by plugins.qgis.org and for
   the plugins not installed yet, and `description[en]`/`about[en]`,
   `description[fr]`/`about[fr]`, which QGIS's plugin manager shows in the
   language of QGIS once the plugin is installed: change the three together.
   When `experimental` changes in `metadata.txt`, add or remove the
   "status: experimental" badge of `README.md` (a unit test checks it).
2. Commit, push, wait for a green pipeline, then tag `X.Y.Z` and push the tag.
3. The CI builds the zip (`make zip`), creates the GitLab release and copies
   the tag to GitHub, where a workflow publishes the plugin to
   plugins.qgis.org (see `PUBLISH.md`).

Local packaging: `make zip` builds `dist/Telepilot_FR-X.Y.Z.zip`,
`make deploy` unzips it into a QGIS plugins folder, `make upload` sends it
to plugins.qgis.org.
