# Changelog

All notable changes to Télépilote FR are documented in this file.

Format: one `## X.Y.Z - YYYY-MM-DD` section per release, newest first, each
change on its own line starting with `Added:`, `Changed:`, `Fixed:` or
`Removed:` (no `###` sub-headings). `make changelog` copies the latest
section into `metadata.txt` and updates `CITATION.cff`; a unit test fails if
the three files disagree on the version.

<!-- --8<-- [start:changes] -->

## 1.1.0 - 2027-01-05

Added: Go to a place: an address, a place name, coordinates or the link of a map, from the plugin menu, for a take-off point and for a new flight zone; an empty project opens on the default base map
Added: To do list: procedures to ask, missions to check or to debrief, certificates and papers soon out of date, by urgency; a button of the panel counts the pressing ones, a click opens each of them
Added: Mission tab: "Check everything" asks the checks, the weather, the profile and what crosses the third-party exclusion in one click; a few words say where each of them stands, and open it
Added: checks and PDF sheet: the address nearest to the point, with its distance, to tell someone who has to come where you are
Added: Mission tab: the arrow beside the list folds the place, day, drone and pilot to a few words, with what needs a look; the sections below have more room
Added: Weather: the table opens on the day of the mission, up to 4 days ahead, with the hours the forecast favours: by day, without rain, wind under your limit
Added: the icon of the plugin in the title bar of the panel
Added: Layers tab: a filter finds a layer by its name, its theme or what it shows
Added: checks: the UAS zones of the SIA, missing or outdated, are imported from their card, and the checks shown have them at once
Added: settings, Panel: the short texts at the top of the tabs can be hidden
Changed: Flight zones tab: the procedures still open stand out, the late ones in colour; the size, height and category are on one line
Changed: list of all the missions: a column gives the place, and the filter looks there too
Changed: the texts agree with the numbers: "1 flight", "2 flights", no longer "flight(s)"
Changed: Flight zones tab: the three "Edit" buttons no longer have the same name
Changed: weather: one hour for everything, the one selected in the table, and one row for all the maps (wind, temperature, rain, visibility); the table shows more hours
Changed: weather: the AROME maps shown follow the hour, the place and the day of the mission; they stayed at the former place
Fixed: weather: without a place chosen, the forecast and the maps stayed at the first centre of the map

## 1.0.0 - 2027-01-04

Added: plugin menu: start or open a mission, draw a flight zone, record a flight, without looking for the tab; each entry can be given a keyboard shortcut
Added: plugin menu, Layers: the layers by theme; ticking one adds it to the project, unticking it removes it, and it can be put back as it was
Added: the arrow of the toolbar button opens the missions
Added: right click on the map: check this point, weather forecast here, prepare a mission on the flight zone under the click
Added: right click on a layer of polygons or points: new flight zone from this layer
Added: icons for the themes of the layers, the tabs of the panel and the sections of Mission and Team; in a narrow panel, arrows scroll the tabs, or the tabs show less (settings, Panel)
Changed: after the trials of remote pilots, the plugin is no longer experimental: it is found without ticking "Show also experimental plugins"
Changed: the button and the menu entry of the panel bring it to the front; when it was behind the one of FlyPath, they closed it
Changed: the toolbar button is in a "Drones" toolbar, shared with FlyPath Plus and FlyPath
Changed: the PDF sheet ends with the author of the plugin and the address of its documentation
Fixed: weather: QGIS could crash when the answer of Open-Meteo or of Météo-France arrived
Fixed: weather: with an empty table, the wind arrows said that the hour selected was not in the forecast; the forecast is now asked first, and the arrows follow

## 0.4.1 - 2026-12-27

Changed: checks: a drone without a class mark lighter than 250 g is in the A1 subcategory, no longer in A3
Changed: checks: in an agglomeration, the prohibition of the restriction map no longer says "outside the open category", which contradicted the declaration to the prefect
Changed: checks: no UAS zone found in an outdated cycle is "to read", no longer "nothing found"; the number of obstacles and of activity areas is the real one, not that of the nearest listed
Fixed: QGIS could crash when a layer was added while its service did not answer
Fixed: checks of large areas: only the first 500 objects of each kind were read, and the nearest residential area could be missed
Fixed: PDF sheet: it was said to be saved when it could not be written (folder read-only, file open elsewhere)
Fixed: data to keep: a point cloud whose download was cut was kept as a whole one; a full disk is told, and the files not received are counted
Fixed: offline layers: a map downloaded with holes was announced as whole
Fixed: flight zones: the edition of an outline could no longer be ended after another project was opened
Fixed: weather: the past hours of a forecast kept from earlier could still be shown on Windows
Fixed: missions: opened from the Flight zones tab just after QGIS started, a mission came without its drone, said missing from the libraries
Fixed: drones: the date of the last flight is written as the other dates
Fixed: settings: the page scrolls; it made the options window of QGIS higher than the screen, with its OK button out of sight
Fixed: weather: in English, the direction of the wind stays on one line in the table of the forecast
Changed: help: the pages show pictures of the panel, in English and in French
Fixed: lists: the selected row can be read whatever the theme; it was white on pale blue under KDE when the list had not the focus
Fixed: checks: no empty box after "Debrief" when no font of the computer has its smiley

## 0.4.0 - 2026-12-23

Added: missions keep their files next to them, for the team and the other computers: the PDF sheet of the checks, and the DJI mission file with FlyPath Plus
Added: flight zones: a box shows or hides each zone, the map framing the ticked ones; a single ticked zone becomes the place of the mission, with the drone and category of its third-party exclusion
Added: flight zones: their missions are listed under them; the third-party exclusion has its own line, in this tab and in Mission, which tells when the mission differs from it
Added: links between libraries: a drone or a flight zone copied to another library stays the same one for missions and flights, and their flight hours add up; a team mission offers to copy its zone and drone to the team
Added: "Tidy up", in the Layers tab, puts the layers of Télépilote FR of a project back in order
Added: the name of the flight zone, or of the FlyPath mission, fills the name of the offline layers and of the data to keep
Added: Profile: the tallest obstacle of the whole area of a mission, from the LiDAR HD height model, with the height to fly following the terrain, or from each take-off point without it
Changed: the layers go in three groups, Flight, Data and Background, so that base maps and downloaded models no longer hide the zones, the route or the layers of the user; one base map and one AROME map are shown at a time
Changed: data to keep: downloading again under the same name, over shared ground, only fetches what is missing
Changed: AROME temperature and precipitation maps: the legend follows the values of each map; dry or clear cells are shown pale green
Changed: before a flight zone is deleted, the question tells how many missions and flights refer to it
Changed: flight log: flights without a duration are counted apart in the totals; the plan flown is shown when FlyPath Plus gives it
Changed: Mission tab: the sections are in the order Checks, Field, Profile, Weather; numbers are written with the decimal sign of the language
Changed: third-party exclusion: the sources are listed one a line, with the DSAC guide of the specific category
Changed: interface for other plugins, version 10: data and files kept with a mission or a drone, plan flown, information and pages of other plugins
Fixed: Profile: the mission of a DJI Enterprise drone (Matrice 4E…) was not found
Fixed: missions: a saved place is never erased silently; a moved FlyPath mission can be saved; a new mission is for today
Fixed: Profile: a profile whose FlyPath mission changed since is said, and left out of the PDF sheet; a warning when the surface model covers a part of the path only, or when the drone passes less than 10 m above buildings or trees
Fixed: flight zones: after a change of the outline, the results of the checks and what crossed the third-party exclusion are no longer shown as those of the new outline
Fixed: libraries: a card damaged by hand no longer prevents the others from being read
Fixed: French texts: wording and agreements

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
