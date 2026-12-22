# Roadmap

What may come next in Télépilote FR. Nothing here is promised, and no date
is given: the order may change with the needs of the users. Suggestions
are welcome on the [issue tracker](https://github.com/sylsta/telepilote_fr/issues).

Done features are listed in the [changelog](CHANGELOG.md), not here.

<!-- --8<-- [start:roadmap] -->

## In progress

- **Feedback on the first versions** (experimental): fixes, and checks of
  every layer and service against the real data, with remote pilots.
- **Flight zones**: sites used again and again, kept in the libraries
  (the core is done): a **Zones** tab to draw them (outline, take-off
  points, height limit) or take them from a FlyPath mission or a layer;
  the Point and Mission tabs working on the zone chosen; the procedures of
  each zone followed (to do, requested, obtained) with their deadlines
  from the day of the flight; the flights of the log linked to their
  zone.
- **FlyPath bridge** (through FlyPath Plus): a flight zone sent to
  FlyPath as its survey area, and a FlyPath mission brought back as a
  zone.

## Planned

- **Profile in the PDF sheet**: the chart of the profile of the mission
  added to the sheet of the checks.
- **Wind map from AROME**: the grids of the Météo-France AROME model
  (1.3 km) on the map, with a free Météo-France API key, next to the
  Open-Meteo arrows.
- **Aeronautical and radio easements** (T5, T7, PT2): the layer comes
  back as soon as the Géoportail de l'urbanisme publishes them; in
  December 2026 its service holds none, and an empty layer would suggest
  that there is no easement.

## Ideas

- **Team offline areas**: prepare an area once and share it with the team
  through a team library.
- **Pilots and deadlines**: certificates, training, insurance of the
  remote pilots of the team, with a reminder of their expiry dates.
- **Flight logs of the drones**: flights imported from the logs of the
  aircraft (time, duration, path) into the flight log.

<!-- --8<-- [end:roadmap] -->
