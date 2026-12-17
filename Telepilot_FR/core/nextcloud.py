# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""What Télépilote FR knows about the Nextcloud desktop client.

Télépilote FR never talks to a Nextcloud server: the desktop client keeps a
local folder in sync, and team libraries are simply folders inside it.
This module only *reads* what the client leaves on disk, to help the user:

* **which folders are synchronised** (:func:`read_sync_folders`), from the
  client configuration file ``nextcloud.cfg``, so that the settings page
  can offer them when adding a team library;
* **whether a library is really shared** (:func:`library_status`): inside a
  synchronised folder, a plain local folder (shared with nobody), or
  missing;
* **files not downloaded yet** (:func:`pending_files`, :func:`is_online_only`).
  With *virtual files*, the client only downloads a file when it is
  opened. On Linux and macOS (suffix mode) a file not downloaded is an
  empty placeholder ``name.json.nextcloud``, invisible to a ``*.json``
  listing; on Windows it keeps its name but its content is in the cloud,
  and reading it offline fails. Either way, items (drones...) would silently be
  missing in the field, so they are counted and the user is told to make
  the library folder "always available offline".

Where the client keeps ``nextcloud.cfg``:

* Linux: ``~/.config/Nextcloud/nextcloud.cfg``;
* Windows: ``%APPDATA%\\Nextcloud\\nextcloud.cfg``;
* macOS: ``~/Library/Containers/com.nextcloud.desktopclient/Data/Library/
  Preferences/Nextcloud/nextcloud.cfg`` since client 33, and
  ``~/Library/Preferences/Nextcloud/nextcloud.cfg`` before.

The file is a Qt ``QSettings`` INI file. Synchronised folders are listed in
its ``[Accounts]`` section with keys such as ``0\\Folders\\1\\localPath``,
or ``0\\FoldersWithPlaceholders\\1\\localPath`` for folders using virtual
files, next to ``virtualFilesMode``, ``paused`` and ``targetPath``. Only
documented, stable keys are read, and every reading error yields "no
folder found" rather than an exception: this is a convenience, never a
requirement.

Pure Python (standard library only), unit tested.
"""

from __future__ import annotations

import configparser
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

#: Suffixes of virtual-file placeholders (Nextcloud, and ownCloud clients).
PLACEHOLDER_SUFFIXES = (".nextcloud", ".owncloud")

#: Windows attributes of files whose content is still in the cloud.
_FILE_ATTRIBUTE_OFFLINE = 0x1000
_FILE_ATTRIBUTE_RECALL_ON_OPEN = 0x40000
_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x400000
_ONLINE_ONLY_ATTRIBUTES = (
    _FILE_ATTRIBUTE_OFFLINE
    | _FILE_ATTRIBUTE_RECALL_ON_OPEN
    | _FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
)

#: "0\Folders\1\localPath" and its variants.
_FOLDER_KEY = re.compile(
    r"^(?P<account>\d+)\\(?P<group>Folders|FoldersWithPlaceholders|Multifolders)"
    r"\\(?P<folder>[^\\]+)\\(?P<field>\w+)$"
)


@dataclass(frozen=True)
class SyncFolder:
    """A folder kept in sync by the Nextcloud desktop client.

    :ivar local_path: the folder on this computer.
    :ivar account: server host (and user when known), for display.
    :ivar remote_path: the folder on the server.
    :ivar virtual_files: ``""`` / ``"off"`` for classic synchronisation,
        ``"suffix"`` (Linux, macOS) or ``"wincfapi"`` (Windows) for virtual
        files.
    :ivar paused: synchronisation paused by the user.
    """

    local_path: Path
    account: str = ""
    remote_path: str = ""
    virtual_files: str = ""
    paused: bool = False

    @property
    def uses_virtual_files(self) -> bool:
        """True if files may be left in the cloud until opened."""
        return self.virtual_files not in ("", "off")


# ----------------------------------------------------------------------
# Client configuration
# ----------------------------------------------------------------------
def config_candidates(platform: str | None = None, env=None, home=None) -> list[Path]:
    """Possible locations of ``nextcloud.cfg``, most likely first.

    Arguments exist for the tests; by default the running system is used.
    """
    platform = platform or sys.platform
    env = os.environ if env is None else env
    home = Path(home) if home is not None else Path.home()
    if platform.startswith("win"):
        appdata = env.get("APPDATA")
        return [Path(appdata) / "Nextcloud" / "nextcloud.cfg"] if appdata else []
    if platform == "darwin":
        return [
            home
            / "Library/Containers/com.nextcloud.desktopclient/Data/Library"
            / "Preferences/Nextcloud/nextcloud.cfg",
            home / "Library/Preferences/Nextcloud/nextcloud.cfg",
        ]
    config_home = env.get("XDG_CONFIG_HOME") or str(home / ".config")
    return [
        Path(config_home) / "Nextcloud" / "nextcloud.cfg",
        # Flatpak installation of the client.
        home
        / ".var/app/com.nextcloud.desktopclient.nextcloud/config/Nextcloud"
        / "nextcloud.cfg",
    ]


def _qsettings_value(raw: str) -> str:
    """Decode a value written by Qt's QSettings in an INI file.

    QSettings quotes values containing special characters, escapes
    backslashes and quotes, and (with Qt5) writes non-ASCII characters as
    ``\\xHHHH``. Only what can appear in a path is decoded.
    """
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        value = value[1:-1]
    value = re.sub(r"\\x([0-9a-fA-F]{1,4})", lambda m: chr(int(m.group(1), 16)), value)
    return value.replace('\\"', '"').replace("\\\\", "\\")


def read_sync_folders(config_path: Path | None = None) -> list[SyncFolder]:
    """Folders synchronised by the Nextcloud desktop client on this computer.

    :param config_path: the ``nextcloud.cfg`` to read; by default the first
        existing one of :func:`config_candidates`.
    :return: the folders, in the order of the file; empty if the client is
        not installed, not configured, or its file cannot be read.
    """
    if config_path is None:
        config_path = next((p for p in config_candidates() if p.is_file()), None)
        if config_path is None:
            return []
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # keys are case-sensitive in QSettings
    try:
        parser.read(config_path, encoding="utf-8")
    except (OSError, configparser.Error, UnicodeDecodeError):
        return []
    if not parser.has_section("Accounts"):
        return []
    accounts = parser["Accounts"]

    fields: dict[tuple[str, str, str], dict[str, str]] = {}
    for key, raw in accounts.items():
        match = _FOLDER_KEY.match(key)
        if match:
            ident = (match["account"], match["group"], match["folder"])
            fields.setdefault(ident, {})[match["field"]] = _qsettings_value(raw)

    folders = []
    for (account, group, _folder), values in fields.items():
        local = values.get("localPath")
        if not local:
            continue
        mode = values.get("virtualFilesMode", "")
        if group == "FoldersWithPlaceholders" and not mode:
            mode = "suffix"
        folders.append(
            SyncFolder(
                local_path=Path(local),
                account=_account_label(accounts, account),
                remote_path=values.get("targetPath", ""),
                virtual_files=mode,
                paused=values.get("paused", "false").lower() == "true",
            )
        )
    return folders


def _account_label(accounts, account: str) -> str:
    """ "user@host" (or "host") of an account, for display."""
    url = _qsettings_value(accounts.get(f"{account}\\url", ""))
    host = urlparse(url).hostname or url
    user = _qsettings_value(
        accounts.get(f"{account}\\dav_user", "")
        or accounts.get(f"{account}\\webflow_user", "")
    )
    return f"{user}@{host}" if user and host else host


# ----------------------------------------------------------------------
# Library status
# ----------------------------------------------------------------------
def _normalise(path: Path) -> str:
    """Comparable form of a path (resolved, case-insensitive on Windows)."""
    text = str(Path(path).expanduser().resolve())
    return text.casefold() if sys.platform.startswith("win") else text


def sync_folder_for(path: Path, folders: list[SyncFolder]) -> SyncFolder | None:
    """The synchronised folder containing ``path`` (the deepest one)."""
    target = _normalise(path)
    inside = [
        folder
        for folder in folders
        if target == _normalise(folder.local_path).rstrip("/\\")
        or target.startswith(_normalise(folder.local_path).rstrip("/\\") + os.sep)
    ]
    # Nested synchronised folders: the deepest one is the relevant one.
    best = max(inside, key=lambda f: len(str(f.local_path)), default=None)
    return best


def is_macos_file_provider(path: Path) -> bool:
    """True for a folder of the macOS virtual-files client (File Provider).

    Such folders live under ``~/Library/CloudStorage/Nextcloud-…`` and are
    not listed as local paths in ``nextcloud.cfg``.
    """
    parts = Path(path).expanduser().parts
    return any(
        a == "CloudStorage" and b.startswith("Nextcloud")
        # No strict= argument: it only exists from Python 3.10 (QGIS on macOS
        # bundles 3.9); the second sequence is one item shorter on purpose.
        for a, b in zip(parts, parts[1:])
    )


def is_online_only(path: Path) -> bool:
    """True if the file's content is still in the cloud (Windows).

    The Windows "files on demand" (cloud files API) placeholders keep the
    file name; their attributes tell that reading them requires a download.
    Always False on other systems, where placeholders have a suffix
    instead (see :func:`pending_files`).
    """
    try:
        attributes = getattr(os.stat(path), "st_file_attributes", 0)
    except OSError:
        return False
    return bool(attributes & _ONLINE_ONLY_ATTRIBUTES)


def pending_files(directory: Path, suffix: str = ".json") -> list[Path]:
    """Item files of ``directory`` that are not downloaded yet.

    :return: suffix placeholders (``x.json.nextcloud``) and Windows
        online-only files, sorted.
    """
    directory = Path(directory)
    if not directory.is_dir():
        return []
    pending = []
    for path in directory.iterdir():
        name = path.name
        if (
            any(name.endswith(suffix + ph) for ph in PLACEHOLDER_SUFFIXES)
            or name.endswith(suffix)
            and not name.startswith(".")
            and is_online_only(path)
        ):
            pending.append(path)
    return sorted(pending)


@dataclass(frozen=True)
class LibraryStatus:
    """How a library folder is shared.

    :ivar kind: ``"missing"``, ``"local"`` (not synchronised: shared with
        nobody), ``"nextcloud"`` (inside a folder of the desktop client) or
        ``"file_provider"`` (macOS virtual-files client).
    :ivar folder: the synchronised folder (``"nextcloud"`` only).
    :ivar pending: number of item files (drones...) not downloaded yet.
    """

    kind: str
    folder: SyncFolder | None = None
    pending: int = 0

    @property
    def needs_offline(self) -> bool:
        """True if files may be missing offline (virtual files in use)."""
        return (
            self.pending > 0
            or (self.folder is not None and self.folder.uses_virtual_files)
            or self.kind == "file_provider"
        )


def library_status(
    root: Path, folders: list[SyncFolder], subfolders=None
) -> LibraryStatus:
    """Describe how the library folder ``root`` is shared on this computer.

    :param subfolders: item folders checked for files not downloaded;
        defaults to every item folder known in this session (see
        core/library.py, including those registered by other plugins).
    """
    if subfolders is None:
        # Imported here: core/library.py does not depend on this module.
        from Telepilot_FR.core.library import item_folders

        subfolders = item_folders()
    root = Path(root)
    if not root.is_dir():
        return LibraryStatus("missing")
    pending = sum(len(pending_files(root / sub)) for sub in subfolders)
    folder = sync_folder_for(root, folders)
    if folder is not None:
        return LibraryStatus("nextcloud", folder, pending)
    if is_macos_file_provider(root):
        return LibraryStatus("file_provider", None, pending)
    return LibraryStatus("local", None, pending)
