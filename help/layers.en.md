# Layers

The **Layers** page of the panel adds to the project, in one click, the
layers useful to prepare a flight in France: regulation, protected areas,
base maps, relief, obstacles, RTK and geodesy, cadastre.

!!! warning "For geo-awareness only"
    These layers show official open data as published, and grant no
    authorisation. The aeronautical information (AIP, AIP supplements,
    NOTAM) and the orders in force prevail; checking them remains the remote
    pilot's responsibility.

[![The Layers tab, with the themes Regulation and Protected areas unfolded](img/screenshots/en/layers-panel.png)](img/screenshots/en/layers-panel.png)

## Adding layers

1. Tick the layers you want (hover a layer to see its source, licence and
   the scale from which it is drawn). The ticks are remembered.
2. Click **Add to project**.

The info icon at the right of a layer opens the page of its source (the
producer's page of the dataset) in your web browser. Once added, each layer
also has this icon at the right of its name in the QGIS layer tree, and the
page is in its properties (*Metadata*, *Links*). The *About* window (**?**) lists all
the sources. The hillshade and the contour lines have none: their producer
has no page of its own for them.

The page lists the themes **folded**: the arrow unfolds a theme, and the
number beside its name, "(2/6)", tells how many of its layers are ticked.

**Filter…**, above the list, finds a layer: type one or several words of its name,
its theme or its description, in any order, with or without accents. The themes
then unfold. A layer out of sight keeps its tick: **Select all** and **Select
none** only act on the layers shown.

### Where the layers go in the project

In the layer tree of QGIS, what is higher hides what is lower. The place of a
layer therefore depends on what it is, not on when you add it:

```text
FlyPath                        FlyPath puts it back on top itself
Télépilote FR – Flight         what you prepare
    Flight zones
    Offline area, Flight log
    Weather                      wind arrows, then AROME maps
Télépilote FR – Data           what you read, by theme
    Regulation, Protected areas, Obstacles and buildings…
… your own layers …
Télépilote FR – Background     what covers the whole map
    Downloaded models
    Relief
    Base maps
```

- **One base map is shown at a time**, the last one asked for, and one AROME
  map: on top of each other, they hide each other. To see several: right-click
  the group, *Mutually Exclusive Group*.
- The themes of *Data* come folded; the downloaded models come ticked.
- If the bottom of your project already holds online base maps, the
  *Background* group goes just above them.
- A group is created with its first layer. You can rename it or move it, even
  into another group: it is still used for the layers added later.

**Tidy up**, to the right of *Add to project*, puts the layers of Télépilote
FR back in this order: useful for a project made with an earlier version, or
after moving things around. Your own layers do not move, and the names, the
styles and the ticks are kept. Nothing is tidied up until you ask for it.

When the project is **empty**, it is first set to the French projection
RGF93 v1 / Lambert-93 (EPSG:2154) and the map to metropolitan France, and
only then are the layers added: the services are asked for France straight
away, not for the whole world. A project that already has layers keeps its
projection and its view.

The hillshades are added **without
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
are the usual set for a flight: UAS geographical zones, ZICAD, drone
restrictions (objects), national parks, national nature reserves, Natura
2000 bird areas, power lines, point structures, Centipède RTK bases (with
their range) and their position control, public geodetic data (map), cadastral
parcels (objects), hillshade and OpenStreetMap. They come first in their
theme on the page, except in *RTK and geodesy*, where the RGP stations
come right after the two Centipède layers.

The objects (WFS) are only requested for the extent of the map (except
the RGP stations and the base network marks, downloaded at once), and the
heaviest are only drawn from a given scale (for instance buildings from
1:10,000): zoom in if a layer stays empty.

### From the menu

*Plugins > Télépilote FR > Layers* gives the same layers, by theme, without
opening the panel:

[![The Layers menu, and the layers of a theme](img/screenshots/en/menu-layers-alone.png)](img/screenshots/en/menu-layers-alone.png)

- A tick says that the layer **is in the project**. Ticking adds the layer at
  once, in its place; unticking removes it. These ticks are not those of the
  tab, which prepare a selection.
- The menu stays open to tick several of them (on macOS, the one of the menu
  bar closes at each click).
- A layer removed can be put back **as it was**, with its style, by the button
  *Put it back* of the message, for 15 seconds.
- As long as no dataset of the SIA is imported, ticking the UAS geographical
  zones asks for the file to import.

At the end of the menu: *Add the default layers*, *Import the UAS zones of the
SIA…* (to do again at each cycle) and *Tidy up the layers*.

## The catalogue

### Regulation

| Layer | Source | Notes |
| --- | --- | --- |
| UAS geographical zones (SIA) | SIA (DGAC), file to import, see below | official zones in the European ED-269 format, with restriction (prohibited, authorisation required, conditional), reasons, message and vertical limits in metres above the ground (AGL) or the sea (AMSL); one object per volume |
| Drone restrictions (map) | DGAC – IGN, Géoplateforme (WMTS) | the map of the restrictions for the open category and model aircraft shown on the Géoportail |
| Drone restrictions (objects) | DGAC – IGN, Géoplateforme (WFS) | the same restrictions as objects: the attribute `limite` gives the maximum height as text ("Vol interdit", "Hauteur maximale de vol de 30 m"…), `remarque` the context; drawn from 1:250,000 |
| No aerial data capture zones (ZICAD) | SGDSN – IGN, Géoplateforme (WFS, objects asked in Lambert-93) | zones where photos, video or other data may not be captured from an aircraft without a derogation, **even where flying is allowed**; in purple, with the decree of each zone in the attributes; drawn from 1:5,000,000 |

### Protected areas (PatriNat, Géoplateforme, WFS)

Protected natural areas often have their own rules for drones: flying
forbidden or subject to an authorisation, ban on disturbing the wildlife,
minimum height. These layers show **where** such rules may apply; the
rules themselves are in the decree or order of each area (see its page on
the INPN or the site of its manager). They are objects, one colour per
kind, half-transparent, with the name of each site as label: click a site
with *Identify Features* for its attributes, among which `url_fiche`, its
page on the INPN. The national parks show their core (solid outline) and
their area of adhesion (dashed outline, where the charter of the park
applies rather than the rules of the core); their integral reserves are in
their own layer. The national nature reserves, the Natura 2000 bird areas,
the regional nature reserves, the biotope protection orders, the hunting
and wildlife reserves and the regional nature parks are drawn from
1:1,000,000, so that the whole of France is not downloaded; the other
protected areas at every scale.

| Layer | Why it matters for a remote pilot |
| --- | --- |
| National parks (ticked by default), core and area of adhesion | in the core of a park, flying is often forbidden or subject to an authorisation of the park |
| National nature reserves (ticked by default) | own rules of each reserve, often restrictive (overflight, disturbance) |
| Integral reserves of national parks | the strictest protection, inside the core of the parks |
| Regional nature reserves, nature reserves of Corsica | own rules of each reserve |
| Biotope protection orders | prefectoral orders which may forbid overflight or disturbance |
| National hunting and wildlife reserves | disturbance of the wildlife |
| Natura 2000 – bird areas (SPA) (ticked by default) | disturbance of the birds; an impact assessment may be required |
| Regional nature parks | for information: the charter of the park may set local rules |

The data are produced by PatriNat (OFB, MNHN) for the INPN, open data
whose source must be cited, and served by the WFS of the IGN Géoplateforme
(feature types `patrinat_pn2:pn`, `patrinat_rnn:rnn`, `patrinat_zps:zps`,
`patrinat_ripn:ripn`, `patrinat_rnr:rnr`, `patrinat_rnc:pnm`,
`patrinat_apb:apb`, `patrinat_rncfs:rncfs`, `patrinat_pnr:pnr`). The
INPN's own map service is not used: it was out of service in December
2026.

### Population and sensitive sites (BD TOPO, Géoplateforme, WFS)

| Layer | Drawn from | Notes |
| --- | --- | --- |
| Residential areas | 1:250,000 | towns, villages and hamlets in light brown: the open category keeps its distances from them (150 m in A3) |
| Activity or interest areas | 1:100,000 | hospitals, prisons, military sites, schools, industrial sites…, their kind (`nature`) as label; one colour per category of the BD TOPO, each with its check box in the legend of the layer: administrative or military, health, science and education, sport, culture and leisure, industry and trade, religious, water management. Untick the categories of no use for your flights (sport grounds, water works…) to hide them: the [checks](verification.md) still look at all of them |

None of them is ticked by default.

### Obstacles and buildings (BD TOPO, Géoplateforme, WFS)

| Layer | Drawn from |
| --- | --- |
| Power lines | 1:50,000 |
| Point structures (antennas, pylons, wind turbines…) | 1:25,000 |
| Linear structures (walls, dams, ski lifts…) | 1:25,000 |
| Buildings, with their height | 1:10,000 |
| Aerodromes | 1:1,000,000 |
| Aerodrome runways | 1:1,000,000 |

### RTK and geodesy

| Layer | Source | Notes |
| --- | --- | --- |
| Centipède RTK bases | Centipède RTK (WFS) | base stations of the collaborative Centipède network, with their mount point on the caster `caster.centipede.fr:2101`, and a circle around each base, of the range set in the [settings](settings.md) (50 km by default, as the "Buffer 50km" of the Centipède map); the 2,000 or so bases are downloaded at once (one GeoJSON of about 1 MB); the circles are computed by QGIS when drawing: a new range is drawn at once; they are drawn from 1:3,000,000 by default (settings), and their *Range* entry in the legend of the layer, unfolded when the layer is added, hides or shows them; offline, the bases up to the range around the area are kept; licence ODbL |
| Centipède RTK bases: position control | Centipède RTK (WFS, "Antenna Position control") | gap between the position declared for each base and the position it broadcasts: a base far from its declared position gives a wrong RTK fix; licence ODbL |
| Permanent GNSS stations (RGP) | IGN, Géoplateforme (WFS) | the 512 stations (metropolitan France and overseas) are downloaded at once, whatever the extent of the map: the service declares their geometry as generic, which QGIS's WFS reader may take for a table without geometry |
| Public geodetic data (map) | IGN, Géoplateforme (vector WMS, layer `GEODESIE_DATA`) | the public geodetic data drawn as an image by the service, at every scale; to click on a mark and read its attributes, use the layers below; taken offline as tiles, like the other image layers |
| Geodetic marks (detail network, base network) | IGN, Géoplateforme (WFS) | marks of known coordinates; detail network drawn from 1:100,000; the base network (about 3,000 marks) is downloaded at once, like the RGP stations; the detail network is read by the WFS reader of GDAL (the service declares a generic geometry, which QGIS's own WFS reader sometimes took for a table) |
| Levelling benchmarks (NGF) | IGN, Géoplateforme (WFS) | marks of precisely known altitude; drawn from 1:50,000; read by the WFS reader of GDAL, as the detail network |

Each kind of point has its own symbol: small blue triangles for the
detail network, larger purple triangles with a white dot for the base
network, brown diamonds for the levelling benchmarks and red stars for
the RGP stations. The Centipède bases are drawn as on the Centipède map: a
circle coloured by the state of the base (green: active, yellow: being
checked, red: off, black: fault reported), with its mount point as label
up to 1:5,000,000. The range circles are very light, green around the
active bases and ochre with an orange outline around the bases off; in the
legend they are a small circle. The position control
is drawn as on the Centipède control
map: a circle coloured by the horizontal gap (green below 1 cm,
yellow up to 10 cm, orange up to 1 m, red beyond), with the mount point to
the right (up to 1:2,500,000), the horizontal gap in red above and the
height gap in blue below (up to 1:6,000,000), in metres.

### Cadastre and administrative boundaries (Parcellaire Express, Admin Express, Géoplateforme)

| Layer | Notes |
| --- | --- |
| Cadastral parcels (map) | tiles; drawn from 1:25,000 (unreadable below) |
| Cadastral parcels (objects) | parcels with their section and number; drawn from 1:5,000, labelled with their number (field `numero`) |
| Public forests | the forests of the State (domaniales, solid dark green outline) and the other public forests managed by the ONF (communal, departmental…, dashed outline), with their name; WFS of the ONF on the Géoplateforme, Licence Ouverte 2.0; drawn from 1:250,000: aerial pictures for broadcast or commercial use need the agreement of the ONF there (see the [checks](verification.md)) |
| Regions | Admin Express (WFS, Lambert-93), latest edition; boundaries as thick violet grey lines, name inside; every scale |
| Departments | the same, thinner lines; every scale |
| Intermunicipalities (EPCI) | the same, dashed lines; drawn from 1:1,000,000 |
| Municipalities | the same, thin lines; drawn from 1:250,000 |
| Agricultural parcel register | the parcels declared for the CAP (RPG), latest edition, light green, with their crop in the attributes: whom to ask before taking off from a field; WFS, Lambert-93; drawn from 1:25,000 |

None of the administrative boundaries is ticked by default. They are drawn
without fill, so that they can be stacked over the map; click a boundary
to read its codes (INSEE, SIREN) and, for the municipalities, the
population.

### Relief and base maps (IGN, Géoplateforme, WMTS; OpenStreetMap)

| Layer | Drawn from | Notes |
| --- | --- | --- |
| OpenStreetMap | every scale | the default base map (the only one ticked by default: base maps hide each other); © OpenStreetMap contributors, data under the ODbL; never taken offline, its [tile usage policy](https://operations.osmfoundation.org/policies/tiles/) forbidding bulk downloading |
| Plan IGN | every scale | general base map |
| Aerial photographs | every scale | latest orthophotos (BD ORTHO) |
| CORINE Land Cover - 2018 | every scale | land cover in 2018 (artificial, agricultural, forest and natural areas, wetlands, water); not ticked by default; its legend (the classes) is folded, unfold it with the arrow |
| Hillshade | 1:5,000,000 | computed from the IGN's terrain model (no tiles beyond) |
| Contour lines (map) | 1:100,000 | unreadable at smaller scales |
| Contour lines (objects) | 1:25,000 by default, set in the [settings](settings.md) | the same lines as objects (WFS, asked in Lambert-93, for the extent of the map), thin brown lines with their altitude written along them; to read the altitude of a line by clicking on it |
| Terrain relief HD | 1:50,000 | hillshade of the LiDAR HD terrain model, where LiDAR HD is available |
| Above-ground relief HD | 1:25,000 | hillshade of the LiDAR HD surface model: buildings, hedges and trees near the take-off point |
| Height model from LiDAR HD (CHM) | 1:25,000 | hillshade of the LiDAR HD height model (surface minus terrain): only what stands above the ground, buildings, hedges and trees, whatever the slope; raster WMS of the Géoplateforme, asked in Lambert-93; taken offline as tiles |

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
downloaded by hand, then imported under the list of layers:

1. Click the globe button next to **Import…**: the download page of the
   SIA opens. Choose the dataset in force (its dates are shown), and
   download the ZIP file (free; the shop may ask you to validate a free
   order).
2. Click **Import…** and choose the ZIP file (or the JSON file it
   contains).

Télépilote FR converts the zones (circles become polygons, one object per
volume) into your personal library (`sia` folder). The line under the list
of layers shows the cycle imported and until when it is in force; it turns
into a warning once the cycle is over. If the project already shows the
zones, the layer switches to the new cycle when it is the one in force. The
[checks](verification.md) of the Mission tab read the same file.

Limits of the dataset, as stated by the SIA: no activation times (only
"permanent" yes or no), no NOTAM nor AIP supplements; zones published
without lateral limits are drawn as circles. It is for geo-awareness only.

## Working offline

To use the layers in the field without network, prepare an area in the
**Field** section of the Mission tab: see [Working offline](offline.md).

## When a layer cannot be added

The message gives the reason given by the service. Usually the service did
not answer (no network, service down for maintenance): try again later. If
a layer keeps failing while the others work, its service may have renamed
it: please [report it](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/issues).
