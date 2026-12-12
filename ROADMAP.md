# Roadmap

What may come next in Télépilote FR. Nothing here is promised, and no date
is given: the order may change with the needs of the users. Suggestions
are welcome on the [issue tracker](https://github.com/sylsta/telepilote_fr/issues).

Done features are listed in the [changelog](CHANGELOG.md), not here.

<!-- --8<-- [start:roadmap] -->

## In progress

- **First public release (0.1.0)** on the QGIS plugin repository, as an
  experimental plugin.

## Planned

- **Zone check**: for a take-off point or the extent of a flight, the UAS
  geographical zones and drone restrictions that apply, with their maximum
  heights and the authorisations they require, in one list.
- **Wind at the take-off point**: the forecast hour by hour of the wind at
  10 m, 80 m and 120 m above the ground, of its direction and of the gusts,
  for a point of the map or a FlyPath mission (Météo-France models through
  [Open-Meteo](https://open-meteo.com), CC BY 4.0). On by default, with a
  clear warning: the free Open-Meteo service is for non-commercial use
  only; a professional use needs an Open-Meteo API key, to enter in the
  settings. Shown as what it is: a forecast for a grid cell, not a
  measurement on site.
- **Wind map of an area**: wind forecast grids of the Météo-France AROME
  model (1.3 km) on the map, with a free Météo-France API key.

## Ideas

- **Team offline areas**: prepare an area once and share it with the team
  through a team library.

<!-- --8<-- [end:roadmap] -->
