# Verification

The **Checks** section of the [Mission](mission.md) tab says what the data say
at a take-off point or over an area, check by check: the UAS geographical
zones of the SIA, the drone restrictions of the open category, the ZICAD,
the protected areas, the distance to the residential areas, the activity or
interest areas and the obstacles around, the nearest Centipède RTK base, and
the times of the sun.

!!! warning "Nothing found is not an authorisation"
    The tab only reports what it found in each source, at the time it
    asked. "Nothing found" means nothing more: the data may be incomplete
    or late, some rules are in no data at all (gatherings of people, an
    order of the prefect, a NOTAM, the consent of the landowner), and the
    regulations in force, the decision to fly and its responsibility stay
    with the remote pilot. Nothing here ever says that a flight is allowed.

## Use

1. At the top of the [Mission](mission.md) tab, choose the **place**: a
   take-off point or an area.
2. Choose the **day** of the flight: it sets the times of the sun and the
   cycle of the UAS zones of the SIA used. Changing it afterwards works
   these two checks out again, without a new request.
3. Choose the **drone** of the flight (optional): the procedures to plan
   follow its class and its card.
4. Click **Check**. About fifteen requests are sent in the background (the
   progress is in the QGIS task bar); the panel stays usable.

Over an area, an object counts as soon as it meets it, and the distances are
measured from its edge (0 inside it); the nearest Centipède base and the sun
are those of its centre. An area of 10 km a side at most can be checked.

When the point or the area is a [flight zone](zones.md), its checks are
kept with it (result and day), and the procedures found that are a
request to someone are added to its
[procedures](zones.md#procedures-and-deadlines).

For a zone with an outline, a line **Third-party exclusion**, above the
sub-tabs, gives the perimeter. A second one marks with ⚠ what crosses it, and a
flight that differs from the one computed for: another drone, another category,
or a higher height limit of the zone; hover it for the details. **Set…** or
**Edit…** opens the [calculation](zones.md#third-party-exclusion); **Take them** gives
the mission the drone and the category of the calculation.

Each check is a card, marked by its status; the cards are stacked, the
most serious first, the sun last, under a line counting each status:

| Mark | Meaning |
| --- | --- |
| ⛔ | the data forbid it at the point (flight prohibited, ZICAD) |
| ⚠ | a constraint applies (height limit, conditions of a zone, residential area closer than 150 m) |
| 🛈 | something to read (protected area, site or obstacle nearby, Centipède base far away); shown as ℹ when no font of the computer has this symbol |
| ○ | nothing found in that source |
| ? | the source could not be read (no network, service down, UAS zones not imported): nothing can be said |

Each card gives what was found, then the details (zones, sites,
distances). Hover a card for the source it was read in. A detail with a
page (the INPN page of a protected area, the site of the authority of a
UAS zone) is a link. Nothing is kept: run the checks again on the day of
the flight.

[![The Checks section, one box per source](img/screenshots/en/mission-checks-panel.png)](img/screenshots/en/mission-checks-panel.png)

## The checks

| Check | Source | What is looked for |
| --- | --- | --- |
| UAS zones (SIA) | the dataset imported in the [Layers](layers.md#uas-geographical-zones-of-the-sia) tab, cycle in force on the chosen day | the zones whose horizontal outline contains the point, with their restriction, their vertical limits, and the site of their authority; an outdated cycle is flagged, and finding no zone in it is "to read", not "nothing found"; with none imported, or an outdated one, **Import…** is offered on the spot |
| Drone restrictions | Géoplateforme WFS, `carte_restriction_drones_lf` (DGAC) | the restriction containing the point: flight prohibited, or the maximum height read in its text (`limite`), and its remark; near an aerodrome, the remark gives its reference altitude, from which the height is counted (not from the ground) |
| ZICAD | Géoplateforme WFS (SGDSN) | a zone where capturing data from an aircraft is forbidden without a derogation, even where flying is allowed |
| Protected areas | Géoplateforme WFS, the nine PatriNat feature types of the [Layers](layers.md#protected-areas-patrinat-geoplateforme-wfs) tab | the protected areas containing the point, with their INPN page, where their rules are |
| Public forests | Géoplateforme WFS, `ONF.FORETS_PUBLIQUES` (ONF) | the public forests containing the point: forests of the State (domaniales) or other public forests (communal…) |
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

### Another place chosen after a check

The results are those of the place checked. When you choose another place (or
edit the outline of the zone), they stay readable but **greyed**, below the line
"Results of another place: check again". Nothing uses them then: neither the
PDF sheet, nor the height limits of the [profile](profile.md) and of FlyPath
Plus. Going back to the first place makes them usable again, without a new
request.

### Without network

The checks need a network. In the field without network:

- if the place was already checked since the mission was opened, these results
  stay shown, with their time;
- otherwise, the UAS zones and the sun are still given, the other cards are
  marked ?.

In both cases, the last result kept with the mission and the flight zone is not
replaced.

## Nearest address and contacts

After the procedures, the **address nearest to the point** (to the centre of the
area, for an area) comes from the Base Adresse Nationale, by the geocoding
service of the IGN Géoplateforme, asked with the checks. With the coordinates, it
tells someone who has to come (emergency services, a landowner) where you are.
It is the nearest one as the crow flies, with its distance: it is not the way to
come, which a river or a cliff may cut. The PDF sheet gives it under the
coordinates.

**Contacts** then gives the town hall (and the delegated
town halls), the municipal police, the gendarmerie brigade and the police
station competent for the commune of the point, or for each commune the
area meets (20 at most): phone (a link to call), e-mail, website, address
and page on service-public.gouv.fr. They come from the
[Annuaire de l'administration](https://www.data.gouv.fr/datasets/service-public-gouv-fr-annuaire-de-ladministration-base-de-donnees-locales)
of Service-Public.gouv.fr (DILA, Licence Ouverte 2.0), asked with the
checks; the communes come from Admin Express (IGN). They are for
information: informing a town hall is a courtesy, not a procedure of the
open category. The PDF sheet takes them along for the field.

## PDF sheet

**PDF sheet…** saves what is shown as a PDF file (A4), to take along or
to attach to a file (for a
[saved mission](mission.md#the-files-kept-with-a-mission), a copy is also kept
with it): day and time of the checks, day of the flight, the
point or the area, the nearest address, the drone chosen, the warning, an extract of the map
of the project (its visible layers) with the point or the area drawn on
it, each check with its status in words and its source, and the
procedures to plan with their links and sources; in the Mission tab, the
[profile](profile.md) of the FlyPath flight when it was computed; for a
flight zone, its [third-party exclusion](zones.md#third-party-exclusion)
and what crosses it. Nothing is asked to the services again: run the
checks again first to have a fresh sheet. The map is drawn when the sheet
is made, from the layers shown: online layers may take a moment.

## Debrief

**Debrief 🙂** opens the [flight log](flights.md) on a new flight
filled in from the checks shown: day of the flight, point or area, first
commune found, drone chosen, worst result, and the PDF sheet if saved. For a
[saved mission](mission.md#saving-a-mission), it is available without making
the checks again: the result and the sheet are those kept with the mission, if
the place has not changed.

## Procedures to plan

Under the checks, **Procedures to plan** lists what follows from what was
found and from the drone chosen, each with the link to the official page
and, in its tooltip, the source it was read in and the day (21 December
2026; 22 December for the agglomeration and the military low flying
areas). They are reminders for the open category, never an
authorisation: the regulations change, and only the official texts
count.

| Found | Procedure | Source |
| --- | --- | --- |
| ZICAD | derogation to capture data, asked at least two months before | [procedure of the Haut fonctionnaire de défense](https://demarche.numerique.gouv.fr/commencer/derogation-zicad) |
| Core of a national park | individual authorisation of the director of the park for an overflight below 1,000 m (up to two months for the Écrins) | decree of the park; [example of the Écrins](https://demarche.numerique.gouv.fr/commencer/demande-d-autorisation-de-survol-drone-dans-le-coe) |
| Other protected area | its own decree or order, on its INPN page | INPN |
| Public forest | pictures for broadcast or commercial use (or any communication): written agreement of the ONF, obtained before any other request, asked at least two months before; private pictures exempt; local rules may forbid take-off or flight (reserves, Natura 2000) | [ONF procedure, forests of eastern Île-de-France](https://demarche.numerique.gouv.fr/commencer/gestiondesautorisationsenforet); elsewhere, the ONF agency of the forest |
| UAS zone with conditions or prohibited | its conditions and its authority, from the dataset | SIA |
| Flight prohibited on the restriction map, other than for an agglomeration | only outside the open category (specific category); a prohibition coming from the military very low altitude network (RTBA) applies only during its hours of activity, published the day before (AZBA maps of the SIA) | [specific category](https://www.ecologie.gouv.fr/politiques-publiques/exploitation-drones-categorie-specifique) |
| Agglomeration (remark of the map) | in an agglomeration or less than 50 m from it, the open category allows only a flight for a professional activity, declared to the prefect from 10 to 30 working days before the first day of the flights (Sundays and public holidays not counted; CERFA 15476, AlphaTango in the specific category; arrêté of 23 December 2025); the prefect may forbid it or set conditions; for leisure, never in public space there | [CERFA 15476](https://entreprendre.service-public.fr/vosdroits/R42699), [DSAC guide of the specific category, § 19.5](https://www.ecologie.gouv.fr/sites/default/files/documents/Guide_categorie_Specifique_0.pdf) |
| Military low flying area (remark of the map) | a drone of more than 900 g (or not chosen) is notified beforehand to the armed forces on AlphaTango: at the earliest two days before the flight at 4:00, at the latest on its day at 4:00 (Paris time), 12 hours at most per notification; active Monday to Friday; the other restrictions still apply: where the map prohibits the flight, this notification does not lift the prohibition | [DSAC guide of the specific category, § 18.1 c and 19.6](https://www.ecologie.gouv.fr/sites/default/files/documents/Guide_categorie_Specifique_0.pdf) |
| Residential area closer than 150 m | by class: A1 with C0 or C1, or without a class mark under 250 g; A2 with C2 and the A2 certificate (30 m from uninvolved people, 5 m in low speed mode); otherwise A3 needs the 150 m | [open category](https://www.ecologie.gouv.fr/politiques-publiques/exploitation-drones-categorie-ouverte) |
| Always | no flight at night in the open category; derogation of the prefect at least 30 days before | [open category sheet](https://www.ecologie.gouv.fr/sites/default/files/documents/Fiche_Reflexe_categorie_Ouverte.pdf) |
| Always | orders of the prefect: some departments make take-off and flight in natural areas subject to authorisation (for example the [order of the Ariège of 28 July 2026](https://www.parc-pyrenees-ariegeoises.fr/wp-content/uploads/2026/08/2026_AP_ARIEGE_reglementation-survol-drones-espaces-nat.pdf): massifs above 1,000 m, reserves, Natura 2000), and temporary bans are taken (prisons, events), published in the collection of administrative acts of the prefecture and in no dataset; the departments of the communes and forests found are named | [the prefectures](https://www.interieur.gouv.fr/prefectures) |
| Always | never over a gathering of people in the open category | [open category training](https://www.ecologie.gouv.fr/politiques-publiques/formation-categorie-ouverte-uas) |
| Always | private property: overflight allowed if it does not hinder the owner (code des transports, L. 6211-3); agreement of the owner to take off from it or to fly low over it | [notice of the prefecture of Indre-et-Loire](https://www.indre-et-loire.gouv.fr/index.php/contenu/telechargement/40881/288412/file/Notice_Aeronef_Sans_Equipage_a_Bord.pdf) |
| Always | AlphaTango: operator from 250 g or with a camera, drone registered with electronic signalling from 800 g; with a drone chosen, what its card lacks | [open category](https://www.ecologie.gouv.fr/politiques-publiques/exploitation-drones-categorie-ouverte) |
