# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""A small SIA dataset for the QGIS tests (same data as the unit tests)."""

from test_sia import DATASET, NAME, _raw

__all__ = ["DATASET", "NAME", "raw_dataset"]


def raw_dataset() -> bytes:
    """The dataset as the SIA writes it (UTF-8 with byte order mark)."""
    return _raw()
