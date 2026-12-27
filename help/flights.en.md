# Flight log

The **Flight log** section of the **Team** tab keeps the flights of the
team: when, how long, with which drone, by whom, where, in which category,
for what, and what the checks said before. Each flight is a small file of
a [library](settings.md), like a drone card: in a team library, everyone
sees the same log.

!!! note "A log for the team"
    Télépilote FR keeps this log to follow the activity of the drones and
    of the pilots. It does not present it as a regulatory record: what an
    operator must keep depends on its category and its authorisations.

[![The Flight log section of the Team tab](img/screenshots/en/team-flights-panel.png)](img/screenshots/en/team-flights-panel.png)

## Adding a flight

- **New flight…**: an empty form, at the current time, with your name as
  pilot.
- **Debrief 🙂**, after the checks of the [Mission](mission.md)
  tab: the form filled in from them: the day of the
  flight, the point (or the area), the flight zone checked, if any, with
  its name as place (else the first commune found), the drone, the pilot
  and the category chosen, the
  worst result of the checks and the PDF sheet if you saved one.
- **Duplicate…** (⋯ menu): the same drone, place and pilot, starting now.

| Field | Notes |
| --- | --- |
| Start | day and time of the take-off, in the time of the place |
| Duration | in minutes; "unknown" leaves it empty |
| Drone | a drone of the inventory; its name is kept with the flight, even if its card is deleted later |
| Pilot | your name by default (settings) |
| Flight zone | a [flight zone](zones.md): chosen, it gives its name as place, its category and its take-off point when none is set; its name is kept with the flight, even if the zone is deleted later |
| Place | commune or name of the site; the take-off point, when the flight comes from the checks, is shown below |
| Category | A1, A2, A3, or the specific category (standard scenario, PDRA, authorisation); proposed from the class of the drone |
| Purpose | leisure, pictures, inspection, mapping, training, other |
| Batteries | number of batteries (or of rotations) |
| Plan flown | only when a plugin keeps plans in the mission, such as FlyPath Plus: the one that was flown; proposed when there is only one |
| Checks | the worst result of the checks made before the flight, and when |
| PDF sheet | the sheet of the checks, if saved |
| Notes | remarks, incidents |
| Library | where the flight is written: the library of its drone by default |

Under the form, a warning in orange says when the pilot holds no valid
certificate for the category on the day of the flight (in STS, the CATS
and the practical training of the scenario of the drone), is not in the
[Pilots](pilots.md) section, or when a paper of the drone is out of date
then. It never prevents saving the flight.

## Flying it again

**Fly it again…** (⋯ menu) prepares the same flight for another day, in the
[Mission](mission.md) tab. It helps to follow a site over time:

- the flight comes from a mission: it is taken up in a new mission, with its
  place, drone, pilot and, with FlyPath Plus, the **FlyPath plan** kept;
- otherwise the place, drone, pilot and category of the flight are taken.

The day is today: change it, run **Check** again, then save. What is no longer
in your libraries is said.

## The list

The flights of every library, newest first, on two lines: date and place,
then drone, pilot, duration, category and the mark of the checks. Filter
them by drone and by pilot; the line below gives the number of flights
shown and their hours. Double click (or **Edit…**) to edit a flight.

In the **Drones** section, each drone shows its number of flights and
its hours; deleting a drone with flights warns that they keep its name.

## Export and map

In the ⋯ menu:

- **Export as CSV…**: the flights shown, newest first, in a file a
  spreadsheet opens (semicolons, accents kept);
- **Show the flights on the map**: their take-off points in a layer of the
  project, *Flight log*, labelled with their date.

The *Flight log* layer reads a read-only GeoPackage file,
`telepilote_flight_log.gpkg`, kept like the one of the
[flight zones](zones.md#the-file-of-the-layers) (folder of the plugin, or
next to the project): it stays when QGIS is closed. It then follows the
list, filters included: a flight added or changed, also by a colleague,
appears in it, and a project that is opened shows the flights of the list.
