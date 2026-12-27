# Screenshots

`make screenshots` photographs the panel in QGIS, in French and in English,
for the documentation, plugins.qgis.org or a talk. Nothing is to click:
QGIS starts, the pictures are taken one after the other, QGIS closes.

```bash
make screenshots
make screenshots SCREENSHOTS_ARGS="--lang fr --only mission zones"
```

The pictures go to `screenshots/fr/` and `screenshots/en/`, a folder that Git
ignores: copy those you keep to `help/img/`. A picture taken again replaces
the previous one.

## What is shown

- **A throw-away profile**: QGIS starts on a temporary profile, deleted at the
  end, with a copy of this working tree. Your profiles, your libraries, your
  Nextcloud folders and your API keys are neither read nor shown.
- **An invented team**: two drones, two pilots, two flight zones, two missions
  and four flights, with dates counted from today. The place is real (the
  vineyards between the Pic Saint-Loup and the Hortus, Hérault), nothing else.
- **Real services**: the base map, the checks, the profile and the weather are
  asked on the day of the pictures, so the network is needed. The flight path
  of the profile is drawn by the script in the manner of FlyPath, which is not
  needed.

What could not be read is said at the end (`!`): the picture is there, without
these data. A picture that failed is said too (`FAIL`), and `qgis.log` is then
kept next to the pictures.

## Options

| Option | Effect |
| --- | --- |
| `--lang fr en` | languages (both by default) |
| `--only WORD…` | the pictures whose name contains one of these words |
| `--out FOLDER` | another folder |
| `--qgis PROGRAM` | another QGIS, such as `qgis4` or the path of `qgis-bin.exe` |
| `--theme "Night Mapping"` | a theme of QGIS |
| `--size 1500x950` | size of the QGIS window |
| `--scale 2` | pictures twice as fine |
| `--place 3.84,43.79` | longitude and latitude of the invented zone |
| `--sia FILE` | UAS zones of the SIA to import (ZIP or JSON): without them, the first check says that none is imported |
| `--hidden` | in a virtual screen, to go on working (Linux, `xvfb-run`) |

## Adding a picture

In `scripts/screenshots_qgis.py`, add to the `Studio` class a method marked
`@shot("name")` that brings the panel to the wanted state, then calls
`self.window(page)` (the whole QGIS), `self.panel(page)` (the panel alone) or
`self.dialog(opening)` (a window, closed without saving).
