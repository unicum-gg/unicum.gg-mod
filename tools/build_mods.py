"""Build one .wotmod per mod, and one zip per hub page.

    python tools/build_mods.py --version 1.0.0

Writes, for the mods declared in tools/mods.py:

  dist/mods/gg.unicum_<version>.wotmod             the core: every mod needs it
  dist/mods/gg.unicum.statistics_<version>.wotmod  one per mod
  ...
  dist/mods/gg.unicum.<mod>_<version>_wot_<client>.zip
                                                   one per hub page, laid out
                                                   as the game folder and
                                                   carrying THREE archives:
                                                   the mod, the core, and
                                                   openwg_gameface
                                                   (not for a mod in
                                                   development: see below)

This module is also where "what a mod's archive holds" is decided, ONCE.
`tools/build_release.py` imports `build_all` from here and wraps the same
archives in the pack's zip, which carries every shipped one instead of a
page's three; it holds no copy of the staging, the member list or the meta.xml.
Through 0.12.0 it held its own copy, and built an eighth archive -- one fat
`gg.unicum_<version>.wotmod` with every mod inside it, under the same file
name and the same id as the core's archive here. That archive is gone, and
`gg.unicum_<version>.wotmod` now means one thing everywhere: the core.

WHY dist/mods/ AND NOT dist/

dist/ holds the pack's zip, the one download the pack's page serves. Everything
a per-mod page needs -- its zip, and the archives that zip is assembled from --
sits under dist/mods/. That is the split `tools/publish_hub.py` already reads
when it picks the file to upload ("The pack's zip sits in dist/, a mod's in
dist/mods/"), so keeping it means the publisher needs no change to reach a page.
There are five pages today: the pack's, and one each for statistics, twitch,
reload and skirmish. The minimap is waiting for a title, and the restyle is in
development, which `mods.py` keeps as two different facts.

A MOD IN DEVELOPMENT: THE ARCHIVE, NEVER THE ZIP

This is the LOCAL tool, and it builds every mod in the manifest, the ones
`mods.IN_DEVELOPMENT` names included -- that is how an unfinished mod gets
tested exactly as a player would receive it, and `--only restyle` is the usual
way to ask for just that one. What it does not write for one is the hub zip,
because there is nowhere to send it: `mods.py` refuses to let a mod in
development carry a hub page at all, and `tools/publish_hub.py` refuses one
before it looks for anything ("restyle is in development, so it does not go to
the hub"). A zip laid out for a player to unpack,
for a mod no player can be given, would only ever be mistaken for one that
could be published, so it is not written and the line that says so is printed
in its place. `tools/build_release.py` is the other half of the same status:
it builds `mods.shipped()` and nothing else, so nothing unfinished reaches
the pack or dist/mods/.

WHY THE CORE RIDES IN EVERY ZIP AND HAS NO PAGE OF ITS OWN

Using the core is the condition of using a mod: it carries the account
link, the uploads, the settings window and the shared canvas. Giving it a hub
page of its own would make the mandatory archive the one that has to clear a
review, and a page that asks for an account link and sends data is the page a
reviewer stops on. So it rides along instead, exactly as openwg_gameface
already does, at a fixed path so a copy from another mod's zip is
overwritten rather than loaded twice.

That makes the LAST zip a player unpacked the core they have, which is why
the entry points check `unicum.API` rather than trusting the core to be the
one they shipped with (dev/mod_unicum_entry.py.in says what happens when it
is not).

WHAT THE SPLIT DOES, MEASURED

It runs, which is the one thing a build this shape had never been shown to do.
Measured in the live client on 2026-12-07: the core's archive on its own
starts, reports `installed() == ['core']` and stops cleanly; core +
statistics + reload install and unwind together; the statistics archive
WITHOUT the core refuses with its own message rather than an exception; and a
mod's entry point loading BEFORE the core's still ends up correct, because the
core comes up on first use and the client's loader iterates a `set`
(tools/mods.py records both measurements). `mods.DEBTS` is empty, and the
imports that still cross between mods are inside the installer functions in
`src/unicum/__init__.py`, where an ImportError means "that archive is not
installed" rather than taking the core down.

Runs on Python 3; compiling needs the client's Python 2.7 (--python27).

The archive-content helpers build_all() calls -- description, stage,
compile_all, members, meta, archive -- live in tools/build_mods_lib.py so
neither file runs long; this module keeps the command line and the zip
assembly, and imports them from there.
"""
from __future__ import annotations

import argparse
import re
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import mods
from install_dev import PYTHON27_CANDIDATES

from build_mods_lib import (CORE_API, DIST, GAMEFACE, ICONS, archive,
                            compile_all, description, members, meta, stage)

# Where the client's own paths.xml is published, to read the folder it looks in.
#
# unicum-gg/wot.src mirrors the client's game root off the update CDN, so this
# names the folder the live client will actually read, rather than a constant
# somebody has to remember to bump. It is a build's whole dependence on a
# client version: nothing inside a .wotmod names one.
PATHS_XML = 'https://raw.githubusercontent.com/unicum-gg/wot.src/EU/sources/paths.xml'
PATHS_MODS = re.compile(r'\./mods/([0-9][0-9.]*)')

VERSION = re.compile(r'^\d+\.\d+\.\d+$')


def game_version(given: str | None, game: Path | None = None) -> str:
    """The client version a zip puts the archives under.

    Here rather than in build_release.py because every zip written in this
    repo names that folder, and this module is the one the other imports: one
    copy of the rule, and the import goes one way only.

    The installed client first, when one is to hand: its own paths.xml names
    the folder it will read, and it is right the moment the update lands.

    The mirror is the fallback, and only ever a fallback, because it is copied
    off the CDN some time after a release: on the day 2.4.1.0 shipped it still
    read 2.4.0.2, which would have put the mod in the folder the client had
    just stopped looking at -- a package that installs and does nothing, which
    is the one failure a release must not ship.
    """
    if given:
        return given
    if game is not None:
        local = Path(game) / 'paths.xml'
        if local.is_file():
            found = PATHS_MODS.search(local.read_text(encoding='utf-8', errors='replace'))
            if found:
                return found.group(1)
    try:
        with urllib.request.urlopen(PATHS_XML, timeout=30) as response:
            text = response.read().decode('utf-8', 'replace')
    except urllib.error.URLError as error:
        raise SystemExit(f'{PATHS_XML}: {error.reason}; pass --game-version')
    found = PATHS_MODS.search(text)
    if not found:
        raise SystemExit(f'no mods folder in {PATHS_XML}; pass --game-version')
    return found.group(1)


def python27(given: str | None) -> list[str]:
    candidates = [Path(given)] if given else PYTHON27_CANDIDATES
    for candidate in candidates:
        if candidate.is_file():
            return [str(candidate)]
    raise SystemExit('Python 2.7 not found; pass --python27')


def build_all(wanted, py27: list[str], version: str) -> dict:
    """Every wanted mod's archive, into dist/mods/. -> {mod key: path}

    The one implementation of "build a mod's archive", called by both command
    lines: this one wraps what comes back in a zip per hub page, and
    build_release.py wraps all of it in the pack's zip.

    One scratch tree and ONE run of the client's Python for the lot, which is
    why staging and compiling are separate steps: per mod it would start that
    interpreter seven times to compile the same files.
    """
    # Asked for every mod before anything is built: finding out that the
    # fourth has no description after three archives are on disk is a worse
    # failure than refusing up front.
    for key in sorted(wanted):
        description(mods.MODS[key])

    DIST.mkdir(parents=True, exist_ok=True)
    built: dict = {}
    with tempfile.TemporaryDirectory() as scratch:
        roots = {}
        # mods.MODS's order, not the caller's: it is the order they are meant
        # to ship in, and it is what the zips and the printed lines follow.
        for key in mods.MODS:
            if key in wanted:
                roots[key] = stage(mods.MODS[key], Path(scratch), version)
        compile_all(py27, Path(scratch))
        print('archives')
        for key, root in roots.items():
            built[key] = archive(mods.MODS[key], root, version)
    return built


def bundle(mod, built: dict, version: str, client: str) -> Path:
    """The zip a player unzips: this mod, the core it needs, and openwg."""
    gameface = sorted(GAMEFACE.glob('net.openwg.gameface_*.wotmod'))
    if len(gameface) != 1:
        raise SystemExit(f'expected one net.openwg.gameface_*.wotmod in {GAMEFACE}, '
                         f'found {len(gameface)}')
    for stale in DIST.glob(f'{mod.mod_id}_{version}_wot_*.zip'):
        stale.unlink()
    target = DIST / f'{mod.mod_id}_{version}_wot_{client}.zip'
    folder = f'mods/{client}'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as handle:
        handle.write(built[mod.key], f'{folder}/{built[mod.key].name}')
        handle.write(built['core'], f'{folder}/{built["core"].name}')
        handle.write(gameface[0], f'{folder}/net.openwg/{gameface[0].name}')
    print(f'  {target.name}: {target.stat().st_size / 1024:.0f} KB')
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description='Build one .wotmod per unicum.gg mod.')
    parser.add_argument('--version', required=True, help='x.y.z')
    parser.add_argument('--python27', help="path to Python 2.7 (the client's version)")
    parser.add_argument('--game-version', help='the client the zips target, e.g. 2.4.2.0')
    parser.add_argument('--game', default=r'C:/Games/World_of_Tanks_EU',
                        help='an installed client, whose paths.xml names the folder it reads')
    parser.add_argument('--only', nargs='*', metavar='MOD',
                        help='build these mods and the core (default: all, '
                             'a mod in development included)')
    args = parser.parse_args()
    if not VERSION.match(args.version):
        raise SystemExit('--version must be x.y.z')

    # Every mod in the manifest, matched against MODS and not against
    # mods.shipped(): asking for a mod in development by name is the main way
    # its archive ever gets built, so `--only restyle` has to keep working.
    wanted = set(args.only or mods.MODS) | {'core'}
    unknown = wanted - set(mods.MODS)
    if unknown:
        raise SystemExit(f'unknown mod(s): {", ".join(sorted(unknown))}')

    py27 = python27(args.python27)
    client = game_version(args.game_version, Path(args.game) if args.game else None)
    print(f'client   {client}')

    built = build_all(wanted, py27, args.version)
    print('zips')
    for key in built:
        if key == 'core':
            continue
        if not mods.ships(key):
            # The archive is built above and is the whole point of building a
            # mod in development; the zip is not, because a zip exists to be
            # uploaded to a page and this mod has none -- mods.py forbids one
            # while it is unfinished, and publish_hub.py refuses a mod without
            # one. Said out loud rather than skipped quietly, so the missing
            # zip reads as a decision instead of a build that half failed.
            print(f'  {mods.MODS[key].mod_id}: in development, no zip '
                  '(no hub page to publish one to)')
            continue
        bundle(mods.MODS[key], built, args.version, client)


if __name__ == '__main__':
    main()
