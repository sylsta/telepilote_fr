# Changelog

All notable changes to Télépilote FR are documented in this file.

Format: one `## X.Y.Z - YYYY-MM-DD` section per release, newest first, each
change on its own line starting with `Added:`, `Changed:`, `Fixed:` or
`Removed:` (no `###` sub-headings). `make changelog` copies the latest
section into `metadata.txt` and updates `CITATION.cff`; a unit test fails if
the three files disagree on the version.

<!-- --8<-- [start:changes] -->

## 0.4.0 - 2026-12-23

Added: "Tidy up", in the Layers tab, puts the layers of Télépilote FR of a project back in order, for the projects of earlier versions or after moving things around; the layers of the user do not move
Changed: the layers go in three groups: Flight (flight zones, offline area, flight log, weather), Data (by theme, folded) and Background (downloaded models, relief, base maps)
Changed: one base map is shown at a time, the last one asked for, and one AROME map (an option of their groups, which can be switched off)
Changed: the downloaded models are added unticked, as they hide the base maps
Changed: the layer of the third-party exclusion is added with the first perimeter, instead of being there empty
Added: Mission tab: the name of the FlyPath mission is shown beside the place, as the one of a flight zone
Added: the name of the flight zone, or of the FlyPath mission, fills the name of the offline layers and of the data to keep; a name typed is kept
Changed: data to keep: a download named as an earlier one, over ground that it shares, completes it; only the models, tiles and BD TOPO that it lacks are downloaded
Fixed: Profile: with a flight zone chosen and no FlyPath mission, the message says that the zone gives no flight path, instead of speaking of FlyPath only
Fixed: Profile: the mission of a DJI Enterprise drone (Matrice 4E…) was not found, FlyPath drawing only its take-off point among the waypoints: the flight is read along its path; a mission planned while the section is shown appears by itself
Changed: Missions: a plan kept in a new mission by another plugin (FlyPath Plus) offers the name of the FlyPath mission
Changed: Missions: a map view or FlyPath mission is kept with its origin and name; the name window sums up what is saved; what is not saved is said
Fixed: Missions: a saved place is never erased silently, a moved FlyPath mission can be saved, a mission without place opens without place
Fixed: Mission tab: opening another mission clears the profile computed
Fixed: Mission tab: a new mission is for today, not for the day of the mission open before it
Fixed: French texts: the question before deleting a zone or a mission of a shared library spoke of it in the masculine; one name for one thing (survey area, terrain following, categories, elevation models, the boxes of the checks)
Changed: Mission tab: the sections are in the order Checks, Field, Profile, Weather
Changed: data to keep: the layers added to the project are ticked, and the map goes to them when it shows another place
Changed: AROME temperature and precipitation maps: the legend is computed from the values of each map, instead of fixed scales
Changed: AROME precipitation and visibility maps: the cells with nothing to report (dry, visibility above 10 km) are very pale green instead of invisible
Added: Flight zones: a box for each zone shows or hides it on the map, which frames the ticked zones
Changed: Flight zones: the third-party exclusion has its own line under the description of the zone, with its button, instead of an entry in the ⋯ menu
Changed: Third-party exclusion dialog: the DSAC guide of the specific category is always listed in the sources, under its full title
Changed: Third-party exclusion dialog: the sources are listed one a line under "Sources:"
Changed: Flight zones: a single ticked zone becomes the place of the mission being prepared, with the drone and category of its third-party exclusion, also when QGIS starts
Added: Mission tab: a line for the third-party exclusion of the flight zone, marking a drone, category or height different from the ones it was computed for
Added: Flight zones: the missions of the selected zone are listed under it, and open from there
Fixed: a drone or a flight zone copied to another library stays the same one for what points at it: a colleague who has only the copy finds the zone and the drone of a mission, and two cards of one aircraft are no longer told apart as two drones
Changed: the flights and hours of a drone, or of a flight zone, add up those noted on its copies in the other libraries
Added: a mission saved in a team library, or copied to it, offers to copy there its flight zone and its drone when the team does not have them; the remote pilot keeps only a name in it
Added: other plugins can list what they keep for a flight zone under it (the presets of FlyPath Plus)
Changed: before a flight zone is deleted, the question tells how many missions and flights refer to it
Added: flight log: the plan flown, offered by the plugin that made it (FlyPath Plus) when a flight is noted, shown in the log and in the CSV export
Added: interface for other plugins, version 9: links kept by the copies between libraries, data kept with a drone, plan flown, information under a flight zone, pages of the panel
Changed: in the lists where a flight zone or a drone is chosen, those of the same name are followed by their library
Added: documentation: how the cards of the libraries point at each other, with a diagram, and what a copy in another library changes
Changed: the numbers of the texts are written with the decimal sign of the language (12,4 ha in French); coordinates keep a point
Changed: flight log: the flights noted without a duration are told apart in the totals, instead of counting for 0.0 h
Changed: Mission tab: the third-party exclusion takes one line, and one for what is to look at, whole in the tooltip; a link takes its drone and category when the mission has others
Changed: the About page also tells of the flight zones, the missions, the remote pilots and the flight log
Added: missions: the PDF sheet of the checks saved is also kept next to the mission file, for the team and the other computers; "Open the PDF sheet" in the menu of the mission
Added: interface for other plugins, version 10: files kept with a mission (FlyPath Plus keeps there the DJI mission file), renamed, copied and deleted with it

## 0.3.1 - 2026-12-23

Fixed: a base map, a relief or a downloaded model no longer hides the flight zones, the FlyPath route or the layers of the user, whatever the order in which they are added: they go to the bottom of the project, in the group "Télépilote FR – Background" (projects already made are left as they are)
Fixed: a group renamed or moved into another group is found again, instead of a second one being made
Changed: the downloaded layers of the BD TOPO go with the data of their theme

## 0.3.0 - 2026-12-23

Added: First steps, a window opened once when no drone and no remote pilot is registered: the library of the team found in Nextcloud, added in one click, then the pilot and the drone; also in the menu of the "?" button
Added: a line at the top of the Mission tab says when a drone or a remote pilot is missing, or which library cannot be read, with the button to do something about it
Changed: a team library found in Nextcloud is also announced when the plugin is installed or enabled while QGIS runs

## 0.2.0 - 2026-12-23

Added: Mission tab, to prepare a flight in one place: its place (rectangle, map view, FlyPath mission, flight zone, line or take-off point), day, category, drone and pilot, saved in the libraries and shared with the team
Added: checks of the place of a mission in the open data: UAS zones of the SIA, drone restrictions, ZICAD, protected areas, public forests, residential areas, sites and obstacles, nearest Centipède base, times of the sun; each result gives its source, and "nothing found" is never an authorisation
Added: procedures to plan after the checks (ZICAD, national park, ONF, agglomeration, night, orders of the prefect, AlphaTango…), each with its official link and the day it was read
Added: contacts of the town hall, municipal police, gendarmerie and police of the communes concerned
Added: PDF sheet of the checks, with a map, to take along or to attach to a request
Added: Flight zones tab: the sites where the team flies, drawn, taken from the FlyPath mission or from a layer, with their take-off points, height limit and category; shown on the map, exported as GeoPackage, GeoJSON or KML
Added: procedures of each flight zone, with by when to ask them, counted from the days planned for the flights
Added: third-party exclusion: the perimeter free of uninvolved persons around a flight zone (A2, A3, STS-01, STS-02, authorisation), with the roads and buildings that cross it
Added: profile of the FlyPath mission: ground, buildings and trees, drone, obstacles, and the height limits of the place (120 m, flight zone, drone restrictions, aerodromes)
Added: flight log of the team: flights filled in from a mission (Debrief), hours by drone, map, CSV export; Fly it again prepares the same flight for another day
Added: remote pilots of the team with their certificates, and papers of the drones (insurance, registration, maintenance), with a warning before they expire
Added: temperature and rain in the hourly forecast, wind arrows around the point and, with a free key of Météo-France, AROME maps of the wind, temperature, precipitation and visibility
Added: layer of the public forests managed by the ONF
Added: for other plugins, missions, flights, flight zones, pilots and terrain models in `Telepilot_FR.api`, and their own actions in the Mission and Flight zones tabs (API version 8)
Changed: four tabs: Layers (with the import of the UAS zones of the SIA), Flight zones, Mission (Checks, Weather, Profile, Field) and Team (Pilots, Drones, Flight log); the former Download, Offline and Wind tabs are now in Mission, the Drones tab in Team, Help and About under the "?" button
Changed: the protected areas are objects with a legend, names and attributes, instead of images; the activity areas have one colour and one check box per category; the Centipède bases and their range are one layer
Changed: in a project made with an earlier version, remove the layers of the protected areas, of the activity areas and of the Centipède bases (and their range), then add them again
Changed: in French, the dates are written the day first
Removed: the "Aeronautical and radio easements" layer: its source publishes no such easement yet, and an empty layer would suggest that there is none
Fixed: on macOS (Python 3.9), the Centipède bases and their range could not be styled
Fixed: under Linux and macOS, the files of a team library on a network drive could only be read by the colleague who wrote them
Fixed: in QGIS 4, warnings "Received feature geometry has Z values" when some layers were drawn
Fixed: in French, the direction of the wind reads SO, O, NO instead of SW, W, NW

## 0.1.1 - 2026-12-17

Fixed: the plugin did not load with Python 3.9, bundled with QGIS on macOS (TypeError: unsupported operand type(s) for |: 'type' and 'NoneType'); ruff now checks the code against Python 3.9
Fixed: dates ending with "Z" (UTC) are read with Python 3.9 too, in the drone inventory and the messages

## 0.1.0 - 2026-12-13

Added: "Télépilote FR" panel, next to the FlyPath panel when FlyPath is installed, on the right otherwise, with Plugins menu entries and a toolbar button; tabs Layers, Download, Offline, Wind, Drones, About
Added: "Layers" page: the layers useful to prepare a flight in France, added in one click to a "Télépilote FR" group, one sub-group per theme: regulation (UAS geographical zones of the SIA, drone restrictions, ZICAD, aeronautical and radio easements), protected areas, population and sensitive sites, obstacles and aerodromes, RTK and geodesy (Centipède bases, their range and position control, RGP stations, geodetic marks), cadastre and administrative boundaries, relief (including LiDAR HD and contour lines), base maps (OpenStreetMap, Plan IGN, aerial photographs, CORINE Land Cover)
Added: layers ready to use: the usual set for a flight ticked by default, an empty project set to Lambert-93 and framed on metropolitan France, each layer drawn from a suited scale, styles and labels of their own (Centipède bases as on the Centipède maps, parcel numbers, altitudes of the contour lines…)
Added: page of the source of each layer: info icon in the Layers page and next to the layer in the QGIS layer tree, link in the layer metadata, list of the sources in the About page
Added: "Download" page: import of the UAS geographical zones of the SIA (the Layers page shows the cycle in force); LiDAR HD models and point clouds, RGE ALTI at 1 m or 5 m and BD TOPO of an area, with an estimate before downloading, one layer per model, kept in the personal library
Added: "Offline" page: the visible layers of the project downloaded for an area (drawn rectangle, map view or FlyPath mission) with an estimate and a cancellable download, then the project switched to these copies for the field and back
Added: "Wind" page: hourly forecast of the wind at 10, 80 and 120 m, of the gusts and of the direction at the take-off point (Météo-France models via Open-Meteo, free for non-commercial use only; API key for a professional use), values above an indicative limit highlighted
Added: "Drones" page: the team's drone inventory (model, class, mass, serial number, operator number, AlphaTango registration, electronic signalling), with indicative reminders of the French rules, import and export
Added: libraries: a personal one and team libraries shared with Nextcloud, found automatically
Added: settings in Settings > Options > Télépilote FR: libraries, user name, limits of the downloads, Centipède range and scales, contour lines scale, wind limit and Open-Meteo key
Added: public interface `Telepilot_FR.api` for other plugins
Added: interface and documentation in English and French
Added: for testers, `make profile` in the source repository creates a lean QGIS profile with Télépilote FR, FlyPath and FlyPath Plus

<!-- --8<-- [end:changes] -->
