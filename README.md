# Télépilote FR

[![QGIS.org](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fplugins.qgis.org%2Fplugins%2FTelepilot_FR%2Fjson&query=%24.latest_version&label=QGIS.org&color=4c1&logo=qgis&logoColor=white)](https://plugins.qgis.org/plugins/Telepilot_FR/)
[![Downloads](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fplugins.qgis.org%2Fplugins%2FTelepilot_FR%2Fjson&query=%24.downloads&label=Downloads&color=4c1)](https://plugins.qgis.org/plugins/Telepilot_FR/#plugin-versions)
[![QGIS minimum version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fplugins.qgis.org%2Fplugins%2FTelepilot_FR%2Fjson&query=%24.versions%5B0%5D.qgis_min&label=QGIS&prefix=%E2%89%A5%20&color=589632)](https://plugins.qgis.org/plugins/Telepilot_FR/#plugin-versions)
[![QGIS 3 and 4](https://img.shields.io/badge/QGIS-3%20%7C%204-589632?logo=qgis&logoColor=white)](https://qgis.org/)
[![Status: experimental](https://img.shields.io/badge/status-experimental-orange)](https://plugins.qgis.org/plugins/Telepilot_FR/)
![Platforms](https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)](LICENSE)
[![CI](https://img.shields.io/gitlab/pipeline-status/sthery%2Ftelepilote_fr?gitlab_url=https%3A%2F%2Fgitlab.huma-num.fr&branch=main&logo=gitlab&label=CI)](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/pipelines?ref=main)
[![Online services](https://img.shields.io/github/actions/workflow/status/sylsta/telepilote_fr/services.yml?branch=main&label=online%20services&logo=github)](https://github.com/sylsta/telepilote_fr/actions/workflows/services.yml)
[![Documentation](https://img.shields.io/readthedocs/telepilote-fr?label=docs&logo=readthedocs&logoColor=white)](https://telepilote-fr.readthedocs.io/)
[![Last commit](https://img.shields.io/github/last-commit/sylsta/telepilote_fr/main)](https://github.com/sylsta/telepilote_fr/commits/main)

<!-- The first three badges read the plugin page of plugins.qgis.org: they
show an error until the first version is approved there. "Online services"
is the weekly check of the online layers (.github/workflows/services.yml,
see PUBLISH.md); "status: experimental" goes with experimental=True in
metadata.txt and is removed with it. -->

QGIS 3 / QGIS 4 plugin to **prepare drone flights in France**.

- A **Télépilote FR panel**, placed next to the
  [FlyPath](https://plugins.qgis.org/plugins/FlyPath/) mission planner when
  it is installed, whose mission it reads (Télépilote FR also works
  without it).
- The **layers** useful to prepare a flight, added to the project in one
  click: UAS geographical zones of the SIA (imported from its ED-269 file),
  drone restrictions, ZICAD, protected areas, residential areas and
  activity areas (one check box per category), obstacles, Centipède RTK
  bases and their range, geodesy, cadastre, public forests and
  administrative boundaries, relief (LiDAR HD) and base maps; each with a
  link to the page of its source.
- **Flight zones**: the sites where the team flies, drawn on the map,
  taken from the FlyPath mission or from an object selected, with their
  outline (edited with QGIS's vertex tool), take-off points, height limit
  and planned category, shown on the map with their flights from the log;
  the procedures each zone needs, with by when to ask them from the days
  planned for its flights; the perimeter free of uninvolved persons
  around it (A2, A3, STS-01, STS-02, authorisation), drawn on the map with
  the roads and buildings that cross it.
- **Mission**: a flight to prepare: its place (drawn rectangle, map view,
  FlyPath mission, flight zone, line for a corridor, or take-off point), day,
  category, drone and pilot, chosen once, with the certificates and papers out
  of date that day, saved in the libraries and shared with the team, noted in
  the flight log on the return and **flown again** another day; for:
  - **checks**: what the data say there, check by check (UAS zones,
    restrictions, ZICAD, protected areas, public forests, residential
    areas, sites and obstacles, Centipède base, sun), never an
    authorisation; the **procedures to plan** (ZICAD, national park, ONF,
    night, agglomeration, A1/A2/A3 by class of the drone, orders of the
    prefect, AlphaTango…), each with its official link and the day it was
    read; the **contacts** of the town hall, gendarmerie and police
    (Annuaire de l'administration); a **PDF sheet**;
  - **weather**: hourly forecast of the wind at 10, 80 and 120 m, gusts,
    temperature and rain, and **wind arrows** around the point (Météo-France
    models via Open-Meteo; free service for non-commercial use only, API key
    for a professional use); with a free Météo-France key, **AROME maps**
    straight from Météo-France: wind on every cell, **temperature,
    precipitation and visibility**;
  - the **profile** of the FlyPath mission: ground (RGE ALTI), buildings
    and trees (LiDAR HD), drone, obstacles and the 120 m limit;
  - the **field**: the layers of the project downloaded and the project
    switched to the local copies; **data** to keep and process: LiDAR HD
    models and point clouds, RGE ALTI at 1 m or 5 m, BD TOPO.
- **Libraries**: a personal library in the QGIS profile and team
  libraries, folders shared with Nextcloud (found automatically in the
  Nextcloud folders, same name for the whole team), set up in a page of
  the QGIS options; they hold:
  - the team's **drone inventory**: model, class, mass, serial number,
    operator number, AlphaTango registration and electronic signalling
    device, with reminders of the French rules;
  - the **flight log**: flights with their drone, pilot, place, category
    and the result of the checks, totals by drone, CSV export, map;
  - the **flight zones**: sites used again and again (outline, take-off
    points, height limit, procedures);
  - the **remote pilots** and their certificates, with their ends of validity;
  - the **missions** prepared.
- A **public interface** (`Telepilot_FR.api`) for other plugins:
  libraries, drones, flights, flight zones, terrain models, signals, their own
  information shown on each drone, and their own actions and data in the
  missions.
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

[![Interface languages](https://img.shields.io/badge/interface-English%20%7C%20Fran%C3%A7ais-informational)](Telepilot_FR/resources/i18n/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://pre-commit.com/)

See [CONTRIBUTING.md](CONTRIBUTING.md) for the layout, the development
setup and the tests, [PUBLISHING.md](PUBLISHING.md) for the checklist of a
new version, and [PUBLISH.md](PUBLISH.md) for the publication chain.

- Main repository: <https://gitlab.huma-num.fr/sthery/telepilote_fr>
- Mirror: <https://github.com/sylsta/telepilote_fr>
- Changelog: [CHANGELOG.md](CHANGELOG.md)

## License

GNU General Public License v3.0 or later. See [LICENSE](LICENSE).
