#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Take the screenshots of Télépilote FR in QGIS (``make screenshots``).

QGIS is started once per language of the plugin (every translation found in
``resources/i18n``, and English) on a *throw-away profile*, with this
working tree and an invented team (drones, pilots, zone, missions, flights).
The everyday profiles, their libraries and their API keys are neither read
nor shown. The pictures are taken by ``screenshots_qgis.py``, which runs
inside QGIS; this file prepares the profile, waits, and says what was taken.

The network is needed: the map, the checks, the profile and the weather come
from the real services, on the day the pictures are taken.

Examples::

    python3 scripts/screenshots.py                     # every language
    python3 scripts/screenshots.py --lang fr --only mission weather
    python3 scripts/screenshots.py --hidden            # in a hidden screen
    python3 scripts/screenshots.py --theme "Night Mapping" --scale 2
    python3 scripts/screenshots.py --qgis /usr/bin/qgis4
    python3 scripts/screenshots.py --docs              # those taken: in help/

Only the standard library is used, so the script runs with any Python 3.9+.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import qgis_profile  # noqa: E402 - next to this file

#: Name of the profile in the temporary folder.
PROFILE = "screenshots"

#: Language of the source texts: it has no translation file.
SOURCE_LANGUAGE = "en"

#: QGIS locale of a language, when the language alone is not enough (dates).
LOCALES = {"fr": "fr_FR", "en": "en_US"}

#: Size of every picture, in pixels.
SIZE = "1280x960"

#: The invented place: vineyards between the Pic Saint-Loup and the Hortus
#: (Hérault), in a protected area.
PLACE = "3.8400,43.7900"

#: Pictures shown by the pages of the documentation, one folder per language.
HELP = HERE.parent / "help"
HELP_PICTURES = "img/screenshots"

#: What the scripts tell each other (one JSON text in this variable).
VARIABLE = "TELEPILOTE_FR_SCREENSHOTS"
REPORT = "report.json"


def languages(package: Path) -> list[str]:
    """Languages of the plugin: English and each ``<name>_<language>.ts``.

    A translation added to the plugin is photographed without any change here.
    """
    files = package.glob("resources/i18n/*.ts")
    return sorted({SOURCE_LANGUAGE, *(file.stem.rsplit("_", 1)[1] for file in files)})


def not_compiled(package: Path, asked: list[str]) -> list[str]:
    """Languages asked whose ``.qm`` file is missing: they would be English."""
    folder = package / "resources" / "i18n"
    return [
        lang
        for lang in asked
        if lang != SOURCE_LANGUAGE and not list(folder.glob(f"*_{lang}.qm"))
    ]


def pictures_of_the_docs(help_folder: Path) -> list[str]:
    """Pictures that the pages show, as ``fr/zones.png``."""
    link = re.compile(re.escape(HELP_PICTURES) + r"/([a-z_A-Z]+/[\w-]+\.png)")
    pages = help_folder.glob("*.md")
    return sorted(
        {name for page in pages for name in link.findall(page.read_text("utf-8"))}
    )


def png_size(file: Path) -> tuple[int, int]:
    """Width and height written at the start of a PNG file."""
    return struct.unpack(">II", file.read_bytes()[16:24])


def to_docs(taken: Path, help_folder: Path = HELP) -> bool:
    """Copy to the documentation the pictures its pages show.

    All or none: pages of two languages with pictures of two days would not
    match. The size is checked, against pictures of an older run. With
    ``pngquant`` installed they weigh about three times less, which counts in a
    Git repository, where each new set adds to the others.
    """
    names = pictures_of_the_docs(help_folder)
    size = tuple(int(value) for value in SIZE.split("x"))
    wrong = []
    for name in names:
        if not (taken / name).is_file():
            wrong.append(f"{name}: not taken")
        elif png_size(taken / name) != size:
            wrong.append(f"{name}: not {SIZE}")
    if wrong:
        print(f"Nothing copied from {taken}:", *wrong, sep="\n  ")
        print('Run "make screenshots" first.')
        return False
    folder = help_folder / HELP_PICTURES
    shutil.rmtree(folder, ignore_errors=True)
    for name in names:
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(taken / name, target)
    lighter = shutil.which("pngquant")
    if lighter:
        files = [str(folder / name) for name in names]
        options = ["--force", "--ext", ".png", "--skip-if-larger", "--strip"]
        # Another code than 0 only says that a file was left as it was.
        subprocess.run([lighter, *options, "--", *files], check=False)
    else:
        print("pngquant is not installed: the pictures are copied as they are.")
    weight = sum((folder / name).stat().st_size for name in names) / 1e6
    print(f"{len(names)} picture(s), {weight:.1f} MB, in {folder}")
    print("Look at them, then add this folder to Git.")
    return True


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(
        description="Take the screenshots of Télépilote FR in QGIS, on a "
        "throw-away profile with an invented team."
    )
    known = languages(qgis_profile.find_plugin_package(HERE.parent))
    parser.add_argument(
        "--lang",
        nargs="+",
        choices=known,
        default=known,
        help="languages (all those of the plugin by default)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=HERE.parent / "screenshots",
        help="folder of the pictures, one sub-folder per language",
    )
    parser.add_argument(
        "--docs",
        action="store_true",
        help="take nothing: copy the pictures already taken to the documentation",
    )
    parser.add_argument(
        "--only",
        nargs="+",
        default=[],
        metavar="WORD",
        help="only the pictures whose name contains one of these words",
    )
    parser.add_argument("--qgis", default="qgis", help="QGIS program to start")
    parser.add_argument("--theme", default="", help='QGIS theme, as "Night Mapping"')
    parser.add_argument(
        "--size", default=SIZE, help=f"size of the pictures, in pixels ({SIZE})"
    )
    parser.add_argument(
        "--panels",
        action="store_true",
        help="also the panel alone, at its own size (<name>-panel.png)",
    )
    parser.add_argument(
        "--scale", type=float, default=1, help="2 for pictures twice as fine"
    )
    parser.add_argument(
        "--place", default=PLACE, help="longitude,latitude of the invented zone"
    )
    parser.add_argument(
        "--sia", type=Path, help="UAS zones of the SIA (ZIP or JSON) to import"
    )
    parser.add_argument(
        "--hidden",
        action="store_true",
        help="in a virtual screen (Linux, needs xvfb-run)",
    )
    parser.add_argument(
        "--timeout", type=int, default=900, help="seconds given to each language"
    )
    args = parser.parse_args(argv)
    try:
        args.size = [int(value) for value in args.size.lower().split("x")]
        args.place = [float(value) for value in args.place.split(",")]
        if len(args.size) != 2 or len(args.place) != 2:
            raise ValueError
    except ValueError:
        parser.error("--size is like 1280x960, --place like 3.84,43.79")
    if args.sia and not args.sia.is_file():
        parser.error(f"no such file: {args.sia}")
    return args


def make_profile(base: Path, locale: str) -> Path:
    """Write the throw-away profile under ``base`` and return it.

    The settings are written for QGIS 3 and QGIS 4, each reads its own. The
    plugin is copied, not linked: nothing is written in the working tree.
    """
    profile = base / "profiles" / PROFILE
    plugins = profile / "python" / "plugins"
    plugins.mkdir(parents=True)
    package = qgis_profile.find_plugin_package(HERE.parent)
    shutil.copytree(package, plugins / package.name, ignore=qgis_profile.COPY_IGNORE)
    settings = qgis_profile.build_settings(locale, [package.name])
    # The first steps are opened by the script, not by the start of QGIS.
    settings += "\n[telepilote_fr]\nfirst_steps_seen=true\n"
    for major in (3, 4):
        file = qgis_profile.settings_file(profile, major)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(settings, encoding="utf-8")
    startup = qgis_profile.build_startup()
    (profile / "python" / "startup.py").write_text(startup, encoding="utf-8")
    return profile


def command(args: argparse.Namespace, base: Path) -> list[str]:
    """The command line that starts QGIS on the profile, with the script."""
    line = [args.qgis, "--nologo", "--noversioncheck"]
    line += ["--profiles-path", str(base), "--profile", PROFILE]
    line += ["--code", str(HERE / "screenshots_qgis.py")]
    if args.hidden:
        width, height = (round(value * args.scale) + 100 for value in args.size)
        screen = f"-screen 0 {width}x{height}x24"
        line = ["xvfb-run", "-a", "-s", screen, *line]
    return line


def take(args: argparse.Namespace, lang: str) -> bool:
    """Take the pictures in one language; False if one is missing."""
    out = args.out.expanduser().resolve() / lang
    out.mkdir(parents=True, exist_ok=True)
    report = out / REPORT
    report.unlink(missing_ok=True)
    base = Path(tempfile.mkdtemp(prefix="telepilote-screenshots-"))
    try:
        profile = make_profile(base, LOCALES.get(lang, lang))
        order = {
            "profile": str(profile),
            "team": str(base / "Nextcloud" / "Drones"),
            "out": str(out),
            "report": str(report),
            "lang": lang,
            "only": args.only,
            "theme": args.theme,
            "size": args.size,
            "scale": args.scale,
            "panels": args.panels,
            "place": args.place,
            "sia": str(args.sia.resolve()) if args.sia else "",
        }
        env = {**os.environ, VARIABLE: json.dumps(order)}
        if args.scale != 1:
            env["QT_SCALE_FACTOR"] = str(args.scale)
        print(f"[{lang}] QGIS is starting, leave its window alone…", flush=True)
        log = out / "qgis.log"
        with log.open("wb") as stream:
            try:
                subprocess.run(
                    command(args, base),
                    env=env,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    timeout=args.timeout,
                    check=False,
                )
            except FileNotFoundError as exc:
                sys.exit(f"Program not found: {exc.filename} (see --qgis, --hidden)")
            except subprocess.TimeoutExpired:
                print(f"[{lang}] stopped after {args.timeout} s (--timeout)")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return tell(lang, out, report, log)


def tell(lang: str, out: Path, report: Path, log: Path) -> bool:
    """Say what was taken, and why the rest was not."""
    if not report.is_file():
        print(f"[{lang}] no picture taken: QGIS did not answer, see {log}")
        return False
    done = json.loads(report.read_text(encoding="utf-8"))
    for name in done["taken"]:
        print(f"  ok   {name}")
    for name, reason in done["notes"]:
        print(f"  !    {name}: {reason}")
    for name, reason in done["failed"]:
        print(f"  FAIL {name}: {reason}")
    complete = done["finished"] and not done["failed"]
    if complete:
        report.unlink()
        log.unlink(missing_ok=True)
    elif not done["finished"]:
        print(f"[{lang}] QGIS stopped before the end, see {log}")
    print(f"[{lang}] {len(done['taken'])} picture(s) in {out}")
    return complete


def main(argv: list[str] | None = None) -> int:
    """Take the pictures of every language asked."""
    args = parse_args(argv)
    if args.docs:
        return 0 if to_docs(args.out.expanduser().resolve()) else 1
    package = qgis_profile.find_plugin_package(HERE.parent)
    missing = not_compiled(package, args.lang)
    if missing:
        sys.exit(f'Not compiled: {", ".join(missing)}. Run "make i18n-compile" first.')
    results = [take(args, lang) for lang in args.lang]
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
