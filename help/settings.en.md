# Settings and libraries

The settings of Télépilote FR are in the QGIS options:
*Settings > Options… > Télépilote FR* (*QGIS > Preferences… > Télépilote
FR* on macOS). *Plugins > Télépilote FR > Settings…* opens that page
directly. Changes are applied when you click *OK*.

[![The Télépilote FR page of the QGIS options](img/screenshots/en/settings-window.png)](img/screenshots/en/settings-window.png)

## Libraries

Télépilote FR keeps its data in **libraries**: folders with one
sub-folder per kind of data: `drones` (the [drone inventory](drones.md)),
`flights` (the [flight log](flights.md)), `zones` (the [flight zones](zones.md)),
`pilots` (the [remote pilots](pilots.md)) and `missions` (the
[missions](mission.md#saving-a-mission)).

- The **personal library** is in your QGIS profile
  (`<profile>/telepilote_fr`). It is always there, cannot be removed, and
  only you see it. It is *not* inside the plugin folder, which QGIS
  replaces at every update.
- A **team library** is a folder shared by your team, typically a folder
  synchronised by the [Nextcloud](https://nextcloud.com/) desktop client
  (any shared folder works: network drive, other synchronisation tool).
  Everyone who adds the same folder sees and edits the same data. On a
  network drive, everyone needs the right to write in this folder; the files
  take the permissions that the computer gives to new files.

Other plugins may keep their own data in the same libraries, each in its
own sub-folder: one list of libraries for all of them.

The table of the settings page lists the libraries:

| Column | |
| --- | --- |
| Name | double-click to rename a team library. **The name of a team library is shared**: renaming it renames it for the whole team |
| Description | free text, shared with the team in the same way (the column appears once you have a team library) |
| Folder | the library folder. A long path is shortened in the middle; hover it to see it whole |
| Status | how the library is shared on this computer (see below); a warning icon marks the statuses that need your attention; hover it for an explanation |

- **Add from Nextcloud…** lists the folders synchronised by the Nextcloud
  desktop client on this computer (read from the client's configuration,
  without connecting to the server), then lets you choose or create the
  team folder inside it, and asks for a name. This is the easiest way to
  add a team library.
- **Add a team library…** asks for the folder. If the folder is already a
  team library, its shared name is used; otherwise you are asked for a
  name, and Télépilote FR writes the library's identity (see
  [Shared identity](#shared-identity-of-a-team-library)) when you click
  *OK*. An empty folder is fine.
- **Found in your Nextcloud folders** lists the team libraries that exist in
  your Nextcloud folders but are not in your list yet, typically created
  by a colleague, with their name and creator. Select one and click **Add
  the selected library** (or double-click it). This list is only shown
  when there is something to add. A few seconds after QGIS starts, a
  message also tells you once about each new library found, with a button
  opening this page; so do the [First steps](installation.md#first-steps),
  with a button adding it.
- **Use the new folder**: when the folder of a team library moved (your
  Nextcloud folder was moved or renamed, for instance), its status reads
  *moved: found in …*; select it and click this button to use the new
  folder. A message at QGIS start-up reminds you of it until it is done.
- **Remove** takes the selected team library out of the list. **No file is
  deleted**: the folder stays where it is, and you can add it again later.
  The personal library cannot be removed.
- **Save new items in** chooses the library proposed by default when you
  add something (a drone, for instance).

### Links between the cards

The cards of a library point at each other:

![A flight points at its mission and at the preset flown; a mission and a preset each point at a flight zone and a drone](img/library_links_en.svg)

A flight also points directly at its zone and its drone, and the [third-party
exclusion](zones.md#third-party-exclusion) of a zone at the drone it was computed
for. The remote pilot is only named. The presets are those of the FlyPath Plus
plugin, if you have it.

A link does not depend on the name: renaming a zone or a drone breaks nothing.

**A copy in another library is a second card**, on its own: changing one does not
change the other. It remembers the card it comes from, and a link looks for the
exact card first, then for its copy. So a mission prepared on your personal zone
finds, for a colleague, the copy of the team.

When you save or copy a mission in a team library, Télépilote FR offers to copy
there the zone and the drone it lacks. The card of the remote pilot, with their
certificates, is never copied.

When nothing is found, the mission opens on the place it has kept, and a flight
keeps the names of its zone and its drone.

!!! tip "For a team"
    Create the zones and the drones of the team **directly in its library**:
    choose it in **Save new items in**. You avoid double cards, which end up
    different.

!!! note "Earlier copies"
    A copy made before version 0.4.0 does not know where it comes from. Two cards
    of one drone are recognised by their model and serial number; for a zone,
    choose the one of the team again in the mission.

### Status of a library

| Status | Meaning |
| --- | --- |
| *QGIS profile* | the personal library |
| *Nextcloud (user@server)* | the folder is synchronised by the Nextcloud desktop client: your colleagues see the same data |
| *Nextcloud (macOS)* | the folder is managed by the macOS virtual-files client |
| ⚠ *… virtual files* | the client only downloads files when they are opened: in the field, without network, files may be missing. In the Nextcloud client, make this folder **always available offline** |
| ⚠ *… N files not downloaded* | these files are on the server but not on this computer yet; they are ignored until downloaded (same remedy) |
| ⚠ *… identity conflict* | Nextcloud kept two versions of the library identity file; the main one is used, and the copy named in the tooltip can be deleted |
| ⚠ *… synchronisation paused* | resume the synchronisation in the Nextcloud client |
| ⚠ *local folder, not shared* | the folder is not synchronised by Nextcloud: your colleagues will not see it (fine if it is shared another way, e.g. a network drive) |
| ⚠ *moved: found in …* | the folder is no longer where it was, but the same library was found elsewhere in your Nextcloud: use *Use the new folder* |
| ⚠ *not found* | the folder does not exist on this computer |

Télépilote FR never connects to the Nextcloud server and never asks for a
password: it only reads what the desktop client leaves on this computer.

### Shared identity of a team library

Each team library folder holds a small file, `telepilote-library.json`,
with the library's identifier, name, description, creator and last
modifier:

```json
{
  "format": "telepilote-library",
  "format_version": 1,
  "id": "9f8e7d6c5b4a39281706f5e4d3c2b1a0",
  "name": "Drones lab",
  "description": "Drones of the UMR ART-Dev drone team",
  "created": "2026-12-10T19:00:00+00:00",
  "created_by": "Sylvain",
  "modified": "2026-12-10T19:00:00+00:00",
  "modified_by": "Sylvain"
}
```

It is what makes the library the same for everyone:

- everyone sees the same name and description, and renaming the library
  renames it for the whole team. If a colleague renamed it meanwhile, you
  are asked before overwriting their change;
- Télépilote FR finds the libraries of your Nextcloud folders and proposes
  them, so a new colleague only needs the Nextcloud share;
- a library whose folder moved is recognised at its new place, because
  the identifier does not depend on the folder.

What stays personal (in your QGIS settings): the path of the folder on your
computer, whether you use the library, and the default library. Unknown
keys of the file are kept when Télépilote FR rewrites it, and a file of a
newer format version is reported rather than half read.

## User

**Your name** is written as *modified by* in the files you save, so that
your colleagues know who changed what. Leave it empty to use your login
name (shown in grey).

## Panel

When the [panel](panel.md#tabs) is wide enough, each of its tabs shows its icon
and its name. **Tabs of a narrow panel** says what it does otherwise:

- **Icons and names, arrows to scroll** (by default): all of them, two arrows at
  the end of the bar giving access to the tabs out of sight;
- **Names only**;
- **Name of the open tab, icons of the others**: the shortest with a name,
  but the tabs move when you change tab;
- **Icons only**.

A tab without its name says it when the mouse is over it.

**Show the short texts at the top of the tabs**: untick it to gain a line or two in
each tab and section. The texts that warn, such as "Nothing found never means allowed",
are always shown.

## Layers of the zones and flight log

The layers of the [flight zones](zones.md#the-file-of-the-layers) and of the
[flight log](flights.md) are read-only GeoPackage files, rewritten from the
libraries. **Their files**:

- **In the folder of the plugin** (by default):
  `<QGIS profile>/telepilote_fr/map/`, whether the project is saved or not;
- **Next to the project**: in the folder of the project file, to share it or
  take it away with its zones. While the project is not saved, or when it is
  kept in a database, the files stay in the folder of the plugin.

Changing the setting moves the layers of the open project. A project that
already has its files next to it keeps them there when opened on a computer
set otherwise.

!!! warning "Project in a synchronised folder"
    A GeoPackage is a database: if the project is in a shared Nextcloud
    folder and two people open it at the same time, the synchronisation may
    create conflicting copies. No zone is lost (they are in the libraries),
    but prefer the folder of the plugin in that case.

## Offline areas

The estimated volume of an [offline area](offline.md) is
compared with two limits before anything is downloaded: above **Ask to
confirm above** (250 MB by default) you are asked whether to go on, above
**Refuse above** (1,000 MB by default) the download is refused. The aerial
photographs weigh the most: shrink the area rather than raising these
limits.

## Downloads

The same two limits for a download of [data](download.md) in the Mission tab
(LiDAR HD models): **Ask to confirm above** (1,024 MB by default) and
**Refuse above** (5,120 MB by default). A LiDAR HD tile of 1 km² weighs
about 16 MB per model; a point cloud tile, 500 MB to 2 GB (counted 1 GB).

## Centipède RTK

*Range of the bases* (50 km by default, 5 to 100 km) is the radius of the
circle drawn around each Centipède base by the layer *Centipède RTK bases*
(its *Range* entry in the legend hides or shows the circles). 50 km is the range shown on the Centipède map; the RTK precision
drops with the distance to the base (about 1 cm per 10 km), so 20 to 30 km
is safer for centimetre work. The circles are drawn again at once with the
new value: the layer is not reloaded.

*Circles drawn from* (1:3,000,000 by default) is the scale from which the
circles are drawn. At 1:3,000,000 a circle of 50 km is about 3 cm across
with metropolitan France on screen; at smaller scales the 2,000 or so
circles overlap into a patch. There is no limit when zooming in: even when
a circle is larger than the screen, its tint tells whether the place is
within the range of a base. With a smaller range, a larger scale (a
smaller number, such as 1:1,000,000) keeps the circles readable.

## Contour lines (objects)

*Drawn from* (1:25,000 by default) is the scale from which the layer
*Contour lines (objects)* is drawn and asked from the service. A smaller
scale (a larger number) shows the lines sooner, but in the mountains they
get slow to load and hard to read. The layers already in the project
follow the new value when the settings are saved.

## Weather

- **Show the Weather section (forecast and maps)**: on by default; off, the
  [Weather](weather.md) section of the Mission tab sends no request at all.
- **Highlight the wind above**: the indicative limit (36 km/h by default;
  *none* for no highlight). Indicative only: the limit is the one of the
  drone's manual.

Then one block per service, each with its **API key**. A key is kept
encrypted in the QGIS authentication database (QGIS asks for its master
password, or to create one) and never shown back; an empty field keeps the
saved key, **Forget the key** removes it.

### Hourly forecast (Open-Meteo)

Without a key, the free Open-Meteo service is used: it is for
**non-commercial use only**. For a professional use, enter the key of an
Open-Meteo subscription.

### AROME maps (Météo-France)

Optional. A free key of
[portail-api.meteofrance.fr](https://portail-api.meteofrance.fr) (the
*AROME model* API, [how to get it](weather.md#arome-from-meteo-france)),
professional use included. It gives the [maps](weather.md#the-maps) whose name ends with *AROME*:
the wind on every cell of the model, and the
[temperature, precipitation and visibility](weather.md#temperature-precipitation-and-visibility).
The hourly forecast stays on Open-Meteo.
