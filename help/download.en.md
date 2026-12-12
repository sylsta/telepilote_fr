# Download

The **Download** tab gets source data to keep and to process for your own
work, in your personal library. It complements the **Offline** tab, which
takes map layers into the field.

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
volume) into your personal library (`sia` folder). The line at the top
of the frame shows the cycle imported and until when it is in force; it turns
into a warning once the cycle is over. If the project already shows the
zones, the layer switches to the new cycle when it is the one in force.

Limits of the dataset, as stated by the SIA: no activation times (only
"permanent" yes or no), no NOTAM nor AIP supplements; zones published
without lateral limits are drawn as circles. It is for geo-awareness only.

The same line, under the list of layers of the **Layers** tab, shows the
cycle in force while you choose the layers.

## Elevation models: LiDAR HD and RGE ALTI

The IGN publishes the models of the LiDAR HD programme at 0.5 m, in tiles
of 1 × 1 km in Lambert-93: **terrain** (MNT, the ground only), **surface**
(MNS, with buildings and trees) and **height** (MNH, surface minus
terrain). They are published progressively: some areas have no tiles yet,
and the zones where aerial data capture is forbidden (ZICAD) have no
values. The **RGE ALTI 1 m** is the terrain model of the whole of France
(no longer updated since 2024): for the areas without LiDAR HD, about 4 MB
per km². **RGE ALTI 5 m** is the same model resampled at 5 m by the
service (close to, but not, the official RGE ALTI 5 m product), about
0.16 MB per km², for large areas. The **point cloud** (classified LiDAR
HD points, COPC LAZ) weighs 500 MB to 2 GB per km²: it is counted 1 GB a
tile in the estimate, for small areas only. **BD TOPO** writes the BD TOPO
layers of the catalogue for the area (buildings, power lines, point and
linear structures, aerodromes and runways, residential and activity
areas) into one GeoPackage, added to the project with their styles
(counted 2 MB per km²).

1. Choose the **area**: a rectangle drawn on the map (**Draw**), the map
   view, or the FlyPath mission. It is outlined on the map while the tab
   is shown.
2. Give it a **name** and tick the **models** you want.
3. The estimate gives the number of tiles of the grid and the volume at
   most (16 MB per tile and per LiDAR HD model, 4 MB for the RGE ALTI).
   It is compared with the limits of the [settings](settings.md): above
   the first you are asked, above the second the download is refused.
4. Click **Download**. The tiles are downloaded in the background, one at
   a time; **Cancel the download** removes what was already downloaded.

The tiles of each model are assembled into a virtual raster (`.vrt`), one
layer per model (the point clouds: one layer per tile), added to the project in a *Télépilote FR – elevation
models* group when *Add to the project when done* is ticked. The tiles not
published yet are reported.

The downloads are listed under the frame, newest first, and kept in your
personal library (`downloads` folder): **Add to project**, **Open
folder**, **Delete**.

The tile index is the layer `IGNF_LIDAR-HD_METADONNEE:metadata` of the
Géoplateforme; the RGE ALTI is asked tile by tile from its raster WMS
(`ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES`, raw altitudes). The data is
under the Licence Ouverte 2.0 (Etalab).

The point clouds are written to the disk as they arrive; they are
downloaded with Python's own HTTP client, which uses the proxy of the
environment, not the one of the QGIS settings.
