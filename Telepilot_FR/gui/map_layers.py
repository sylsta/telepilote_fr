# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The GeoPackage files of the map layers of the plugin (flight zones,
gui/zone_map.py; flight log, gui/flights_page.py).

The libraries are the source: a file is rewritten from them, and its layers
are read-only in the project. A file is updated *in place* through the OGR
provider (never replaced): the layers open on it stay valid, and Windows
does not let an open file be replaced anyway.

Where the files are is decided by core/map_files.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

from qgis.core import (
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsGeometry,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

from Telepilot_FR.core import map_files
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum
from Telepilot_FR.toolbelt.log_handler import WARNING, PlgLogger


class Table(NamedTuple):
    """One table of a file: its name, geometry type and fields, as in the
    address of a memory layer (``&field=name:string(120)``)."""

    name: str
    geometry: str  # "MultiPolygon" or "Point"
    fields: str

    def field_names(self) -> list[str]:
        return [
            part.split("=", 1)[1].split(":", 1)[0]
            for part in self.fields.split("&")
            if part.startswith("field=")
        ]


class MapFileError(OSError):
    """A file of the map layers could not be read or written."""


#: What was last written in each file, not to write it again when nothing
#: changed (a selection in a list redraws the layers): digest of the content,
#: then size and date of the file.
_WRITTEN: dict[str, tuple] = {}


def source(path: Path, table: Table) -> str:
    """The address of a table of a file for the OGR provider."""
    return f"{path}|layername={table.name}"


def layer_file(layer) -> Path | None:
    """The file of a layer of this module (None for another provider)."""
    if layer is None or layer.providerType() != "ogr":
        return None
    return Path(layer.source().split("|", 1)[0])


def _open(path: Path, table: Table) -> QgsVectorLayer:
    return QgsVectorLayer(source(path, table), table.name, "ogr")


def usable(path: Path, tables) -> bool:
    """Whether the file holds every table with its fields (a file of an
    earlier version of the plugin may lack some)."""
    if not Path(path).is_file():
        return False
    for table in tables:
        layer = _open(path, table)
        if not layer.isValid():
            return False
        names = set(layer.fields().names())
        if not set(table.field_names()) <= names:
            return False
    return True


def create(path: Path, tables) -> None:
    """A new, empty file with these tables (an existing one is replaced)."""
    path = Path(path)
    _WRITTEN.pop(str(path), None)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise MapFileError(str(exc)) from exc
    for index, table in enumerate(tables):
        empty = QgsVectorLayer(
            f"{table.geometry}?crs=EPSG:4326{table.fields}", table.name, "memory"
        )
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = table.name
        options.actionOnExistingFile = qenum(
            QgsVectorFileWriter,
            "ActionOnExistingFile.CreateOrOverwriteFile"
            if index == 0
            else "ActionOnExistingFile.CreateOrOverwriteLayer",
        )
        result = QgsVectorFileWriter.writeAsVectorFormatV3(
            empty, str(path), QgsCoordinateTransformContext(), options
        )
        if result[0] != qenum(QgsVectorFileWriter, "WriterError.NoError"):
            raise MapFileError(f"{path}: {result[1]}")


def _digest(tables, records) -> str:
    return json.dumps(
        [
            [
                table.name,
                [
                    [geometry.asWkt(7), attributes]
                    for geometry, attributes in records.get(table.name, [])
                ],
            ]
            for table in tables
        ],
        sort_keys=True,
        default=str,
    )


def _stamp(path: Path) -> tuple:
    try:
        stat = Path(path).stat()
    except OSError:
        return ()
    return stat.st_mtime_ns, stat.st_size


def write(path: Path, tables, records: dict) -> bool:
    """Put ``records`` (``{table name: [(geometry, {field: value}), ...]}``,
    geometries in WGS 84) in the file, made if needed, in place of what its
    tables held.

    :return: False when the file already held exactly that.
    :raises MapFileError: when it cannot be written.
    """
    path = Path(path)
    digest = _digest(tables, records)
    if _WRITTEN.get(str(path)) == (digest, _stamp(path)):
        return False
    if not usable(path, tables):
        create(path, tables)
    for table in tables:
        layer = _open(path, table)
        provider = layer.dataProvider()
        if not layer.isValid() or not provider.truncate():
            raise MapFileError(f"{path}: {table.name}")
        features = []
        for geometry, attributes in records.get(table.name, []):
            feature = QgsFeature(layer.fields())
            geometry = QgsGeometry(geometry)
            if table.geometry.startswith("Multi"):
                geometry.convertToMultiType()
            feature.setGeometry(geometry)
            for key, value in attributes.items():
                feature.setAttribute(key, value)
            features.append(feature)
        if features:
            done, _added = provider.addFeatures(features)
            if not done:
                raise MapFileError(f"{path}: {table.name}")
        del provider, layer  # the file handle is let go of
    _WRITTEN[str(path)] = (digest, _stamp(path))
    return True


def tokens(path: Path, tables) -> set:
    """The library tokens written in the file (core/map_files.py)."""
    found = set()
    for table in tables:
        layer = _open(path, table)
        index = layer.fields().indexOf(map_files.LIBRARY_FIELD)
        if layer.isValid() and index >= 0:
            found |= {str(value) for value in layer.uniqueValues(index) if value}
    return found


def _in_plugin_folder(path: Path) -> bool:
    folder = preferences.personal_root() / map_files.MAP_FOLDER
    return map_files.same_path(Path(path).parent, folder)


def put(
    project_file: str,
    name: str,
    tables,
    records: dict,
    *,
    own=(),
    current: Path | None = None,
    relocate: bool = False,
    force: bool = False,
) -> tuple[Path, bool]:
    """Write ``records`` in the file where it must be for this project.

    A file next to a project holding objects of libraries not available here
    is left as it is (copied along when the project is saved elsewhere).

    :param name: the name of the file (core/map_files.py).
    :param own: the tokens of the libraries available here.
    :param current: the file the layers read now, if any.
    :param relocate: the location was just changed in the settings.
    :param force: rewrite a file holding objects of other libraries.
    :return: ``(path, left as it was)``.
    :raises MapFileError: when the file cannot be written.
    """
    path = map_files.target(
        preferences.map_location(),
        name,
        project_file,
        preferences.personal_root(),
        current,
        relocate,
    )
    if not force:
        # The file already at the new place, then the one the layers read.
        for kept in (path, current):
            if (
                kept is None
                or not kept.is_file()
                or _in_plugin_folder(kept)
                or not map_files.foreign(tokens(kept, tables), own)
            ):
                continue
            if map_files.same_path(kept, path):
                return path, True
            # Saved in another folder: the file goes with the project.
            if not path.is_file() and not _in_plugin_folder(path):
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    map_files.copy_database(kept, path)
                    return path, True
                except OSError as exc:
                    PlgLogger.log(str(exc), WARNING)
                    return kept, True
    try:
        write(path, tables, records)
    except MapFileError as exc:
        fallback = map_files.personal_path(preferences.personal_root(), name)
        if map_files.same_path(path, fallback):
            raise
        # A folder of the project that cannot be written.
        PlgLogger.log(str(exc), WARNING)
        path = fallback
        write(path, tables, records)
    return path, False


def read_only(layer) -> None:
    """The objects are changed in the plugin, not in the layer."""
    layer.setReadOnly(True)


def point_to(layer, path: Path, table: Table) -> bool:
    """Make an existing layer read this table of this file, keeping its name
    and style.

    :return: False when the layer was invalid (file moved or missing): its
        style was not loaded then, and is to be given again.
    """
    was_valid = layer.isValid()
    if not map_files.same_path(layer_file(layer), path) or not was_valid:
        layer.setDataSource(source(path, table), layer.name(), "ogr")
    read_only(layer)
    return was_valid


def new_layer(path: Path, table: Table, name: str) -> QgsVectorLayer:
    """A read-only layer of the project on a table of a file."""
    layer = QgsVectorLayer(source(path, table), name, "ogr")
    read_only(layer)
    return layer


def reload(layer) -> None:
    """Show what the file holds now."""
    layer.dataProvider().reloadData()
    layer.updateExtents(True)
    layer.triggerRepaint()
