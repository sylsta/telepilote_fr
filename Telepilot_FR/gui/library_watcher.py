# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Tell when the files of a kind of item change in the libraries: a colleague
saving a zone or a flight in a synchronised team folder.

A list of names, dates and sizes is taken when the page reads the libraries;
a change of a watched folder is only reported when that list differs, so that
what the page itself saved (and has read already) does nothing.
"""

from __future__ import annotations

from pathlib import Path

from qgis.PyQt.QtCore import QFileSystemWatcher, QObject, QTimer, pyqtSignal


class LibraryWatcher(QObject):
    """Watch one sub-folder of the libraries; emits :attr:`changed`."""

    changed = pyqtSignal()

    def __init__(self, kind: str, parent: QObject | None = None, delay_ms: int = 1500):
        """:param kind: the sub-folder (``library.ZONES``, ``FLIGHTS``).
        :param delay_ms: wait after a change: a synchronisation writes several
            files in a row.
        """
        super().__init__(parent)
        self._kind = kind
        self._folders: list[Path] = []
        self._seen: tuple = ()
        self._watcher = QFileSystemWatcher(self)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(delay_ms)
        self._watcher.directoryChanged.connect(lambda *_: self._timer.start())
        self._timer.timeout.connect(self.check)

    def watch(self, libraries) -> None:
        """(Re)arm on these libraries, and remember what they hold now."""
        watched = self._watcher.directories()
        if watched:
            self._watcher.removePaths(watched)
        roots = [Path(lib.root) for lib in libraries if lib.available()]
        self._folders = [root / self._kind for root in roots]
        # The library folder too: the sub-folder is made with its first item.
        paths = [str(p) for p in [*roots, *self._folders] if p.is_dir()]
        if paths:
            self._watcher.addPaths(paths)
        self._seen = self.snapshot()

    def snapshot(self) -> tuple:
        found = []
        for folder in self._folders:
            try:
                for path in sorted(folder.glob("*.json")):
                    stat = path.stat()
                    found.append((str(path), stat.st_mtime_ns, stat.st_size))
            except OSError:
                continue
        return tuple(found)

    def check(self) -> bool:
        """Emit :attr:`changed` when the files differ from those seen."""
        now = self.snapshot()
        if now == self._seen:
            return False
        self._seen = now
        self.changed.emit()
        return True

    def stop(self) -> None:
        self._timer.stop()
        watched = self._watcher.directories()
        if watched:
            self._watcher.removePaths(watched)
