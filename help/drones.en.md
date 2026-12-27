# Drone inventory

The **Drones** section of the **Team** tab lists your team's drones, with what a
remote pilot needs in France: model, class marking, mass, serial number,
operator number, AlphaTango registration and electronic signalling device.
The drones are kept in the [libraries](settings.md): those of a team
library are shared by everyone who uses it.

[![The Drones section of the Team tab, with the details of the drone selected](img/screenshots/en/team-drones-panel.png)](img/screenshots/en/team-drones-panel.png)

## The list

Each row shows the name of the drone, then its model, its class and its
AlphaTango registration (or its serial number), and the number of its
flights and hours in the [flight log](flights.md). A ⇄ icon marks the
drones of a team library. The **filter** searches the names, models, classes,
serial numbers, registrations, operator numbers and notes.

Below the list, the details of the selected drone: every field, the
[reminders](#reminders) about it, its notes, and when and by whom it was
last changed.

Double-click a drone (or click **Edit…**) to edit it. The **⋯** button, and
a right click on a drone, offer the other actions:

| Action | |
| --- | --- |
| **Duplicate…** | a new card for **another drone of the same model**, in the same library: the model, class, mass and operator number are kept; the serial number, registration and signalling identifier are left empty, as they belong to one aircraft |
| **Copy to another library…** | the **same drone** in another library (every field kept), for instance from your personal library to the team's. The two cards stay linked: what points at one (mission, third-party exclusion…) finds the other, and their flights add up |
| **Import…** | adds drone files (`.json`) received from someone else |
| **Export…** | saves the card as a file. You are asked whether to include the serial number, the operator number, the registration and the signalling identifier: answer *No* to share the card outside your team |
| **Delete…** | deletes the card, after confirmation. In a team library, it is deleted for everyone |

The **▤** button opens the library folder, **⚙** the
[settings](settings.md).

## A drone card

| Field | |
| --- | --- |
| **Name** | the name your team uses for this drone ("Mavic 3E n°2"); unique in its library |
| **Manufacturer**, **Model** | when [FlyPath](https://plugins.qgis.org/plugins/FlyPath/) is loaded, its list of drone models is offered, and the drone selected in FlyPath is proposed for a new card; any other model can be typed |
| **Class** | the class marking (CE label) C0 to C6, or *No class* for a drone bought before 2024 or privately built |
| **Take-off mass** | maximum take-off mass in grams, as declared by the maker; *Not specified* when unknown |
| **Distance after termination** | for a C6 drone, the most probable distance it still covers after its flight termination is activated, given by the manufacturer: the buffer of the STS-02 around a [flight zone](zones.md) |
| **Serial number** | the manufacturer's serial number |
| **Operator number** | the operator registration number given by AlphaTango (`FRA` and 13 characters), written on every drone of the operator. The number already used by your other drones is proposed |
| **AlphaTango registration** | the registration of the aircraft (`UAS-FR-…`), from 800 g or for a drone fitted with an electronic signalling device |
| **Signalling device** | the French electronic signalling device: built into the drone, added beacon, or none; and its **identifier**, as declared on AlphaTango |
| **Deadlines** | the papers of the drone with their ends of validity: liability insurance, AlphaTango registration (valid 5 years), maintenance, other (see [Remote pilots](pilots.md#the-papers-of-the-drones)); a paper ending within 60 days or out of date is shown in the list |
| **Notes** | free text (storage, batteries…) |

[![The card of a drone](img/screenshots/en/drone-form-window.png)](img/screenshots/en/drone-form-window.png)

## Reminders

Télépilote FR checks a few points of the card and shows reminders, in the
dialog while you type and in the details of the drone:

- no operator number, for a drone of 250 g or more;
- no AlphaTango registration, for a drone of 800 g or more or fitted with
  an electronic signalling device;
- a drone of 800 g or more declared without electronic signalling device;
- an added beacon without its identifier;
- a mass that does not fit the class marking (C0 under 250 g, C1 under
  900 g, C2 under 4 kg, C3 to C6 under 25 kg);
- an operator number or a registration that does not look like
  `FRA…` / `UAS-FR-…`.

Nothing is assumed about what is not filled in: no reminder depends on the
mass while it is not specified. Reminders never prevent saving.

!!! warning "Indicative reminders"
    The reminders follow the French rules known to this version of the
    plugin. The regulations change, and only the official texts count.

## Shared drones

In a team library, everyone sees the same drones. As for everything kept
in the libraries:

- each card records who changed it last, and when;
- if a colleague changed a drone since you opened it, you are asked
  before overwriting their change;
- when Nextcloud kept two versions of a card (two changes at the same
  time), the copy is marked with ⚠ and **Resolve…** shows the differences
  and lets you keep one version, the other, or both.

Changes made by colleagues appear when the page is shown again.

## Other plugins

Other plugins can read the inventory and add their own information to each
drone (a few words at the end of its row, lines in its details, a warning
before deleting it). See [the interface for other plugins](development/api.md).
