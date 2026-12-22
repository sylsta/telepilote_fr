# Flight zones

The **Flight zones** tab keeps the sites where your team flies: a field, a
structure inspected, a training ground. A zone has an outline, take-off
points, a height limit and the category of the flights planned there. Each
zone is a small file of a [library](settings.md), like a drone card: in a
team library, everyone works on the same sites.

!!! note "Next step"
    A zone will keep the procedures it needs (requested, obtained) with
    their deadlines.

## Creating a zone

**New zone** offers four ways:

- **Draw on the map**: click the vertices of the outline; double click to
  finish (three vertices at least). Right click (or Backspace) removes the
  last vertex, Escape gives up.
- **From the FlyPath mission**: the survey area of the mission shown in
  FlyPath becomes the outline, and each of its take-off areas a take-off
  point (*Take-off 1*, *Take-off 2*…).
- **From the object selected**: the first object selected in the active
  layer: a polygon (a cadastral parcel, a public forest, a protected
  area…) becomes the outline, a point becomes a take-off point.
- **From a layer…**: choose a layer of the project (its polygons or
  points), the field giving the names of its objects (guessed: *nom*,
  *name*, *nom_site*…), then the object, by typing a part of its name.
  Its name is proposed as name of the zone. The objects are listed by
  name, 5 000 at most: for another one, select it on the map and use
  *From the object selected*.

A form then asks for its name and its library:

| Field | Notes |
| --- | --- |
| Name | how the zone is listed (made unique in its library) |
| Description | the field, the structure, the purpose of the site |
| Category | the category of the flights planned: A1, A2, A3, or the specific category |
| Height limit | above the ground; 120 m by default (the open category), less near an aerodrome or in some UAS zones; "none" leaves it empty |
| Notes | access, parking, people to warn… |
| Library | where the zone is written |

## The list

The zones of every library, by name, on two lines: the name, then the
area, the number of take-off points, the height limit, the category and
the mark of the last checks. *Point only* marks a zone without outline;
team zones show a small badge. Filter them by name, description or notes;
double click (or **Edit…**) to edit the form.

Under the list, the zone selected: its description, its area (ha) and the
length of its outline, its height limit, its category, its last checks,
and its flights and hours from the [flight log](flights.md).

## Outline and take-off points

- **Edit the outline**: the outline goes to a temporary layer, in editing
  mode, with QGIS's vertex tool: move, add or delete vertices, with
  snapping and undo. **Finish** saves the new outline, **Cancel** leaves
  the zone as it was.
- **Clear**: the zone keeps only its take-off points.
- **Add…** a take-off point: click it on the map, then name it.
- **Remove** the take-off point selected.

## On the map

The outlines and take-off points of all the zones are shown in the group
**Flight zones** of the project (layers *Outlines* and *Take-off points*),
labelled with their names; the zone selected has a thick outline. The
group is made once and then updated. **Zoom** moves the map to the zone.

## Using a zone

**Use** gives the zone selected to another tab:

- **As take-off point (Point tab)**: its first take-off point (the centre
  of its outline if it has none), for the checks and the wind;
- **As mission area (Mission tab)**: its polygon, for the checks, the
  offline areas and the data (a zone with an outline).

Other plugins may add their own entries after these two: with FlyPath
Plus, **As survey area (FlyPath)** gives the outline of the zone to
FlyPath.

The zone can also be chosen in these tabs (**Flight zone**). The checks of
a zone are kept with it: their result and their day are its *last
checks*, the zone is named on the PDF sheet, and **Log this flight…**
proposes it in the [flight log](flights.md), its name as place.

## Other actions

In the ⋯ menu:

- **Duplicate…**: a copy, without its procedures and checks, to adapt;
- **Copy to another library…**: the same zone in another library (your
  personal one to a team one, for instance);
- **Delete…**: after a confirmation; in a team library, the zone is
  deleted for everyone.

When two people change the same zone at the same time, the second one is
asked before overwriting the changes of the first; a synchronisation
conflict (Nextcloud) shows both files.
