# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Asks Météo-France the rasters of one AROME map (core/arome.py).

A wind map needs 2 rasters (the wind components), 3 at 10 m (with the
gusts), the other maps one; they are asked one after the other through
QGIS's network manager, without blocking.
The service allows a limited number of requests a minute, so:

* one map is asked at a time (:attr:`AromeLoader.busy`);
* the rasters of the maps already asked are kept in memory, so that coming
  back to an hour or a height asks nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

from Telepilot_FR.core import arome
from Telepilot_FR.toolbelt.compat import qenum

#: Maps kept in memory.
CACHE_SIZE = 60


def fetch(url: str, key: str, done) -> None:
    """Ask ``url`` with the key, through QGIS's network manager (proxy,
    SSL); ``done(status, content, error)`` is called in the main thread,
    ``status`` 0 when nothing answered."""
    request = QNetworkRequest(QUrl(url))
    request.setRawHeader(b"apikey", key.encode("ascii", "ignore"))
    reply = QgsNetworkAccessManager.instance().get(request)

    def finished():
        status = reply.attribute(
            qenum(QNetworkRequest, "Attribute.HttpStatusCodeAttribute")
        )
        content = bytes(reply.readAll())
        error = "" if status == 200 else reply.errorString()
        reply.deleteLater()
        done(int(status or 0), content, error)

    reply.finished.connect(finished)


def read_raster(content: bytes):
    """(values as rows from north to south, geotransform) of the first band
    of a GeoTIFF held in memory.

    :raises ValueError: if it is not a raster.
    """
    # Imported here: GDAL's Python module is in every QGIS, but not in the
    # plain Python that only checks that the modules of the plugin import.
    from osgeo import gdal

    path = f"/vsimem/telepilote_fr_arome_{id(content)}.tif"
    gdal.FileFromMemBuffer(path, content)
    try:
        dataset = gdal.Open(path)
        if dataset is None:
            raise ValueError("Not a raster")
        values = dataset.GetRasterBand(1).ReadAsArray().tolist()
        geotransform = tuple(dataset.GetGeoTransform())
        dataset = None
    except RuntimeError as exc:  # GDAL with exceptions on
        raise ValueError(str(exc)) from exc
    finally:
        gdal.Unlink(path)
    return values, geotransform


@dataclass(frozen=True)
class Rasters:
    """The rasters of one map."""

    u: list
    v: list
    gusts: list | None
    geotransform: tuple
    #: Run of the model they come from.
    run: datetime


@dataclass(frozen=True)
class Grid:
    """The raster of one map other than the wind."""

    values: list
    geotransform: tuple
    #: Run of the model it comes from.
    run: datetime


@dataclass(frozen=True)
class Failure:
    """Why there is no map: a kind of core/arome.py (``ERROR_*``, or
    ``"range"``: the model does not go that far) and the service's words."""

    kind: str
    detail: str = ""


class AromeLoader:
    """Asks the rasters of a map, one map at a time."""

    def __init__(self, request=None, now=None):
        """
        :param request: ``request(url, key, done)`` (:func:`fetch`; the
            tests give their own).
        :param now: gives the current time (for the tests).
        """
        self._request = request or fetch
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._cache: dict = {}
        self.busy = False

    def cached(
        self, valid: datetime, height: int | None, area, kind: str = arome.KIND_WIND
    ) -> Rasters | Grid | None:
        return self._cache.get((kind, valid, height, area))

    def load(
        self,
        valid: datetime,
        height: int | None,
        area,
        key: str,
        done,
        kind: str = arome.KIND_WIND,
    ) -> bool:
        """Give ``done`` the :class:`Rasters` of a wind map, the
        :class:`Grid` of another one, or a :class:`Failure`; at once when
        they are kept in memory.

        :return: False if another map is being asked (nothing is done).
        """
        found = self.cached(valid, height, area, kind)
        if found is not None:
            done(found)
            return True
        if self.busy:
            return False
        runs = arome.candidate_runs(valid, self._now())
        if not runs:
            done(Failure("range"))
            return True
        self.busy = True
        self._next_run(runs, (kind, valid, height, area), key, done)
        return True

    def _next_run(self, runs, job, key, done) -> None:
        asked = list(arome.requests(job[0], job[2]))
        self._next_raster(runs, job, key, done, asked, [])

    def _next_raster(self, runs, job, key, done, asked, rasters) -> None:
        kind, valid, _height, area = job
        if not asked:
            if kind == arome.KIND_WIND:
                gusts = rasters[2][0] if len(rasters) > 2 else None
                result = Rasters(
                    rasters[0][0], rasters[1][0], gusts, rasters[0][1], runs[0]
                )
            else:
                result = Grid(rasters[0][0], rasters[0][1], runs[0])
            if len(self._cache) >= CACHE_SIZE:
                self._cache.pop(next(iter(self._cache)))
            self._cache[job] = result
            self.busy = False
            done(result)
            return
        name, level, suffix = asked[0]
        url = arome.url(name, runs[0], valid, level, area, suffix)

        def received(status, content, error):
            if status == 200:
                try:
                    raster = read_raster(content)
                except ValueError as exc:
                    self._fail(Failure(arome.ERROR_SERVICE, str(exc)), done)
                    return
                self._next_raster(runs, job, key, done, asked[1:], [*rasters, raster])
                return
            kind = arome.error_kind(status)
            # The latest run may not be there, or not as far as this time:
            # the one before is asked, with all its rasters.
            if kind == arome.ERROR_MISSING and len(runs) > 1:
                self._next_run(runs[1:], job, key, done)
                return
            self._fail(Failure(kind, arome.reason(content) or error), done)

        self._request(url, key, received)

    def _fail(self, failure: Failure, done) -> None:
        self.busy = False
        done(failure)
