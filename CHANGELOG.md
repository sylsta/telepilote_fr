# Changelog

All notable changes to Télépilote FR are documented in this file.

Format: one `## X.Y.Z - YYYY-MM-DD` section per release, newest first, each
change on its own line starting with `Added:`, `Changed:`, `Fixed:` or
`Removed:` (no `###` sub-headings). `make changelog` copies the latest
section into `metadata.txt` and updates `CITATION.cff`; a unit test fails if
the three files disagree on the version.

<!-- --8<-- [start:changes] -->

## 0.2.0 - 2026-12-21

Added: checks at the take-off point (Checks section of the Point tab): what the data say at the point for a chosen day, one row per check: UAS zones of the SIA containing the point (imported cycle in force that day), drone restrictions of the open category (prohibited, maximum height), ZICAD, protected areas (with their INPN page), nearest residential area within 1 km (flagged closer than the 150 m of the A3 subcategory), activity or interest areas and obstacles (power lines, point structures) within 500 m, nearest active Centipède base and its position control, sunrise, sunset and civil twilight. Run in the background on request, shown as stacked cards (the most serious first, under a count of each status), each giving its source; "nothing found" is never presented as an authorisation, and a source that cannot be read is said so
Added: contacts of the communes after the checks and in the PDF sheet: town hall, municipal police, gendarmerie and police station competent for the commune of the point or the communes of the area (phone, e-mail, website, address), from the Annuaire de l'administration of Service-Public.gouv.fr (DILA, Licence Ouverte 2.0)
Added: PDF sheet of the checks (point or area): day and time, drone, warning, extract of the map of the project, each check with its status in words and its source, procedures with their links and sources
Added: Flight zones tab, before Point: the sites where the team flies, from every library, filtered, with their area, take-off points, height limit, category, last checks and flights from the log; a new zone drawn on the map, taken from the FlyPath mission (its survey area and take-off areas) or from the object selected in the active layer (a polygon as outline, a point as take-off point); its outline edited with QGIS's vertex tool on a temporary layer, or cleared; take-off points added by a click on the map, or removed; edit, duplicate, copy to another library, delete, zoom; the outlines and take-off points of all the zones in a "Flight zones" group of the project, the zone selected with a thick outline
Added: flight zones, core: a site used again and again (polygon, take-off points, height limit, planned category, procedures and where they stand, last checks), one JSON file in the `zones` sub-folder of the libraries; the checks over a polygon (objects meeting it, distances from its outline), not only a rectangle; a flight of the log can point at its zone; `api.zones()`, `api.find_zone()` (API version 3)
Added: flight log (Flight log section of the Drones tab, next to the Inventory): the flights of every library, newest first, filtered by drone and pilot, with their hours; a form for a new flight (the library of its drone by default), edit, duplicate, delete; "Log this flight…" after the checks of the Point and Mission tabs fills the form in from them (day, point or area, commune, drone, worst result, PDF sheet); flights and hours of each drone in the inventory; CSV export of the flights shown; their take-off points in a temporary layer
Added: flight log, core: one JSON file per flight in the `flights` sub-folder of the libraries (personal or team), with its drone, pilot, place, category, purpose, batteries, result of the checks and PDF sheet; totals by drone; CSV export; `api.flights()` (API version 2)
Added: public forests: layer of the forests of the State and other public forests managed by the ONF (Cadastre theme, WFS of the ONF on the Géoplateforme), check "Public forests" at the point or over the area, and its procedure: written agreement of the ONF for pictures for broadcast or commercial use, before any other request, at least two months before
Added: procedures always reminded, held by no dataset: orders of the prefect (natural areas subject to authorisation in some departments, temporary bans; the departments of the communes and forests found are named), no overflight of gatherings of people, agreement of the owner to take off from a private property or fly low over it; each with its source, read on 21 December 2026
Added: wind map (Wind section of the Point tab): arrows of the forecast on a grid of 5 × 5 points 1 km apart around the point (wider to cover a large FlyPath mission), in one Open-Meteo request, for the hour selected in the table and the height chosen (10, 80 or 120 m), in a temporary layer of the project; coloured by the indicative limit (gusts counted at 10 m), labelled with the speed; another hour or height updates the layer without a new request
Added: profile of the FlyPath mission (Profile section of the Mission tab): the ground (RGE ALTI, elevation service of the Géoplateforme), the buildings and trees (LiDAR HD surface models downloaded in the Data section) and the drone along the flight path of a flight of the mission, with the power lines crossed and the point structures within 50 m (BD TOPO); heights above the ground and the surface, warning above the 120 m of the open category or when the path goes into the ground; the mission is read from FlyPath's waypoint layer and its altitude, nothing of FlyPath is changed
Added: checks over the mission area (Checks section of the Mission tab): the same checks as at a take-off point, counting the objects that meet the area and measuring the distances from its edge, for areas of up to 10 km a side
Added: procedures to plan, after the checks: ZICAD derogation, authorisation in the core of a national park, rules of the other protected areas, conditions of the UAS zones, flights outside the open category, agglomeration, subcategory near residential areas by class of the drone, night, AlphaTango; each with its official link, its source and the day it was read (21 December 2026); the drone of the flight is chosen in the inventory
Changed: the Download and Offline tabs are the two sections, Offline and Data, of one "Zone" tab: the area of the mission (drawn rectangle, map view or FlyPath mission) is chosen once at the top and outlined on the map, with the 1 km margin in the Offline section; the panel then had four tabs: Layers, Point, Zone, Drones
Changed: the Wind and Verification tabs are the two sections, Checks and Wind, of one "Point" tab, second after Layers: the take-off point (map centre, point clicked on the map or FlyPath mission) is chosen once at the top and marked once on the map
Changed: the UAS zones of the SIA are imported on the Layers page (Import… and a button to the download page of the SIA, next to the line of the cycle in force), no longer on the Download page, which keeps the data of an area
Changed: About is no longer a tab: Help and About are under a "?" button at the end of the tab bar, next to a Settings button; About Télépilote FR is also in the Plugins menu
Changed: the activity or interest areas have one colour per category of the BD TOPO (administrative or military, health, science and education, sport, culture and leisure, industry and trade, religious, water management), each with its check box in the legend, to hide the categories of no use for a flight; the checks still look at all of them. A layer added with an earlier version keeps its single style: remove it and add it again
Changed: the "Range" entry in the legend of the Centipède bases is unfolded when the layer is added, so that its circles (active and off bases) are seen at once
Fixed: texts still naming the former Download page or the Layers "page" (settings, checks): they name the Data section of the Mission tab and the Layers tab
Fixed: an answer of Open-Meteo arriving after the plugin was unloaded (wind forecast, wind map) is ignored instead of reaching a destroyed page
Changed: the Zone tab is renamed Mission, to tell the area of a mission from the flight zones to come

## 0.1.2 - 2026-12-19

Removed: the "Aeronautical and radio easements" layer: the Géoportail de l'urbanisme publishes no T5, T7 nor PT2 easement yet (checked in December 2026), and an empty layer would suggest that there is none; it comes back with the data (see the roadmap)
Changed: the protected areas are objects (WFS of the Géoplateforme) instead of image tiles: one colour per kind with a legend, the name of each site as label, and its attributes (among which its INPN page) with Identify Features; the national parks show their core and their area of adhesion apart, without their integral reserves (own layer); the heavier ones are drawn from 1:1,000,000. A project made with an earlier version keeps its image layers of the protected areas: remove them and add the layers again
Fixed: with Python 3.9 (QGIS on macOS), the Centipède bases and their range could not be styled (zip(strict=), new in Python 3.10)
Changed: the CI checks that every module loads with Python 3.9, the version bundled with QGIS on macOS
Changed: the Centipède RTK bases and their range are one layer, downloaded once: the circles of the range are a rule of its style, drawn from the scale of the settings, with a "Range" entry in the legend of the layer to hide or show them, shown there as a small circle; they are drawn with the range on the ground whatever the CRS of the map, and the bases just outside the map have their circle drawn too (QGIS 3.36 and later). The mount point is no longer written along the circles (it stays next to each base). A project made with an earlier version keeps its "Centipède RTK bases: range" layer: remove it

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
