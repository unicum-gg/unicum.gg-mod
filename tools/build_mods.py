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
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import mods
from install_dev import (AS3_BUILD, FLAGS_BUILD, ICON_BUILD, PYTHON27_CANDIDATES, RES,
                         RESTYLE_BUILD)

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / 'src'
#: A subfolder of its own, for the reason the header gives: dist/ is the pack's
#: zip, dist/mods/ is every per-page archive and zip.
DIST = REPO / 'dist' / 'mods'
TEMPLATE = REPO / 'dev' / 'mod_unicum_entry.py.in'

GAMEFACE = REPO / 'vendor' / 'openwg'

# Where the client's own paths.xml is published, to read the folder it looks in.
#
# unicum-gg/wot.src mirrors the client's game root off the update CDN, so this
# names the folder the live client will actually read, rather than a constant
# somebody has to remember to bump. It is a build's whole dependence on a
# client version: nothing inside a .wotmod names one.
PATHS_XML = 'https://raw.githubusercontent.com/unicum-gg/wot.src/EU/sources/paths.xml'
PATHS_MODS = re.compile(r'\./mods/([0-9][0-9.]*)')

VERSION = re.compile(r'^\d+\.\d+\.\d+$')

#: A mod's description comes from its README, which is also its hub page.
#:
#: It used to be a second file under dev/descriptions, written by hand beside
#: the page text it duplicated. Two files holding the same sentence is how one
#: of them goes stale, and the stale one is always the one nobody reads. The
#: README's opening paragraph is the summary a player gets on the portal, so it
#: is the summary the archive's meta.xml gets too. See tools/hub_pages.py.

#: What the core offers its mods, raised only when something is taken away
#: or changes meaning, never for an addition. The entry points compare against
#: it so an older zip overwriting a newer core is a refusal with a reason
#: rather than a loop of caught exceptions. It moves in step with the core's
#: own `unicum.API` (release_check pins `CORE_API <= unicum.API`): 2 since the
#: ratings drawing left the core for the Statistics archive, so a core at 2 no
#: longer offers what an archive built against 1 expected of it.
CORE_API = 2

#: build/icon's files, and where they land inside an archive.
ICONS = {
    'unicum.png': 'res/gui/maps/icons/unicum/icon.png',
    'twitch.png': 'res/gui/maps/icons/unicum/twitch.png',
}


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


def description(mod) -> str:
    """The mod's one-paragraph summary, read from its English README.

    Its first paragraph, not the whole page: meta.xml's <description> is one
    line in a mod manager's list, and the page it now shares a source with is
    several screens long. splitlines() so a README saved with CRLF reads the
    same, and the paragraph is rejoined with spaces because a README writes a
    <br>-joined block as several source lines.
    """
    path = REPO / mods.SRC / 'unicum' / mod.key / 'README.md'
    if not path.is_file():
        raise SystemExit(str(path) + " is missing: write " + mod.key
                         + "'s README, it is the text its hub page and its meta.xml show")
    lines = path.read_text(encoding='utf-8').splitlines()
    if not lines or not lines[0].startswith('# '):
        raise SystemExit(str(path) + ' must open with "# " and the page title')
    summary = []
    for line in lines[1:]:
        if line.strip():
            summary.append(line.strip())
        elif summary:
            break
    if not summary:
        raise SystemExit(str(path) + ' has a title but no opening paragraph')
    return ' '.join(summary)



def stage(mod, scratch: Path, version: str) -> Path:
    """This mod's own sources in a scratch tree, with the version in them."""
    root = scratch / mod.key
    package = root / 'unicum'
    for path in sorted(SRC.rglob('*')):
        if not path.is_file() or path.suffix in ('.pyc', '.pyo'):
            continue
        rel = path.relative_to(SRC).as_posix()
        if mods.owner(rel) != mod.key:
            continue
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)

    init = package / '__init__.py'
    if init.is_file():
        text, count = re.subn(r"^VERSION = '[^']*'$", f"VERSION = '{version}'",
                              init.read_text(encoding='utf-8'), flags=re.M)
        if count != 1:
            raise SystemExit('VERSION not found in src/unicum/__init__.py')
        init.write_text(text, encoding='utf-8')

    entry = root / f'{mod.entry}.py'
    text = TEMPLATE.read_text(encoding='utf-8')
    for name, value in (('__MOD__', mod.key),
                        ('__CORE_API__', str(CORE_API))):
        if name not in text:
            raise SystemExit(f'{TEMPLATE} has no {name} to substitute')
        text = text.replace(name, value)
    text, count = re.subn(r"^__version__ = '[^']*'$", f"__version__ = '{version}'", text, flags=re.M)
    if count != 1:
        raise SystemExit(f'__version__ not found in {TEMPLATE}')
    entry.write_text(text, encoding='utf-8')
    return root


def compile_all(py27: list[str], stage: Path) -> None:
    """Every .py to .pyc with the client's Python, so the magic matches; the sources are not shipped."""
    result = subprocess.run(
        py27 + ['-c',
                'import compileall, sys; sys.exit(0 if compileall.compile_dir(sys.argv[1], quiet=1, force=1) '
                'else 1)', str(stage)],
        capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f'compiling failed:\n{result.stdout}\n{result.stderr}')


def members(mod, root: Path) -> list[tuple[Path, str]]:
    """(file on disk, path inside the .wotmod), in a stable order."""
    out: list[tuple[Path, str]] = [
        (root / f'{mod.entry}.pyc', f'res/scripts/client/gui/mods/{mod.entry}.pyc')]

    package = root / 'unicum'
    if package.is_dir():
        for path in sorted(package.rglob('*')):
            # .py because the sources are compiled and never shipped; .md
            # because a mod's README is its hub page's text -- read by
            # `description` above and by tools/hub_pages.py, written for
            # players reading the portal, not a runtime asset. Measured: the
            # first archives built here carried all eight READMEs, 35419
            # bytes of page text, into the client, while the fat archive
            # build_release.py used to write never did. Everything else under
            # the package IS an asset and ships.
            if path.is_file() and path.suffix not in ('.py', '.md'):
                out.append((path, 'res/scripts/client/unicum/'
                            + path.relative_to(package).as_posix()))

    mine = lambda rel: mods.shipper(rel) == mod.key

    for swf in sorted(AS3_BUILD.glob('*.swf')):
        # No name test for unicum.markers.boot.swf: the manifest names it in
        # mods.NOT_SHIPPED, so `mine()` answers no for it like it does for
        # anything else no mod claims.
        if mine(f'build/as3/{swf.name}'):
            out.append((swf, f'res/gui/flash/{swf.name}'))

    if mine('build/restyle'):
        # The restyled client libraries keep the client's own file names and
        # go in at the client's own path: that IS the override. A missing
        # directory is a build that has not run, not a mod that ships
        # nothing, so it says so rather than quietly producing an archive
        # with no art in it.
        libraries = sorted(RESTYLE_BUILD.glob('*.swf'))
        if not libraries:
            raise SystemExit('no libraries in build/restyle: run '
                             'python dev/redesign/build.py first')
        out += [(swf, f'res/gui/flash/{swf.name}') for swf in libraries]

    if mine('build/flags'):
        flags = sorted(FLAGS_BUILD.glob('*.png'))
        if not flags:
            raise SystemExit('no flags in build/flags: run npm run build in tools/flags first')
        out += [(flag, f'res/gui/maps/icons/unicum/flags/{flag.name}') for flag in flags]

    for name, inside in ICONS.items():
        if mine(f'build/icon/{name}'):
            if not (ICON_BUILD / name).is_file():
                raise SystemExit(f'no build/icon/{name}: run npm run icon in tools/badges first')
            out.append((ICON_BUILD / name, inside))
    if mine('build/icon/tankButton'):
        out += [(icon, f'res/gui/maps/icons/unicum/tankButton/{icon.name}')
                for icon in sorted((ICON_BUILD / 'tankButton').glob('*.png'))]

    for path in sorted(RES.rglob('*')):
        if not path.is_file():
            continue
        rel = 'res/' + path.relative_to(RES).as_posix()
        if mine(rel):
            out.append((path, rel))
    return out


def meta(mod, version: str) -> str:
    return ('<root>\n'
            f'    <id>{mod.mod_id}</id>\n'
            f'    <version>{version}</version>\n'
            f'    <name>{mod.title}</name>\n'
            f'    <description>{description(mod)}</description>\n'
            '</root>\n')


def archive(mod, root: Path, version: str) -> Path:
    target = DIST / f'{mod.mod_id}_{version}.wotmod'
    files = members(mod, root)
    # Stored, never deflated: the client rejected deflated members in 2.3.1.3.
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_STORED) as handle:
        handle.writestr('meta.xml', meta(mod, version))
        for path, inside in files:
            handle.write(path, inside)
    print(f'  {target.name}: {len(files)} files, {target.stat().st_size / 1024:.0f} KB')
    return target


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
