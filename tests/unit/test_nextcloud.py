# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Unit tests of the Nextcloud desktop client detection (no QGIS, no network)."""

from pathlib import Path

import pytest

from telepilote_fr.core import nextcloud
from telepilote_fr.core.item_store import ItemStore
from telepilote_fr.core.nextcloud import (
    SyncFolder,
    config_candidates,
    library_status,
    pending_files,
    read_sync_folders,
    sync_folder_for,
)

CONFIG = r"""[General]
clientVersion=33.0.1
showExperimentalOptions=true

[Accounts]
0\url=https://cloud.example.org
0\dav_user=sthery
0\Folders\1\localPath={main}/
0\Folders\1\targetPath=/
0\Folders\1\paused=false
0\FoldersWithPlaceholders\2\localPath={lab}/
0\FoldersWithPlaceholders\2\targetPath=/Lab
0\FoldersWithPlaceholders\2\virtualFilesMode=suffix
1\url=https://other.example.org/
1\Folders\1\localPath="/home/St\x00e9phane/Other/"
1\Folders\1\paused=true
version=2
"""


@pytest.fixture
def config(tmp_path):
    main = tmp_path / "Nextcloud"
    lab = tmp_path / "Lab"
    main.mkdir()
    lab.mkdir()
    path = tmp_path / "nextcloud.cfg"
    path.write_text(CONFIG.format(main=main.as_posix(), lab=lab.as_posix()), "utf-8")
    return path, main, lab


def test_read_sync_folders(config):
    path, main, lab = config
    folders = read_sync_folders(path)
    assert [f.local_path for f in folders] == [
        main,
        lab,
        Path("/home/Stéphane/Other"),
    ]
    assert folders[0] == SyncFolder(main, "sthery@cloud.example.org", "/", "", False)
    assert folders[1].uses_virtual_files and folders[1].remote_path == "/Lab"
    assert folders[2].paused and folders[2].account == "other.example.org"


@pytest.mark.parametrize("content", ["", "[General]\nx=1\n", "not an ini file ["])
def test_unusable_config_gives_no_folder(tmp_path, content):
    path = tmp_path / "nextcloud.cfg"
    path.write_text(content, encoding="utf-8")
    assert read_sync_folders(path) == []
    assert read_sync_folders(tmp_path / "missing.cfg") == []


def test_config_candidates_per_system(tmp_path):
    linux = config_candidates("linux", env={}, home=tmp_path)
    assert linux[0] == tmp_path / ".config" / "Nextcloud" / "nextcloud.cfg"
    xdg = config_candidates("linux", env={"XDG_CONFIG_HOME": "/xdg"}, home=tmp_path)
    assert xdg[0] == Path("/xdg/Nextcloud/nextcloud.cfg")
    windows = config_candidates("win32", env={"APPDATA": "/appdata"}, home=tmp_path)
    assert windows == [Path("/appdata/Nextcloud/nextcloud.cfg")]
    mac = config_candidates("darwin", env={}, home=tmp_path)
    assert "com.nextcloud.desktopclient" in str(mac[0])
    assert mac[1] == tmp_path / "Library/Preferences/Nextcloud/nextcloud.cfg"


def test_sync_folder_for_picks_the_deepest(config):
    path, main, lab = config
    folders = read_sync_folders(path)
    nested = SyncFolder(main / "Drones")
    (main / "Drones").mkdir()
    assert sync_folder_for(main / "Drones" / "x", [*folders, nested]) == nested
    assert sync_folder_for(main / "Team", folders).local_path == main
    assert sync_folder_for(main.parent / "NextcloudOther", folders) is None


def test_pending_files_and_listing(tmp_path):
    folder = tmp_path / "drones"
    folder.mkdir()
    (folder / "vineyard.json.nextcloud").write_text("", encoding="utf-8")
    (folder / "quarry.json.owncloud").write_text("", encoding="utf-8")
    (folder / "notes.txt.nextcloud").write_text("", encoding="utf-8")
    assert [p.name for p in pending_files(folder)] == [
        "quarry.json.owncloud",
        "vineyard.json.nextcloud",
    ]
    assert pending_files(tmp_path / "missing") == []
    # Placeholders are never read as items.
    from notes import Note

    assert ItemStore(folder, Note).list_items() == []


def test_windows_online_only_files_are_skipped(tmp_path, monkeypatch):
    from notes import Note

    store = ItemStore(tmp_path, Note)
    path = store.save(Note(name="Cloud"))
    monkeypatch.setattr(
        "telepilote_fr.core.item_store.is_online_only", lambda p: p == path
    )
    monkeypatch.setattr(nextcloud, "is_online_only", lambda p: p == path)
    assert store.list_items() == []
    assert pending_files(tmp_path) == [path]


def test_library_status(config, tmp_path):
    path, main, lab = config
    folders = read_sync_folders(path)

    assert library_status(tmp_path / "missing", folders).kind == "missing"

    local = tmp_path / "Documents" / "Drones"
    local.mkdir(parents=True)
    assert library_status(local, folders).kind == "local"

    team = main / "Drones-team"
    (team / "drones").mkdir(parents=True)
    status = library_status(team, folders)
    assert (status.kind, status.folder.local_path, status.needs_offline) == (
        "nextcloud",
        main,
        False,
    )

    lab_team = lab / "Team"
    (lab_team / "drones").mkdir(parents=True)
    (lab_team / "drones" / "m4e.json.nextcloud").write_text("", encoding="utf-8")
    status = library_status(lab_team, folders)
    assert status.pending == 1 and status.needs_offline

    provider = tmp_path / "Library" / "CloudStorage" / "Nextcloud-cloud" / "Team"
    provider.mkdir(parents=True)
    status = library_status(provider, folders)
    assert status.kind == "file_provider" and status.needs_offline
