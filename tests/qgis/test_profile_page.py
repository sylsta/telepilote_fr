# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The Profile section of the Mission tab: the FlyPath mission read from its
layers, the LiDAR HD surface, the chart and its texts."""

import json
from urllib.parse import parse_qs, urlsplit

import pytest
from osgeo import gdal
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QRectF
from qgis.PyQt.QtGui import QImage, QPainter
from qt_helpers import destroy

from Telepilot_FR.core import flypath, lidar, profile, verification
from Telepilot_FR.core.zone import FlightZone
from Telepilot_FR.gui import profile_page
from Telepilot_FR.gui.profile_page import ProfilePage
from Telepilot_FR.toolbelt.compat import qenum

LON, LAT = 3.8767, 43.6108
EAST = 3.8867  # about 805 m towards the east


@pytest.fixture
def project():
    project = QgsProject()
    yield project
    project.clear()


def _flypath_layers(project, kind="waypoints"):
    """FlyPath's group and waypoint layer, as FlyPath 7 makes them: two
    flights, the waypoints of the first written out of order."""
    group = project.layerTreeRoot().addGroup("FlyPath")
    group.setCustomProperty("flypath_group", True)
    layer = QgsVectorLayer(
        "Point?crs=EPSG:4326&field=seq:integer&field=wp_type:string(10)"
        "&field=mission:integer&field=ground_elevation_m:double"
        "&field=flight_height_m:double&field=display_offset:string(10)",
        "FlyPath — Waypoints",
        "memory",
    )
    if kind:
        layer.setCustomProperty("flypath_kind", kind)
    rows = [
        (2, 0, EAST, 70.0),
        (1, 0, LON, 60.0),
        (1, 1, EAST, None),
        (2, 1, EAST, None),
        (3, 1, LON, None),
    ]
    features = []
    for seq, mission, lon, height in rows:
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, LAT)))
        feature.setAttribute("seq", seq)
        feature.setAttribute("mission", mission)
        if height is not None:
            feature.setAttribute("flight_height_m", height)
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer, False)
    group.addLayer(layer)
    return layer


def test_flights_of_the_flypath_mission(qgis_app, project):
    assert profile_page.flypath_flights(project) == []
    _flypath_layers(project)
    flights = profile_page.flypath_flights(project)
    assert len(flights) == 2
    first, second = flights
    # In the order of their sequence number, with their heights; NULL
    # heights (no terrain follow) are None.
    assert [(w.lon, w.height_m) for w in first] == [(LON, 60.0), (EAST, 70.0)]
    assert len(second) == 3 and {w.height_m for w in second} == {None}


def test_older_flypath_without_kind(qgis_app, project):
    _flypath_layers(project, kind="")
    assert len(profile_page.flypath_flights(project)) == 2


def test_enterprise_drone_is_read_along_its_line(qgis_app, project, monkeypatch):
    # FlyPath draws only the take-off point of each flight for a DJI
    # Enterprise drone in System mode: the flight is its path line.
    page = ProfilePage(project=project, altitude=lambda: 30)
    try:
        assert page.flight_combo.count() == 0
        group = project.layerTreeRoot().addGroup("FlyPath")
        group.setCustomProperty("flypath_group", True)
        points = QgsVectorLayer(
            "Point?crs=EPSG:4326&field=seq:integer&field=mission:integer"
            "&field=flight_height_m:double",
            "FlyPath — Waypoints",
            "memory",
        )
        points.setCustomProperty("flypath_kind", "waypoints")
        start = QgsFeature(points.fields())
        start.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(LON, LAT)))
        start.setAttribute("seq", 1)
        start.setAttribute("mission", 0)
        points.dataProvider().addFeatures([start])
        path = QgsVectorLayer(
            "LineString?crs=EPSG:4326&field=id:integer&field=mission:integer",
            "FlyPath — Path",
            "memory",
        )
        path.setCustomProperty("flypath_kind", "path")
        line = QgsFeature(path.fields())
        line.setGeometry(
            QgsGeometry.fromPolylineXY(
                [QgsPointXY(LON, LAT), QgsPointXY(EAST, LAT), QgsPointXY(LON, LAT)]
            )
        )
        line.setAttributes([0, 0])
        path.dataProvider().addFeatures([line])
        for layer in (points, path):
            project.addMapLayer(layer, False)
            group.addLayer(layer)
        # Read by itself, without the section being shown again.
        assert page._read_timer.isActive()
        page.read_mission()
        assert page.flight_combo.itemText(0) == "Flight 1 (3 waypoints)"
        (flight,) = profile_page.flypath_flights(project)
        assert [w.lon for w in flight] == pytest.approx([LON, EAST, LON])
        assert not flight.heights_unknown

        # With terrain follow, the heights kept by the panel…
        points.dataProvider().changeAttributeValues({1: {2: 40.0}})
        heights = [40.0, 55.0, 42.0]
        monkeypatch.setattr(flypath, "preview_heights", lambda number: heights)
        (flight,) = profile_page.flypath_flights(project)
        assert [w.height_m for w in flight] == heights
        # … or, when they are not those of this line, none and a warning.
        heights = [12.0, 55.0, 42.0]
        (flight,) = profile_page.flypath_flights(project)
        assert flight.heights_unknown and {w.height_m for w in flight} == {None}
    finally:
        page.shutdown()
        destroy(page)


def _fetch(url):
    """Ground from 100 to 180 m eastwards, a power line in the middle."""
    query = parse_qs(urlsplit(url).query)
    if url.startswith(profile.ALTI_URL):
        lons = [float(v) for v in query["lon"][0].split("|")]
        return json.dumps(
            {"elevations": [100 + (lon - LON) / (EAST - LON) * 80 for lon in lons]}
        ).encode()
    features = []
    if query["TYPENAMES"][0] == verification.POWER_LINES_TYPE:
        from Telepilot_FR.core.offline import lonlat_to_mercator

        x, y = lonlat_to_mercator((LON + EAST) / 2, LAT)
        features.append(
            {
                "type": "Feature",
                "properties": {"voltage": "63 kV"},
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[x, y - 300], [x, y + 300]],
                },
            }
        )
    return json.dumps({"type": "FeatureCollection", "features": features}).encode()


class SyncRunner:
    def __init__(self, fail=""):
        self.calls = []
        self.fail = fail

    def __call__(self, waypoints, height, on_done):
        self.calls.append((waypoints, height))
        if self.fail:
            on_done(None, self.fail)
        else:
            on_done(profile.run(waypoints, height, _fetch), "")


def test_page_computes_and_describes(qgis_app):
    flights = [
        [profile.Waypoint(LON, LAT), profile.Waypoint(EAST, LAT)],
        [profile.Waypoint(LON, LAT, 50), profile.Waypoint(EAST, LAT, 250)],
    ]
    runner = SyncRunner()
    page = ProfilePage(runner=runner, flights=lambda: flights, altitude=lambda: 50)
    try:
        assert page.flight_combo.count() == 2
        assert page.flight_combo.itemText(0) == "Flight 1 (2 waypoints)"
        # The altitude set in FlyPath for the waypoints without height.
        assert page.height_spin.value() == 50
        # A height typed here is kept when the mission is read again.
        page.height_spin.setValue(55)
        page.read_mission()
        assert page.height_spin.value() == 55
        page.height_spin.setValue(50)
        assert page.compute()
        assert runner.calls[0] == (flights[0], 50)
        summary = page.summary_label.text()
        assert "take-off at 100 m" in summary
        assert "from -30 to 50 m above the ground" in summary
        assert "Power line 63 kV crossed at" in summary
        assert "No LiDAR HD surface model" in summary
        # Below the ground at the end: a warning.
        assert page.warning_label.isVisibleTo(page)
        assert "goes into the ground" in page.warning_label.text()

        # The second flight climbs to 250 m above the take-off point.
        page.flight_combo.setCurrentIndex(1)
        page.compute()
        assert "Above the limit of 120 m (open category)" in page.warning_label.text()
        assert page.chart.ranges()[3]  # the 120 m line is drawn

        # The chart draws itself in an image.
        image = QImage(400, 240, qenum(QImage, "Format.Format_ARGB32"))
        painter = QPainter(image)
        page.chart.paint(painter, QRectF(0, 0, 400, 240))
        painter.end()
        assert "Ground: " in page.chart.describe_at(400)
    finally:
        page.shutdown()
        destroy(page)


def test_page_without_mission_or_network(qgis_app):
    page = ProfilePage(
        runner=SyncRunner("HTTP 503"), flights=list, altitude=lambda: None
    )
    try:
        assert not page.compute_button.isEnabled()
        assert "No FlyPath mission shown" in page.status_label.text()
        assert page.height_spin.value() == profile_page.DEFAULT_HEIGHT_M
        assert not page.compute()
    finally:
        destroy(page)
    zone = FlightZone(name="Bosquet <b>")
    page = ProfilePage(flights=list, altitude=lambda: None, zone=lambda: zone)
    try:
        assert "flight zone “Bosquet <b>” alone" in page.status_label.text()
    finally:
        destroy(page)
    flights = [[profile.Waypoint(LON, LAT), profile.Waypoint(EAST, LAT)]]
    page = ProfilePage(
        runner=SyncRunner("HTTP 503"), flights=lambda: flights, altitude=lambda: None
    )
    try:
        page.compute()
        assert page.status_label.text() == "The profile failed: HTTP 503."
    finally:
        destroy(page)


def test_surface_from_downloaded_mns(qgis_app, personal_root, tmp_path):
    to_l93 = QgsCoordinateTransform(
        QgsCoordinateReferenceSystem("EPSG:4326"),
        QgsCoordinateReferenceSystem("EPSG:2154"),
        QgsProject.instance(),
    )
    start = to_l93.transform(QgsPointXY(LON, LAT))
    x0, y0 = int(start.x()) - 100, int(start.y()) + 100
    # A surface model 400 m wide, at 120 m, over the first half of the path.
    folder = lidar.new_download_folder(personal_root, "test")
    (folder / "mns").mkdir(parents=True)
    path = folder / "mns" / "mns.tif"
    dataset = gdal.GetDriverByName("GTiff").Create(
        str(path), 40, 40, 1, gdal.GDT_Float32
    )
    dataset.SetGeoTransform((x0, 10, 0, y0, 0, -10))
    dataset.SetProjection(QgsCoordinateReferenceSystem("EPSG:2154").toWkt())
    dataset.GetRasterBand(1).Fill(120.0)
    dataset = None
    lidar.write_download(
        lidar.Download(
            name="test",
            folder=folder,
            box_l93=(x0, y0 - 400, x0 + 400, y0),
            vrts={"mns": "mns/mns.tif"},
        )
    )
    samples = profile.sample_path(
        [profile.Waypoint(LON, LAT), profile.Waypoint(EAST, LAT)], 50
    )
    values = profile_page.mns_sampler()(samples)
    assert values[0] == pytest.approx(120)
    assert values[-1] is None  # beyond the model
    # No download: no surface at all.
    assert profile_page.mns_sampler(tmp_path / "empty")(samples) is None


def test_height_limit_and_flight_zone(qgis_app):
    """The limit of the flight zone or of a drone restriction, the path
    compared with the outline of the zone, and the part of the PDF sheet."""
    from Telepilot_FR.core.zone import FlightZone

    flights = [[profile.Waypoint(LON, LAT), profile.Waypoint(EAST, LAT)]]
    half = 0.0002
    zone = FlightZone(
        name="Vignes",
        max_height_m=40,
        outline=[
            (LON - 0.0003, LAT - half),
            ((LON + EAST) / 2, LAT - half),
            ((LON + EAST) / 2, LAT + half),
            (LON - 0.0003, LAT + half),
        ],
    )
    restriction, ceiling = [], []
    page = ProfilePage(
        runner=SyncRunner(),
        flights=lambda: flights,
        altitude=lambda: 50,
        zone=lambda: zone,
        restriction_height=lambda: restriction[0] if restriction else None,
        restriction_ceiling=lambda: ceiling[0] if ceiling else None,
    )
    try:
        assert page.sheet_part() is None  # nothing computed yet
        page.compute()
        warnings = page.warning_label.text()
        assert "Above the limit of 40 m (flight zone 'Vignes') from 0 to" in warnings
        assert "The path leaves the flight zone 'Vignes' from" in warnings
        assert "Height limit: 40 m above the ground (flight zone 'Vignes')" in (
            page.summary_label.text()
        )
        assert page.chart.limit_m == 40
        title, image, part_warnings, lines = page.sheet_part()
        assert title == "Profile of flight 1 of the FlyPath mission"
        assert image.width() == 1200 and not image.isNull()
        assert part_warnings and lines

        # A lower restriction found by the checks; a larger zone, inside.
        restriction.append(30)
        zone.outline = [
            (LON - 0.0003, LAT - half),
            (EAST + 0.001, LAT - half),
            (EAST + 0.001, LAT + half),
            (LON - 0.0003, LAT + half),
        ]
        page.compute()
        assert "drone restriction found by the checks" in page.warning_label.text()
        summary = page.summary_label.text()
        assert "The path stays inside the flight zone 'Vignes'." in summary
        assert "from the edge of the zone" not in summary  # 22 m away

        # Near an aerodrome: 20 m above its reference altitude of 120 m, so
        # at most 140 m of altitude whatever the ground; the drone flies at
        # 150 m (50 m above the take-off point, at 100 m).
        restriction.clear()
        zone.max_height_m = None
        ceiling.append(profile.Ceiling(20, 120))
        page.compute()
        assert (
            "Above the altitude of 140 m allowed near the aerodrome (20 m above "
            "its reference altitude of 120 m) from 0 to"
        ) in page.warning_label.text()
        assert (
            "Near an aerodrome: 20 m above its reference altitude of 120 m"
        ) in page.summary_label.text()
        assert page.chart.limit.ceiling == profile.Ceiling(20, 120)
        line = page.chart.limit_line()
        assert line[0] == pytest.approx(140) and line[-1] == pytest.approx(140)
    finally:
        page.shutdown()
        destroy(page)


def test_a_profile_planned_again_is_not_used(qgis_app):
    """The route or the height changed since: said, and left out of the sheet."""
    first = [profile.Waypoint(LON, LAT), profile.Waypoint(EAST, LAT)]
    flights = [first]
    samples = profile.sample_path(first, 60)
    surface = [105.0] * 5 + [None] * (len(samples) - 5)
    result = profile.Profile(samples, [50.0] * len(samples), surface=surface)
    page = ProfilePage(
        runner=lambda _points, _height, done: done(result, ""),
        flights=lambda: flights,
        altitude=lambda: 60,
    )
    try:
        assert page.compute() and page.sheet_part() is not None
        warnings = page.texts(result)[0]
        assert any("5 m above buildings" in text for text in warnings)
        assert any("% of the path only" in text for text in warnings)
        page.height_spin.setValue(80)
        assert page.is_stale() and page.sheet_part() is None
        assert "compute it again" in page.warning_label.text()
        page.height_spin.setValue(60)
        assert not page.is_stale()
        # Planned again elsewhere, then removed from the map.
        flights[0] = [profile.Waypoint(LON, LAT + 0.01), profile.Waypoint(EAST, LAT)]
        assert page.sheet_part() is None
        flights.clear()
        assert page.sheet_part() is not None
    finally:
        page.shutdown()
        destroy(page)
