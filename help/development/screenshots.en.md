# Screenshots

`make screenshots` photographs the panel in QGIS, in every language of the
plugin, for the documentation, plugins.qgis.org or a talk. Nothing is to click:
QGIS starts, the pictures are taken one after the other, QGIS closes.

```bash
make screenshots
make screenshots SCREENSHOTS_ARGS="--lang fr --only mission zones"
```

The pictures go to `screenshots/`, one sub-folder per language (`en`, `fr`…),
a folder that Git ignores. A picture taken again replaces the previous one.

## In the documentation

The pages of the panel show these pictures. To renew them, when the interface
has changed:

```bash
make screenshots         # every language, same day
make screenshots-docs    # once looked at: copied to help/img/screenshots/
git add help/img/screenshots
```

The copy takes the pictures named by the pages, all or none, and refuses
pictures of QGIS of another size than 1280 × 960. Install `pngquant` to have them about three times
lighter: Git keeps every version of a picture. A page shows a picture with
`img/screenshots/<language>/<name>.png`; `make docs` fails if it is missing.

Each language has the same 20 views, each one photographed twice:

- `zones.png`: QGIS as a whole, 1280 × 960 pixels, with a tab of the panel, or
  with a window or a menu of the plugin over it. The size is exact on every screen, even
  one that has two pixels per point. QGIS must fit on the screen: on a smaller
  one, use `--hidden` (Linux) or `--size`;
- `zones-panel.png`, `drone-form-window.png`, `menu-map-alone.png`: the panel,
  the window or the menu **alone**, at its own size. The pages that describe them show these ones; those that
  speak of the map show QGIS as a whole.

The languages are read from `resources/i18n`: English, and each `.ts` file.
A translation added to the plugin is photographed without changing the
script, once compiled (`make screenshots` does it).

## What is shown

- **A throw-away profile**: QGIS starts on a temporary profile, deleted at the
  end, with a copy of this working tree. Your profiles, your libraries, your
  Nextcloud folders and your API keys are neither read nor shown.
- **An invented team**: two drones, two pilots, two flight zones, four missions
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
| `--lang fr en` | some languages only (all by default) |
| `--docs` | take nothing, copy the pictures to the documentation |
| `--only WORD…` | the pictures whose name contains one of these words |
| `--out FOLDER` | another folder |
| `--qgis PROGRAM` | another QGIS, such as `qgis4` or the path of `qgis-bin.exe` |
| `--theme "Night Mapping"` | a theme of QGIS |
| `--size 1600x1200` | another size than 1280x960 |
| `--scale 2` | pictures twice as fine (2560 × 1920) |
| `--place 3.84,43.79` | longitude and latitude of the invented zone |
| `--sia FILE` | UAS zones of the SIA to import (ZIP or JSON): without them, the first check says that none is imported |
| `--hidden` | in a virtual screen, to go on working (Linux, `xvfb-run`) |

## Adding a picture

In `scripts/screenshots_qgis.py`, add to the `Studio` class a method marked
`@shot("name")` that brings the panel to the wanted state, then calls
`self.window(page)` (QGIS, the panel on this page), `self.dialog(opening)`
(a window over QGIS, closed without saving) or `self.menus(chain, at)` (a menu
and its submenus, drawn where they would open).
