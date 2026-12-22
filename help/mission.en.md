# Mission area

The **Mission** tab gathers what concerns the area of the mission. The area is
chosen once, at the top of the tab, and used by its first three sections:

- **Offline**: the visible layers of the project for the area, to
  [work in the field without network](offline.md);
- **Data**: the [data of the area](download.md) to keep and process:
  LiDAR HD models and point clouds, RGE ALTI, BD TOPO;
- **Checks**: [what the data say](verification.md) over the area, and the
  procedures to plan, as for a take-off point;
- **Profile**: the [ground, the buildings and trees and the drone](profile.md)
  along the flight path of the FlyPath mission (it reads the mission
  itself, not the area).

## Choosing the area

- *Drawn rectangle* (the default: click **Draw** and drag it on the map
  around the flight area);
- *Map view*: the whole map window, often much larger than the flight
  area;
- *FlyPath mission*: the mission shown by FlyPath in the project;
- *Flight zone*: a [flight zone](zones.md) with an outline, chosen in a
  second list. The checks look at its **polygon** (the objects meeting
  it, the distances from its edge) and keep the zone, as for a take-off
  point of a zone; the Offline and Data sections take its bounding
  rectangle. Both are outlined: the polygon, and the rectangle.

While the tab is shown, the area is **outlined with a blue dashed line on
the map**. In the Offline section it is a layer of the project, **Offline
area (margin of 1 km)**: it includes the margin, is unticked like any other
and goes when the section is left (it is not taken offline and QGIS asks
nothing about it when closing). In the Data and Checks sections, a mere
outline of the area alone.

Each section keeps its own name, estimate, button and list: one prepares
offline areas, the other downloads data.
