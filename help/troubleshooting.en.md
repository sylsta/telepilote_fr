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
