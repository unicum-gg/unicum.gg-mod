"""Build one .wotmod per mod, and one zip per hub page.

    python tools/build_mods.py --version 1.0.0

Writes, for the mods declared in tools/mods.py:

  dist/gg.unicum_<version>.wotmod            the core: every mod needs it
  dist/gg.unicum.statistics_<version>.wotmod    one per mod
  ...
  dist/<mod>_<version>_wot_<client>.zip  one per hub page, laid out as the
                                             game folder and carrying THREE
                                             archives: the mod, the core,
                                             and openwg_gameface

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

WHAT THIS CANNOT DO YET

The core's `unicum/__init__.py` still installs all 30 features and imports
every mod to do it, which `mods.DEBTS` records. Until that is one
entry per mod, a core archive built here imports modules it does not
ship, so these archives assemble but do not run. The splitting of the
features is the src/ half of the work; this is the build half, and it is kept
out of build_release.py so the single-archive path that ships today stays
untouched.

Runs on Python 3; compiling needs the client's Python 2.7 (--python27).
"""
from __future__ import annotations

import argparse
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

import mods
from build_release import GAMEFACE, VERSION, compile_all, game_version, python27
from install_dev import AS3_BUILD, FLAGS_BUILD, ICON_BUILD, RES, RESTYLE_BUILD

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / 'src'
# A subfolder of its own: the CORE's archive is named from its mod id, which
# is the mod's, so it would overwrite the single archive build_release.py
# still writes beside it. It did, once, and sent me looking for a missing
# mod in the wrong file.
DIST = REPO / 'dist' / 'mods'
TEMPLATE = REPO / 'dev' / 'mod_unicum_entry.py.in'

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
#: rather than a loop of caught exceptions.
CORE_API = 1

#: build/icon's files, and where they land inside an archive.
ICONS = {
    'unicum.png': 'res/gui/maps/icons/unicum/icon.png',
    'twitch.png': 'res/gui/maps/icons/unicum/twitch.png',
}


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


def members(mod, root: Path) -> list[tuple[Path, str]]:
    """(file on disk, path inside the .wotmod), in a stable order."""
    out: list[tuple[Path, str]] = [
        (root / f'{mod.entry}.pyc', f'res/scripts/client/gui/mods/{mod.entry}.pyc')]

    package = root / 'unicum'
    if package.is_dir():
        for path in sorted(package.rglob('*')):
            if path.is_file() and path.suffix != '.py':
                out.append((path, 'res/scripts/client/unicum/'
                            + path.relative_to(package).as_posix()))

    mine = lambda rel: mods.shipper(rel) == mod.key

    for swf in sorted(AS3_BUILD.glob('*.swf')):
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
                        help='build these mods and the core (default: all)')
    args = parser.parse_args()
    if not VERSION.match(args.version):
        raise SystemExit('--version must be x.y.z')

    wanted = set(args.only or mods.MODS) | {'core'}
    unknown = wanted - set(mods.MODS)
    if unknown:
        raise SystemExit(f'unknown mod(s): {", ".join(sorted(unknown))}')

    # Asked for every mod before anything is built: finding out that the
    # fourth has no description after three archives are on disk is a worse
    # failure than refusing up front.
    for key in sorted(wanted):
        description(mods.MODS[key])

    py27 = python27(args.python27)
    client = game_version(args.game_version, Path(args.game) if args.game else None)
    print(f'client   {client}')
    DIST.mkdir(exist_ok=True)

    built: dict = {}
    with tempfile.TemporaryDirectory() as scratch:
        roots = {}
        for key in mods.MODS:
            if key not in wanted:
                continue
            roots[key] = stage(mods.MODS[key], Path(scratch), args.version)
        compile_all(py27, Path(scratch))
        print('archives')
        for key, root in roots.items():
            built[key] = archive(mods.MODS[key], root, args.version)
        print('zips')
        for key in roots:
            if key == 'core':
                continue
            bundle(mods.MODS[key], built, args.version, client)


if __name__ == '__main__':
    main()
