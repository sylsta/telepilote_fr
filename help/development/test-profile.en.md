# Test profile

`make profile` creates a lean QGIS user profile named `telepilote`, next to
your other profiles. Use it to see the plugin as a new user sees it, to try
the offline mode without the plugins and settings of your everyday profile,
or as a light profile for the field. Your other profiles are never
changed, and the `default` profile is always refused.

```bash
make profile
qgis --profile telepilote        # or Settings > User Profiles > telepilote
```

## What the profile contains

- **Plugins**: this working tree is *linked* (Plugin Reloader picks up your
  changes); FlyPath and FlyPath Plus are *copied* from the `default`
  profile when they are installed there, FlyPath being recognised by its
  metadata whatever its folder name. All three are enabled; a missing one
  is reported, and enabled anyway so that it starts as soon as you install
  it from the plugin manager in this profile.
- **Core plugins**: Processing stays enabled; MetaSearch, DB Manager and
  the GRASS, SAGA and OTB providers are disabled.
- **Language**: the interface is in French (`--locale`).
- **Toolbars**: on the first start only, `python/startup.py` hides the core
  toolbars a pilot does not need: digitizing (the three of them), snapping,
  raster, vector, database, web, labels, mesh, annotations, help and GPS.
  Toolbars added by plugins are never hidden. Show any of them again from
  *View > Toolbars*: QGIS keeps your layout from then on. The names of all
  the toolbars found are written to the *Profile* tab of the *Log
  Messages* panel. To hide the toolbars again, delete the
  `lean_profile/applied` setting (*Settings > Options > Advanced*) and
  restart QGIS.

The Interface Customization file of QGIS is not used: it removes elements
instead of hiding them, and its format changes in QGIS 4.

## Options

Pass them through `PROFILE_ARGS`, or run `python3 scripts/qgis_profile.py`
directly (standard library only, no QGIS needed).

| Option | Effect |
| --- | --- |
| `--force` | replace the profile if it exists (links are removed, never the linked checkouts) |
| `--dev PATH...` | link other checkouts too, repository or plugin folder (`--dev ~/dev/flypath-plus`) |
| `--copy` | copy the `--dev` plugins instead of linking them |
| `--from-profile NAME` | profile to copy FlyPath and FlyPath Plus from (`default`); `none` to copy nothing |
| `--root PATH` | create the profile in another tree, as QGIS's `--profiles-path` |
| `--name NAME` | another profile name |
| `--qgis 4` | create it for QGIS 4 (`QGIS4` tree and settings file) |
| `--locale CODE` | interface language (`fr_FR`); `system` for the language of the system |

A throw-away profile, outside your QGIS settings:

```bash
make profile PROFILE_ARGS="--root /tmp/qgis-test --dev ~/dev/flypath-plus"
qgis --profiles-path /tmp/qgis-test --profile telepilote
```

On Windows, symbolic links need the developer mode: without it the plugins
are copied, and the profile must be recreated (`--force`) to take changes
into account. On macOS, start QGIS with
`open -n -a QGIS --args --profile telepilote`.
