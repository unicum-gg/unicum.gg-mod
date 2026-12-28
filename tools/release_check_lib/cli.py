# -*- coding: utf-8 -*-
"""Load the built .wotmod archives the way the client does, outside the game.

    python2.7 tools/release_check.py dist/mods/gg.unicum_1.0.0.wotmod
    python2.7 tools/release_check.py dist/mods/*.wotmod

The selftest drives the mod from its sources. A release is something else:
compiled modules only, imported from scripts/client/, and resources that exist
nowhere on disk, only in the client's virtual tree. This extracts the
archives, imports them from their .pyc files with the fake client of
tools/checks, answers ResMgr from the res/ tree they merge into, and checks
that each entry point starts its mod and that every resource the mod reads
through resources.py is there.

WHY IT TAKES MORE THAN ONE PATH

A release is no longer one archive. It is a core plus one archive per mod that
ships (tools/mods.py), and `gg.unicum_<version>.wotmod` means the core and
nothing else. So this takes one or more paths, `dist/mods/*.wotmod` included,
and asks two different questions of them: of each archive on its own, whether
it holds exactly what its mod ships and nothing another archive ships; and of
all of them together, whether the INSTALL they make comes up, extracted into
one tree the way ResMgr merges them in the client. One path still works, which
is the common case while a single mod is being rebuilt.

WHAT A RELEASE MAY NOT CARRY

A mod in development reaches no player (`mods.IN_DEVELOPMENT`, restyle today),
and this is the gate that makes that stick: `_check_development` refuses a run
that mixes an unfinished archive into a set that otherwise reads as a release,
which is what `dist/mods/*.wotmod` is in the CI. It does not refuse the archive
itself, because an unfinished mod is real code that wants testing exactly as a
player would receive it: handed over alone, or with the core beside it so that
there is something to run, it gets the whole check and a line saying that no
release carries it. So "what ships" is the yardstick wherever this file asks
what a release should hold, and the whole manifest is still the yardstick
wherever it asks which mod a file belongs to -- an archive in development is
checked against its own mod, not against nothing.

NOTHING HERE LISTS WHAT A MOD SHIPS

`tools/mods.py` does. The entry module to look for is the mod's `entry`, its
modules and package assets are whatever `owner()` gives it under src/, and the
files from outside src/ are its `SHIPS`. The only thing this adds is WHERE a
shipped path lands inside an archive (`_INSIDE`), which the manifest leaves to
the builder. That split is what keeps the check honest: a mod added to the
manifest is covered the day it is added, and an archive that quietly ships
nothing fails here instead of in a player's client.

WHAT A LONE MOD ARCHIVE CANNOT PROVE

The package's `__init__` is the core's, and a mod's archive does not carry it,
so nothing runs without the core's archive in the same run. An archive handed
over on its own gets the whole static half and then the one thing it alone can
prove: that its entry stands down and says why, rather than failing every tick
(dev/mod_unicum_entry.py.in). What needs running code -- the badge drawn from
the packaged masks, the packaged flag, the resources read through ResMgr, the
layout declaration -- needs the core beside it, which is what
`dist/mods/*.wotmod` is for, and what a release now is.

Python 2.7, same as the client.
"""
from __future__ import absolute_import
import glob
import logging
import os
import sys
import zipfile

from .constants import _ID, Archive
from .manifest import _assets, _owned
from .paths import check, mods
from .support import Said
from .verify import _check_archive, _check_development, _check_install


def _paths(args):
    """The archives named on the command line, wildcards expanded."""
    if not args:
        raise SystemExit(__doc__)
    found = []
    for arg in args:
        # Git Bash expands a wildcard before the script sees it; cmd.exe and
        # PowerShell hand it over verbatim. Expanded here so one line works
        # from all three, and so a path that is simply wrong says so rather
        # than ending in a zipfile error about a file nobody named.
        matched = sorted(glob.glob(arg))
        if not matched:
            raise SystemExit('no archive at %s' % arg)
        for path in matched:
            if not path.endswith('.wotmod'):
                raise SystemExit('%s is not a .wotmod; the zips beside them are what a player '
                                 'downloads, and each one HOLDS archives rather than being one'
                                 % path)
            if path not in found:
                found.append(path)
    return found


def _read(path):
    """One archive's namelist, meta.xml and which mod it is.

    The mod comes from meta.xml's id, which is what the client and every mod
    manager read, and from the file name only as a fallback: an archive renamed
    by hand is still the mod its meta.xml claims, and the two are checked
    against each other afterwards.

    Read against the whole manifest, a mod in development included: an archive
    of one must come back as the mod it is, so that `_check_development` can
    say "this is in development" rather than "this is no mod in tools/mods.py",
    which is the refusal a typo earns and says nothing about what to do next.
    """
    with zipfile.ZipFile(path) as handle:
        names = set(handle.namelist())
        if 'meta.xml' not in names:
            raise SystemExit('%s has no meta.xml, so the client cannot read its id or version'
                             % path)
        # Left as bytes: only the id and the version are wanted, and the
        # description beside them is a README's prose, in two languages.
        meta = handle.read('meta.xml')
    by_id = dict((mod.mod_id, key) for key, mod in mods.MODS.items())
    declared = _ID.search(meta)
    named, _, version = os.path.basename(path)[:-len('.wotmod')].rpartition('_')
    key = by_id.get(declared.group(1) if declared else None, by_id.get(named))
    if key is None:
        raise SystemExit('%s says it is "%s", which is no mod in tools/mods.py'
                         % (path, declared.group(1) if declared else named))
    return Archive(path=path, names=names, key=key, version=version, meta=meta)


def main():
    paths = _paths(sys.argv[1:])
    logging.basicConfig(level=logging.INFO, format='       %(name)s: %(message)s')
    said = Said()
    logging.getLogger().addHandler(said)

    assets, absent = _assets()
    if absent:
        print('not built, so not checked: %s' % ', '.join(absent))
    owned = _owned()
    # The core first, whatever order they were named in: it is the archive the
    # others cannot do without, so it is the one to read a verdict on first.
    order = list(mods.MODS)
    archives = sorted((_read(path) for path in paths), key=lambda one: order.index(one.key))

    # FIRST, before anything is extracted or imported: it is the only check
    # here whose answer can be "these files must not go out at all", and the
    # verdict a reader needs at the top of the run rather than after six
    # archives' worth of ok lines.
    _check_development(archives)

    # A release is one version, and mixing them is how a player ends up with a
    # 0.12.0 core under a 0.13.0 mod: the core arrives in every mod's zip at
    # the same path, so the last one unzipped wins. Asked only of more than
    # one archive, since the per-archive check below reads each one's version
    # against its own meta.xml anyway.
    if len(archives) > 1:
        versions = sorted(set(archive.version for archive in archives))
        check('one version for the lot (%s)' % ', '.join(versions), len(versions) == 1)
    for archive in archives:
        print(os.path.basename(archive.path))
        _check_archive(archive, assets, owned)
    _check_install(archives, said)
    # check() exits on the first failure. The last line does not say "release
    # check passed" over a run that carried an unfinished mod, because that is
    # the line somebody quotes as proof a build is good to go out.
    dev = [archive.key for archive in archives if not mods.ships(archive.key)]
    verdict = 'release check passed'
    if dev:
        verdict = ('checked; %s %s in development, so this is no release'
                   % (' and '.join(dev), 'is' if len(dev) == 1 else 'are'))
    print('\n%d archive%s, %s'
          % (len(archives), '' if len(archives) == 1 else 's', verdict))
