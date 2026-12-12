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

## Coming next

Elevation and LiDAR HD data for an area (terrain, surface and height
models, point clouds, RGE ALTI) will be added to this tab: see the
[roadmap](roadmap.md).
