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
