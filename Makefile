# Télépilote FR - development tasks.
# Run "make help" for the list of targets.

PLUGIN       := Telepilot_FR
# Base name of the translation files (telepilote_fr_fr.ts): it is the
# __slug__ of __about__.py, which the plugin uses to find its .qm file, and
# stays telepilote_fr although the plugin folder is now Telepilot_FR.
I18N_NAME    := telepilote_fr
PYTHON       ?= python3
# pylupdate5/lrelease come with the Qt5 tools (Debian: pyqt5-dev-tools,
# qttools5-dev-tools). The .ts/.qm formats are identical for Qt5 and Qt6, so
# the compiled translations work in QGIS 3 and QGIS 4 alike.
PYLUPDATE    ?= pylupdate5
LRELEASE     ?= lrelease
LOCALES      := fr
# Default deployment target: the default profile of the QGIS 3 settings dir
# on Linux. Override e.g. with "make deploy QGIS_PLUGINS=..." for QGIS 4.
QGIS_PLUGINS ?= $(HOME)/.local/share/QGIS/QGIS3/profiles/default/python/plugins
VERSION      := $(shell sed -n 's/^version=//p' $(PLUGIN)/metadata.txt)

PY_SOURCES   := $(shell find $(PLUGIN) -name '*.py' -not -path '*/__pycache__/*')

.PHONY: help install-dev lint format test test-qgis i18n-update i18n-compile i18n-reset \
        changelog docs docs-serve zip upload deploy dev profile \
        screenshots screenshots-docs clean

help:
	@echo "install-dev   install development tools and pre-commit hooks"
	@echo "lint          ruff check + ruff format --check"
	@echo "format        ruff format + ruff check --fix"
	@echo "test          unit tests (no QGIS needed)"
	@echo "test-qgis     QGIS tests (run inside a QGIS Python environment)"
	@echo "i18n-update   refresh the .ts files from the code ($(PYLUPDATE))"
	@echo "i18n-compile  compile .ts into .qm ($(LRELEASE))"
	@echo "i18n-reset    put the .ts files back as committed (before git am)"
	@echo "changelog     sync metadata.txt and CITATION.cff from CHANGELOG.md"
	@echo "docs          build the documentation into site/"
	@echo "docs-serve    preview the documentation with live reload"
	@echo "zip           zip the working tree into dist/"
	@echo "upload        upload the zip to plugins.qgis.org (OSGEO_USER/OSGEO_PASSWORD)"
	@echo "deploy        unzip the plugin into QGIS_PLUGINS"
	@echo "dev           compile the translations and link the sources into QGIS_PLUGINS"
	@echo "profile       create a lean QGIS profile \"telepilote\" linked to the sources"
	@echo "screenshots   photograph the panel in QGIS, into screenshots/"
	@echo "screenshots-docs  copy these pictures to the documentation"

install-dev:
	$(PYTHON) -m pip install -r requirements/development.txt
	pre-commit install

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .
	ruff check --fix .

test:
	$(PYTHON) -m pytest tests/unit

test-qgis:
	QT_QPA_PLATFORM=offscreen $(PYTHON) -m pytest tests/qgis

# The .ts files are also changed by the commits (patches) that add or
# change texts, and pylupdate writes them differently (line numbers,
# order). After this target, "git am" refuses any patch that touches them
# ("does not match index"): commit the result, or run "make i18n-reset"
# before applying patches.
i18n-update:
	$(PYLUPDATE) -noobsolete $(PY_SOURCES) \
		$(foreach l,$(LOCALES),-ts $(PLUGIN)/resources/i18n/$(I18N_NAME)_$(l).ts)
	@echo "Note: the .ts files now differ from the last commit; commit them,"
	@echo "or run 'make i18n-reset' before applying patches with git am."

# Put the .ts files back as committed (local changes to them are lost).
i18n-reset:
	git checkout -- $(PLUGIN)/resources/i18n/

i18n-compile:
	$(LRELEASE) $(PLUGIN)/resources/i18n/*.ts

changelog:
	$(PYTHON) scripts/sync_changelog.py

docs:
	mkdocs build --strict

docs-serve:
	mkdocs serve

zip: i18n-compile
	# Stage a clean copy: no caches, no .ts sources, plus the LICENSE file
	# that plugins.qgis.org expects inside the plugin folder.
	rm -rf build && mkdir -p build dist
	cp -r $(PLUGIN) build/
	cp LICENSE build/$(PLUGIN)/LICENSE
	find build -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -f build/$(PLUGIN)/resources/i18n/*.ts
	rm -f dist/$(PLUGIN)-$(VERSION).zip
	cd build && zip -qr ../dist/$(PLUGIN)-$(VERSION).zip $(PLUGIN)

upload: zip
	$(PYTHON) scripts/upload_plugin.py dist/$(PLUGIN)-$(VERSION).zip

deploy: zip
	mkdir -p "$(QGIS_PLUGINS)"
	rm -rf "$(QGIS_PLUGINS)/$(PLUGIN)"
	unzip -q dist/$(PLUGIN)-$(VERSION).zip -d "$(QGIS_PLUGINS)"

# Development install: QGIS loads the plugin straight from the working tree
# (a symbolic link), so a change is picked up by reloading the plugin
# (Plugin Reloader) without packaging. The translations are compiled first:
# without the .qm files, which are not versioned, the plugin stays in
# English whatever the QGIS language.
# Example for a profile named "dev":
#   make dev QGIS_PLUGINS=~/.local/share/QGIS/QGIS3/profiles/dev/python/plugins
dev: i18n-compile
	mkdir -p "$(QGIS_PLUGINS)"
	@if [ -e "$(QGIS_PLUGINS)/$(PLUGIN)" ] && [ ! -L "$(QGIS_PLUGINS)/$(PLUGIN)" ]; then \
		echo "$(QGIS_PLUGINS)/$(PLUGIN) is a real folder (installed copy):"; \
		echo "remove it first, the development link replaces it."; \
		exit 1; \
	fi
	ln -sfn "$(CURDIR)/$(PLUGIN)" "$(QGIS_PLUGINS)/$(PLUGIN)"
	@# Warn (without failing) when the .ts files carry uncommitted changes:
	@# the next "git am" touching them would be refused.
	@if command -v git > /dev/null && [ -d .git ] && \
		! git diff --quiet -- $(PLUGIN)/resources/i18n/; then \
		echo "Warning: the .ts files differ from the last commit (make"; \
		echo "i18n-update?): git am will refuse patches touching them."; \
		echo "Commit them, or run 'make i18n-reset' first."; \
	fi

# Lean test profile (scripts/qgis_profile.py): a new QGIS profile named
# "telepilote" with this working tree linked, FlyPath and FlyPath Plus
# copied from the default profile, and the toolbars a pilot does not need
# hidden. Extra arguments go through PROFILE_ARGS, for instance:
#   make profile PROFILE_ARGS="--force --dev ~/dev/flypath-plus"
#   make profile PROFILE_ARGS="--root /tmp/qgis-test"
PROFILE_ARGS ?=
profile: i18n-compile
	$(PYTHON) scripts/qgis_profile.py --dev "$(CURDIR)" $(PROFILE_ARGS)

# Pictures of the panel (scripts/screenshots.py): QGIS starts on a throw-away
# profile with an invented team, once per language. Needs the network.
#   make screenshots SCREENSHOTS_ARGS="--lang fr --only mission --hidden"
SCREENSHOTS_ARGS ?=
screenshots: i18n-compile
	$(PYTHON) scripts/screenshots.py $(SCREENSHOTS_ARGS)

# Once looked at: those shown by the pages, into help/img/screenshots/.
screenshots-docs:
	$(PYTHON) scripts/screenshots.py --docs

clean:
	rm -rf build dist site .pytest_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
