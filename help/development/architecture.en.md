# Architecture

```text
Telepilot_FR/
├── __init__.py           classFactory (QGIS entry point)
├── __about__.py          metadata read from metadata.txt
├── metadata.txt          name, version, QGIS range, changelog
├── Telepilot_FR_main.py  menus, toolbar button, the panel and its placement
├── api.py                public interface for other plugins (stable)
├── core/                 logic without Qt widgets (unit tested without QGIS)
│   ├── annotators.py     information added by other plugins to the drones
│   ├── dates.py          relative dates ("2 h ago")
│   ├── drone.py          the drone card, its JSON format, the reminders
│   ├── drone_store.py    the drone files of a library
│   ├── flypath.py        FlyPath's drone models and flight altitude, when
│   │                     FlyPath is loaded (read only)
│   ├── layer_catalog.py  the layers of the Layers tab, QGIS data sources
│   ├── sia.py            UAS geographical zones of the SIA (ED-269 → GeoJSON)
│   ├── offline.py        offline areas: tiles, estimates, MBTiles, offline.json
│   ├── lidar.py          LiDAR HD, RGE ALTI and BD TOPO downloads: tile grid,
│   │                     index, estimate, download.json
│   ├── wind.py           forecast at a point (Open-Meteo request, answer)
│   ├── arome.py          AROME from Météo-France (requests, rasters to arrows and values)
│   ├── sun.py            sunrise, sunset, civil twilight (NOAA)
│   ├── checks.py         statuses of the Verification checks
│   ├── verification.py   the checks at a point or over an area (requests,
│   │                     point in polygon, distances)
│   ├── contacts.py       town halls, gendarmerie, police of the communes
│   │                     (Annuaire de l'administration)
│   ├── procedures.py     procedures to plan from the checks and the drone,
│   │                     each rule dated and linked to its source
│   ├── profile.py        profile of a FlyPath flight: samples, ground (RGE
│   │                     ALTI service), obstacles, heights above the ground
│   ├── flight.py         the flight log: one JSON flight per file (flights
│   │                     sub-folder of the libraries), totals, CSV export
│   ├── zone.py           flight zones: outline, take-off points, height
│   │                     limit, procedures (zones sub-folder of the libraries)
│   ├── mission.py        missions saved: place, day, team, last checks
│   │                     (missions sub-folder of the libraries)
│   ├── terrain_models.py which ground model downloaded covers a place
│   ├── mission_actions.py  actions added by other plugins to the mission, and
│   │                     the picture of the mission they receive
│   ├── zone_actions.py   actions added by other plugins to the flight zones
│   ├── zone_plan.py      procedures of a flight zone: when to ask them from
│   │                     the days planned, and their state on a day
│   ├── workdays.py       working days and public holidays of France
│   ├── flight_details.py the plan flown, said by another plugin when a flight
│   │                     is noted
│   ├── links.py          links between items when they are copied from one
│   │                     library to another (copy_of)
│   ├── exclusion.py      the perimeter kept free of uninvolved persons around
│   │                     a flight zone: rings by category, drone, height
│   ├── crossing.py       roads, paths, railways, buildings (BD TOPO) meeting
│   │                     the outer edge of the perimeter of a zone
│   ├── pilot.py          remote pilots and their certificates (pilots sub-folder)
│   ├── todo.py           what is left to do, from every tab, by urgency
│   ├── deadline.py       dated papers: certificates, insurance…, states, checks
│   ├── item.py           identifiers, timestamps, file names of JSON items
│   ├── atomic_file.py    files written whole or not at all, readable by the
│   │                     team (never tempfile.mkstemp: mode 0600)
│   ├── item_store.py     one folder of JSON items: atomic writes, hashes,
│   │                     Nextcloud conflict copies, protection of
│   │                     colleagues' changes
│   ├── library.py        Library (a folder, one sub-folder per item kind),
│   │                     item folders registered by other plugins
│   ├── geocoding.py      coordinates typed, addresses and places (Géoplateforme)
│   ├── plural.py         texts that agree with a number: "{} flight[|s]"
│   ├── library_info.py   shared identity file of a team library, discovery
│   ├── first_steps.py    what is still to register before a first flight, and
│   │                     when the First steps open by themselves
│   └── nextcloud.py      what the Nextcloud desktop client leaves on disk
├── gui/
│   ├── dock.py           the panel: one tab per feature (add_page), help
│   │                     and settings buttons at the end of the tab bar
│   ├── panel_tabs.py     its tabs: icons and names, or less when the panel is
│   │                     too narrow for both (choice of the settings)
│   ├── todo_list.py      the To do window and its button (core/todo.py)
│   ├── main_menu.py      entries of the plugin menu that prepare a flight,
│   │                     and the missions behind the arrow of the button
│   ├── layers_menu.py    the Layers submenu: a tick is a layer of the project
│   ├── map_menu.py       right click on the map (checks, forecast, mission on
│   │                     the zone under the click) and on a layer
│   ├── first_steps.py    the First steps window, and the line of the Mission
│   │                     tab when a drone or a pilot is missing
│   ├── mission_status.py  "Check everything", and where each part stands
│   ├── mission_summary.py  the choices of a mission folded, in a few words
│   ├── drones_tab.py     the Team tab: Pilots, Drones, Flight log
│   ├── drones_page.py    the drone inventory (list, details, actions)
│   ├── flights_page.py   the flight log (list, form, totals, CSV, map)
│   ├── pilots_page.py    the Pilots section of the Team tab
│   ├── deadlines_editor.py  table of certificates or papers (pilot, drone)
│   ├── zones_page.py     the Flight zones tab (list, details, form, actions)
│   ├── zone_procedures.py  the days planned and procedures of a zone
│   ├── exclusion_dialog.py  the perimeter free of uninvolved persons of a zone
│   ├── map_layers.py     the GeoPackages of the map layers (zones, log)
│   ├── map_notice.py     what a page says about the file of its layers
│   ├── library_watcher.py  changes of colleagues in the library folders
│   ├── zone_map.py       the layers of the flight zones, drawing tool,
│   │                     outline editing, shapes from FlyPath, a selection
│   │                     or an object of a layer
│   ├── layer_feature_dialog.py  an object chosen in a layer (New zone)
│   ├── drone_dialog.py   creating or editing a drone card
│   ├── list_view.py      two-line lists for the narrow panel
│   ├── network.py        one small request without blocking QGIS
│   ├── messages.py       translated texts of the codes of core/
│   ├── layers_page.py    the Layers tab (catalogue, SIA import)
│   ├── sia_files.py      the imported UAS zones of the SIA: import, cycle
│   ├── source_indicators.py  info icons of the catalogue layers in the
│   │                     layer tree
│   ├── layer_loader.py   adding catalogue layers to the project
│   ├── layer_tree.py     place of the groups and layers in the project
│   ├── layer_styles.py   styles of the vector layers
│   ├── offline.py        offline areas: download task, switch, extents
│   ├── offline_page.py   the offline section (prepare, list, switch, delete)
│   ├── download_page.py  the Data page (LiDAR HD, RGE ALTI, BD TOPO)
│   ├── terrain_layers.py the ground model of a place as a layer (api)
│   ├── lidar_download.py the download task of the Data section, VRTs
│   ├── area_picker.py    the place of the mission (area or point),
│   │                     shared by the sections of the Mission tab
│   ├── zone_page.py      the Mission tab: the place, the header, Checks,
│   │                     Field, Profile and Weather sections
│   ├── mission_header.py day, category, drone and pilot of the flight, and
│   │                     what they lack that day (`team_issues`)
│   ├── mission_bar.py    the missions saved: list, save, all missions
│   ├── mission_actions_row.py  the buttons of other plugins
│   ├── field_page.py     the Field section: offline layers or data to keep
│   ├── place_dialog.py   go to a place: search and uses (core/geocoding.py)
│   ├── point_picker.py   the take-off point (buttons, marker), in the place
│   ├── wind_page.py      the Weather section (forecast table, wind arrows, AROME maps)
│   ├── wind_map.py       the layer of arrows of the wind map
│   ├── weather_map.py    the coloured AROME grids (temperature, rain, visibility)
│   ├── arome_loader.py   the rasters of an AROME map, one map at a time
│   ├── verification_page.py  the Checks section and its task
│   ├── check_sheet.py    the PDF sheet of the checks (HTML, map extract)
│   ├── profile_page.py   the Profile section: FlyPath flights, LiDAR HD
│   │                     surface, chart drawn with QPainter, its task
│   ├── about_page.py     the About window: purpose, limits, links
│   ├── settings_page.py  page of the QGIS options (libraries, user name)
│   ├── style.py          palette colours, icons, help labels
│   └── dialogs.py        message boxes in plain text
├── toolbelt/             logger, Qt5/Qt6 compatibility, preferences
│                         (QgsSettings), events (shared signals)
└── resources/            icons, translations (i18n/*.ts)
```

## The panel and FlyPath

Télépilote FR works without FlyPath. It has its own panel
(`gui/dock.py`, object name `TelepiloteFrDock`, under which QGIS saves its
position). When FlyPath is installed, the panel is tabified with FlyPath's
(`FlyPathDock`) with `QMainWindow.tabifyDockWidget`, **once**: a setting
(`telepilote_fr/dock_placed`) records it, and the layout saved by QGIS
governs afterwards. As QGIS loads plugins in an unspecified order, the
placement is attempted at `initGui` and again at `initializationCompleted`.

The First steps window opens by itself once (`telepilote_fr/first_steps_seen`),
when the panel is **in front**: with FlyPath's panel over it, it waits for the
tab to be clicked (`visibilityChanged`). It never opens during the start of
QGIS, over another window, or when a library declared cannot be read.

Télépilote FR never changes anything of FlyPath. It only reads: the list
of its drone models and its flight altitude (`core/flypath.py`, its panel
widgets read through guarded `getattr`), and the layers of its mission
(its layer group, custom property `flypath_group`: the extent for the
pickers, the waypoint layer for the profile). Writing into FlyPath (a
flight zone sent as its survey area) is left to FlyPath Plus, through
`Telepilot_FR.api`.

## Translations

The plugin folder (its identifier for QGIS and plugins.qgis.org) is
`Telepilot_FR`; the internal identifier `__slug__` of `__about__.py` stays
`telepilote_fr`: it names the settings group (`telepilote_fr/…`), the
personal library (`<profile>/telepilote_fr`), the custom properties of
layers and projects and the translation files, so that settings, libraries
and projects made before the folder was renamed keep working.

The interface is written in English; `resources/i18n/telepilote_fr_fr.ts`
holds the French translation, compiled into `.qm` at packaging time. The
translator is installed for the language chosen in the QGIS options.

## Libraries

A library is a folder with one sub-folder per kind of item (`drones`...).
The personal library is `<profile>/telepilote_fr`; team libraries are
listed in the QGIS settings (`telepilote_fr/team_libraries`, JSON), with
the default library and the user name (`toolbelt/preferences.py`). Each
team library holds a shared identity file, `telepilote-library.json`
(`core/library_info.py`), which gives the whole team the same name and
lets the plugin find a library in the Nextcloud folders or after it moved.

Items are small JSON documents, one per file (`core/item_store.py`):
writes are atomic (temporary file then rename), every file read keeps its
SHA-256 hash so that a colleague's change made meanwhile is detected
before overwriting it, Nextcloud conflict copies are listed as such, and
files not downloaded yet (virtual files) are skipped rather than read
offline.

Other plugins may keep their own items in the same libraries: they call
`core.library.register_item_folder("<folder>")` so that their sub-folder
is checked for files not downloaded and never searched for libraries, and
connect to `toolbelt.events.events().librariesChanged`, emitted when the
settings page is applied.

The search of the Nextcloud folders for new or moved team libraries runs
five seconds after QGIS has started (`initializationCompleted` then a
timer), never during the start-up itself, and only announces what it found
in the message bar: nothing is added without the user.

## Drones

A drone card is a JSON file of the `drones` sub-folder of a library
(`core/drone.py` documents the format, `telepilote-drone` version 1). The
reminders (`core/drone.reminders`) return codes, turned into sentences by
`gui/messages.py`; they only use what the card holds and assume nothing
about empty fields.

When FlyPath is loaded, the drone dialog offers its list of drone models,
read from FlyPath's panel (`core/flypath.py`, every access guarded):
nothing else is read from FlyPath, and nothing of FlyPath is changed.

## Interface for other plugins

`api.py` is the only module other plugins should use; it gathers the
libraries, the drones, the flights, the flight zones, the signals
(`toolbelt/events.py`), the annotators (`core/annotators.py`) and the
zone actions (`core/zone_actions.py`). The plugin registers itself in `api`
at `initGui` (for `show_drones` and `open_settings`) and unregisters at
`unload`. See [Interface for other plugins](api.md).

## Layers

`core/layer_catalog.py` describes each layer: theme, title, source
(WMTS, WMS, WFS, or the SIA file), service address and layer name, tile
matrix set, CRS, licence, attribution, style, scale from which it is
drawn, and membership of the "flight preparation" set. `qgis_uri()` builds
the data source string of the QGIS `wms` and `WFS` providers; the WFS
layers always use `restrictToRequestBBOX` (only the extent of the map is
requested: the Géoplateforme allows 30 requests per second per address).
Titles and descriptions are marked with `QT_TRANSLATE_NOOP("Layers", …)`.

`gui/layer_tree.py` decides where everything the plugin adds goes in the
layer tree, which is also the drawing order: `ORDER` lists the groups and the
layers without a group from top to bottom, whatever tab makes them and
whatever the order of the clicks. `group(project, key)` gives a group: the one
that exists, recognised by a custom property wherever the user moved it and
whatever its name, or a new one in its place. **No other module calls
`insertGroup`**, and nothing already in a project is moved, except by `tidy`,
asked with the button of the Layers tab. A node of the tree cannot be moved:
a copy is inserted, then the node removed, so no reference to a node is kept
from one step to the next. The groups of `EXCLUSIVE` show one layer at a time
(an option of the groups of QGIS, set when they are made).

`gui/layer_loader.py` adds the layers of the catalogue to the group of their
theme (custom property `telepilote_fr/theme`), each in a fixed draw
order (vectors above images), sets an empty project to Lambert-93
(`FRANCE_CRS`; the page then frames `FRANCE_EXTENT` on the map canvas),
removes the legend of the layers whose service only publishes a
placeholder (`legend=False`), recognises the layers already in the project by a
custom property (`telepilote_fr/layer_id`), and writes source and licence
in the layer metadata. Its `find_by_property` finds the layers the plugin
makes itself (wind map, flight log, flight zones) by their own custom
property, so that they are updated rather than added twice. Its layer factory can be replaced: the QGIS tests
use memory layers and never the network.
`tests/qgis/test_layer_services.py` checks every service for real when
`TELEPILOTE_NETWORK_TESTS=1`.

The UAS geographical zones of the SIA are downloaded by the user (the
SIA shop cannot be used by a program reliably) and imported by
`core/sia.py`: the ED-269 JSON (UTF-8 with byte order mark) becomes a
GeoJSON file in `<personal library>/sia`, one feature per volume, circles
as 72-sided polygons computed on the sphere. The effective date comes
from the file name (`UASZones_<date>_…`) or the title; a dataset is in
force for 28 days (AIRAC cycle), and the page uses the most recent one in
force. The import is started from the Layers tab (`gui/sia_files.py`,
`import_dataset`), next to the line of the cycle in force.

## Offline areas

`core/offline.py` plans the download of the online layers of an area for
use without network (the GUI part comes on top of it). The area is a
`Box` in Web Mercator metres, grown by a ground margin. The image layers
are downloaded as WMTS tiles of the PM pyramid (XYZ numbering:
`tile_range`, `tiles`, `tile_url`), from zoom 8 (`MIN_ZOOM`) to a maximum
per layer (`MAX_ZOOM`, 16 by default; aerial photographs up to zoom 18 for
an area of at most 10 km a side, 17 beyond, see `photo_max_zoom`), within
the tile matrix set of the layer and without the zoom levels hidden by its
visibility scale (`zoom_levels`). `plan()` estimates tiles, bytes (average
tile weights, `TILE_BYTES`) and duration (10 requests per second); above
`WARN_BYTES` (250 MiB) the user confirms, above `MAX_BYTES` (1 GiB) the
download is refused. The tiles of a layer go into an MBTiles file
(`MBTilesWriter`, TMS rows), read by GDAL without network; the object
layers into a GeoPackage. Each area is a folder of
`<personal library>/offline` described by `offline.json`
(`Area`, `write_area`, `read_area`, `areas`); an area is reported as old
after 28 days (`STALE_DAYS`, one AIRAC cycle).

`gui/offline.py` does it. `DownloadTask` (a `QgsTask`: QGIS task bar,
cancellable) fetches the tiles with `QgsBlockingNetworkRequest` (QGIS
proxy and SSL settings), at most 10 requests per second, and writes the
objects of each WFS layer for the area with `QgsVectorFileWriter`
(`filterExtent`: only the area is requested); a layer of which fewer than
half the tiles arrived counts as failed, and a cancelled download removes
its folder. `go_offline` / `go_online` change the data source of the
catalogue layers of the project (MBTiles read by the `gdal` provider,
GeoPackage by `ogr`), keeping style, opacity, scales and place in the
tree; the online source is kept in the custom property
`telepilote_fr/online_source`, the area in use in the project file
(`telepilote_fr/offline_area`). The raster renderer is made again for the
new data (RGBA bands for MBTiles, one ARGB band for WMTS).
`flypath_box` reads, without changing anything, the group of FlyPath's
layers (custom property `flypath_group`). `gui/offline_page.py` is the
Field section of the Mission tab (`gui/zone_page.py`): extent chosen once
for the tab (`gui/area_picker.py`: rectangle drawn with `QgsMapToolExtent`,
map view or FlyPath mission, shared with the Data section) outlined on the
map by a `QgsRubberBand` while the tab is shown, margin included in this
section only, visible catalogue layers only, estimate detailed
per layer in its tooltip, state of the project, estimate, thresholds of
the settings (`preferences.offline_thresholds`), list of the prepared
areas (`area_size`), switch, deletion (`core.offline.delete_area`, which
only ever removes a folder of the offline root holding an
`offline.json`); a download still running is cancelled when the plugin
is unloaded.

## Weather

The section has one block per source, which do not depend on each other:
the forecast of Open-Meteo (table and wind arrows) and the maps of
Météo-France.

`core/wind.py` builds the request to Open-Meteo's Météo-France API
(`/v1/meteofrance`: AROME then ARPEGE; wind at 10, 80 and 120 m, gusts and
direction, km/h; temperature at 2 m and precipitation of the hour; local
time of the point, 4 days, today included) and reads its answer.
`core/weather_window.py` finds in it the hours of the day of the mission that are by
day, dry and under the wind limit; a missing value is never taken for a good one.
Without a key, the free server `api.open-meteo.com` (non-commercial use
only); with one, `customer-api.open-meteo.com` and `apikey`. The key is
stored encrypted in QGIS's authentication database
(`preferences.set_open_meteo_key`); a plain setting only says whether one
exists, so that users without a key are never asked for the master
password. `gui/wind_page.py` asks one forecast per click on Refresh,
through `QgsNetworkAccessManager` (proxy, SSL), keeps the last answer in
`<personal library>/wind/last.json` for use without network. The point is
the one of the place of the Mission tab (`PlacePoint` of
`gui/area_picker.py`: the point, the first take-off point of the flight
zone, or the centre of the area). The weekly service check (`tests/qgis/test_layer_services.py`)
calls the free service once.

The wind arrows of the first block ask the forecast of a grid of 5 × 5 points around the point
in one request (lists of coordinates: `grid_points`, `grid_url`,
`parse_grid`), and `gui/wind_map.py` puts it in a memory layer of the
project (custom property `telepilote_fr_wind_map`), in the group *Weather*
it shares with the coloured maps (`weather_group`, custom property
`telepilote_fr_weather`), above the group of the AROME maps, for the hour selected
in the table and the height chosen: the arrows are placed at the points
asked, not at the centre of the model cell given back. The layer and its
rule-based renderer are made once; another hour or height only replaces
its features (the renderer is made again only when the limit changes:
replacing renderers while Python held references to their rules crashed
QGIS when the project was cleared).

The second block needs a key of Météo-France
(`preferences.set_meteofrance_key`) and a point in the area of the model;
it asks the WCS of AROME 0.01°. Both blocks draw their arrows in the same
layer, which shows those asked last. For the wind, `core/arome.py` builds one GetCoverage per variable, time and
height (U and V components, gusts at 10 m), tries the latest run of the
model and then the ones before (the list of coverages, 2 MB, is never
asked), and turns the rasters into the same `GridCell` arrows.
`gui/arome_loader.py` asks them with the key in the `apikey` header, reads
the GeoTIFF with GDAL in memory, asks one map at a time and keeps the maps
received. The block has its own list of hours, the next 48 in the time of
the computer, kept in UTC: it needs no forecast of Open-Meteo. The network test of this service runs
only when `METEOFRANCE_API_KEY` is set.

The temperature, precipitation and visibility maps (`arome.KINDS`) use the
same loader with one raster each (`arome.requests`; the precipitation
coverage ids end with their duration, `_PT1H`). `gui/weather_map.py` writes
the values as a GeoTIFF in `<personal library>/weather` (named after map,
hour, run and area; removed after 30 days) and shows it in one raster layer
per map (custom property `telepilote_fr_weather_map`) with a fixed colour
scale. The temperature GeoTIFF holds °C although its description says
kelvins: `arome.celsius` accepts both. The precipitation raster is labelled
as a rate by GDAL (GRIB parameter 0-1-52) but is an accumulation over one
hour, in mm.

## Verification

`core/verification.py` runs every check at a point, over a rectangle or
over a polygon (`Area`: a rectangle in Web Mercator, of no size for a
point, with the `outline` of a polygon) with a `fetch(url)`
function it is given, so that the whole run is unit tested with canned
answers. The Géoplateforme objects are asked in Web Mercator in a box
around the point (`BBOX`, GeoJSON); whether the point is inside an object,
and its distance to it, are computed in pure Python on the geometry
(even-odd rule, distance to the segments, Web Mercator lengths times
cos(latitude)). The UAS zones of the SIA are read from the imported
GeoJSON, the Centipède bases from their whole list. `core/checks.py`
turns what is found into statuses (forbidden, limited, note, clear,
unknown), none of which says that a flight is allowed; a failed request
gives "unknown", never "clear". `core/sun.py` computes the sun times
(NOAA solar calculator). `gui/verification_page.py` runs the checks in a
`QgsTask` (`QgsBlockingNetworkRequest`: proxy, SSL), stacks one card per
check (`CheckCard`, the most serious first) with its source in the
tooltip, and cancels a task still running when the plugin is unloaded.
`core/procedures.py` turns the findings and the drone chosen into the
procedures to plan, each rule dated (`CHECKED`) and linked to its source
(`SOURCES`); `core/contacts.py` finds the communes (Admin Express) and
their town hall, gendarmerie and police in the Annuaire de
l'administration; `gui/check_sheet.py` prints the report to PDF (HTML in
a `QTextDocument`, map extract drawn by `QgsMapRendererSequentialJob`).

The profile of a mission (`core/profile.py`) reads FlyPath's waypoint
layer (custom property `flypath_kind` = `waypoints` in FlyPath's group;
fields `seq`, `mission`, `flight_height_m`) and the altitude set in
FlyPath's panel (`altitudeSpin`), samples the path every 10 m (1,000
samples at most), asks the ground to the elevation service of the
Géoplateforme (`elevation.json`, resource `ign_rge_alti_wld`, 150 points a
request), reads the LiDAR HD surface models downloaded in the Data section
(`gui/profile_page.py`, `mns_sampler`), and finds the power lines crossed
(segment intersections in Web Mercator) and the point structures within
50 m. The take-off point is the first waypoint of the flight, from which
FlyPath measures its heights. The chart is drawn with QPainter (no
plotting library). The height limit (`height_limit`) is the lowest of the
open category, the flight zone chosen in the area picker of the Mission
tab and the drone restrictions of the checks shown there counted from the
ground (`facts["ground_height_m"]`); the lowest ceiling of an aerodrome
(`facts["ceiling_m"]`, a height counted from the reference altitude read
in the remark of the restriction map, `checks.reference_altitude`) is a
`Ceiling` of the limit, which `HeightLimit.at(ground)` turns into the
height left above the ground at each sample. Both are given to
`ProfilePage` as callables by `ZonePage`; `spans_above` gives the parts of
the path above the limit (`LimitSpan`: where, how high, by how much, and
whether the ceiling is what is passed).
`zone_fit` compares the samples with the outline of the zone
(`verification.inside_outline`, `outline_edge_distance`). The checks page
of the Mission tab adds `ProfilePage.sheet_part()` (title, chart drawn in
an image, warnings, lines) to its PDF sheet through `extra_parts`.

Another day chosen after a check asks nothing: `verification.with_day` gives
the same report with the sun of that day and, when another cycle of the SIA
is in force, its zones read in the imported file.

## Flight log and flight zones

The remote pilots (`core/pilot.py`, `pilots` sub-folder) and the papers
of the drones (`Drone.deadlines`) are lists of `core/deadline.Deadline`:
kind, number, dates, and a state on a day (expired, soon within 60 days,
valid, no date). `pilot_issue` checks the certificate of a pilot for the
category of a flight (`COVERS`), `expired_on` the papers of a drone; the
flight form shows both (`mission_header.team_issues`, also shown in
the Mission tab), the Team tab lists
what is urgent above its sections (`DronesTab.refresh_deadlines`,
`pilots_page.urgent_lines`).

A mission (`core/mission.py`) keeps the choices of the Mission tab and the
worst status of the last checks, never their results. `gui/mission_bar.py`
does not know the fields: the page gives `choices()` and `apply_mission()`.
What was changed is told by comparing `Choices.key()` with the one taken when
the mission was opened or saved; a choice left alone is written back as it was
in the file, so that a zone or a drone missing on this computer is not lost.
The deadlines of the zone's procedures are counted from the day of the mission
on a copy of the zone (`mission.procedure_steps`).

Flights (`core/flight.py`) and flight zones (`core/zone.py`) are items of
the libraries, like the drones: one JSON file each, in the `flights` and
`zones` sub-folders, read and written by `ItemStore` (atomic writes,
change detection, conflict copies), with their own format identifier and
version; keys a version does not know are kept. A flight points at its
drone and its zone by identifier, and keeps their names. The flight log
(`gui/flights_page.py`) gives the inventory the totals of each drone
through an annotator registered by `gui/drones_tab.py`; "Debrief" of the checks emits `logFlightRequested`, and the plugin opens
the log on a flight filled in from the report (`flight.from_report`). A
flight zone gives the checks its polygon, or its first take-off point
(`FlightZone.area`).

The Flight zones tab (`gui/zones_page.py`) lists the zones of every
library. `gui/zone_map.py` holds what touches the map: `PolygonTool`, a
map tool drawing an outline in a rubber band; `OutlineEditor`, which puts
the outline in a temporary memory layer in editing mode and triggers
QGIS's own vertex tool (moving, adding, deleting vertices, snapping and
undo come from QGIS), then reads the outline back or rolls back;
`flypath_zone`, the union of the survey areas of the FlyPath mission and a
take-off point in each take-off area; `selected_shape`, the first object
selected in a layer; `feature_shape`, any object of a layer, chosen in
`gui/layer_feature_dialog.py` among `zone_layers` (polygons and points,
the flight zone layers left out) by the names `feature_labels` reads
(`MAX_FEATURES` at most, the name field guessed by `guess_name_field`).
`show_zones` keeps one group, *Flight zones*, with outline, take-off and
exclusion layers, made once with their style and then only their content
changes, so that no Python reference to a renderer that QGIS may replace is
kept. The flights and hours of each zone come from the flight log
(`flight.totals_by_zone`).

### Files of the map layers

The layers of the zones and of the flight log read GeoPackages
(`gui/map_layers.py`) rewritten from the libraries, which stay the only
source. `core/map_files.py` (pure) decides where each file is (folder of the
plugin or next to the project) and when a file next to a project must be
left alone: every object carries the *token* of its library, and a file
holding tokens of libraries not available here is not rewritten
(`map_layers.put`). A file is updated in place through the OGR provider
(truncate and add), never replaced, so that the layers open on it stay valid
(Windows would not allow it); the layers are read-only. The zone selected is
told by a layer variable (`telepilote_selected_zone`) read by a rule of the
renderer: selecting rewrites nothing.

The layers follow the project through `fileNameChanged` (emitted before the
project is written under a new name, so that the file saved points to the new
place), `readProject` and `projectSaved`; after such an event the layers are
only updated, never added. `gui/library_watcher.py` watches the library
folders and compares names, dates and sizes, not to react to the page's own
saves. `core/zone_export.py` writes the GeoJSON and KML of *Export the
zones…*.

The plugin gives the zones (`ZonesPage.zonesChanged`) to the two pickers:
`PointPicker.set_zones` (a menu of take-off points; `zone()` is the zone
of the point, dropped by any other point) and `AreaPicker.set_zones` (the
zones with an outline: `box()` is their bounding rectangle for the
sections that take a rectangle, `zone_area()` their polygon for the
checks). *Use* of the Flight zones tab goes through `pointRequested` and
`areaRequested`, then the actions other plugins register through the API
(`core/zone_actions.py`, like the drone annotators: the menu is built at
each opening, a failing action is reported and skipped). The checks page adds the zone to the report
(`Report.zone_id`, `zone_name`), from which the PDF sheet names it and
draws its polygon and `flight.from_report` fills the flight; its
`zoneChecked` signal brings the result back to `ZonesPage.record_checks`,
written as the zone's `last_checks`, with the procedures of the checks the
zone keeps (`zone_plan.found_procedures`: the requests to someone,
`TRACKED`), added as to do when the zone does not have them yet
(`zone_plan.add_found`).

A zone keeps the days planned for its next flights (`planned_from`,
`planned_to`, the key `planned` of its file) and its procedures
(`ProcedureState`). `core/zone_plan.py` gives each procedure its window
(`window`: the latest day, and for the declaration to the prefect the
earliest one, in working days from `core/workdays.py`; for the
notification to the armed forces a window repeated for each day of
flights) and its state on a day (`state`, `steps`: late, ends before the
last day, due within 14 days, open, too early, to do, requested, done);
the lead times are the constants of `core/procedures.py`.

The perimeter free of uninvolved persons (`core/exclusion.py`) is a
`Plan` of `Ring`s (kind, width, rule, source) computed from the category,
the drone and the height (`plan`), kept in the zone (`exclusion`).
`gui/zone_map.exclusion_rings` turns it into polygons: the outline
projected in metres (`exclusion.metric_crs`: Lambert-93 in metropolitan
France, the UTM zone elsewhere), buffered at the outer edge of each ring
minus the buffer at its inner edge, projected back to WGS 84; `show_zones`
puts them in a third layer of the group, *Third-party exclusion*, made
with the first perimeter (never empty in a new project), styled by kind.
`zone_map.exclusion_outer` gives the outer edge in Web Mercator;
`core/crossing.find` asks the WFS for `troncon_de_route`,
`troncon_de_voie_ferree` and `batiment` in its box (`wfs_box_url`), keeps
what meets it (`verification.meets_outline`: in service, not fictive, not
in a tunnel) and sums it up (`Crossing`), kept in the plan as long as the
rings do not change (`Plan.same_rings`). The exclusion dialog runs it in a
`QgsTask` (`crossing_runner`); `exclusion_dialog.sheet_part` gives the
rings and what crosses them to the PDF sheet, whose `extra` takes a list
of parts (an image may be None).
`gui/zone_procedures.py` edits the days and the procedures, the details
of the zone list them (`messages.plan_line`) and its summary carries the
mark of the most urgent.
