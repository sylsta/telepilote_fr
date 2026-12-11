# Changelog

All notable changes to Télépilote FR are documented in this file.

Format: one `## X.Y.Z - YYYY-MM-DD` section per release, newest first, each
change on its own line starting with `Added:`, `Changed:`, `Fixed:` or
`Removed:` (no `###` sub-headings). `make changelog` copies the latest
section into `metadata.txt` and updates `CITATION.cff`; a unit test fails if
the three files disagree on the version.

<!-- --8<-- [start:changes] -->

## 0.1.0 - 2026-12-11

Added: "Télépilote FR" panel, opened as a tab next to the FlyPath panel when FlyPath is installed, on the right otherwise; Plugins menu entries, toolbar button and "About" page
Added: "Drones" page: the team's drone inventory (manufacturer, model, class C0 to C6, take-off mass, serial number, operator number, AlphaTango registration, electronic signalling device and its identifier, notes), with duplicate, copy to another library, import, export without identifiers, delete and conflict resolution
Added: "Layers" page, the first of the panel: layers useful to prepare a flight added to the project in one click, in theme sub-groups of a "Télépilote FR" group, listed on the page in the same order as in the layer tree, with source and licence: UAS geographical zones of the SIA (ED-269 file imported, cycle validity shown), drone restrictions (map and objects), ZICAD, protected areas (national parks and their integral reserves, national, regional and Corsican nature reserves, biotope protection orders, hunting and wildlife reserves, Natura 2000 bird areas, regional nature parks; PatriNat data on the Géoplateforme), Plan IGN, aerial photographs, hillshades and contour lines, BD TOPO obstacles, geodetic marks, levelling benchmarks, RGP stations, Centipède RTK bases, cadastre; default layers (the usual set for a flight) ticked the first time and listed first in their theme, "Select all", "Select none" and "Select the default layers" buttons; an empty project is set to Lambert-93 (EPSG:2154) and framed on metropolitan France before the layers are added; layers without a real legend (hillshades, ZICAD, protected areas) added without legend box, the other image legends folded; a distinct symbol for each kind of reference point; relief layers drawn from a suited scale (hillshade 1:5,000,000, contour lines 1:100,000, LiDAR HD terrain 1:50,000 and surface 1:25,000), as are the ZICAD (1:5,000,000), point structures (1:25,000), aerodromes (1:1,000,000) and cadastral map (1:25,000); the RGP stations and the base network marks downloaded at once as points, their service declaring a generic geometry
Added: "Offline" page: offline areas, the online layers of the project downloaded for the map view or the FlyPath mission (plus 1 km), with an estimate of volume and duration before downloading, a background task, zoom levels suited to each layer (aerial photographs up to zoom 18 for areas of up to 10 km), confirmation above 250 MB and refusal above 1 GB (settings); the project switched to the local copies and back, an area older than 28 days reported; the prepared areas listed with date, layers and size, deletable when not in use
Added: indicative reminders of the French rules on each drone card (operator number, AlphaTango registration, electronic signalling, class and mass)
Added: FlyPath's drone models offered for the model of a drone when FlyPath is loaded
Added: libraries: a personal library in the QGIS profile and team libraries (folders shared with Nextcloud), with the same name for the whole team, discovery in the Nextcloud folders and recognition of moved folders
Added: settings page in Settings > Options > Télépilote FR: libraries and their sharing status, default library, user name
Added: public interface `telepilote_fr.api` for other plugins (libraries, drones, signals, information shown on each drone)
Added: interface and documentation in English and French

<!-- --8<-- [end:changes] -->
