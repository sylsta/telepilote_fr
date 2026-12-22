# Télépilote FR

**Télépilote FR** is a QGIS 3 / QGIS 4 plugin to prepare drone flights in
France: the data of the site, what they say, the procedures to plan, the
weather, the field without network, the drones and the flights of the team.

It adds a **Télépilote FR panel** to QGIS. When the
[FlyPath](https://plugins.qgis.org/plugins/FlyPath/) mission planner is
installed, the panel opens as a tab next to FlyPath's and reads its
mission (take-off point, area, waypoints); Télépilote FR also works
without FlyPath.

!!! warning "Unofficial tool"
    Télépilote FR shows official open data but grants no authorisation.
    "Nothing found" never means that a flight is allowed: checking the
    regulations in force, including the UAS geographical zones, and the
    decision to fly remain the remote pilot's responsibility.

## The panel, tab by tab

**Layers**: the [layers](layers.md) useful to prepare a flight, added to
the project in one click: UAS geographical zones of the SIA (imported from
their official file), drone restrictions, no aerial data capture zones
(ZICAD), protected areas, residential areas and activity areas, obstacles
of the BD TOPO, Centipède RTK bases and their range, geodesy, cadastre,
public forests and administrative boundaries, relief and base maps; each
layer links to the page of its source.

**Flight zones**: the [sites where the team flies](zones.md), kept in the
libraries: drawn on the map, taken from the FlyPath mission or from an
object selected (a parcel, a forest…), with their outline, take-off
points, height limit and planned category, shown on the map; the outline
is edited with QGIS's vertex tool. A zone is then used by the Point and
Mission tabs (its take-off point, its polygon), its checks are kept with
it with the procedures they found, by when to ask each one follows from
the days planned for its flights, the perimeter free of uninvolved
persons around it is drawn for a category, a drone and a height (with the
roads and buildings that cross it), and the flights logged there point at
it.

**Point**: the [take-off point](point.md), chosen once (map centre, a
point picked, the FlyPath mission or a flight zone), for two sections:

- **Checks**: [what the data say](verification.md) there for a day (UAS
  zones, restrictions, ZICAD, protected areas, public forests, distances
  to residential areas, sites and obstacles, nearest Centipède base, times
  of the sun), the **procedures to plan** with their official links, the
  **contacts** of the town hall, gendarmerie and police, a **PDF sheet**,
  and the flight noted in the log;
- **Weather**: the [forecast](weather.md) hour by hour (wind at 10, 80 and
  120 m, temperature, rain), **wind arrows** around the point and, with a
  Météo-France key, the **AROME maps**.

**Mission**: the [area of the mission](mission.md), chosen once (drawn
rectangle, map view, FlyPath mission or the polygon of a flight zone),
for four sections:

- **Offline**: its layers downloaded, and the project switched to the
  local copies, to [work in the field without network](offline.md);
- **Data**: its [data to keep and process](download.md): LiDAR HD models
  and point clouds, RGE ALTI, BD TOPO;
- **Checks**: the same [checks](verification.md) over the whole area;
- **Profile**: the [ground, the buildings and trees and the
  drone](profile.md) along the flight path of the FlyPath mission, with
  the obstacles and the 120 m limit.

**Drones**: three sections, under a line listing what expires soon:

- **Inventory**: the team's [drone inventory](drones.md): model, class,
  mass, serial number, operator number, AlphaTango registration and
  electronic signalling device, with reminders of the French rules and
  the flights and hours of each drone;
- **Flight log**: the [flights](flights.md) of the team, with their drone,
  pilot, place, category and the result of the checks; CSV export and map;
- **Pilots**: the [remote pilots](pilots.md) of the team and their
  certificates (OPEN A1/A3, OPEN A2, CATS…) with their ends of validity,
  checked when a flight is logged, as the papers of the drones
  (insurance, registration, maintenance).

The data of the team (drones, flights, flight zones, pilots) are kept in
**libraries**: a personal library in your QGIS profile, and team
libraries, folders shared by your team (typically with Nextcloud). See
[Settings and libraries](settings.md).

## Where to start

- [Installation](installation.md)
- [The panel](panel.md)
- [Layers](layers.md)
- [Flight zones](zones.md)
- [Take-off point](point.md): [checks](verification.md), [weather](weather.md)
- [Mission area](mission.md): [offline](offline.md), [data](download.md),
  [profile](profile.md)
- [Drone inventory](drones.md), [flight log](flights.md),
  [remote pilots](pilots.md)
- [Settings and libraries](settings.md)
- [Troubleshooting](troubleshooting.md)
