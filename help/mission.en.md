# Mission

The **Mission** tab prepares a flight. The place, the day, the category, the
drone and the pilot are chosen once, at the top, and used by its four
sections:

- **Checks**: [what the data say](verification.md) at the place, the
  procedures to plan and the contacts;
- **Field**: the [offline layers](offline.md), to work without network, and
  the [data to keep](download.md): LiDAR HD models and point clouds, RGE
  ALTI, BD TOPO;
- **Profile**: the [ground, the buildings and trees and the drone](profile.md)
  along the flight path of the FlyPath mission (it reads the mission
  itself, not the place chosen);
- **Weather**: the [forecast](weather.md) hour by hour, and the maps.

Changing a choice asks nothing. **[Check everything](#check-everything)** asks
everything in one click; each section also keeps its own button.

As long as no drone or no remote pilot is registered, a line at the top of
the tab says so, with the button to add it ([First
steps](installation.md#first-steps)).

A flight prepared can be [saved](#saving-a-mission) as a **mission**, found
again later and shared with the team.

## Check everything

Below the choices, **Check everything** asks in one click:

- the [checks](verification.md) of the place;
- the [forecast](weather.md), if it reaches the day and if the one shown is more than
  an hour old, or of another place;
- the [profile](profile.md), if FlyPath shows a mission;
- [what crosses the third-party exclusion](zones.md#third-party-exclusion) of the
  flight zone, if it was not searched yet; the result is kept with the zone.

The offline layers and the data to keep are not in it: they take time and room, they
are yours to choose.

Below, a few words say where each part stands. A click opens it, and the tooltip
gives the details.

| Mark | Meaning |
| --- | --- |
| – | to do, to do again (the place, the day or the path changed), or pending |
| … | being asked |
| ✓ | done, nothing in particular to say |
| ⚠ | to read |

For the **checks**, the mark is the one of the worst result (⛔, ⚠, ?, 🛈 or ○). For a
mission opened again, they are the last ones, with their date and "to do again". The
**weather** gives the favoured hours of the day. The **procedures** and the
**exclusion** are there for a flight zone only.

!!! warning "A state, not an authorisation"
    None of these marks says that the flight is allowed: they say what was asked, and
    what is left to read.

## Saving a mission

At the top of the tab, the **Mission** list holds:

- **New mission**: nothing is saved, the tab works as it is; its day is
  today, the other choices are kept;
- the missions **to come** and not flown yet, the nearest first;
- those of the last 7 days without a flight in the log, marked
  **(to debrief)**;
- **All missions…**: a window with the past and flown ones too, a filter
  (*Past, no flight logged* among others), their place, the state of the checks and the
  number of flights.

**Save** keeps the place, the day, the category, the drone and the pilot. The
name window sums them up: check the place there. A line below the list then
says what is not saved. A new mission asks its name (proposed from the day, the
place — flight zone or FlyPath mission — and the drone, then kept up to date
until you change it), notes and, when there are
several, its [library](settings.md#libraries): in a team library, everyone
sees the mission. The button is greyed when there is nothing to save. If
the team library lacks the flight zone or the drone, Télépilote FR offers to copy
them there too, so that your colleagues find them: the tab then goes on with the
cards of the team, and your zone is unticked on the map in favour of its copy.
The card of the remote pilot is never copied, only the name is kept. Opening
another mission with changes not saved offers to keep them.

The **⋯** menu: **Name and notes…**, **Duplicate for another day** (the same
choices, and the same FlyPath plan if any, in a new mission; until it is saved,
opening another mission asks what to do with it), **Copy to another library…**, **Open the PDF sheet** (see below), **Delete…** (the flights stay in the log).

[![The All missions window, with its filter](img/screenshots/en/missions-list-window.png)](img/screenshots/en/missions-list-window.png)

### More room for the sections

The arrow at the left of the list folds the choices (place, day, category, drone,
pilot): one line sums them up. **Check everything** and the state of each part stay
in sight, and the checks, the profile or the weather below take the height of the panel. Click the
arrow or this line to change something.

What needs a look stays in sight, in orange: changes not saved, a certificate or
a paper out of date, a procedure late or to ask soon, what crosses the third-party
exclusion. Your choice is kept for the missions opened next; a **new mission**
always shows its choices, as they are to be made.

### The files kept with a mission

When you save the [PDF sheet](verification.md#pdf-sheet) of the checks, wherever
you save it, a copy is also put in the library, next to the mission: your
colleagues, and your other computers, have it too. **Open the PDF sheet**, in the
**⋯** menu, opens it, and a line below the list says which day it is from. Other
plugins may keep their own files there (FlyPath Plus: the DJI KMZ of the path).

These files follow the mission: renamed with it (its name changes with the day or
the drone), copied to another library with it, deleted with it. **Duplicate for
another day** takes those of the plugins, not the sheet. The sheet is removed
when the place of the mission changes; making the checks again without saving a
new sheet keeps the old one. A PDF sheet may hold names and contacts: in a team
library, the whole team reads it.

!!! note "The checks are to be made again"
    A mission only keeps the worst result of its last checks, their date and
    their PDF sheet, not the rest of their details: the data change. After opening it,
    **Check** again before the flight. Changing the place of a mission
    removes this result.

- A *map view* or a *FlyPath mission* is kept as the rectangle of the
  moment, with where it comes from and, for FlyPath, its name (not the flight
  path). On opening, *FlyPath mission* is chosen again if FlyPath shows the
  same one; otherwise the rectangle is taken, its origin written beside it.
- If the place chosen no longer gives anything (FlyPath no longer shows the
  mission), the saved place is kept, never erased.
- A mission saved without a place opens without a place.
- Opening another mission clears the [profile](profile.md) computed.
- A flight zone or a drone that is not in your libraries (those of the
  personal library of a colleague) is said: the place is then the one kept
  with the mission.
- **Debrief 🙂** links the flight to the mission open. Back from the field,
  open the mission and click it: the flight is filled in with its day, place,
  drone, pilot and the result kept, without making the checks again. A mission
  with a flight logged leaves the list; it stays in **All missions…**.

### The procedures of the flight zone

The [procedures](zones.md#procedures-and-deadlines) stay in the flight zone,
because one authorisation often covers several outings. When the place is a
flight zone, [its state](#check-everything) says how many are not finished (hover for
all of them); a click opens them in the Flight zones tab. The one that cannot wait,
late or to ask soon, is also written below the choices, with its deadline counted
from the **day** of the tab.

### With other plugins

Other plugins may add a button below the choices. With FlyPath Plus, **Prepare
in FlyPath** gives FlyPath the place (area, line or point), the drone, the name
of the mission and the [terrain model](download.md) downloaded; its arrow sets
the take-off point and keeps the plan in the mission. A new mission saved that way is offered the name typed in FlyPath.
Without such a plugin, nothing is shown.

## Choosing the place

- *Drawn rectangle* (the default: click **Draw** and drag it on the map
  around the flight area);
- *Map view*: the whole map window, often much larger than the flight
  area;
- *FlyPath mission*: the mission shown by FlyPath in the project; its name
  (*Mission Name*, in the panel of FlyPath) is written beside it;
- *Flight zone*: a [flight zone](zones.md) with an outline, chosen in a
  second list;
- *Line*: a road, a river, a hedge… (see [below](#a-line));
- *Point*: a take-off point (see [below](#a-take-off-point)).

Each section takes what it needs from the place:

| Place | Checks | Field | Weather |
| --- | --- | --- | --- |
| Rectangle, view, FlyPath mission | the rectangle | the rectangle | its centre |
| Flight zone | its polygon | its bounding rectangle | its first take-off point, else the centre of its outline |
| Line | the band around the line | its bounding rectangle | the centre of its bounding rectangle |
| Point | the point | a square around the point | the point |

When the place is a flight zone, or a take-off point of a zone, the checks
keep the zone: it is written on the PDF sheet, proposed with the flight
logged, and their result becomes the last checks of the zone.

The name of the flight zone, or of the FlyPath mission, also fills the **Name** of
the [offline layers](offline.md) and of the [data to keep](download.md); a name you
have typed is kept.

While the tab is shown, the place is **outlined with a blue dashed line on
the map** (the polygon and the rectangle for a flight zone). For the offline
layers, it is a layer of the project, **Offline area (margin of 1 km)**: it
includes the margin, is unticked like any other and goes when the page is
left (it is not taken offline and QGIS asks nothing about it when closing).

### A line

For a flight along a structure or a river (a *corridor*):

- **Draw**: click the vertices on the map, double-click to finish;
- **Selected objects**: those you selected in a line layer, for instance the
  sections of a road of the BD TOPO. They are joined end to end; if they do not
  follow each other, the plugin says so.

The **half width** (20 m by default) is the distance covered on each side: the
checks look at this band. The line and its width are kept with the mission. An
older version of Télépilote FR opens the mission without its place, and does
not erase it.

### A take-off point

- **Map centre** (the default, until a point is chosen);
- **Pick on map**: click the take-off point on the map;
- **FlyPath mission**: the centre of the mission shown by FlyPath;
- **Address…** (next to the point): [an address, a place name or
  coordinates](panel.md#go-to-a-place);
- **Flight zone** (next to the point): a take-off point of a
  [flight zone](zones.md), chosen in a menu (one entry per zone, a
  sub-menu for a zone of several take-off points; the centre of its
  outline for a zone without one). Any other point leaves the zone.

The point is marked with an orange circle on the map. In the **Field**
section, **Around the point** gives the distance taken on each side (500 m by
default, from 50 m to 5 km).

## The day, the category, the drone and the pilot

| Field | What it is for |
| --- | --- |
| **Day** | times of the sun, cycle of the UAS zones of the SIA, certificates and papers valid that day, PDF sheet, flight logged |
| **Category** | certificate the pilot needs, PDF sheet, flight logged |
| **Drone** | [procedures to plan](verification.md#procedures-to-plan) (its class, its card), papers up to date, PDF sheet, flight logged |
| **Pilot** | certificates, PDF sheet, flight logged |

- The **category** follows the class of the drone until you choose it. *Not
  said* lets it follow the drone again.
- A **flight zone** chosen as the place gives its planned category and the
  next day of its [flights planned](zones.md#procedures-and-deadlines); you
  can change them afterwards.
- Changing the **day** after a check works out the sun and the UAS zones
  again at once (from the file imported), without a new request. The other
  results stay those of the time given at the bottom.
- The **pilot** is chosen among [those of the team](pilots.md), or typed.
- **<New drone\>** and **<New pilot\>**, at the end of the lists, open the
  form of a new [drone](drones.md) or [pilot](pilots.md). Once saved, it is
  chosen for the mission; if you cancel, the previous choice stays.

Below, an orange line says what is missing that day: certificate of the pilot
missing or out of date for the category, insurance, registration or
maintenance of the drone past. Nothing is shown when there is nothing to say,
which is not an authorisation: only the papers typed in the **Team** tab are
looked at.

The drone, the pilot and the category chosen are remembered from one session
to the next. The day is today again, and the place is to be chosen, or found
again by opening a mission.
