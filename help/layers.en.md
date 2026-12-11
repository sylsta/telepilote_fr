# Layers

The **Layers** page of the panel adds to the project, in one click, the
layers useful to prepare a flight in France: regulation, protected areas,
base maps, relief, obstacles, geodesy and RTK, cadastre.

!!! warning "For geo-awareness only"
    These layers show official open data as published, and grant no
    authorisation. The aeronautical information (AIP, AIP supplements,
    NOTAM) and the orders in force prevail; checking them remains the remote
    pilot's responsibility.

## Adding layers

1. Tick the layers you want (hover a layer to see its source, licence and
   the scale from which it is drawn). The ticks are remembered.
2. Click **Add to project**.

The layers go into the **Télépilote FR** group at the top of the layer
tree, in one sub-group per theme: *Regulation*, *Protected areas*,
*Obstacles and buildings*,
*Geodesy and RTK*, *Cadastre*, *Relief* and *Base maps*, from the top down,
so that the regulation and the obstacles stay visible above the base maps.
The page lists the themes in the same order.
A sub-group is created with its first layer; you can rename or move it,
it is still used for the layers added later.

When the project is **empty**, it is first set to the French projection
RGF93 v1 / Lambert-93 (EPSG:2154) and the map to metropolitan France, and
only then are the layers added: the services are asked for France straight
away, not for the whole world. A project that already has layers keeps its
projection and its view.

The hillshades, the ZICAD and the protected areas are added **without
legend**: their service
only publishes a generic placeholder image, which QGIS would show as an
empty "no legend available" box in the layer tree. The legends of the
other image layers are folded: unfold them with the arrow when needed.
A layer already in the project is not added twice (it is recognised even if
you renamed it). Each layer keeps its source, licence and description in
*Layer Properties > Metadata*.

The three icons left of **Add to project** only change the ticks: every
layer (*Select all*), none (*Select none*), or the default layers again
(*Select the default layers*). The default layers, ticked the first time,
are the usual set for a flight: UAS geographical zones, drone restrictions
(map), ZICAD, national parks, national nature reserves, Plan IGN, power
lines and point structures. They come first
in their theme on the page.

The objects (WFS) are only requested for the extent of the map (except
the RGP stations and the base network marks, downloaded at once), and the
heaviest are only drawn from a given scale (for instance buildings from
1:10,000): zoom in if a layer stays empty.

## The catalogue

### Regulation

| Layer | Source | Notes |
| --- | --- | --- |
| UAS geographical zones (SIA) | SIA (DGAC), file to import, see below | official zones in the European ED-269 format, with restriction (prohibited, authorisation required, conditional), reasons, message and vertical limits in metres above the ground (AGL) or the sea (AMSL); one object per volume |
| Drone restrictions (map) | DGAC – IGN, Géoplateforme (WMTS) | the map of the restrictions for the open category and model aircraft shown on the Géoportail |
| Drone restrictions (objects) | DGAC – IGN, Géoplateforme (WFS) | the same restrictions as objects: the attribute `limite` gives the maximum height as text ("Vol interdit", "Hauteur maximale de vol de 30 m"…), `remarque` the context; drawn from 1:250,000 |
| No aerial data capture zones (ZICAD) | SGDSN – IGN, Géoplateforme (WMTS) | zones where photos, video or other data may not be captured from an aircraft without a derogation, **even where flying is allowed**; drawn from 1:5,000,000 |

### Protected areas (PatriNat, Géoplateforme, WMTS)

Protected natural areas often have their own rules for drones: flying
forbidden or subject to an authorisation, ban on disturbing the wildlife,
minimum height. These layers show **where** such rules may apply; the
rules themselves are in the decree or order of each area (see its page on
the INPN or the site of its manager). They are drawn partly transparent,
without legend; hover a layer in the page for its description.

| Layer | Why it matters for a remote pilot |
| --- | --- |
| National parks (ticked by default) | in the core of a park, flying is often forbidden or subject to an authorisation of the park |
| National nature reserves (ticked by default) | own rules of each reserve, often restrictive (overflight, disturbance) |
| Integral reserves of national parks | the strictest protection, inside the core of the parks |
| Regional nature reserves, nature reserves of Corsica | own rules of each reserve |
| Biotope protection orders | prefectoral orders which may forbid overflight or disturbance |
| National hunting and wildlife reserves | disturbance of the wildlife |
| Natura 2000 – bird areas (SPA) | disturbance of the birds; an impact assessment may be required |
| Regional nature parks | for information: the charter of the park may set local rules |

The data are produced by PatriNat (OFB, MNHN) for the INPN, open data
whose source must be cited, and served by the IGN Géoplateforme. The
INPN's own map service is not used: it was out of service in December
2026.

### Obstacles and buildings (BD TOPO, Géoplateforme, WFS)

| Layer | Drawn from |
| --- | --- |
| Power lines | 1:50,000 |
| Point structures (antennas, pylons, wind turbines…) | 1:25,000 |
| Linear structures (walls, dams, ski lifts…) | 1:25,000 |
| Buildings, with their height | 1:10,000 |
| Aerodromes | 1:1,000,000 |

### Geodesy and RTK

| Layer | Source | Notes |
| --- | --- | --- |
| Geodetic marks (detail network, base network) | IGN, Géoplateforme (WFS) | marks of known coordinates; detail network drawn from 1:100,000; the base network (about 3,000 marks) is downloaded at once, like the RGP stations |
| Levelling benchmarks (NGF) | IGN, Géoplateforme (WFS) | marks of precisely known altitude; drawn from 1:50,000 |
| Permanent GNSS stations (RGP) | IGN, Géoplateforme (WFS) | the 512 stations (metropolitan France and overseas) are downloaded at once, whatever the extent of the map: the service declares their geometry as generic, which QGIS's WFS reader may take for a table without geometry |
| Centipède RTK bases | Centipède RTK (WFS) | base stations of the collaborative Centipède network, with their mount point on the caster `caster.centipede.fr:2101`; licence ODbL |

Each kind of point has its own symbol: small blue triangles for the
detail network, larger purple triangles with a white dot for the base
network, brown diamonds for the levelling benchmarks, red stars for the
RGP stations and green hexagons with a white dot for the Centipède bases.

### Cadastre (Parcellaire Express, Géoplateforme)

| Layer | Notes |
| --- | --- |
| Cadastral parcels (map) | tiles; drawn from 1:25,000 (unreadable below) |
| Cadastral parcels (objects) | parcels with their section and number; drawn from 1:5,000 |

### Relief and base maps (IGN, Géoplateforme, WMTS)

| Layer | Drawn from | Notes |
| --- | --- | --- |
| Plan IGN | every scale | general base map |
| Aerial photographs | every scale | latest orthophotos (BD ORTHO) |
| Hillshade | 1:5,000,000 | computed from the IGN's terrain model (no tiles beyond) |
| Contour lines | 1:100,000 | unreadable at smaller scales |
| Terrain relief HD | 1:50,000 | hillshade of the LiDAR HD terrain model, where LiDAR HD is available |
| Above-ground relief HD | 1:25,000 | hillshade of the LiDAR HD surface model: buildings, hedges and trees near the take-off point |

There is no limit when zooming in: beyond its last level of tiles, QGIS
enlarges the most detailed one.

The IGN data is under the Licence Ouverte 2.0 (Etalab); the Centipède data
under the Open Database License. The Géoplateforme needs no key; its object
service (WFS) allows 30 requests per second per address, which is why the
objects are limited to the extent of the map.

## UAS geographical zones of the SIA

The SIA publishes the UAS geographical zones **for free, every 28 days**
(AIRAC cycle), as a ZIP file in its shop: *Produits numériques en libre
disposition > Données zones géographiques UAS*. Each file is the reference
for 28 days; near a change of cycle, the current and the next ones are both
offered. The shop cannot be used by a program reliably, so the file is
downloaded by hand:

1. Click **SIA download page**, choose the dataset in force (its dates
   are shown), and download the ZIP file (free; the shop may ask you to
   validate a free order).
2. Click **Import the SIA dataset…** and choose the ZIP file (or the JSON
   file it contains).

Télépilote FR converts the zones (circles become polygons, one object per
volume) into your personal library (`sia` folder). The line above the
buttons shows the cycle imported and until when it is in force; it turns
into a warning once the cycle is over. If the project already shows the
zones, the layer switches to the new cycle when it is the one in force.

Limits of the dataset, as stated by the SIA: no activation times (only
"permanent" yes or no), no NOTAM nor AIP supplements; zones published
without lateral limits are drawn as circles. It is for geo-awareness only.

## Working offline

In the field there is often no network. Before leaving, prepare an
**offline area**: the online layers of the project are downloaded for it,
and the project can then use these copies without network. Add the layers
you need to the project first (the ticks of the page do not count), then
unfold **Offline** at the bottom of the page:

1. **Area**: the *Map view* (what the map shows), or the *FlyPath mission*
   shown in the project. A margin of 1 km is added around it.
2. **Name** the area (by default *Area* and the date).
3. Read the estimate (size of the area, number of layers, tiles, volume,
   duration) and click **Prepare the area**. The download runs in the
   background (progress in the QGIS task bar, where it can be cancelled);
   a message says when the area is ready and which layers, if any, could
   not be downloaded.
4. In the field, choose the area under **Prepared** and click **Use
   offline**: the layers of the project now read the local files. Save the
   project: it reopens offline. **Back online** points them to their
   services again.

What is downloaded:

| Layers | Kept for offline use |
| --- | --- |
| Image layers (maps, photographs, relief, regulation, protected areas, cadastral map) | their tiles from zoom 8 (a whole region) to zoom 16, zoom 17 for the Plan IGN and the cadastral map; aerial photographs up to zoom 18 (about 0.6 m per pixel) for an area of up to 10 km a side, zoom 17 beyond unless *Aerial photographs up to zoom 18* is ticked; only the zoom levels at which the layer is drawn |
| Objects (WFS) | the objects of the area |
| UAS zones of the SIA | already a local file: nothing to download |

Orders of magnitude, mostly the aerial photographs: about 30 MB for a
3 km square, 150 MB for a 7 km square, 700 MB for a 15 km square at
zoom 18. Above 250 MB you are asked to confirm, above 1 GB the download is
refused (limits of the [settings](settings.md#offline-areas)).

The areas are kept in the personal library, folder `offline`, one
sub-folder per area (an MBTiles file per image layer, a GeoPackage per
object layer, and `offline.json`). An area older than 28 days (one cycle
of the aeronautical information) is reported: **the regulatory layers may
have changed since**, prepare it again before an important flight. Layers
added to the project while it is offline come from their services.

## When a layer cannot be added

The message gives the reason given by the service. Usually the service did
not answer (no network, service down for maintenance): try again later. If
a layer keeps failing while the others work, its service may have renamed
it: please [report it](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/issues).
