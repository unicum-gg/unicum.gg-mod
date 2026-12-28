# -*- coding: utf-8 -*-
from __future__ import absolute_import
import imp
import logging
import os
import shutil
import sys
import tempfile
import zipfile

from .constants import (_CLIENT_READS, _ID, _LISTS, _PACKAGE, _PAGES, _READS,
                        _VERSION)
from .paths import FakeBigWorld, TOOLS, check, install_fake_client, mods
from .support import FakeEventBus, PackageResMgr, _listing


def _check_development(archives):
    """No archive given is a mod in development, unless the run is plainly no release.

    WHY A FAIL AND NOT A WARNING, AND WHY NOT ALWAYS

    `mods.IN_DEVELOPMENT` is the one status a release has to obey, so the only
    question here is what counts as a release. A run that carries a SHIPPING
    MOD's archive is one: `dist/mods/*.wotmod` out of the CI is exactly that
    set, and `tools/publish_hub.py` reads the same folder to decide what to
    upload, so an unfinished archive sitting in it is one glob away from a
    player. That fails, and the message is the one place that can say what to
    ask for instead, so it says it.

    A run carrying nothing but unfinished archives and the core is not a
    release, and failing it would cost the one thing the status is meant to
    leave alone: build_mods.py still builds a mod in development, because
    unfinished code wants testing exactly as a player would receive it, and the
    developer who then checks it -- alone, or with the core beside it, which is
    the only way anything runs at all -- has to get a verdict rather than a
    lecture. Those runs get an `ok` that names the status and go on to the
    whole check. The core is let in because it is no mod a player chooses:
    every mod requires it, so "the core and the one I am working on" is a
    workbench, not a release.

    What is deliberately not on offer is dropping the archive from the run and
    checking the rest. A gate that quietly excuses the unfinished mod is how it
    stays unfinished, and it would also turn a release build that wrongly
    carried one into a run that passes while saying nothing.
    """
    dev = [archive.key for archive in archives if not mods.ships(archive.key)]
    if not dev:
        held = [key for key in mods.MODS if not mods.ships(key)]
        check('no archive given is a mod in development%s'
              % (' (%s, held back)' % ', '.join(held) if held else ', and none is declared'),
              True)
        return
    names, verb = ', '.join(dev), 'is' if len(dev) == 1 else 'are'
    # The core does not make a run a release; another mod's archive does.
    release = sorted(set(archive.key for archive in archives
                         if archive.key != 'core' and mods.ships(archive.key)))
    if release:
        label = ('%s %s in development and reaches no player, and this run is a release: it '
                 'carries %s too. Name the archives that ship rather than the whole folder (%s), '
                 'or take %s out of mods.IN_DEVELOPMENT in tools/mods.py the day it goes out'
                 % (names, verb, ', '.join(release), ', '.join(mods.shipped()), names))
    else:
        label = ('%s %s in development, so this run is no release: checked here, because it is '
                 'built and tested as a player would receive it, but nothing ships it'
                 % (names, verb))
    check(label, not release)


def _check_archive(archive, assets, owned):
    """One archive on its own: it holds its mod, all of it, and nothing else."""
    names, key = archive.names, archive.key
    entry = 'res/scripts/client/gui/mods/%s.pyc' % mods.MODS[key].entry

    # The name a player sees and the name the client reads are the same name:
    # a mod manager lists meta.xml's id and version, the hub lists the file.
    declared, inside = _ID.search(archive.meta), _VERSION.search(archive.meta)
    says = '%s_%s.wotmod' % (declared.group(1) if declared else '?',
                             inside.group(1) if inside else '?')
    check('the file name is what meta.xml says it is (%s)' % says,
          os.path.basename(archive.path) == says)

    sources = sorted(name for name in names if name.endswith('.py'))
    check('no source file ships' + _listing(sources), not sources)
    pages = sorted(name for name in names if name.endswith(_PAGES))
    check('no page text ships' + _listing(pages), not pages)
    check('the entry point is where the client loads mods from (%s)' % entry, entry in names)

    # The owner's rule, asserted rather than trusted: one archive, one mod.
    # `gg.unicum_<version>.wotmod` used to mean two different things -- a core
    # of 103 files and a pack of 413, same id, same entry module -- and this is
    # the line that tells them apart.
    others = {}
    for name in sorted(names):
        # Page text has a check of its own above, which has already run.
        if not name.startswith(_PACKAGE) or name.endswith(_PAGES):
            continue
        theirs = owned.get(name)
        if theirs != key:
            others.setdefault(theirs or 'nothing in src/', []).append(name)
    check('%s is the only mod in the archive%s'
          % (key, '' if not others else ', but it also ships '
             + ', '.join('%s (%d file%s)' % (whose, len(paths), '' if len(paths) == 1 else 's')
                         for whose, paths in sorted(others.items()))),
          not others)

    missing = sorted(set(name for name, whose in owned.items() if whose == key) - names)
    check('every module and package asset %s owns ships%s' % (key, _listing(missing)), not missing)

    mine = set(name for name, (_, whose) in assets.items() if whose == key)
    check('every file mods.SHIPS gives %s ships%s' % (key, _listing(sorted(mine - names))),
          mine <= names)

    # The other direction, which is what keeps the shared canvas shared: a SWF
    # or an icon another archive ships has no business here, because a file
    # shipped twice is a file whichever archive was unzipped last decides.
    strays = {}
    for name in sorted(names):
        if name == 'meta.xml' or name == entry or name.startswith(_PACKAGE):
            continue
        whose = assets.get(name, (None, None))[1]
        if whose != key:
            strays.setdefault(whose or 'no mod in tools/mods.py', []).append(name)
    check('and no file another archive ships%s'
          % ('' if not strays else ': ' + ', '.join(
              '%s (%s%s)' % (paths[0], whose,
                             '' if len(paths) == 1 else ', and %d more of its files'
                             % (len(paths) - 1))
              for whose, paths in sorted(strays.items()))),
          not strays)


def _started(entry):
    """Whether an entry point believes its mod is up.

    Two shapes exist. The per-mod entry (dev/mod_unicum_entry.py.in) keeps a
    bool in `_started`; the single-archive entry that built the retired pack
    (dev/mod_unicum.py.in) kept the package itself in `_loaded`. Both are read
    because an old archive is still a file on disk, and reading the wrong name
    there would end the run with an AttributeError instead of a verdict.
    """
    if hasattr(entry, '_started'):
        return bool(entry._started)
    return getattr(entry, '_loaded', None) is not None


def _load(archive, res, said):
    """Import one archive's entry point and call init(), keeping what it logged."""
    mod = mods.MODS[archive.key]
    entry = imp.load_compiled(mod.entry, os.path.join(
        res, 'scripts', 'client', 'gui', 'mods', mod.entry + '.pyc'))
    check('%s: its entry knows which mod it drives' % archive.key,
          getattr(entry, 'MOD', None) == archive.key)
    del said.records[:]
    entry.init()
    return entry, list(said.records)


def _check_refusals(loaded):
    """Every entry stood down, said why once, and comes back off without raising.

    This is the install a player makes by unzipping one mod and not the core,
    and the only thing a lone mod archive can be asked about at all.
    """
    for key, entry, records in loaded:
        check('%s: its entry did not start, the core not being installed' % key,
              not _started(entry))
        said = [record for record in records
                if record.levelno >= logging.ERROR and 'core' in record.getMessage()]
        check('%s: and said so once, at error level (%d such line(s))' % (key, len(said)),
              len(said) == 1)
    failed = []
    for key, entry, _ in loaded:
        try:
            entry.fini()
        except Exception as exc:
            failed.append('%s (%s)' % (key, exc))
    check('and taking an entry that never started back off raises nothing%s' % _listing(failed),
          not failed)


def _check_running(loaded, keys, res, workdir):
    """The install the archives make: it comes up, it draws, it comes back off."""
    import unicum
    check('the package is the compiled one from the archives',
          os.path.dirname(unicum.__file__) == os.path.join(res, 'scripts', 'client', 'unicum'))
    for key, entry, _ in loaded:
        check('%s: its entry started it' % key, _started(entry))
        check('%s: asking for core API %s, which this core offers (%s)'
              % (key, getattr(entry, 'CORE_API', None), unicum.API),
              getattr(entry, 'CORE_API', 0) <= unicum.API)
    # Not `set(mods.MODS)` any more: what comes up is what this run was handed,
    # which for the whole of dist/mods is every mod that ships and for one
    # mod's archive beside the core's is two. The expected set is the
    # archives', so a mod added later -- or held back as one in development --
    # is covered without touching this line.
    check('every archive given is installed, and nothing else (%s)'
          % ', '.join(sorted(unicum.installed())), unicum.installed() == keys)

    from unicum.core import badge_png, resources
    # As in the client, where the package is no directory on disk.
    resources._ROOT = os.path.join(workdir, 'nowhere')
    del badge_png._masks[:]
    for rel in _READS:
        if mods.owner('unicum/' + rel) not in keys:
            continue
        check('the archives hold %s, read through ResMgr' % rel, bool(resources.read(rel)))
    for rel, name in _LISTS:
        if mods.owner('unicum/' + rel) not in keys:
            continue
        listed = resources.listdir(rel)
        check('%s is listed through ResMgr (%d name(s))' % (rel, len(listed)),
              name in listed if name else bool(listed))
    # The core is installed by definition here, so its masks are there to read.
    check('a badge is drawn from the packaged masks', badge_png.png(3323, '#7A4FB2')[1:4] == b'PNG')
    if mods.shipper('build/flags') in keys:
        from unicum.core.runtime.session import Session
        from unicum.core.textures import FlagCache
        flags = FlagCache(Session(generation=0))
        check('a packaged flag is drawn though the disk holds none',
              flags.source('FR') == 'img://gui/maps/icons/unicum/flags/FR.png'
              and flags.data_uri('FR').startswith('data:image/png;base64,'))
    for path in _CLIENT_READS:
        if mods.shipper('res/' + path) not in keys:
            continue
        check('the client can read %s itself' % path, PackageResMgr.isFile(path))

    # The core's entry FIRST, which is the order that can hurt: the loader
    # calls fini() in no defined order, and a mod taking itself off after the
    # core has already closed everything must not raise.
    order = list(mods.MODS)
    for key, entry, _ in sorted(loaded, key=lambda item: order.index(item[0])):
        entry.fini()
        check('%s: its entry stopped it' % key, not _started(entry))
    check('and the install is empty again%s' % _listing(sorted(unicum.installed())),
          not unicum.installed())


def _check_install(archives, said):
    """Extract every archive into one tree, as ResMgr merges them, and run it."""
    workdir = tempfile.mkdtemp(prefix='unicum-release-')
    try:
        for archive in archives:
            with zipfile.ZipFile(archive.path) as handle:
                handle.extractall(workdir)
        res = os.path.join(workdir, 'res')
        game = os.path.join(workdir, 'game')
        os.makedirs(os.path.join(game, 'res_mods', '2.4.0.0'))
        os.chdir(game)
        install_fake_client(FakeBigWorld())
        sys.modules['gui.shared'].g_eventBus = FakeEventBus()
        PackageResMgr.root = res
        sys.modules['ResMgr'] = PackageResMgr
        sys.path.insert(0, os.path.join(res, 'scripts', 'client'))

        # In the order the client MOUNTS the archives, which is alphabetical
        # and measured (tools/mods.py). The core's file name sorts LAST of
        # them all, '.' coming before '_', so this is the hard case every run:
        # every mod's entry point runs before the core's own.
        loaded, keys = [], set(archive.key for archive in archives)
        for archive in sorted(archives, key=lambda one: os.path.basename(one.path)):
            entry, records = _load(archive, res, said)
            loaded.append((archive.key, entry, records))
        if 'core' in keys:
            _check_running(loaded, keys, res, workdir)
        else:
            _check_refusals(loaded)
    finally:
        os.chdir(TOOLS)
        shutil.rmtree(workdir, ignore_errors=True)
