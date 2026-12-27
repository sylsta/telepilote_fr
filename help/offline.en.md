# Working offline

In the field there is often no network. Before leaving, prepare an
**offline area**: the online layers of the project are downloaded for it,
and the project can then use these copies without network. Add the layers
you need to the project first, from the **Layers** tab, then open the
**Field** section of the [Mission](mission.md) tab, page **Offline layers**. The **visible** layers of the project are taken (those
ticked in the layer tree, so [one base
map](layers.md#where-the-layers-go-in-the-project) by default; the ticks of the Layers tab do not count):
untick the ones you do not need in the field, the estimate follows.

The top of the page tells whether the project uses the online services or
an offline area (with a warning if the area is old), with **Back online**.

[![The Field section, page Offline layers](img/screenshots/en/mission-field-offline-panel.png)](img/screenshots/en/mission-field-offline-panel.png)

## Preparing an area

In **Prepare an area**:

1. **Area**: chosen at the top of the [Mission](mission.md) tab (drawn
   rectangle, map view, FlyPath mission, flight zone, or square around a
   point). A margin of 1 km is added
   around it. While the page is shown, the area, margin included, is
   **outlined with a blue dashed line on the map** (layer *Offline area*,
   which can be unticked): what is outlined is what is
   downloaded.
2. **Name** the area (filled in with the name of the flight zone or of the FlyPath
   mission; for another place, by default *Area* and the date).
3. Read the estimate (size of the area, number of layers, tiles, volume,
   duration; hover it for the detail per layer, heaviest first) and click **Prepare the area**. The download runs in the
   background: a progress bar and **Cancel the download** replace the
   button (it can also be cancelled from the QGIS task bar; a cancelled
   download leaves no file behind);
   a message says when the area is ready and which layers, if any, could
   not be downloaded.

## Using an area

**Prepared areas** lists the areas, newest first, with their date, number
of layers, size on disk, *in use* for the one the project uses, and how
old they are when they are older than 28 days (in the warning colour).

- **Use offline** (or a double click): the layers of the project now read
  the files of the area. Save the project: it reopens offline. Layers of
  the project that are not in the area stay online (a message lists them).
- **Back online** (top of the section) points them to their services again.
- **Delete** removes the files of an area, after confirmation. The area
  the project uses cannot be deleted: go back online first.
- **Open folder** shows its files.

## What is downloaded

| Layers | Kept for offline use |
| --- | --- |
| Image layers (maps, photographs, relief, regulation, cadastral map, public geodetic data) | their tiles (a WMS layer, such as the public geodetic data, is asked tile by tile in the same grid) from zoom 8 (a whole region) to zoom 16, zoom 17 for the Plan IGN and the cadastral map (16 for an area of more than 10 km a side); aerial photographs up to zoom 18 (about 0.6 m per pixel) for an area of up to 10 km a side, zoom 17 beyond unless *Aerial photographs up to zoom 18* is ticked; only the zoom levels at which the layer is drawn |
| Objects (WFS, including the protected areas) | the objects of the area |
| UAS zones of the SIA | already a local file: nothing to download |
| OpenStreetMap | never: its tile usage policy forbids bulk downloading; it stays online. For a base map in the field, add and tick the Plan IGN (or the aerial photographs) before preparing the area |

Orders of magnitude, mostly the aerial photographs: about 30 MB for a
3 km square, 150 MB for a 7 km square, 700 MB for a 15 km square at
zoom 18. Above 250 MB you are asked to confirm, above 1 GB the download is
refused (limits of the [settings](settings.md#offline-areas)).

An image layer that lacks more than 5% of its tiles is told at the end (under
that, in the messages log only): the sea and the edge of the data have none,
but a network cut leaves holes too. Look at it before you leave. When more
than half are missing, the layer is not kept.

The areas are kept in the personal library, folder `offline`, one
sub-folder per area (an MBTiles file per image layer, a GeoPackage per
object layer, and `offline.json`). An area older than 28 days (one cycle
of the aeronautical information) is reported: **the regulatory layers may
have changed since**, prepare it again before an important flight. Layers
added to the project while it is offline come from their services.
