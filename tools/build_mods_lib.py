# -*- coding: utf-8 -*-
"""What a mod's archive holds, decided ONCE.

Split out of tools/build_mods.py so neither file runs long: this half holds
the staging, the member list and the meta.xml -- the helpers build_all()
calls -- and build_mods.py keeps the command line and the zip assembly. The
two run as one module pair; build_mods.py imports from here, never the other
way, so there is one copy of each rule and the import goes one direction only.

Runs on Python 3; compiling needs the client's Python 2.7 (--python27).
"""
from __future__ import absolute_import
from __future__ import annotations

import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import mods
from install_dev import AS3_BUILD, FLAGS_BUILD, ICON_BUILD, RES, RESTYLE_BUILD

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / 'src'
#: A subfolder of its own, for the reason the header gives: dist/ is the pack's
#: zip, dist/mods/ is every per-page archive and zip.
DIST = REPO / 'dist' / 'mods'
TEMPLATE = REPO / 'dev' / 'mod_unicum_entry.py.in'

GAMEFACE = REPO / 'vendor' / 'openwg'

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
