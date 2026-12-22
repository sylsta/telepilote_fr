# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Files written whole or not at all, readable by the team.

A library is often a shared folder (Nextcloud, network drive): a file is
written beside its target then renamed, so that a crash, a synchronisation
client or a colleague never sees half of it.

``tempfile.mkstemp`` is not used: it makes files that only their owner can
read (mode 0600), and the renamed file keeps this mode. On a network drive
under Linux or macOS, the colleagues then see the file and cannot open it.
Here the file is created like any other one, with the permissions of the
folder and of the user (umask, access lists).

Pure Python, unit tested.
"""

from __future__ import annotations

import contextlib
import os
import stat
import uuid
from collections.abc import Iterator
from pathlib import Path

#: The mode that ``mkstemp`` gave to the files of the first versions: not a
#: choice of the user, not kept.
_PRIVATE = 0o600


@contextlib.contextmanager
def replacing(path: Path) -> Iterator[Path]:
    """The path of a temporary file, already created, to fill; it replaces
    ``path`` at the end of the block, and is removed if the block fails.

    It is in the same folder: ``os.replace`` is only atomic within one file
    system. The leading dot hides it from the lists of the libraries and from
    synchronisation clients, if a crash leaves it behind.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.stem}-{uuid.uuid4().hex[:8]}.tmp")
    os.close(os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666))
    try:
        yield temporary
        with contextlib.suppress(OSError):  # no such file, or not possible here
            mode = stat.S_IMODE(path.stat().st_mode)
            if mode != _PRIVATE:
                temporary.chmod(mode)  # permissions chosen by the user
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
