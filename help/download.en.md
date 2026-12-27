# Data of the area

The **Data to keep** page of the **Field** section of the
[Mission](mission.md) tab gets source data of the
area to keep and to process for your own work, in your personal library.
(The UAS geographical zones of the SIA are imported in the
[Layers](layers.md#uas-geographical-zones-of-the-sia) tab.) It complements
the **Offline layers** page, which takes map layers into the field.

[![The Field section, page Data to keep](img/screenshots/en/mission-field-data-panel.png)](img/screenshots/en/mission-field-data-panel.png)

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

1. Choose the **area** at the top of the [Mission](mission.md) tab: a rectangle
   drawn on the map (**Draw**), the map view, or the FlyPath mission. It
   is outlined on the map, without margin, while the section is shown.
2. Give it a **name** (filled in with the one of the flight zone or of the FlyPath
   mission) and tick the **models** you want.
3. The estimate gives the number of tiles of the grid and the volume at
   most (16 MB per tile and per LiDAR HD model, 4 MB for the RGE ALTI).
   It is compared with the limits of the [settings](settings.md): above
   the first you are asked, above the second the download is refused.
4. Click **Download**. The tiles are downloaded in the background, one at
   a time; **Cancel the download** removes what was already downloaded.

The tiles of each model are assembled into a virtual raster (`.vrt`), one
layer per model (the point clouds: one layer per tile). When *Add to the
project when done* is ticked, they go in the *Downloaded models* group, [at
the bottom of the project](layers.md#where-the-layers-go-in-the-project),
**ticked** (they cover the base maps: untick them to see these again), and
the layers of the BD TOPO with the data of their theme. If the map shows
another place, it goes to the data. The tiles not
published yet are reported.

The downloads are listed under the frame, newest first, and kept in your
personal library (`downloads` folder): **Add to project** (which also ticks
again the layers already in the project), **Open folder**, **Delete**.

The tile index is the layer `IGNF_LIDAR-HD_METADONNEE:metadata` of the
Géoplateforme; the RGE ALTI is asked tile by tile from its raster WMS
(`ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES`, raw altitudes). The data is
under the Licence Ouverte 2.0 (Etalab).

The point clouds are written to the disk as they arrive; they are
downloaded with Python's own HTTP client, which uses the proxy of the
environment, not the one of the QGIS settings. A file received in part only
(connection cut) is not kept.

The number of files not received is told at the end, with the reasons in the
messages log: download again under the same name to complete them.

## Completing a download

When the name is that of a download already listed, and the two areas
overlap, that download is **completed** instead of being made again: only the
files that it lacks are asked (one more model ticked, the tiles of a larger
area, the tiles that failed or have been published since). The estimate says
so and counts those only; when nothing is missing, the **Download** button is
greyed. The layers of the project follow the new files, and cancelling leaves
the download as it was.

The BD TOPO is a single file for the whole area: it is asked again only when
the area goes beyond the one it covers (or one of its layers had failed). The
same name for another place, without overlap, makes a download of its own.
