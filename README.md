# Télépilote FR

QGIS 3 / QGIS 4 plugin to **prepare drone flights in France**.

- A **Télépilote FR panel**, placed next to the
  [FlyPath](https://plugins.qgis.org/plugins/FlyPath/) mission planner when
  it is installed (Télépilote FR also works without it).
- **Libraries**: a personal library in the QGIS profile and team libraries,
  folders shared with Nextcloud (found automatically in the Nextcloud
  folders, same name for the whole team), set up in a page of the QGIS
  options.
- The team's **drone inventory**: model, class, mass, serial number,
  operator number, AlphaTango registration and electronic signalling
  device, with reminders of the French rules, kept in these libraries.
- A **public interface** (`telepilote_fr.api`) for other plugins: libraries,
  drones, signals, and their own information shown on each drone.
- The **layers** useful to prepare a flight, added to the project in one
  click: UAS geographical zones of the SIA (imported from its ED-269 file),
  drone restrictions, ZICAD, aeronautical easements, protected areas,
  residential areas and sensitive sites, obstacles, Centipède RTK bases
  and their range, geodesy, cadastre and administrative boundaries,
  relief (LiDAR HD) and base maps; each with a link to the page of its
  source.
- **Downloads**: data of an area to keep and process: LiDAR HD models and
  point clouds, RGE ALTI at 1 m or 5 m, BD TOPO.
- **Offline areas**: the layers of the project downloaded for an area
  (drawn rectangle, map view or FlyPath mission), and the project switched
  to the local copies for the field.
- **Wind**: hourly forecast of the wind at 10, 80 and 120 m and of the
  gusts at the take-off point (Météo-France models via Open-Meteo; free
  service for non-commercial use only, API key for a professional use).
- Interface and documentation in English and French.

**Unofficial tool.** Télépilote FR shows official open data but grants no
authorisation: checking the regulations in force remains the remote
pilot's responsibility.

What may come next: [ROADMAP.md](ROADMAP.md).

## Documentation

<https://telepilote-fr.readthedocs.io/> (English),
<https://telepilote-fr.readthedocs.io/fr/> (French); sources in
[`help/`](help/index.en.md).

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for the layout, the development
setup, the tests and the release process, and [PUBLISH.md](PUBLISH.md) for
the publication chain.

- Main repository: <https://gitlab.huma-num.fr/sthery/telepilote_fr>
- Mirror: <https://github.com/sylsta/telepilote_fr>
- Changelog: [CHANGELOG.md](CHANGELOG.md)

## License

GNU General Public License v3.0 or later. See [LICENSE](LICENSE).
