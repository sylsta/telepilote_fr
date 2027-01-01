# Installation

## Requirements

| | |
| --- | --- |
| QGIS | 3.34 or later, including QGIS 4 |
| FlyPath | optional: when it is installed, the panel opens next to FlyPath's |

## From the QGIS plugin manager

1. Open *Plugins > Manage and Install Plugins*.
2. Télépilote FR is currently an **experimental** plugin: in the *Settings*
   tab, tick *Show also experimental plugins*.
3. In the *All* tab, search for **Télépilote FR** and click *Install Plugin*.

## From a zip file

Download `Telepilot_FR-X.Y.Z.zip` from the
[releases page](https://gitlab.huma-num.fr/sthery/telepilote_fr/-/releases),
then use *Plugins > Manage and Install Plugins > Install from ZIP*.

## Checking the installation

- the *Plugins > Télépilote FR* menu and a toolbar button (a white drone on
  a navy square with a blue, white and red band) are available. The button is
  in the **Drones** toolbar; its arrow opens the missions;
- the **Télépilote FR** panel is shown: next to FlyPath's panel if FlyPath
  is installed, on the right otherwise.

## First steps

The first time the panel is shown, if no drone and no remote pilot is
registered, the **First steps** window opens. It lists three points to set
once, each with its button and a ✓ when it is done:

1. **Library**: where the data are kept. If your team already shares a
   library that is synchronised on this computer by Nextcloud, its name is
   given: click **Add it**, and the drones and pilots of the team are there
   without typing anything. Otherwise, everything is kept in your personal
   library; **Team library…** opens the [settings](settings.md) to create or
   add a shared one.
2. **Remote pilot**: your name and your [certificates](pilots.md), to be
   warned before they expire.
3. **Drone**: its [card](drones.md), with its model and its class: the rules
   to apply depend on them.

**Later** closes the window; it does not open by itself again. To open it
again: **?** at the end of the tab bar, then *First steps…*. As long as a
drone or a pilot is missing, a line at the top of the [Mission](mission.md)
tab says so, with the button to add it.

The window does not open when a library of your settings cannot be read (network
drive unplugged, files of Nextcloud not downloaded yet): your drones may
be there, and the line of the Mission tab says which library it is.

[![The First steps window](img/screenshots/en/first-steps-window.png)](img/screenshots/en/first-steps-window.png)

## Language

The interface follows the language of QGIS: French when QGIS is in French,
English otherwise.

## Updating and uninstalling

Updates are offered by the plugin manager. Uninstalling the plugin leaves
your data in place.
