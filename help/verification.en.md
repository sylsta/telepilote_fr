# Verification

The **Checks** section of the [Point](point.md) tab says what the data say at a take-off point, check
by check: the UAS geographical zones of the SIA, the drone restrictions of
the open category, the ZICAD, the protected areas, the distance to the
residential areas, the activity or interest areas and the obstacles
around, the nearest Centipède RTK base, and the times of the sun.

!!! warning "Nothing found is not an authorisation"
    The tab only reports what it found in each source, at the time it
    asked. "Nothing found" means nothing more: the data may be incomplete
    or late, some rules are in no data at all (gatherings of people, an
    order of the prefect, a NOTAM, the consent of the landowner), and the
    regulations in force, the decision to fly and its responsibility stay
    with the remote pilot. Nothing here ever says that a flight is allowed.

## Use

1. Choose the point at the top of the [Point](point.md) tab (map centre
   by default, a point picked on the map, or the FlyPath mission): the
   [wind](wind.md) uses the same one.
2. Choose the **day** of the flight: it sets the times of the sun and the
   cycle of the UAS zones of the SIA used.
3. Click **Check**. About fifteen requests are sent in the background (the
   progress is in the QGIS task bar); the panel stays usable.

Each check is a card, marked by its status; the cards are stacked, the
most serious first, the sun last, under a line counting each status:

| Mark | Meaning |
| --- | --- |
| ⛔ | the data forbid it at the point (flight prohibited, ZICAD) |
| ⚠ | a constraint applies (height limit, conditions of a zone, residential area closer than 150 m) |
| ℹ | something to read (protected area, site or obstacle nearby, Centipède base far away) |
| ○ | nothing found in that source |
| ? | the source could not be read (no network, service down, UAS zones not imported): nothing can be said |

Each card gives what was found, then the details (zones, sites,
distances). Hover a card for the source it was read in. A detail with a
page (the INPN page of a protected area, the site of the authority of a
UAS zone) is a link. Nothing is kept: run the checks again on the day of
the flight.

## The checks

| Check | Source | What is looked for |
| --- | --- | --- |
| UAS zones (SIA) | the dataset imported in the [Layers](layers.md#uas-geographical-zones-of-the-sia) tab, cycle in force on the chosen day | the zones whose horizontal outline contains the point, with their restriction, their vertical limits, and the site of their authority; an outdated cycle is flagged |
| Drone restrictions | Géoplateforme WFS, `carte_restriction_drones_lf` (DGAC) | the restriction containing the point: flight prohibited, or the maximum height read in its text (`limite`), and its remark |
| ZICAD | Géoplateforme WFS (SGDSN) | a zone where capturing data from an aircraft is forbidden without a derogation, even where flying is allowed |
| Protected areas | Géoplateforme WFS, the nine PatriNat feature types of the [Layers](layers.md#protected-areas-patrinat-geoplateforme-wfs) tab | the protected areas containing the point, with their INPN page, where their rules are |
| Residential areas | BD TOPO, `zone_d_habitation` | the nearest residential area within 1 km; closer than 150 m is flagged |
| Activity or interest areas | BD TOPO, `zone_d_activite_ou_d_interet` | the areas within 500 m (hospitals, schools, prisons, industrial sites…), nearest first |
| Obstacles | BD TOPO, `ligne_electrique` and `construction_ponctuelle` | the power lines and point structures (antennas, pylons, wind turbines…) within 500 m, with their height when the BD TOPO gives it |
| Centipède RTK | Centipède map (ODbL) | the nearest active base, its mount point and distance, and the control of its position; farther than 30 km is flagged, the RTK precision dropping with the distance |
| Sun | computed (NOAA algorithm, about one minute) | sunrise, sunset and civil twilight (sun 6° below the horizon) on the chosen day, in the time of the computer |

The 150 m are the horizontal distance that the A3 subcategory of the open
category keeps from residential, commercial, industrial or recreational
areas (Regulation (EU) 2019/947, UAS.OPEN.040); only the residential areas
of the BD TOPO are looked for, the other kinds of areas are to be checked
on the map. The distances are measured from the point to the outline of
the objects.

The checks need a network; in the field without network, the UAS zones
and the sun are still given, the other cards are marked ?.
