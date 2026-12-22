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
| Point | the [take-off point](point.md), chosen once, with two sections: Checks ([what the data say](verification.md) there: UAS zones, restrictions, ZICAD, protected areas, distances, Centipède base, sun) and Weather ([forecast](weather.md) hour by hour: wind at 10, 80 and 120 m, temperature, rain; wind arrows and AROME maps around the point) |
| Mission | the [area of the mission](mission.md), chosen once, with four sections: Offline ([offline areas](offline.md): the layers of the area downloaded for the field, the project switched to them and back) and Data ([data to keep and process](download.md): LiDAR HD models and point clouds, RGE ALTI, BD TOPO) and Checks (the same [checks](verification.md) over the area), and Profile (the [profile](profile.md) of the FlyPath mission: ground, buildings and trees, drone, obstacles) |
| Drones | three sections: Inventory (the team's [drone inventory](drones.md)), Flight log (the [flights](flights.md) of the team, with their totals by drone) and Pilots (the [remote pilots](pilots.md) and their certificates); above them, what expires soon |

At the right end of the tab bar, two small buttons: **?** (this
documentation, and *About Télépilote FR*: purpose of the plugin, its
limits, sources of the data, links to the source code) and the gear
(the settings). Both are also in *Plugins > Télépilote FR*.
