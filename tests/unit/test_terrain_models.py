# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Which terrain model covers a place."""

from Telepilot_FR.core import lidar, terrain_models

BOX = (770_200.0, 6_279_200.0, 771_800.0, 6_279_800.0)  # two tiles
TILES = ("0770_6280", "0771_6280")


def _download(tmp_path, name, product, tiles):
    folder = tmp_path / name
    folder.mkdir()
    (folder / f"{product}.vrt").touch()
    return lidar.Download(
        name=name,
        folder=folder,
        files={product: [f"{product}/LHD_{t}_X.tif" for t in tiles]},
        vrts={product: f"{product}.vrt"},
    )


def test_the_finest_ground_model_with_every_tile(tmp_path):
    rge = _download(tmp_path, "rge", lidar.RGE_ALTI, TILES)
    part = _download(tmp_path, "part", "mnt", TILES[:1])  # a tile is missing
    surface = _download(tmp_path, "surface", "mns", TILES)
    found = terrain_models.best_model([surface, part, rge], BOX)
    assert (found.name, found.product) == ("rge", lidar.RGE_ALTI)
    full = _download(tmp_path, "full", "mnt", TILES)
    found = terrain_models.best_model([rge, full], BOX)
    assert (found.name, found.product) == ("full", "mnt")
    assert found.path == full.folder / "mnt.vrt"
    # One tile is enough for a smaller place.
    small = (770_200.0, 6_279_200.0, 770_300.0, 6_279_300.0)
    assert terrain_models.best_model([part], small).name == "part"
    # The files were deleted by hand; the surface is never the ground.
    (full.folder / "mnt.vrt").unlink()
    assert terrain_models.best_model([full, surface], BOX) is None


def test_names_of_the_tiles_of_the_rge_alti():
    """The file of a tile carries its name: the coverage relies on it."""
    for product in (lidar.RGE_ALTI, lidar.RGE_ALTI_5M):
        url = lidar.rge_alti_url(TILES[0], product)
        assert TILES[0] in lidar.file_name(url, "")


def test_lambert93():
    assert terrain_models.in_lambert93(BOX)
    assert not terrain_models.in_lambert93((-9e6, 1.0, -8e6, 2.0))
    assert terrain_models.grown((1, 2, 3, 4), 1) == (0, 1, 4, 5)
