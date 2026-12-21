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
│   ├── flypath.py        FlyPath's drone models, when FlyPath is loaded
│   ├── layer_catalog.py  the layers of the Layers page, QGIS data sources
│   ├── sia.py            UAS geographical zones of the SIA (ED-269 → GeoJSON)
│   ├── offline.py        offline areas: tiles, estimates, MBTiles, offline.json
│   ├── wind.py           wind forecast at a point (Open-Meteo request, answer)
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
│   ├── item.py           identifiers, timestamps, file names of JSON items
│   ├── item_store.py     one folder of JSON items: atomic writes, hashes,
│   │                     Nextcloud conflict copies, protection of
│   │                     colleagues' changes
│   ├── library.py        Library (a folder, one sub-folder per item kind),
│   │                     item folders registered by other plugins
│   ├── library_info.py   shared identity file of a team library, discovery
│   └── nextcloud.py      what the Nextcloud desktop client leaves on disk
├── gui/
│   ├── dock.py           the panel: one tab per feature (add_page), help
│   │                     and settings buttons at the end of the tab bar
│   ├── drones_tab.py     the Drones tab: Inventory and Flight log sections
│   ├── drones_page.py    the drone inventory (list, details, actions)
│   ├── flights_page.py   the flight log (list, form, totals, CSV, map)
│   ├── drone_dialog.py   creating or editing a drone card
│   ├── list_view.py      two-line lists for the narrow panel
│   ├── messages.py       translated texts of the codes of core/
│   ├── layers_page.py    the Layers page (catalogue, SIA import)
│   ├── layer_loader.py   adding catalogue layers to the project
│   ├── layer_styles.py   styles of the vector layers
│   ├── offline.py        offline areas: download task, switch, extents
│   ├── offline_page.py   the Offline section (prepare, list, switch, delete)
│   ├── point_page.py     the Point page: the point, Checks and Wind sections
│   ├── zone_page.py      the Zone page: the area, Offline, Data, Checks and
│   │                     Profile sections
│   ├── point_picker.py   the take-off point (buttons, marker), shared
│   ├── wind_page.py      the Wind section (request, table, wind map)
│   ├── wind_map.py       the layer of arrows of the wind map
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

Télépilote FR never touches FlyPath's own widgets.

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
libraries, the drones, the signals (`toolbelt/events.py`) and the
annotators (`core/annotators.py`). The plugin registers itself in `api`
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

`gui/layer_loader.py` adds the layers to the *Télépilote FR* group, in
one sub-group per theme ordered by `GROUP_ORDER` (found again through the
custom property `telepilote_fr/theme`, even renamed), each in a fixed draw
order (vectors above images), sets an empty project to Lambert-93
(`FRANCE_CRS`; the page then frames `FRANCE_EXTENT` on the map canvas),
removes the legend of the layers whose service only publishes a
placeholder (`legend=False`), recognises the layers already in the project by a
custom property (`telepilote_fr/layer_id`), and writes source and licence
in the layer metadata. Its layer factory can be replaced: the QGIS tests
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
force. The import is started from the Layers page (`gui/sia_files.py`,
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
Offline section of the Zone tab (`gui/zone_page.py`): extent chosen once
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

## Wind

`core/wind.py` builds the request to Open-Meteo's Météo-France API
(`/v1/meteofrance`: AROME then ARPEGE; wind at 10, 80 and 120 m, gusts and
direction, km/h, local time of the point, 48 hours) and reads its answer.
Without a key, the free server `api.open-meteo.com` (non-commercial use
only); with one, `customer-api.open-meteo.com` and `apikey`. The key is
stored encrypted in QGIS's authentication database
(`preferences.set_open_meteo_key`); a plain setting only says whether one
exists, so that users without a key are never asked for the master
password. `gui/wind_page.py` asks one forecast per click on Refresh,
through `QgsNetworkAccessManager` (proxy, SSL), keeps the last answer in
`<personal library>/wind/last.json` for use without network. The point is
the one of the Point page (`gui/point_picker.py`, shared with the
checks), marked on the map with a `QgsRubberBand` while the page is
shown. The
weekly service check (`tests/qgis/test_layer_services.py`) calls the free
service once.

## Verification

`core/verification.py` runs every check at a point with a `fetch(url)`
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
check (`CheckCard`, the most serious first) with its source in the tooltip, and cancels a task still running
when the plugin is unloaded.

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
plotting library).
