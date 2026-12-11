# Architecture

```text
telepilote_fr/
├── __init__.py           classFactory (QGIS entry point)
├── __about__.py          metadata read from metadata.txt
├── metadata.txt          name, version, QGIS range, changelog
├── plugin_main.py        menus, toolbar button, the panel and its placement
├── core/                 logic without Qt widgets (unit tested without QGIS)
│   ├── item.py           identifiers, timestamps, file names of JSON items
│   ├── item_store.py     one folder of JSON items: atomic writes, hashes,
│   │                     Nextcloud conflict copies, protection of
│   │                     colleagues' changes
│   ├── library.py        Library (a folder, one sub-folder per item kind),
│   │                     item folders registered by other plugins
│   ├── library_info.py   shared identity file of a team library, discovery
│   └── nextcloud.py      what the Nextcloud desktop client leaves on disk
├── gui/
│   ├── dock.py           the panel: one tab per feature (add_page)
│   ├── about_page.py     purpose, limits, links
│   ├── settings_page.py  page of the QGIS options (libraries, user name)
│   ├── style.py          palette colours, icons, help labels
│   └── dialogs.py        message boxes in plain text
├── toolbelt/             logger, Qt5/Qt6 compatibility, preferences
│                         (QgsSettings), events (shared signals)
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

## Libraries

A library is a folder with one sub-folder per kind of item (`drones`...).
The personal library is `<profile>/telepilote_fr`; team libraries are
listed in the QGIS settings (`telepilote_fr/team_libraries`, JSON), with
the default library and the user name (`toolbelt/preferences.py`). Each
team library holds a shared identity file, `telepilote-library.json`
(`core/library_info.py`), which gives the whole team the same name and
lets the plugin find a library in the Nextcloud folders or after it moved.

Items are small JSON documents, one per file (`core/item_store.py`):
writes are atomic (temporary file then rename), every file read keeps its
SHA-256 hash so that a colleague's change made meanwhile is detected
before overwriting it, Nextcloud conflict copies are listed as such, and
files not downloaded yet (virtual files) are skipped rather than read
offline.

Other plugins may keep their own items in the same libraries: they call
`core.library.register_item_folder("<folder>")` so that their sub-folder
is checked for files not downloaded and never searched for libraries, and
connect to `toolbelt.events.events().librariesChanged`, emitted when the
settings page is applied.

The search of the Nextcloud folders for new or moved team libraries runs
five seconds after QGIS has started (`initializationCompleted` then a
timer), never during the start-up itself, and only announces what it found
in the message bar: nothing is added without the user.
