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

When the panel is too narrow for the four tabs, two arrows at the end of the bar
scroll them. Widen it to see them all, or have them show less in the
[settings](settings.md#panel): the names alone, or the icons.

At the right end of the tab bar, two small buttons: **?** (this
documentation, the [First steps](installation.md#first-steps), and *About Télépilote FR*: purpose of the plugin, its
limits, sources of the data, links to the source code) and the gear
(the settings). Both are also in *Plugins > Télépilote FR*.

[![The About Télépilote FR window and its sources of data](img/screenshots/en/about-window.png)](img/screenshots/en/about-window.png)

## Menu and toolbar

*Plugins > Télépilote FR* also holds what is often needed, without looking for
the right tab. Except *Layers*, each entry shows the tab concerned, then does
the same as its button:

| Entry | Effect |
| --- | --- |
| Layers | the layers of Télépilote FR by theme: see [From the menu](layers.md#from-the-menu) |
| New mission | leaves the mission open (its changes are offered to be saved) to prepare another one |
| Open a mission | the next missions with their day, those to debrief, then *All missions…* |
| New flight zone | draw on the map, from a layer, from the object selected or from the FlyPath mission |
| Record a flight… | a new flight in the [flight log](flights.md) |

[![The Télépilote FR menu, and the missions to open](img/screenshots/en/menu-alone.png)](img/screenshots/en/menu-alone.png)

The button of Télépilote FR is in the **Drones** toolbar, with those of FlyPath
and FlyPath Plus when the latter is installed. A click shows the panel
in front, even if it was behind the one of FlyPath, or hides it if it already
is; the **arrow** beside it opens the missions. If the toolbar is hidden:
*View > Toolbars > Drones*.

[![The arrow of the button: the missions to come and to debrief](img/screenshots/en/menu-button-alone.png)](img/screenshots/en/menu-button-alone.png)

No keyboard shortcut is set. To choose one, open *Settings > Keyboard
Shortcuts* and look for the name of the entry. The search of QGIS (**Ctrl+K**)
also finds these entries, and the missions by their name: type a dot and a
space, then the start of the name (`. record`, `. vineyards`).

## Right click

**On the map**, the *Télépilote FR* submenu starts from the place clicked:

| Entry | Effect |
| --- | --- |
| Check this point | the point becomes the place of the mission, and the [checks](verification.md) are started |
| Weather forecast here | the point becomes the place of the mission, and its [forecast](weather.md) is asked |
| Prepare a mission on "…" | offered for each [flight zone](zones.md) under the click: it becomes the place of the mission |

[![The menu of the right click on a flight zone](img/screenshots/en/menu-map-alone.png)](img/screenshots/en/menu-map-alone.png)

The day, drone and pilot already chosen are kept. If a saved mission is open,
it is left first, its changes being offered to be saved: looking at a point
never changes its place.

This menu is the one of QGIS: it opens with its tools to pan, zoom and select.
With *Identify Features*, a measure or a drawing, the right click has another
role: take the *Pan Map* tool first.

**On a layer** of polygons or points, in the *Layers* panel of QGIS: *New
flight zone from this layer…*.
