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
a short text saying what they do. Once you know them, these texts can be hidden in
the [settings](settings.md#panel).

The tabs **Mission**, **Pilots** and **Drones** are named in the singular or in
the plural after what your libraries hold: one at most, or several.

When the panel is too narrow for the four tabs, two arrows at the end of the bar
scroll them. Widen it to see them all, or have them show less in the
[settings](settings.md#panel): the names alone, or the icons.

At the right end of the tab bar, three small buttons: the [To do](#to-do) list, with
the number of pressing lines, **?** (this
documentation, the [First steps](installation.md#first-steps), and *About Télépilote FR*: purpose of the plugin, its
limits, sources of the data, links to the source code) and the gear
(the settings). They are also in *Plugins > Télépilote FR*.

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
| To do… | what is left to do for your flights: see [below](#to-do) |
| Go to a place… | an address, a place name or coordinates: see [below](#go-to-a-place) |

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

## To do

The **To do** list gathers what is spread over the tabs:

- the [procedures](zones.md#procedures-and-deadlines) of the flight zones where a
  flight is planned, by a mission or by the days written on the zone;
- the [missions](mission.md) to come never checked, and those whose checks are old:
  more than 7 days while the flight is within the week, or more than one day on the
  eve of the flight;
- the missions of the last 7 days without a flight logged, to debrief;
- the certificates of the [pilots](pilots.md) and the papers of the
  [drones](drones.md), out of date or within 60 days of it;
- the UAS zones of the SIA, when those you imported are no longer in force.

The lines are under **Late**, **This week** and **Later**. A click opens what it is
about in the panel; the window stays open beside it, and follows what is done.

The badge of the button counts what is late or for this week: red if something is
late, orange otherwise. Nothing opens by itself.

!!! note "A reminder, not an authorisation"
    The list only knows what your libraries hold, and asks no service. An empty list
    does not mean that a flight is allowed.

## Go to a place

*Plugins > Télépilote FR > Go to a place…* finds a place to fly without looking
for it on the map. Type:

- **an address, a hamlet, a summit, a commune…**, then click **Search** (or
  Return). Each result says what it is and its commune, to tell two places of the
  same name apart. The search is made by the IGN Géoplateforme: nothing is sent
  before you ask for it;
- **coordinates**, read at once and without network: decimal degrees
  (`43.7804, 3.8131`), degrees minutes seconds (`43°46'49"N 3°48'47"E`) or
  Lambert-93 (`765481 6298263`);
- **the link of a map** received in a message (OpenStreetMap, Google Maps,
  Géoportail). A short link holds no coordinates: open it in a browser, then copy
  the address of the page.

Then choose what to do there: **Centre the map**, **Prepare a mission here** (the
point becomes the place of the mission) or **New zone here…** (the map goes there,
and you draw the outline). If the project is still empty, the map opens on the
default base map: OpenStreetMap, or the base map you ticked instead in the
[Layers](layers.md) tab. A project that holds a layer is left as it is.

!!! warning "An address is not a take-off point"
    It may be the middle of a street or the centre of a commune. Adjust the point
    with *Pick on map* before checking it.

The same window opens from the **Address…** button of a
[take-off point](mission.md#a-take-off-point), and from *New zone > At an address or
a place…* in the [Flight zones](zones.md) tab.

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
