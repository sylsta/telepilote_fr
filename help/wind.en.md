# Wind

The **Wind** tab shows, hour by hour for the next two days, the forecast
of the wind at the take-off point: its speed at **10 m, 80 m and 120 m**
above the ground (120 m: the usual maximum height of a drone flight), the
**gusts** at 10 m and the **direction**.

!!! warning "Free Open-Meteo service: non-commercial use only"
    The forecasts come from the Météo-France models (AROME, ARPEGE beyond
    two days) through [Open-Meteo](https://open-meteo.com). Its free
    service needs no key, but is for **non-commercial use only**, with
    fair-use limits (see its [terms](https://open-meteo.com/en/terms)).
    For a professional use (paid missions, a company), take an Open-Meteo
    subscription and enter its API key in the
    [settings](settings.md#wind-open-meteo): the tab then uses the server
    of the subscriptions, and the warning disappears.

!!! note "A forecast, not a measurement"
    The values are those of a model cell of 1.5 to 2.5 km, at a given hour.
    The wind on site, below a ridge, near a hedge or between buildings, can
    be quite different: **the anemometer on site prevails**, and the limit
    is the one of the drone's manual.

## Using it

1. Choose the point: **Map centre** (the default), **Pick on map** (click
   the take-off point), or **FlyPath mission** (the centre of the mission
   shown by FlyPath). The point is marked in orange on the map while the
   tab is shown.
2. Click **Refresh**. One request is sent to Open-Meteo: never on its own,
   nor when the map moves.

The table gives, from the current hour, in km/h and in the local time of
the point:

| Column | Meaning |
| --- | --- |
| Hour | day of the month and hour |
| 10 m, 80 m, 120 m | mean wind at that height above the ground |
| Gusts | gusts at 10 m |
| Direction | where the wind comes from at 10 m (SW: from the south-west); the arrow shows where it goes; hover for the direction at 120 m |

Values above the indicative limit (36 km/h, that is 10 m/s, by default,
set in the [settings](settings.md#wind-open-meteo)) are in bold on an
orange background. Below the table: when the forecast was received and the
altitude of the model cell.

## Without network

The last forecast received is kept (personal library, folder `wind`) and
shown again, with its age: past hours are left out, and a forecast older
than 3 hours is flagged "Old forecast: refresh it before flying". It is
never shown as a fresh one.

## Data and licence

Forecasts: Météo-France models, served by Open-Meteo.com under the
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) licence; the tab
credits them. The tab can be turned off in the settings: it then sends no
request at all.
