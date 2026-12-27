# The panel

The **Télépilote FR** panel gathers the features of the plugin, one tab
per feature. Show or hide it with the toolbar button, *Plugins >
Télépilote FR > Télépilote FR*, or *View > Panels*. The settings are in
the QGIS options: see [Settings and libraries](settings.md).

## Placement

- **With FlyPath**: the first time, the panel is placed as a tab next to
  FlyPath's panel, FlyPath's tab staying in front. Click the *Télépilote FR*
  tab at the bottom of the panel area to switch.
- **Without FlyPath**: the panel goes to the right of the QGIS window.

You can then move it, detach it or stack it with other panels as you like:
QGIS remembers the layout of its panels, and Télépilote FR never places its
panel automatically again.

## Tabs

| Tab | Content |
| --- | --- |
| Layers | the [layers](layers.md) useful to prepare a flight, added to the project in one click, and the import of the UAS geographical zones of the SIA |
| Flight zones | the [flight zones](zones.md) of the team: sites used again and again, with their outline, take-off points and height limit, shown on the map; their procedures with their deadlines, and the perimeter free of uninvolved persons around them |
| Mission | a [flight to prepare](mission.md): place (area or take-off point), day, category, drone and pilot, chosen once and saved as a mission if needed, for four sections: Checks ([what the data say](verification.md) at the place), Field ([offline layers](offline.md), [data to keep](download.md)), Profile (the [profile](profile.md) of the FlyPath mission) and Weather ([forecast](weather.md) hour by hour, wind arrows, AROME maps) |
| Team | three sections: Pilots (the [remote pilots](pilots.md) and their certificates), Drones (the team's [drone inventory](drones.md)) and Flight log (the [flights](flights.md) of the team, with their totals by drone); above them, what expires soon |

**Flight zones**, **Mission**, **Team** and each of their sections begin with
a short text saying what they do.

The tabs **Mission**, **Pilots** and **Drones** are named in the singular or in
the plural after what your libraries hold: one at most, or several.

At the right end of the tab bar, two small buttons: **?** (this
documentation, the [First steps](installation.md#first-steps), and *About Télépilote FR*: purpose of the plugin, its
limits, sources of the data, links to the source code) and the gear
(the settings). Both are also in *Plugins > Télépilote FR*.

[![The About Télépilote FR window and its sources of data](img/screenshots/en/about-window.png)](img/screenshots/en/about-window.png)
