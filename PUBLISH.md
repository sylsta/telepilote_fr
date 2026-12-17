# Publishing Télépilote FR

The release chain is triggered by pushing a tag `X.Y.Z` to GitLab Huma-Num.
The checklist for making a new version is in [PUBLISHING.md](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/blob/main/PUBLISHING.md);
this page explains the chain, its one-time configuration and what to do
when it fails:

1. **GitLab** (`.gitlab-ci.yml`): lint, unit tests and QGIS 3 / QGIS 4 tests,
   then the `package` job builds `dist/Telepilot_FR-X.Y.Z.zip` (translations
   compiled) and checks that the tag equals the version of `metadata.txt`.
   The `package` and `release:gitlab` jobs only run for a version tag
   (`X.Y.Z`): a push to `main`, or any other tag, runs the tests (and the
   mirror) but builds no zip.
2. `release:gitlab` creates the GitLab release, with the notes of the
   matching `CHANGELOG.md` section and a link to the zip.
3. `mirror:github` pushes the tag (and `main`) to
   <https://github.com/sylsta/telepilote_fr>. GitHub is a pure mirror:
   `main` is pushed with `--force`, so that it always equals GitLab's,
   even after a rewrite of the history. Never commit directly on GitHub:
   such commits would be discarded by the next mirror push.
4. **GitHub** (`.github/workflows/publish.yml`) rebuilds the zip from the
   tag and uploads it to plugins.qgis.org with `scripts/upload_plugin.py`.
   This step runs on GitHub because the Huma-Num runners cannot reach
   plugins.qgis.org.

### When the publication fails

Fix the cause (for example the `OSGEO_USER` / `OSGEO_PASSWORD` secrets, which
the workflow checks first), then publish the same tag again from GitHub:
*Actions > Publish to plugins.qgis.org > Run workflow*, branch `main`, tag
`X.Y.Z`. The workflow file of `main` is used and the zip is built from the
tag, so a fix of the workflow pushed to `main` applies without moving the
tag or making a new version. *Re-run jobs* on the failed run also works when
only a secret was missing (secrets are read again), but it replays the
workflow file of the tag.

## One-time configuration

| Where | Name | Value |
| --- | --- | --- |
| GitLab > Settings > CI/CD > Variables (masked, protected) | `GITHUB_TOKEN` | GitHub fine-grained token on `sylsta/telepilote_fr`, with *Contents* and *Workflows* in *Read and write* (the repository holds `.github/workflows/`) |
| GitLab > Settings > Repository > Protected tags | `*` | so that `GITHUB_TOKEN` is available to tag pipelines |
| GitHub > Settings > Secrets and variables > Actions | `OSGEO_USER` | OSGeo user id |
| GitHub > Settings > Secrets and variables > Actions | `OSGEO_PASSWORD` | OSGeo password |

The very first version of a plugin is reviewed by the QGIS plugin
repository staff before it becomes visible; later versions are published
immediately (experimental versions are only shown to users who enabled
experimental plugins).

## Weekly check of the online services

`.github/workflows/services.yml` (*Online services* in the GitHub
*Actions* tab) loads every online layer of the catalogue from the real
services each Monday morning, and can be started by hand (*Run
workflow*). It needs no secret. A failure means a service changed (layer
renamed or withdrawn, new address) or was down twice in a row: GitHub
e-mails it to the account that last changed the workflow file. GitHub
disables scheduled workflows of a repository without activity for 60
days; the mirror pushes of `main` count as activity.

## Documentation on Read the Docs

The documentation (sources in `help/`, configuration in `mkdocs.yml` and
`.readthedocs.yaml`) is built by Read the Docs on every push to the GitHub
mirror, and published at <https://telepilote-fr.readthedocs.io/> (English)
and <https://telepilote-fr.readthedocs.io/fr/> (French).

One-time set-up, on <https://app.readthedocs.org/>:

1. Log in with the GitHub account owning `sylsta/telepilote_fr` and import
   that repository; name the project `telepilote-fr`.
2. In *Settings > Versioning scheme*, choose *Single version without
   translations*: the English/French switch is handled by MkDocs itself
   (`mkdocs-static-i18n`), and the URLs stay short.
3. Check that *Settings > Integrations* lists the GitHub webhook, so that
   each mirrored push triggers a build.

The build runs `mkdocs build` with `fail_on_warning`, like `make docs`
locally: a broken link fails the build.

## Manual publication

```bash
make zip
OSGEO_USER=... OSGEO_PASSWORD=... python3 scripts/upload_plugin.py dist/Telepilot_FR-X.Y.Z.zip
```
