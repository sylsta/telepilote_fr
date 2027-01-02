# Flight zones

The **Flight zones** tab keeps the sites where your team flies: a field, a
structure inspected, a training ground. A zone has an outline, take-off
points, a height limit and the category of the flights planned there. Each
zone is a small file of a [library](settings.md), like a drone card: in a
team library, everyone works on the same sites.

[![The Flight zones tab: the list of the zones and the details of the one selected](img/screenshots/en/zones-panel.png)](img/screenshots/en/zones-panel.png)

## Creating a zone

**New zone** offers five ways:

- **Draw on the map**: click the vertices of the outline; double click to
  finish (three vertices at least). Right click (or Backspace) removes the
  last vertex, Escape gives up.
- **At an address or a place…**: [search a place](panel.md#go-to-a-place): the map
  goes there, then draw the outline as above. The name of the place is proposed
  as name of the zone.
- **From the FlyPath mission**: the survey area of the mission shown in
  FlyPath becomes the outline, and each of its take-off areas a take-off
  point (*Take-off 1*, *Take-off 2*…).
- **From the object selected**: the first object selected in the active
  layer: a polygon (a cadastral parcel, a public forest, a protected
  area…) becomes the outline, a point becomes a take-off point.
- **From a layer…**: choose a layer of the project (its polygons or
  points), the field giving the names of its objects (guessed: *nom*,
  *name*, *nom_site*…), then the object, by typing a part of its name.
  Its name is proposed as name of the zone. The objects are listed by
  name, 5 000 at most: for another one, select it on the map and use
  *From the object selected*.

A form then asks for its name and its library:

| Field | Notes |
| --- | --- |
| Name | how the zone is listed (made unique in its library) |
| Description | the field, the structure, the purpose of the site |
| Category | the category of the flights planned: A1, A2, A3, or the specific category |
| Height limit | above the ground; 120 m by default (the open category), less near an aerodrome or in some UAS zones; "none" leaves it empty |
| Notes | access, parking, people to warn… |
| Library | where the zone is written |

## The list

The zones of every library, by name, on two lines: the name, then the
area, the number of take-off points, the height limit, the category and
the mark of the last checks. *Point only* marks a zone without outline;
team zones show a small badge. Filter them by name, description or notes;
double click (or **Edit the form…**) to edit the form.

Under the list, the zone selected: its description, then its
[procedures](#procedures-and-deadlines) **still open**, in orange when they cannot
wait, and its [third-party exclusion](#third-party-exclusion) with what crosses it.
Then come its area (ha), the length of its outline, its height limit and its category,
the days planned for its next flights, its last checks, and its flights and hours from
the [flight log](flights.md).
**Procedures…**, next to **Edit the form…**, opens the procedures.

Below, **Missions** lists those prepared for this zone (or one of its take-off
points) in the libraries, the next ones first; a click on a name opens the
mission in the Mission tab. Other plugins show what they keep for the zone after
them, such as the presets of FlyPath Plus.

### The zones shown on the map

Each zone has a **box**: ticked, it is shown on the map (outline, take-off
points, third-party exclusion). Each time a box is ticked or unticked, the map
frames all the ticked zones; with none left, it does not move. **Show all on
the map** ticks or unticks the zones listed (those the filter leaves).

The choice is yours: it is remembered on your computer, and changes nothing in
the libraries. A new zone is ticked, as is the zone chosen for the mission or
the one asked for with **Zoom**.

### One zone ticked: the mission follows

When you leave **one zone only ticked**, it becomes the place of the
[mission](verification.md) being prepared (its polygon, or its take-off point
without outline), without leaving the tab; the same when QGIS starts, if one zone
only had been left ticked. The mission takes the drone and the
category of its [third-party exclusion](#third-party-exclusion) (otherwise its
planned category, the drone unchanged) and its next planned day. What you
change afterwards is kept as long as the zone of the mission stays the same. A
saved mission that is open is not changed: use **Use** to change its place.

## Outline and take-off points

- **Edit the outline**: the outline goes to a temporary layer, in editing
  mode, with QGIS's vertex tool: move, add or delete vertices, with
  snapping and undo. **Finish** saves the new outline, **Cancel** leaves
  the zone as it was. With a new outline, the last checks of the zone and what
  crosses its third-party exclusion are to be made again.
- **Clear**: the zone keeps only its take-off points.
- **Add…** a take-off point: click it on the map, then name it.
- **Remove** the take-off point selected.

## On the map

The legend of the *Third-party exclusion* lists only the kinds of ring the
zones shown have.

A project still empty is set to Lambert-93 (UTM outside metropolitan France)
before these layers, or the one of the flight log, go into it. A project that
already has layers keeps its coordinate system: in degrees (EPSG:4326),
distances are stretched east-west there, and the rounded corners of the
third-party exclusion look like ellipses. Set the project CRS (bottom right
of QGIS) to Lambert-93 (EPSG:2154) then.

The outlines and take-off points of the
[ticked zones](#the-zones-shown-on-the-map) are shown in the group
**Flight zones** of the project (layers *Outlines* and *Take-off points*),
labelled with their names; the zone selected has a thick outline. When a
zone has a [perimeter](#third-party-exclusion), a third layer, *Third-party
exclusion*, draws its rings, under the outlines. The group is made when you work in the tab (a
zone selected, created or changed), never when QGIS starts or when the
settings are applied, then updated: the style you give its layers is kept.
**Zoom** moves the map to the zone and puts the group back if it is not
there.

[![A flight zone on the map: outline, take-off point and third-party exclusion](img/screenshots/en/zones.png)](img/screenshots/en/zones.png)

### The file of the layers

These three layers read a GeoPackage file,
`telepilote_flight_zones.gpkg`, written by the plugin from the libraries.
So they stay when QGIS is closed, serve in print layouts, and open without
the plugin (QField, a colleague without Télépilote FR). They are
**read-only**: a zone is changed in the tab, never in the layer. The file
is rewritten when a zone changes, when a project having these layers is
opened, and when a colleague changes a zone of a team library.

Where it goes is chosen in the
[settings](settings.md#layers-of-the-zones-and-flight-log):

- **in the folder of the plugin** (by default), in your QGIS profile:
  nothing to do, but the project only finds its zones on your computer;
- **next to the project**: copy the folder of the project (sent to a
  colleague, a field tablet) and the zones come with it. While the project
  is not saved, the file stays in the folder of the plugin, which the tab
  says, with a **Save the project…** button.

A shared project may hold the zones of libraries you do not have (the
personal one of a colleague; a team folder not connected). Its file is then
**left as it is** and the tab says so: **Replace with mine** rewrites it
with your zones.

## Using a zone

**Use** gives the zone selected to the [Mission](mission.md) tab, as its
place:

- **Take-off point (Mission tab)**: its first take-off point (the centre of
  its outline if it has none);
- **Area (Mission tab)**: its polygon (a zone with an outline).

The planned category of the zone and its next day of flight come with it.

Other plugins may add their own entries after these two: with FlyPath
Plus, **As survey area (FlyPath)** gives the outline of the zone to
FlyPath.

The zone can also be chosen in that tab (**Flight zone**). The checks of
a zone are kept with it: their result and their day are its *last
checks*, the zone is named on the PDF sheet, and **Debrief 🙂**
proposes it in the [flight log](flights.md), its name as place.

## Procedures and deadlines

The checks of a zone (Mission tab) add to it the procedures they
found that are a request to someone: ZICAD derogation, authorisation in
the core of a national park, agreement of the ONF in a public forest,
conditions of a UAS zone, declaration to the prefect in an agglomeration,
notification to the armed forces in a military low flying area. A
procedure the zone already has keeps where it stands; nothing is removed.

**Procedures…** opens the days planned for the next flights (**Flights
planned**, from the first to the last day) and the procedures of the
zone: where each stands (to do, requested, obtained, not needed), the
days it was requested and obtained, the end of validity, a reference and
a note (dates typed as `YYYY-MM-DD`, or chosen in the calendar). **Add** offers the others: night
derogation, or another procedure typed by hand. The column **When** says
by when to ask each procedure, counted from the first day of the flights:

| Procedure | When |
| --- | --- |
| ZICAD derogation, authorisation of the park, agreement of the ONF | 60 days before at the latest (two months) |
| Night derogation | 30 days before at the latest |
| Declaration to the prefect (agglomeration) | from 30 to 10 working days before: every day but Sundays and the public holidays of metropolitan France, neither the day of the declaration nor the first day of the flights counted |
| Notification to the armed forces | for each day of flights, on AlphaTango: from two days before at 4:00 to the day at 4:00 (Paris time) |
| Conditions of a UAS zone, other | no lead time known: ask the authority |

A procedure is marked ✕ when it is late (or obtained but valid only until
a day before the last day of the flights), ⚠ when it must be asked within
14 days. The list shows the mark of the zone (*✕ procedure*, *⚠
procedure*), and the details under it the days planned and every
procedure with its state. More than 7 days planned: a declaration to the
prefect needs supporting documents (a contract, the agreement of the
owner…).

!!! note "Indicative"
    These deadlines come from the rules read in their sources (each
    procedure gives its source in the [checks](verification.md)): the
    authorities may answer later or ask for more, and a department may
    have its own rules. The public holidays of Alsace-Moselle and of the
    overseas departments are not counted.

[![The window of the procedures of a flight zone, with their state and their dates](img/screenshots/en/zone-procedures-window.png)](img/screenshots/en/zone-procedures-window.png)

## Third-party exclusion

Under the description of the zone, the line **Third-party exclusion** says
whether a perimeter is set and what crosses it; it is marked with ⚠ when
something does. Its button, **Exclusion…** (enabled for a zone with an outline), keeps in
the zone the perimeter free of uninvolved persons around it, for a
category of flights, a drone of the inventory and a height (the height
limit of the zone by default). Its rings are drawn around the outline in
the layer **Third-party exclusion** of the *Flight zones* group, and
follow the outline when it is edited:

| Category | Rings around the zone |
| --- | --- |
| A1 | none: no distance is set; never over gatherings of people |
| A2 | 30 m from uninvolved persons, 5 m with the low speed mode active; with the **1:1 rule**, at least the height (EASA recommendation) |
| A3 | 150 m without residential, commercial, industrial or recreational areas: a distance to keep, not an area to clear |
| STS (C5: STS-01) | intervention zone of 10 m, then the buffer of table A of the DSAC guide, by the height (30, 60, 90 or 120 m: the row at or above it) and the mass: 10, 15, 20, 25 m up to 10 kg, 20, 30, 45, 60 m above |
| STS (C6: STS-02) | intervention zone of 10 m, then the distance after the flight termination given by the manufacturer, typed in the [drone card](drones.md) |
| PDRA, authorisation | a ground risk buffer of at least the height (1:1 principle of the SORA): the contingency volume and the buffer are those of the authorisation |

An **extra margin** of your own is the last ring: the area must also
cover a fall after a loss of power, the return to home and the wind
(DSAC guide of the specific category, § 22.3). The dialog shows the
rings with their widths, what to check (a mass not known: the column
above 10 kg is used; an STS-02 without the distance of the
manufacturer…) and the sources. **Remove** takes the rings away. The
details of the zone give the scenario, the height, the drone and the
distance of the outer edge.

A ring gathers the points within the distance of the outline: it does not
take its exact shape, its corners are rounded. Sharp corners would go beyond
the distance at every vertex.

![Exact buffer around a flight zone, compared with sharp corners](img/third_party_exclusion_buffer_en.svg)

!!! note "Indicative"
    These are the regulatory minimums, read on 22 December 2026 in
    Regulation (EU) 2019/947 (UAS.OPEN.030 and 040), the DSAC guide of the
    specific category (annex 5) and the DSAC SORA guide; the method of
    your operations manual (MANEX) decides. The dialog lists the sources of the
    rings and, in every case, the guide of the specific category.

[![The third-party exclusion window: category, drone, height and the distance found](img/screenshots/en/zone-exclusion-window.png)](img/screenshots/en/zone-exclusion-window.png)

### What crosses it

**Search (BD TOPO)**, in the dialog, asks the Géoplateforme for what meets
the outer edge of the rings: the **roads** (by name or number, such as
D17) and **paths**, the **railways**, and the **buildings** (by main use,
with their dwellings), in service and not in a tunnel. These are the
places to mark or close (tape, cones, barriers, people); occupying public
space needs the agreement of the commune. The result is saved with the
rings, with its date, as long as they are not changed after the search
(otherwise the dialog asks to search again); the details of the zone sum
it up. A feature type with many objects (more than 5,000 in the box) is
said: some may be missing.

The rings and what crosses them are printed in the **PDF sheet** of the
checks of the zone (Mission tab), and the layer is drawn on its
map extract when it is shown.

## Other actions

In the ⋯ menu:

- **Export the zones…**: the zones listed (the filter counts), with their
  take-off points and third-party exclusion, in a GeoPackage (three
  layers), GeoJSON or KML file (Google Earth, flight applications), for
  someone without the plugin. Notes and procedures are not exported;
- **Duplicate…**: a copy, without its procedures, days planned and checks
  (its third-party exclusion is kept), to adapt;
- **Copy to another library…**: the same zone in another library (your
  personal one to a team one, for instance). The two stay linked: a mission
  prepared on one finds the other for a colleague; their outlines are changed
  separately;
- **Delete…**: after a confirmation, which tells how many missions, flights
  and data of other plugins refer to the zone; in a team library, the zone is
  deleted for everyone.

When two people change the same zone at the same time, the second one is
asked before overwriting the changes of the first; a synchronisation
conflict (Nextcloud) shows both files.
