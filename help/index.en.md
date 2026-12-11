# Télépilote FR

**Télépilote FR** is a QGIS 3 / QGIS 4 plugin to prepare drone flights in
France.

It adds a **Télépilote FR panel** to QGIS. When the
[FlyPath](https://plugins.qgis.org/plugins/FlyPath/) mission planner is
installed, the panel opens as a tab next to FlyPath's; Télépilote FR also
works without FlyPath.

Its data is kept in **libraries**: a personal library in your QGIS profile,
and team libraries, folders shared by your team (typically with
Nextcloud), which Télépilote FR finds in your Nextcloud folders. See
[Settings and libraries](settings.md).

## What is coming

Version 0.1.0 lays the foundations. The next versions add:

- the team's **drone inventory**: model, class, serial number,
  registration, operator and AlphaTango numbers, kept in these libraries;
- the **layers** useful to prepare a flight, added to the project in one
  click: UAS geographical zones and restrictions, IGN base maps and
  elevation, geodetic marks and levelling benchmarks, Centipède RTK bases,
  cadastre.

!!! warning "Unofficial tool"
    Télépilote FR shows official open data but grants no authorisation.
    Checking the regulations in force, including the UAS geographical
    zones, remains the remote pilot's responsibility.

## Where to start

- [Installation](installation.md)
- [The panel](panel.md)
- [Settings and libraries](settings.md)
- [Troubleshooting](troubleshooting.md)
