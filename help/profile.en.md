# Mission profile

The **Profile** section of the [Mission](mission.md) tab draws, along the flight
path of the FlyPath mission, the ground, the buildings and trees, and the
drone, with the obstacles met on the way.

!!! warning "A help to prepare, not a guarantee"
    The figures come from data of a few metres of accuracy: the ground of
    the RGE ALTI, the surface models of the LiDAR HD (when downloaded), the
    obstacles of the BD TOPO (incomplete: a new line or a crane is not
    there). Look at the place before flying, and keep a safe margin.

## The tallest obstacle of the area

At the top of the section, **Find the tallest obstacle of the area** needs no
flight path: it looks at the whole area of the mission (flight zone, rectangle,
band around a line…), and 10 m around it, in the LiDAR HD **height model (MNH)**, to download first
in [Data to keep](download.md). It gives:

- the height of the tallest object (tree, building, pylon) above the ground
  **under it**, and "Show it on the map";
- the height advised **following the terrain**: that object plus 10 m;
- **without terrain following**, the height from each take-off point of the
  flight zone: the highest top of the area above the ground of the take-off,
  plus 10 m. In hilly places it can be much larger. It also needs the
  **surface model (MNS)**.

A warning, in red, tells of a height above the limit (120 m, flight zone or
drone restriction), of an aerodrome that also limits the altitude, or of a model
covering a part of the area only. Without terrain following, it also tells of a
drone too high above the **lowest ground** of the area (a valley below the
take-off); this needs the ground model (MNT). The way from the take-off to the
area is not looked at. The result
is in the PDF sheet of the checks. The area must fit in a rectangle of 25 km².

!!! warning "What the model does not see"
    Thin wires, cables or masts may be missing, as well as what was built or
    grew since the survey. Look at the place.

## Use

1. Plan the mission in FlyPath: its flight path and its waypoints are on
   the map.
2. In the Profile section, choose the **flight** (a mission split into
   several flights, one per battery, has one line per flight). The
   ⟳ button reads the mission of FlyPath again after a change.
3. Check the **height**: the height of the drone above the take-off point
   for the waypoints whose height FlyPath does not give (without terrain
   follow, FlyPath writes no height on its waypoints: all of them fly at
   the altitude set in FlyPath, read here by default).
4. Click **Compute the profile**. The requests run in the background (the
   progress is in the QGIS task bar).

[![The Profile section: the ground, the drone and the height limit along the flight path](img/screenshots/en/mission-profile-panel.png)](img/screenshots/en/mission-profile-panel.png)

## What is drawn

- **Ground** (brown): the altitude of the ground every 10 m along the path,
  from the elevation service of the Géoplateforme (RGE ALTI);
- **Buildings and trees** (green): the LiDAR HD surface model (MNS), when
  a download of [data](download.md) covers the path;
  otherwise it is said, and they are not taken into account;
- **Drone** (blue, waypoints as dots): the altitude of the take-off point
  (the ground at the first waypoint, from which FlyPath measures its
  heights) plus the height of the drone;
- **Obstacles** (red): the power lines crossed (dashed) and the point
  structures (pylons, antennas, wind turbines…) within 50 m of the path, as
  a bar of their height when the BD TOPO gives it;
- **The height limit above the ground** (orange, dashed), when the drone
  comes near it: the lowest of the 120 m of the open category, the height
  limit of the [flight zone](zones.md) chosen as mission area, and the
  lowest limit of the drone restrictions found by the
  [checks](verification.md) of the area. Near an aerodrome, the restriction
  map counts its height from the **reference altitude of the aerodrome**
  (written in its remark), not from the ground: the drone stays under that
  altitude, so the line follows it and leaves less height above a ground
  higher than the aerodrome (for example 60 m above an aerodrome at 300 m
  leave 25 m over a ground at 335 m). The heights without a reference
  altitude, such as the 50 m of a civil control zone, are counted from the
  ground.

Hover the chart to read the values at a point of the path.

## Summary

Under the chart: the length of the path and the altitude of the take-off
point, the lowest and highest heights of the drone above the ground, the
lowest clearance above the buildings and trees, and each obstacle with its
distance from the start; the height limit and where it comes from, and
near an aerodrome the altitude not to pass and the height it leaves along
the path. A warning, in red, says where the drone goes higher than the
limit (from where to where along the path, and how high, or how far over
the altitude of the aerodrome), when the ground or the surface is above
it (a path that goes into a slope: terrain follow off), when it passes less
than 10 m above buildings or trees, and when the surface model covers a part
of the path only; a line says what could not be read.

When the mission is planned again in FlyPath, or the height changes, a warning
asks to compute the profile again; until then, it is left out of the PDF sheet.

## In the flight zone

When the area of the Mission tab is a [flight zone](zones.md), the path
is compared with its outline:

- a warning, in red, for each part of the path out of the zone (from
  where to where, and how far out);
- otherwise a line says that the path stays inside the zone, and another
  one when it passes closer than 10 m to its edge, to keep a margin for
  the positioning and the wind.

## In the PDF sheet

The profile computed goes into the **PDF sheet** of the checks of the
Mission tab, after the checks: the chart, the warnings and the summary.

Nothing of FlyPath is changed: the mission is only read.
