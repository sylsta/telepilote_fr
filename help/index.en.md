# Télépilote FR

**Télépilote FR** is a QGIS 3 / QGIS 4 plugin to prepare drone flights in
France.

It adds a **Télépilote FR panel** to QGIS. When the
[FlyPath](https://plugins.qgis.org/plugins/FlyPath/) mission planner is
installed, the panel opens as a tab next to FlyPath's; Télépilote FR also
works without FlyPath.

Its **Drones** page holds the team's [drone inventory](drones.md): model,
class, mass, serial number, operator number, AlphaTango registration and
electronic signalling device, with reminders of the French rules.

Its data is kept in **libraries**: a personal library in your QGIS profile,
and team libraries, folders shared by your team (typically with
Nextcloud), which Télépilote FR finds in your Nextcloud folders. See
[Settings and libraries](settings.md).

Its **Layers** page adds to the project, in one click, the
[layers](layers.md) useful to prepare a flight: UAS geographical zones of
the SIA, drone restrictions, no aerial data capture zones (ZICAD),
protected areas, residential areas and sensitive
sites, obstacles of the BD TOPO, Centipède RTK bases and their range,
geodesy, cadastre and administrative boundaries, relief and base maps;
each layer links to the page of its source.

Its **Point** page is about the [take-off point](point.md), chosen once:
what the data say there (UAS zones, drone restrictions, ZICAD, protected
areas, distance to the residential areas, sites and obstacles around,
nearest Centipède base, times of the sun: [checks](verification.md)), and
the forecast of the wind, hour by hour, at 10, 80 and 120 m above the
ground ([wind](wind.md)).

Its **Zone** page is about the [area of the mission](zone.md), chosen
once: its layers downloaded and the project switched to the local copies,
to [work in the field without network](offline.md), and its data to keep
and process: LiDAR HD models and point clouds, RGE ALTI, BD TOPO
([data](download.md)).

!!! warning "Unofficial tool"
    Télépilote FR shows official open data but grants no authorisation.
    Checking the regulations in force, including the UAS geographical
    zones, remains the remote pilot's responsibility.

## Where to start

- [Installation](installation.md)
- [The panel](panel.md)
- [Drone inventory](drones.md)
- [Layers](layers.md)
- [Take-off point](point.md): [checks](verification.md), [wind](wind.md)
- [Mission area](zone.md): [offline](offline.md), [data](download.md)
- [Settings and libraries](settings.md)
- [Troubleshooting](troubleshooting.md)
