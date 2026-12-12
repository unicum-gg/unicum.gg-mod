"""Build the release: the archive of every mod that ships, and the pack.

    python tools/build_release.py --version 1.0.0

Writes dist/unicum.gg_<version>_wot_<game version>.zip, the pack's download,
laid out as the game folder so unzipping it IS the install:

  mods/<game version>/gg.unicum_<version>.wotmod            the core
  mods/<game version>/gg.unicum.<mod>_<version>.wotmod      one per mod
  mods/<game version>/net.openwg/net.openwg.gameface_<its version>.wotmod

The archives themselves are built by tools/build_mods.py -- this script
imports its `build_all` rather than holding a second copy of the staging, the
member list or the meta.xml -- and they stay on disk under dist/mods/, where
tools/publish_hub.py reads them for the per-mod pages.

WHAT A RELEASE LEAVES OUT

Not every mod in the manifest reaches players: `mods.IN_DEVELOPMENT` names the
unfinished ones, and this script builds `mods.shipped()` and nothing else. It
holds back the ARCHIVE as well as the zip entry, which is the part worth
saying out loud: the CI reads `dist/mods/*.wotmod` as the release it checks
(tools/release_check.py takes that glob), so an unshippable archive left in
that folder by the very tool that builds a release would stop the glob
describing the release. Building a mod in development is tools/build_mods.py's
job, and it still builds every one, because unfinished code is real code that
wants testing exactly as a player would receive it.

ONE NAME, ONE ARTEFACT

Through 0.12.0 this built a FAT gg.unicum_<version>.wotmod: all seven mods in
one 413-file archive, carrying the same file name and the same <id> as the
core's own archive from build_mods.py. Two different files called the
same thing, so which one a player had depended on which build they downloaded
from where. `gg.unicum_<version>.wotmod` now means the CORE and nothing else,
everywhere, and the pack is this zip: the same archives a player would
otherwise collect page by page.

It is also the shape that fixes a mod that could not work. The fat archive
shipped `unicum/restyle/*.pyc` but never staged build/restyle, so the
published pack carried the restyle code with NONE of the five Scaleform
libraries it exists to install: a mod that loads and draws nothing. Each mod
travelling in its own archive, built by the one function that knows what that
mod ships (mods.SHIPS), is what makes that unrepresentable.

openwg_gameface is what the garage features need. It is bundled from
vendor/openwg/ (MIT, its license beside it) under net.openwg/, the folder every
mod that ships it uses, so a copy from another mod is overwritten rather than
loaded twice. Update it by replacing that file.

Build the inputs first, as for development:

    cd tools/flags && npm install && npm run build && cd ../..
    cd tools/badges && npm install && npm run icon && cd ../..
    python tools/build_as3.py --game "C:/Games/World_of_Tanks_EU"
    python dev/redesign/build.py --game "C:/Games/World_of_Tanks_EU"

Runs on Python 3; compiling needs the client's Python 2.7 (--python27).
"""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

import mods
from build_mods import GAMEFACE, VERSION, build_all, game_version, python27

REPO = Path(__file__).resolve().parent.parent
DIST = REPO / 'dist'

#: The zip's stem, which is the pack's name rather than a mod id: the pack has
#: no archive of its own any more. tools/publish_hub.py globs this same stem
#: when it uploads the pack's version, so the two have to agree.
NAME = 'unicum.gg'

# The two folders the rating and Twitch badges are written into used to be
# shipped, each holding a 1x1 marker, because the client indexes its
# resource folders as it starts: an image written into a folder it knew draws
# at once, one in a folder created later draws only from the next start on.
#
# They are not shipped any more, and nothing was lost. `badges.py` creates
# them itself on the first run (its `_write` makes the directory), so the only
# thing the shipped folders ever bought was one client start -- and the mod
# asks for that start itself, on a run that had to create a folder
# (src/unicum/core/first_run.py). The flags are
# unaffected either way: all 252 of them ride inside the statistics archive,
# under res/gui/maps/icons, where ResMgr has them from the first second.
#
# What it buys is the instruction a player reads. Unzipping used to lay down
# `mods/`, `mods/net.openwg/` AND two folders under `res_mods/`, which had to
# be spelled out and made this mod look harder to install than every other one
# on the hub. Now the zip is .wotmod files and nothing else.


def pack(built: dict, version: str, client: str) -> Path:
    """The zip a player unzips into the game folder: every shipped archive, and openwg.

    Deflated, unlike the archives inside it: ZIP_STORED is what the CLIENT
    demands of a .wotmod's own members (it rejected deflated ones in 2.3.1.3);
    this zip is opened by the player's unzipper, which has no such opinion,
    and the archives it carries are already stored.
    """
    missing = [key for key in mods.shipped() if key not in built]
    if missing:
        raise SystemExit('the pack is every mod that ships; nothing built for '
                         + ', '.join(missing))
    gameface = sorted(GAMEFACE.glob('net.openwg.gameface_*.wotmod'))
    if len(gameface) != 1:
        raise SystemExit(f'expected one net.openwg.gameface_*.wotmod in {GAMEFACE}, found {len(gameface)}')
    DIST.mkdir(exist_ok=True)
    # A rebuild for another client must not leave two zips for this version.
    for stale in DIST.glob(f'{NAME}_{version}_wot_*.zip'):
        stale.unlink()
    target = DIST / f'{NAME}_{version}_wot_{client}.zip'
    folder = f'mods/{client}'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as handle:
        # mods.shipped()'s order, which is mods.MODS's, so the listing reads
        # core first: the file names inside a zip are what somebody checking
        # an upload looks at.
        for key in mods.shipped():
            handle.write(built[key], f'{folder}/{built[key].name}')
        handle.write(gameface[0], f'{folder}/net.openwg/{gameface[0].name}')
    print(f'wrote {target} ({len(built) + 1} archives, {target.stat().st_size / 1024:.0f} KB, '
          f'with {gameface[0].name})')
    return target


def page_zips(built: dict, version: str, client: str) -> list:
    """One zip per mod that has a hub page of its own: it, the core, openwg.

    A page is its own product. Somebody who downloads the minimap from its
    page gets the minimap, the core that runs it, and the Gameface library
    the core needs -- and nothing else. The pack's zip carries all of them at
    once, which is a different download for a different page.

    These used to be composed by hand at publication time, which is exactly
    how a release reached the hub with the pack updated and the other pages
    still on the version before. Building them here means `publish_hub.py`
    finds them where it already looks, and a release either has all of its
    downloads or fails before anything is sent.

    The layout is the one the hub has been served since 0.14.2, read back off
    the published archives: three deflated entries, the mod and the core
    under `mods/<client>/`, openwg under `mods/<client>/net.openwg/`.
    """
    gameface = sorted(GAMEFACE.glob('net.openwg.gameface_*.wotmod'))
    if len(gameface) != 1:
        raise SystemExit(f'expected one net.openwg.gameface_*.wotmod in {GAMEFACE}, '
                         f'found {len(gameface)}')
    core = built.get('core')
    if core is None:
        raise SystemExit('every page carries the core, and none was built')

    folder = f'mods/{client}'
    out = []
    for key in mods.shipped():
        mod = mods.MODS[key]
        if key == 'core' or not mod.hub:
            continue
        where = built[key].parent
        for stale in where.glob(f'{mod.mod_id}_{version}_wot_*.zip'):
            stale.unlink()
        target = where / f'{mod.mod_id}_{version}_wot_{client}.zip'
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as handle:
            handle.write(built[key], f'{folder}/{built[key].name}')
            handle.write(core, f'{folder}/{core.name}')
            handle.write(gameface[0], f'{folder}/net.openwg/{gameface[0].name}')
        out.append(target)
        print(f'wrote {target.name} ({target.stat().st_size / 1024:.0f} KB)')

    pageless = [k for k in mods.shipped()
                if k != 'core' and not mods.MODS[k].hub]
    if pageless:
        print('no page, so no zip: ' + ', '.join(pageless))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description='Build every unicum.gg archive and the pack zip.')
    parser.add_argument('--version', required=True, help='x.y.z')
    parser.add_argument('--python27', help='path to Python 2.7 (the client\'s version)')
    parser.add_argument('--game-version',
                        help='the client the zip targets, e.g. 2.4.1.0; read off --game, then the mirror')
    parser.add_argument('--game', default=r'C:/Games/World_of_Tanks_EU',
                        help="an installed client, whose paths.xml names the folder it reads")
    args = parser.parse_args()
    if not VERSION.match(args.version):
        raise SystemExit('--version must be x.y.z')

    py27 = python27(args.python27)
    folder_version = game_version(args.game_version, Path(args.game) if args.game else None)
    print(f'client   {folder_version}')
    held = [key for key in mods.MODS if not mods.ships(key)]
    if held:
        # On a line of its own, aligned with the one above, because a release
        # built without a mod must never be silent: the only other clue is the
        # size of the zip, and nobody reads a size. Printed only when there is
        # something to print, so an all-shipped manifest says nothing.
        print('in dev   ' + ', '.join(held) + ', held back from this release')
    # The pack is every mod that SHIPS, which is why this takes no --only: a
    # zip missing a finished one is a download that silently stops offering a
    # feature. The unfinished ones are not built here AT ALL, not even into
    # dist/mods/, because the CI reads `dist/mods/*.wotmod` as the release
    # (tools/release_check.py is handed that glob): an archive nobody may
    # install, left in that folder by the tool whose job is to build a
    # release, would make the glob stop describing the release. A mod in
    # development gets its archive from tools/build_mods.py instead.
    built = build_all(set(mods.shipped()), py27, args.version)
    pack(built, args.version, folder_version)
    # Every hub page's own download, built in the same run as the pack: they
    # used to be composed by hand at publication time, and that is how the
    # pack went out updated while the other pages stayed a version behind.
    page_zips(built, args.version, folder_version)


if __name__ == '__main__':
    main()
