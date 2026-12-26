# Troubleshooting

## Where are the plugin messages?

*View > Panels > Log Messages*, tab **Télépilote FR**. Attach its content
to a bug report, with the QGIS version.

## The panel is not next to FlyPath's

The panel is placed next to FlyPath's only once, the first time both are
present; afterwards your own layout is kept. To bring it back, drag the
*Télépilote FR* title bar onto FlyPath's panel: QGIS stacks them as tabs.

## The panel has disappeared

Click the toolbar button, or *Plugins > Télépilote FR > Télépilote FR*.

## The interface is in English although QGIS is in French

The translations are compiled (`.qm` files) when the plugin is packaged.
An installation from the plugin manager or from a release zip has them. A
copy of the source code (a `git clone`, a symbolic link) has not: run
`make dev`, or `make i18n-compile`, then restart QGIS or reload the plugin.
See [Contributing](development/contributing.md).

## A team library is missing, or shows "not found"

Open the settings (*Plugins > Télépilote FR > Settings…*) and look at the
**Status** column: hover it for an explanation. A library whose folder
moved is recognised in your Nextcloud folders (*moved: found in …*): select
it and click **Use the new folder**. See
[Settings and libraries](settings.md#status-of-a-library).

## Files of a team library are missing in the field

The Nextcloud client uses *virtual files* for that folder: files are only
downloaded when opened. In the Nextcloud client, make the library folder
**always available offline** before leaving.

## A check says "could not be read"

The service of that source did not answer (no network, service down or
changed): nothing can be said about it, and it is never shown as "nothing
found". Run the checks again later; the message of the card gives the
error. Without network, only the UAS zones of the SIA (imported file) and
the sun can be checked.

## The UAS zones are "?" in the checks

No dataset of the SIA has been imported, or its cycle is outdated: import
the current file in the [Layers](layers.md#uas-geographical-zones-of-the-sia)
tab.

## The contacts are empty

The Annuaire de l'administration did not answer, or holds no town hall,
gendarmerie or police for these communes: the card says which. Over a
large area, only the first 20 communes are asked.

## The profile says "No FlyPath mission shown"

The Profile section reads the waypoints of the mission that FlyPath shows
on the map: plan (or open) the mission in FlyPath, then click ⟳. A
mission of FlyPath older than its version 7 may not name its waypoint
layer: the section then looks for a layer with `seq` and `mission` fields
in FlyPath's group.

When the place is a **flight zone**, the message says it otherwise: the zone
gives an outline, not a flight path. Plan the mission over that zone in
FlyPath, then read it again with ⟳.

With a DJI Enterprise drone in *System* mode (Matrice 4E…), FlyPath draws only
the take-off point among the waypoints: the Profile then reads the flight along
the line of the path.

## A Show button of the weather is greyed

Below the table, the **wind arrows** use the hours of the table: click
**Refresh** first. In the **AROME maps** block, the point may be out of the
area of the model (overseas). Both are greyed while a map is being asked,
and when the Weather section is turned off in the settings.

## No AROME map

The line under the **Show** button of the block says why. *Météo-France refuses the key*: the key
has expired, or the account is not subscribed to the **AROME model** API
(generate the key after subscribing). *Too many requests*: wait a minute.
*AROME does not go as far as this hour*: choose an earlier hour. Without
an AROME map, the wind arrows of Open-Meteo, below the table, stay
available.

The *Wind / Temperature / Precipitation / Visibility* list appears only with
a [Météo-France key](weather.md#arome-from-meteo-france). A precipitation or
visibility layer that looks empty is normal in fine weather: the line under
the button gives the numbers.

## The procedures of a zone have no deadline

The deadlines are counted from the first day of the flights: in
**Procedures…**, tick **Flights planned** and give the days. Some
procedures have no lead time known (the conditions of a UAS zone, a
procedure typed by hand): their *When* says "to do", ask the authority.

## What crosses the perimeter says "some may be missing"

The search asks the BD TOPO for the objects in the rectangle around the
rings, 5,000 at most of each kind: in the middle of a town, there may be more
buildings.
Narrow the rings or the zone, or look at the BD TOPO layers of the
[Layers](layers.md) tab on the map. "Could not be read" means the
Géoplateforme did not answer: search again later.

## A base map hides my zones or my layers

In the layer tree, what is higher hides what is lower. The base maps added
before version 0.4.0 could end up on top. Click **Tidy up** in the *Layers*
tab: the layers of Télépilote FR take
[their place](layers.md#where-the-layers-go-in-the-project) again, yours do
not move.

## The layers of the zones are not found when a project is opened

The file of the layers stayed in the folder of the plugin of another
computer. If QGIS reports unavailable layers, keep them: on opening, the
plugin links them to the file of this computer, with your zones. For a project to carry its zones, choose
**Next to the project** in the
[settings](settings.md#layers-of-the-zones-and-flight-log) before sharing
it, and give the whole folder.

## "The file of these layers… is left as it is"

The file next to the project holds zones (or flights) of a library you do
not have or that cannot be reached: rewriting it would remove them. Connect
the team folder again, add the library in the [settings](settings.md), or
click **Replace with mine** if you do not need these objects.

## A flight or a drone shows "conflict"

Two people changed the same file of a team library at the same time, and
Nextcloud kept both versions. For a drone, **Resolve…** shows the
differences and keeps one version; for a flight, delete the copy you do
not want (⋯ > **Delete…**).
