# Weather

The **Weather** section of the [Mission](mission.md) tab is a table, hour by hour,
and maps around the point. There is **one hour for everything**: the one selected
in the table is the one of the maps.

| | Source | What it gives |
| --- | --- | --- |
| **The table** | Open-Meteo (no key) | at the take-off point: wind at 10, 80 and 120 m, gusts, direction, temperature, rain |
| **The maps** | Open-Meteo (no key) | wind arrows around the point |
| | Météo-France, AROME model (free key) | wind, temperature, precipitation, visibility |

The weather is the one of a point, written at the top of the section: the
point chosen as the place, the first take-off point of the flight zone, or
the centre of the area.

All the weather layers are in a **Weather** group of the layer tree, below
the flight zones: one click hides them all. You can move it or rename it, the next
layers still go there. The layers of a project saved before this group stay
where they are.

## The table (Open-Meteo)

!!! warning "Free Open-Meteo service: non-commercial use only"
    The forecasts come from the Météo-France models (AROME, ARPEGE beyond
    two days) through [Open-Meteo](https://open-meteo.com). Its free
    service needs no key, but is for **non-commercial use only**, with
    fair-use limits (see its [terms](https://open-meteo.com/en/terms)).
    For a professional use (paid missions, a company), take an Open-Meteo
    subscription and enter its API key in the
    [settings](settings.md#weather): the tab then uses the server
    of the subscriptions, and the warning disappears.

!!! note "A forecast, not a measurement"
    The values are those of a model cell of 1.5 to 2.5 km (about 10 km after two
    days), at a given hour. The wind on site, below a ridge, near a hedge or between buildings, can
    be quite different: **the anemometer on site prevails**, and the limit
    is the one of the drone's manual.

### Ask for the forecast

1. Choose the [place](mission.md#choosing-the-place) at the top of the tab.
2. Click **Refresh**. One request is sent to Open-Meteo: never on its own,
   nor when the map moves.

The table gives four days, today included, from the current hour, in the local
time of the point; the hours of the night are greyed. It opens on the **day of the
mission**, and a line above it gives the hours the forecast favours that day:

- by day, from sunrise to sunset;
- without rain nor snow;
- with the wind at 10, 80 and 120 m and the gusts up to the indicative limit.

This line reads the forecast, it does not say that a flight is possible: the
[checks](verification.md), the manual of the drone and the anemometer on site
prevail. After two days, the forecast comes from a coarser model (ARPEGE, cells of
about 10 km): refresh it the day before, then in the morning. A day farther than
four days has no forecast yet: the line says from which day to look again.

| Column | Meaning |
| --- | --- |
| Hour | day of the month and hour |
| 10 m, 80 m, 120 m | mean wind at that height above the ground, in km/h (120 m: the usual maximum height of a drone flight) |
| Gusts | gusts at 10 m, in km/h |
| Dir. | where the wind comes from at 10 m (SW: from the south-west); the arrow shows where it goes; hover for the direction at 120 m |
| °C | temperature at 2 m |
| Rain | rain and snow fallen in the hour before, in mm |

Winds above the indicative limit (36 km/h, that is 10 m/s, by default,
set in the [settings](settings.md#weather)) are in bold on an
orange background. Below the table: when the forecast was received and the
altitude of the model cell, with a warning when the forecast is the one of
another place (farther than 10 km).

[![The Weather section: the table hour by hour](img/screenshots/en/mission-weather-panel.png)](img/screenshots/en/mission-weather-panel.png)

## The maps

Below the table, one row: **Map**, the height for the wind, and **Show**.

1. Select an **hour** in the table.
2. Choose the **Map**: *Wind – Open-Meteo*, or one of AROME.
3. Click **Show**. If the table is empty, or shows the forecast of another place,
   it is filled first: the map needs its hours.

Then select another hour, or another height: the map follows. The choice of the map
is kept for the next time.

### Wind of Open-Meteo

One request asks the forecast of a grid of 5 × 5 points, 1 km apart, around the
point (more apart, up to 5 km, to cover a large FlyPath mission around it), at 10,
80 or 120 m (120 m by default).

The arrows are put in a layer of the **Weather** group, *Wind – day hour – height*,
in memory: it is gone when the project is closed. Each arrow points to
where the wind goes, is longer for a stronger wind, and is coloured by the
indicative limit of the settings: green up to 75 % of it, orange up to it,
red above (at 10 m, the gusts count). Its label gives the speed in km/h,
and the gusts at 10 m.

Selecting another hour or another height updates the layer at once,
without a new request; **Show** asks the grid again (for a new point,
or a fresher forecast).

!!! note "Model cells"
    Each arrow is the forecast of the model cell (1.5 to 2.5 km) holding
    its point: neighbouring arrows may be the same cell, and the effects
    of the relief or of the obstacles finer than a cell are not in them.
    The map shows the general flow around the site, not the wind at the
    edge of a wood or behind a building.

[![The wind arrows on the map, coloured after the limit of the settings](img/screenshots/en/mission-weather.png)](img/screenshots/en/mission-weather.png)

## AROME from Météo-France

The maps whose name ends with *AROME* show the AROME model itself, asked to
Météo-France. They need a free key; without one, the row offers **Add a key…**,
which opens the settings. The map asked for replaces on screen the coloured map
shown before it, which stays in the project, unticked.

For the wind:

* one arrow per cell of the model (0.01°, about 1 km), 4 km around the
  point, or more to cover a large FlyPath mission around it (beyond 200
  arrows, one cell out of two or more is drawn);
* the heights of the model, **10, 20, 50 or 100 m** (100 m by default);
* the layer of the arrows is the one of Open-Meteo: it shows those
  asked last, and its name ends with *AROME*.

The maps shown **follow the place and the day of the mission**: choose another point
(on the map, by an [address](panel.md#go-to-a-place)…) or another flight zone, and
they are asked again there. Not when the place is the *Map view*: click **Show**
then. *Centre the map* moves the map, not the place of the mission: the status line says
so when the map asked is out of sight.

Each hour and each height is asked when you choose it, for the layers shown (2 requests for the wind, 3 at 10 m with the gusts; those
already received are kept). The status line gives the run of the model (a new
one every 3 hours, available a few hours later, up to 51 hours: the last
days of the table have no AROME map).

The data are under the
[Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/),
free for any use, professional included.

To get a key:

1. create an account on
   [portail-api.meteofrance.fr](https://portail-api.meteofrance.fr);
2. subscribe to the **AROME model** API (free);
3. generate a key of the *API Key* kind and paste it in the settings (group
   **Weather**, *AROME maps*, **API key**). A key has an end of validity:
   generate another when it is refused.

The model covers metropolitan France and its neighbours: overseas, the
**Show** is greyed for these maps, and the wind of Open-Meteo stays
available.

## Temperature, precipitation and visibility

These three maps are coloured grids of the AROME model (cells of about
1 km), added to the project over **30 km** around the point (more for a
large FlyPath mission), below the wind arrows.

| Map | What it shows | Colours |
| --- | --- | --- |
| Temperature | at 2 m, at the hour selected | from blue to red, between the lowest and the highest of the map |
| Precipitation | total of the hour ending at the hour selected (rain and snow, mm) | very pale green up to 0.1 mm, then light blue to red, up to the highest of the map |
| Visibility | the lowest of that same hour | red up to 1 km, orange, yellow, grey up to 10 km, very pale green above |

The legend of the temperature and the precipitation is **computed for each
map**, from its real values: one colour does not mean the same value from one
map or hour to another, read the legend. The one of the visibility is fixed.

A precipitation or visibility layer **all in pale green** is therefore good
news. The
status line gives the numbers: the value at the point and the extremes on the
map (the model caps the visibility around 20 km). The opacity of the layer
(60 %) is set in its properties, and yours is kept.

The map **shown** follows the hour of the table, with the wind arrows; those unticked
keep the hour written in their name until you choose them again. Each map is one
request per hour (those already received are kept).

The grids are GeoTIFF files in the `weather` folder of the personal library:
a saved project finds them again. They are removed after 30 days, a forecast
of that age being of no use.

!!! note "One forecast per cell"
    Rain and fog are often very local: a dry or clear cell is no guarantee.
    Look at the sky, and at the rain radar on the day of the flight.

## Without network

The last forecast received is kept (personal library, folder `wind`) and
shown again, with its age: past hours are left out, and a forecast older
than 3 hours is flagged "Old forecast: refresh it before flying". It is
never shown as a fresh one.

## Data and licence

Forecasts: Météo-France models, served by Open-Meteo.com under the
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) licence; the
AROME maps with a key: Météo-France, Licence Ouverte 2.0. The sources are credited below the
maps. The section can be turned off in the settings: it then sends no
request at all.
