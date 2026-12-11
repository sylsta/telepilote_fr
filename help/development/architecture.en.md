# Architecture

```text
telepilote_fr/
├── __init__.py           classFactory (QGIS entry point)
├── __about__.py          metadata read from metadata.txt
├── metadata.txt          name, version, QGIS range, changelog
├── plugin_main.py        menus, toolbar button, the panel and its placement
├── core/                 logic without Qt widgets (unit tested without QGIS)
├── gui/
│   ├── dock.py           the panel: one tab per feature (add_page)
│   └── about_page.py     purpose, limits, links
├── toolbelt/             logger, Qt5/Qt6 compatibility
└── resources/            icons, translations (i18n/*.ts)
```

## The panel and FlyPath

Télépilote FR works without FlyPath. It has its own panel
(`gui/dock.py`, object name `TelepiloteFrDock`, under which QGIS saves its
position). When FlyPath is installed, the panel is tabified with FlyPath's
(`FlyPathDock`) with `QMainWindow.tabifyDockWidget`, **once**: a setting
(`telepilote_fr/dock_placed`) records it, and the layout saved by QGIS
governs afterwards. As QGIS loads plugins in an unspecified order, the
placement is attempted at `initGui` and again at `initializationCompleted`.

Télépilote FR never touches FlyPath's own widgets.

## Translations

The interface is written in English; `resources/i18n/telepilote_fr_fr.ts`
holds the French translation, compiled into `.qm` at packaging time. The
translator is installed for the language chosen in the QGIS options.
