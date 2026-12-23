# Interface for other plugins

Other QGIS plugins can use the libraries and the drone inventory of
Télépilote FR through **`Telepilot_FR.api`**, and only through it: the
other modules may change from one version to the next. `api.API_VERSION`
grows when something is added.

Declare the dependency in the `metadata.txt` of your plugin, so that the
plugin manager installs Télépilote FR with it:

```ini
plugin_dependencies=Télépilote FR
```

## Libraries

```python
from Telepilot_FR import api

for library in api.libraries():  # personal first, then team ones
    if library.available():  # a team folder may be missing
        folder = library.folder("presets")
api.default_library()  # where new items go by default
api.user_name()  # to write as "modified by"
```

A plugin keeping its own items in the libraries uses a sub-folder of its
own and declares it once, at start-up:

```python
api.register_item_folder("presets")
```

The folder is then checked for files not downloaded by Nextcloud (virtual
files), and never searched for team libraries.

The libraries and the user name are the user's to set, in the settings
page. A plugin that kept such settings itself in an earlier version can
hand them over once:

```python
library = api.add_team_library("/home/me/Nextcloud/Drones", "Drone team")
api.set_default_library(library)
api.set_user_name("Marie Curie")
```

## Drones

```python
for drone, library in api.drones():  # readable cards of every library
    print(drone.id, drone.name, drone.full_model, drone.class_mark)

found = api.find_drone(drone_id)  # (drone, library) or None
api.show_drones(drone_id)  # show the inventory (Team tab) on it
```

A card copied to another library is a **new** card, with its own `id`: it
remembers the first one (`copy_of`). `find_drone` and `find_zone` give a copy
when the card asked for is not there, so a link written by a colleague still
works (`API_VERSION >= 9`). To know what points at a card, compare with all its
identifiers, not with its `id` alone:

```python
cards = [drone for drone, _library in api.drones()]  # read once
mine = [p for p in presets if p.drone_id in api.link_ids(drone, cards)]
```

The mission given to the actions has them too: `mission.drone_ids`,
`mission.zone_ids`.

In a list to choose from, `api.names_apart(cards)` gives the name of each card,
followed by its library when several have the same one.

An item of yours saved in a team library should not point at the personal
cards of its author. This offers to copy them to the library, as the missions
do, and gives the cards to point at instead (`API_VERSION >= 9`):

```python
cards = api.share_links(library, zone_id=item.zone_id, drone_ids=item.drones)
item.drones = [cards[i].id if i in cards else i for i in item.drones]
```

Refer to a drone by its `id`: names and files change. `api.drones()` reads
the folders: call it once per refresh. The fields of a drone are described
in the docstring of `Telepilot_FR.core.drone` (`name`, `manufacturer`,
`model`, `class_mark`, `mass_g`, `serial`, `operator_number`,
`registration`, `signalling`, `signalling_id`, `notes`, `deadlines`,
`fts_distance_m`...).

What a plugin knows of a drone, and the drone card does not say, can be kept with
it, for the whole team when the card is in a team library (`API_VERSION >= 9`):

```python
api.save_drone_data("my_plugin", drone.id, {"model": "M4E"})  # None removes it
drone.plugins.get("my_plugin")  # when the drones are read again
```

`api.show_zone(zone_id)`, `api.show_zone(zone_id, exclusion=True)` and
`api.show_mission("profile")` (`checks`, `field`, `profile`, `weather`) show the
right page of the panel (`API_VERSION >= 9`).

## Flight log

```python
for flight, library in api.flights():  # newest first (API_VERSION >= 2)
    print(flight.start, flight.duration_min, flight.drone_id, flight.place)
```

A flight is a JSON file of the `flights` sub-folder of a library; its
fields are described in the docstring of `Telepilot_FR.core.flight`
(`start`, `duration_min`, `drone_id`, `drone_name`, `pilot`, `place`,
`lon`, `lat`, `area`, `category`, `purpose`, `batteries`,
`checks_status`, `sheet`, `notes`...).

A plugin that makes the plans says which one was flown (`API_VERSION >= 9`). When
a flight is noted (**Debrief**), the form offers what it gives for the mission:

```python
def details(mission):
    for plan in (mission.data or {}).get("plans", []):
        yield api.FlightDetail(
            text=f"{plan['kind']}, {plan['altitude']} m",  # read by everybody
            data={"plan": plan["id"]},  # for you
        )


api.register_flight_details("my_plugin", details)  # in initGui
api.unregister_flight_details("my_plugin")  # in unload

for flight, library in api.flights():
    kept = flight.plugins.get("my_plugin")  # {"text": …, "data": …}, or None
```

A single plan is chosen in advance; among several, the pilot chooses. The text
stays in the log for the colleagues who do not have the plugin, and goes in the
CSV export (`plan`).

## Flight zones

```python
for zone, library in api.zones():  # by name (API_VERSION >= 3)
    print(zone.id, zone.name, zone.outline, zone.max_height_m)
    for takeoff in zone.takeoffs:
        print(takeoff.name, takeoff.lon, takeoff.lat)

found = api.find_zone(zone_id)  # (zone, library) or None, see the drones
```

A flight zone is a site used again and again: a polygon (`outline`, WGS 84
`(lon, lat)` vertices, not closed), take-off points, a height limit, the
procedures it needs and where they stand (`procedures`: `code`, `status`
todo, requested, obtained or not_needed, dates, reference) and the days
planned for its next flights (`planned_from`, `planned_to`, ISO dates or
""; `Telepilot_FR.core.zone_plan.steps(zone, day)` gives by when to ask
each procedure and its state on a day), and the perimeter free of
uninvolved persons around it (`exclusion`, a
`Telepilot_FR.core.exclusion.Plan` or None: its `rings` with their kind
and width, the category, the drone and the height they were computed
for, and what crosses them, `crossing`). It is a JSON
file of the `zones` sub-folder of a library; its format is described in
the docstring of `Telepilot_FR.core.zone`. A flight of the log points at
its zone by `zone_id`.

## Adding information to the drones

A plugin linking its own data to drones can show it in the inventory
(Drones section of the Team tab):

```python
def annotate(drone):
    presets = my_presets_for(drone.id)  # read once per refresh, not here
    if not presets:
        return None
    return api.DroneAnnotation(
        badge=f"{len(presets)} presets",  # end of the row
        lines=["Presets: " + ", ".join(presets)],  # details
        delete_warning=f"{len(presets)} presets refer to this drone.",
    )


api.register_drone_annotator("my_plugin", annotate)  # in initGui
api.unregister_drone_annotator("my_plugin")  # in unload
```

Texts are plain text (never HTML). An annotator is called for each drone on
every refresh of the page: it must be fast and change nothing. An
annotator raising an exception is skipped, and reported once in the log.

## Remote pilots

```python
for pilot, library in api.pilots():  # by name (API_VERSION >= 5)
    for certificate in pilot.certificates:
        print(pilot.name, certificate.kind, certificate.until)

found = api.find_pilot("Sylvain Théry")  # (pilot, library) or None
```

A pilot is a JSON file of the `pilots` sub-folder of a library
(`Telepilot_FR.core.pilot`); its certificates, like the `deadlines` of a
drone, are `Deadline` objects (`kind`, `number`, `obtained`, `until`,
`note`; `Telepilot_FR.core.deadline`), whose `state(day)` is `expired`,
`soon`, `valid` or `no_date`.

## Missions

```python
for mission, library in api.missions():  # latest day first (API_VERSION >= 6)
    print(mission.day, mission.name, mission.drone_name, mission.pilot)

found = api.find_mission(mission_id)  # (mission, library) or None
```

A mission is a JSON file of the `missions` sub-folder of a library
(`Telepilot_FR.core.mission`). Its `place` has a `kind` (`zone`, `point`,
`line` or `area`), a point (`lon`, `lat`), a `box` in degrees and, for a flight zone,
`zone_id`. The flights logged from it have its identifier in `mission_id`.

## Adding actions to the mission

A plugin that can do something with the mission prepared adds a button to the
Mission tab, below its choices (`API_VERSION >= 7`):

```python
def prepare(mission):
    my_tool.set_area(mission.outline)  # WGS 84 (lon, lat) vertices
    if mission.drone is not None:
        my_tool.set_drone(mission.drone.model)


api.register_mission_action(
    "my_plugin.prepare",  # the plugin, a dot, the action
    "Prepare in my tool",  # already translated
    prepare,  # called with the mission of the moment
    enabled=lambda mission: bool(mission.outline),  # optional, must be fast
    tooltip="Give the area and the drone to my tool",  # optional
    note=lambda mission: "plan kept" if mission.data else "",  # optional
)  # in initGui
api.unregister_mission_action("my_plugin.prepare")  # in unload
```

The actions of one plugin share one button: the first registered is the
button, the others are in its menu. They receive a `MissionContext`
(`Telepilot_FR.core.mission_actions`): day, category, drone, pilot, flight
zone, `outline` (empty for a point), `point`, `line` and `half_width_m` (since
version 8; the outline is then the band around the line), `height_limit_m` (the lowest
limit above the ground known: 120 m, the flight zone, the checks shown),
`aerodrome_ceiling`, `name` and `proposed_name` (the name of a mission not
saved yet), and `data`.

`data` is what the plugin keeps in the mission, seen by the whole team when
the mission is in a team library:

```python
api.save_mission_data("my_plugin", {"plan": plan})  # JSON values, None removes
api.current_mission("my_plugin").data
```

A mission not saved yet asks its name, and a change of a colleague is never
overwritten without asking: `save_mission_data` returns False when nothing
was written. In the file, it is under `plugins`, by plugin.

A plugin can also keep **files** next to the mission file, a DJI mission file for
instance (`API_VERSION >= 10`). Each has a name after the stem of the mission
file, starting with `_`, in lower case, with an extension other than `.json`:

```python
api.save_mission_data(
    "my_plugin",
    {"plan": plan},
    files={"_nadir.kmz": "/tmp/x/mission.kmz", "_old.kmz": None},  # None removes
)
api.current_mission("my_plugin").file("_nadir.kmz")  # a Path, or None if unsaved
```

The files follow the mission: renamed, copied to another library and deleted with
it, and taken by **Duplicate for another day**. Keep the name after the stem in
your data, not a path: the stem changes when the mission is renamed. A file may
be missing (a synchronisation in progress): check it before using it.

## Terrain model of a place

A plugin that follows the ground asks for the finest **ground** model
downloaded in the Data section (MNT LiDAR HD, else RGE ALTI; never the surface
model), with `API_VERSION >= 8`. A place is a list of WGS 84 `(lon, lat)`
points: an outline, a line, a point.

```python
model = api.terrain_model(points)  # name, product, path; None if none covers it
layer = api.terrain_layer(points)  # the raster layer, added to the project

size = api.terrain_download_size(points)  # bytes at most, None if not possible
if layer is None and size and ask_the_user(size):
    api.download_terrain(points, "Vineyard", on_done=lambda ok: use_it())
```

The model covers the place and 100 m around it, tile by tile: a download
lacking a tile is not used there. `download_terrain` takes 500 m around the
place, in the background; `terrain_download_size` gives None outside
metropolitan France, over the limit of the settings or while another download
runs.

## Adding information to the flight zones

A plugin linking its own data to flight zones can list it under the zone
selected in the Flight zones tab, each entry a link that opens it
(`API_VERSION >= 9`):

```python
def annotate(zone, ids):
    # ids: the zone, and the zones it was copied from or to: a colleague's
    # data may point at any of them.
    presets = [p for p in my_presets if p.zone_id in ids]
    if not presets:
        return None
    return api.ZoneAnnotation(
        title="My presets",
        entries=[(p.name, lambda p=p: my_tool.show(p)) for p in presets],
        delete_warning=f"{len(presets)} presets refer to this zone.",
    )


api.register_zone_annotator("my_plugin", annotate)  # in initGui
api.unregister_zone_annotator("my_plugin")  # in unload
```

Register it again when your data changes: the list shown is read again.

## Adding actions to the flight zones

A plugin that can do something with a flight zone adds an entry to the
**Use** menu of the Flight zones tab (`API_VERSION >= 4`):

```python
def send_to_my_tool(zone):
    my_tool.set_area(zone.outline)  # WGS 84 (lon, lat) vertices


api.register_zone_action(
    "my_plugin.area",  # unique key, prefixed by the plugin
    "As area of my tool",  # menu entry, already translated
    send_to_my_tool,  # called with the zone selected
    enabled=lambda zone: zone.has_outline,  # optional
    tooltip="Give the outline of the zone to my tool",  # optional
)  # in initGui
api.unregister_zone_action("my_plugin.area")  # in unload
```

The menu is built each time it opens: the entries follow the plugin's own
two (take-off point and area, Mission tab), each enabled when `enabled(zone)` is true.
An action raising an exception is skipped and reported in the log.

## Signals

```python
api.events().librariesChanged.connect(reload)  # settings applied
api.events().dronesChanged.connect(reload)  # inventory changed here
```

`dronesChanged` is emitted for changes made in the inventory. Changes
made by colleagues arrive through Nextcloud without notification: read
the libraries again when your own page is shown.

## Settings

`api.open_settings()` opens the settings page (libraries, user name).
`api.show_drones()` and `api.open_settings()` do nothing when Télépilote
FR is not loaded.
