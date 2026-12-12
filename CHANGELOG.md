# Changelog

All notable changes to Télépilote FR are documented in this file.

Format: one `## X.Y.Z - YYYY-MM-DD` section per release, newest first, each
change on its own line starting with `Added:`, `Changed:`, `Fixed:` or
`Removed:` (no `###` sub-headings). `make changelog` copies the latest
section into `metadata.txt` and updates `CITATION.cff`; a unit test fails if
the three files disagree on the version.

<!-- --8<-- [start:changes] -->

## 0.1.0 - 2026-12-11

Added: "Télépilote FR" panel, a tab next to the FlyPath panel when FlyPath is installed, on the right otherwise, with Plugins menu entries and a toolbar button
Added: "Layers" page: in one click, the layers useful to prepare a flight in France, in theme sub-groups of a "Télépilote FR" group, with source and licence: UAS geographical zones of the SIA (ED-269 file to import, validity of the cycle shown), drone restrictions, no aerial data capture zones (ZICAD), aeronautical and radio easements, protected areas (national parks, nature reserves, biotope protection orders, Natura 2000 bird areas…), OpenStreetMap, Plan IGN, aerial photographs, CORINE Land Cover 2018, relief, residential areas and sensitive sites, BD TOPO obstacles and aerodrome runways, public geodetic data (map), geodetic marks, RGP stations, Centipède RTK bases with their range and their position control, cadastre, agricultural parcel register, administrative boundaries
Added: layers ready to use: the usual set for a flight ticked by default, an empty project set to Lambert-93 and framed on metropolitan France, each layer drawn from a suited scale, one symbol per kind of reference point, the Centipède RTK bases coloured by state with their mount point, a circle of their range (set in the settings, 50 km by default) and their position control coloured by gap, as on the Centipède maps, the cadastral parcels labelled with their number, the reference points always loaded as points even though their service declares a generic geometry
Added: "Download" page: data to keep and process; the UAS geographical zones of the SIA are imported there (the Layers page shows the cycle in force and opens it); the LiDAR HD terrain, surface and height models and point clouds, the RGE ALTI at 1 m or 5 m and the BD TOPO (GeoPackage) of an area (drawn rectangle, map view or FlyPath mission), downloaded tile by tile with an estimate before, assembled into one layer per model and kept in the personal library
Added: page of the source of each layer: info icon in the Layers page and next to the layer in the QGIS layer tree, link in the layer metadata, list of the sources in the About page
Added: "Offline" page: the visible online layers of the project downloaded for a rectangle drawn on the map, the map view or a FlyPath mission, the area outlined on the map, with an estimate before downloading and a download that can be cancelled, then the project switched to these copies for the field and back; prepared areas listed, reported when older than 28 days, deletable
Added: "Wind" page: hourly forecast of the wind at 10, 80 and 120 m, of the gusts and of the direction at the take-off point (map centre, point clicked or FlyPath mission), Météo-France models via Open-Meteo, values above an indicative limit highlighted, last forecast kept for use without network; the free Open-Meteo service is for non-commercial use only, with a warning, and an API key can be set for a professional use
Added: "Drones" page: the team's drone inventory (model, class C0 to C6, mass, serial number, operator number, AlphaTango registration, electronic signalling), with indicative reminders of the French rules on each drone, FlyPath's drone models, import, export without identifiers and resolution of synchronisation conflicts
Added: libraries: a personal one and team libraries shared with Nextcloud, found automatically in the Nextcloud folders
Added: settings in Settings > Options > Télépilote FR: libraries, default library, user name, limits of the offline downloads, range of the Centipède bases and the scales from which their circles and the contour lines (objects) are drawn, wind limit and Open-Meteo key
Added: public interface `telepilote_fr.api` for other plugins
Added: interface and documentation in English and French
Added: for testers, `make profile` in the source repository (scripts/qgis_profile.py) creates a lean QGIS profile: Télépilote FR, FlyPath and FlyPath Plus enabled, the toolbars a pilot does not need hidden

<!-- --8<-- [end:changes] -->
