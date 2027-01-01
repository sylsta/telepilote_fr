# Télépilote FR

**Télépilote FR** is a QGIS 3 / QGIS 4 plugin to prepare drone flights in
France: the data of the site, what they say, the procedures to plan, the
weather, the field without network, the drones and the flights of the team.

It adds a **Télépilote FR panel** to QGIS. When the
[FlyPath](https://plugins.qgis.org/plugins/FlyPath/) mission planner is
installed, the panel opens as a tab next to FlyPath's and reads its
mission (take-off point, area, waypoints); Télépilote FR also works
without FlyPath.

[Plugin](https://plugins.qgis.org/plugins/user/sylther/) for QGIS 3/4, mainly
developed by [Sylvain Théry](https://www.linkedin.com/in/sylvain-th%C3%A9ry/) -
CNRS - [UMR 5281 ART-Dev](https://art-dev.cnrs.fr/).

!!! warning "Unofficial tool"
    Télépilote FR shows official open data but grants no authorisation.
    "Nothing found" never means that a flight is allowed: checking the
    regulations in force, including the UAS geographical zones, and the
    decision to fly remain the remote pilot's responsibility.

[![QGIS with the Télépilote FR panel: a mission on a flight zone, and the result of its checks](img/screenshots/en/mission-checks.png)](img/screenshots/en/mission-checks.png)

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
is edited with QGIS's vertex tool. A zone is then used as the
place of the Mission tab (its take-off point, its polygon), its checks are kept with
it with the procedures they found, by when to ask each one follows from
the days planned for its flights, the perimeter free of uninvolved
persons around it is drawn for a category, a drone and a height (with the
roads and buildings that cross it), and the flights logged there point at
it.

**Mission**: a [flight to prepare](mission.md): its place (drawn rectangle,
map view, FlyPath mission, flight zone, line or take-off point), its day, its
category, its drone and its pilot, with what is out of date that day,
saved as a mission if needed, for four sections:

- **Checks**: [what the data say](verification.md) at the place (UAS zones,
  restrictions, ZICAD, protected areas, public forests, distances to
  residential areas, sites and obstacles, nearest Centipède base, times of
  the sun), the **procedures to plan** with their official links, the
  **contacts** of the town hall, gendarmerie and police, a **PDF sheet**,
  and the flight noted in the log;
- **Weather**: the [forecast](weather.md) hour by hour (wind at 10, 80 and
  120 m, temperature, rain), **wind arrows** around the point and, with a
  Météo-France key, the **AROME maps**;
- **Profile**: the [ground, the buildings and trees and the
  drone](profile.md) along the flight path of the FlyPath mission, with
  the obstacles and the 120 m limit;
- **Field**: the layers downloaded, and the project switched to the local
  copies, to [work without network](offline.md); the [data to keep and
  process](download.md): LiDAR HD models and point clouds, RGE ALTI, BD
  TOPO.

**Team**: three sections, under a line listing what expires soon:

- **Pilots**: the [remote pilots](pilots.md) of the team and their
  certificates (OPEN A1/A3, OPEN A2, CATS…) with their ends of validity,
  checked when a flight is logged, as the papers of the drones
  (insurance, registration, maintenance);
- **Drones**: the team's [drone inventory](drones.md): model, class,
  mass, serial number, operator number, AlphaTango registration and
  electronic signalling device, with reminders of the French rules and
  the flights and hours of each drone;
- **Flight log**: the [flights](flights.md) of the team, with their drone,
  pilot, place, category and the result of the checks; CSV export and map.

The data of the team (drones, flights, flight zones, missions, pilots) are kept in
**libraries**: a personal library in your QGIS profile, and team
libraries, folders shared by your team (typically with Nextcloud). See
[Settings and libraries](settings.md).

## Where to start

- [Installation](installation.md)
- [The panel](panel.md)
- [Layers](layers.md)
- [Flight zones](zones.md)
- [Mission](mission.md): [checks](verification.md), [weather](weather.md),
  [profile](profile.md), [offline](offline.md), [data](download.md)
- [Drone inventory](drones.md), [flight log](flights.md),
  [remote pilots](pilots.md)
- [Settings and libraries](settings.md)
- [Troubleshooting](troubleshooting.md)
