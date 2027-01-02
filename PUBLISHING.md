# Making a new version

A checklist for releasing Télépilote FR `X.Y.Z`. How the release chain works,
the one-time configuration (tokens, secrets, Read the Docs) and what to do
when a step fails are in [PUBLISH.md](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/blob/main/PUBLISH.md).

## 1. Choose the version number

- `X.Y.Z`, without a leading `v`: the tag must be exactly the `version=` of
  `metadata.txt`, or the packaging job stops.
- `Z` for fixes only, `Y` for new features, `X` when settings, libraries or
  saved projects of earlier versions would no longer be read. `1.0.0` is the
  exception: it ends the trials of the 0.x versions with remote pilots, and
  reads all they saved.
- A tag that has been pushed is never moved nor reused: if something is
  wrong after the tag, fix it and release `X.Y.Z+1`.

## 2. Prepare `main`

1. Start from an up-to-date `main` (`git pull`), with every patch applied
   (`git am`). If `make i18n-update` was run, commit the `.ts` files or put
   them back with `make i18n-reset`.
2. In `CHANGELOG.md`, add a section on top of the others:

    ```text
    ## X.Y.Z - YYYY-MM-DD

    Added: ...
    Changed: ...
    Fixed: ...
    Removed: ...
    ```

    One change per line, for users, in English.
3. Run `make changelog`: it copies the section into `metadata.txt`
   (`version=` and `changelog=`) and updates `CITATION.cff`.
4. If the presentation of the plugin changed, update `description` and
   `about` in `metadata.txt` in their three versions: the plain keys (French
   then English, shown by plugins.qgis.org), `[en]` and `[fr]` (shown by the
   plugin manager in the language of QGIS).
5. `experimental=` in `metadata.txt`: `True` hides the version from users
   who did not enable experimental plugins. When it changes, add or remove
   the "status: experimental" badge of `README.md`.
6. `ROADMAP.md`: remove what this version delivers. The documentation
   (`help/`, English and French) is normally updated with the code; check
   the pages of what changed.

## 3. Check locally

```bash
make lint          # ruff, against Python 3.9 (QGIS on macOS)
make test          # unit tests
make docs          # documentation, fails on any warning
make zip           # dist/Telepilot_FR-X.Y.Z.zip
```

Then install the zip in a clean QGIS profile (*Plugins > Manage and Install
Plugins > Install from ZIP*), in QGIS 3 and QGIS 4, after removing any
earlier `Telepilot_FR` (or `telepilote_fr`) folder from that profile: the
plugin loads, the panel opens, the interface is translated in a French
QGIS. A tester on macOS checks Python 3.9.

## 4. Commit and push

```bash
git commit -am "Release X.Y.Z"
git push origin main
```

Wait for a green pipeline on GitLab Huma-Num (lint, unit tests, QGIS 3 and
QGIS 4 tests). The `mirror:github` job copies `main` to GitHub, and Read the
Docs rebuilds the documentation.

## 5. Tag

```bash
git tag X.Y.Z
git push origin X.Y.Z
```

The tag is pushed to GitLab only, never to GitHub directly.

## 6. Follow the publication

1. GitLab, pipeline of the tag: `package` builds the zip, `release:gitlab`
   creates the release with the notes of the `CHANGELOG.md` section,
   `mirror:github` pushes the tag to GitHub.
2. GitHub, *Actions > Publish to plugins.qgis.org*: uploads the zip.
3. plugins.qgis.org e-mails the result of its security scan; the details
   are in the *Security* tab of the version.

If the GitHub workflow fails or does not start, fix the cause, then
*Actions > Publish to plugins.qgis.org > Run workflow*, branch `main`, tag
`X.Y.Z` (see [PUBLISH.md](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/blob/main/PUBLISH.md)). Last resort, from the working tree:
`make zip`, then `scripts/upload_plugin.py` with the OSGeo credentials.

## 7. After the publication

- The plugin page on plugins.qgis.org shows `X.Y.Z`, and so do the badges
  of `README.md` (shields.io caches them for a few minutes).
- Update the plugin from the QGIS plugin manager and check that it starts.
- <https://telepilote-fr.readthedocs.io/> and `/fr/` show the new changelog.
- FlyPath Plus: if it uses something new of `Telepilot_FR.api`, release it
  after Télépilote FR, and raise its requirement if needed.
