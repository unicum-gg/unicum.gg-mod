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
import collections
import glob
import imp
import logging
import os
import re
import shutil
import sys
import tempfile
import zipfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

from checks.client import install_fake_client
from checks.common import check
from checks.engine import FakeBigWorld

import mods

#: Where the package lives inside an archive, which is where ResMgr merges it.
_PACKAGE = 'res/scripts/client/unicum/'

#: Where a path the build ships from outside src/ lands inside an archive.
#:
#: `mods.SHIPS` says WHICH mod ships a file; this says WHERE it goes, the one
#: thing the manifest leaves to the builder (`members()` in build_mods.py).
#: Restated rather than imported because that builder runs on Python 3 and
#: this runs on the client's 2.7 -- and it is not a second source of truth: if
#: the two disagree, the archive is missing a file named here, which fails.
_INSIDE = (
    ('build/as3/', 'res/gui/flash/'),
    # The restyled client libraries keep the client's own file names and go in
    # at the client's own path: that IS the override.
    ('build/restyle/', 'res/gui/flash/'),
    ('build/flags/', 'res/gui/maps/icons/unicum/flags/'),
    ('build/icon/tankButton/', 'res/gui/maps/icons/unicum/tankButton/'),
    # res/ is already written in the archive's own layout, so it ships as it is.
    ('res/', 'res/'),
)

#: The two shipped files that are renamed on the way in (build_mods.ICONS).
_RENAMED = {
    'build/icon/unicum.png': 'res/gui/maps/icons/unicum/icon.png',
    'build/icon/twitch.png': 'res/gui/maps/icons/unicum/twitch.png',
}

#: Suffixes that are page text, not a runtime asset.
#:
#: A mod's README is what its hub page says (tools/hub_pages.py), written for
#: players reading the portal. Both builders exclude it now; they did not, and
#: the per-mod archives then carried all eight of them into the client, 35419
#: bytes of page text, which is why this is a check and not a comment.
_PAGES = ('.md',)

#: Package resources the code reads through `resources.py`, by the path it asks
#: for. Each is checked in the run that carries the mod `mods.owner()` gives
#: it, because a lone archive holds only its own.
_READS = (
    'core/web/hangar/tank_menu.js', 'core/web/hangar/tank_menu.css',
    'core/web/hangar/account_card.js', 'core/web/hangar/account_card.css',
    'core/web/results/replay_tab.js',
    'twitch/web/hangar/twitch_panel.js', 'twitch/web/hangar/twitch_panel.css',
    'statistics/web/stronghold/core.js', 'statistics/web/results/battle_results.js',
    'statistics/web/results/battle_results.css',
    'core/badge_glyphs.json',
)

#: Folders the code LISTS through `resources.py`, with a name that must be in
#: each, or None where only the listing itself can be asserted.
_LISTS = (
    ('core/web/hangar/panel_icons', 'settings.png'),
    ('twitch/web/hangar/panel_icons', 'collapse.png'),
    ('core/web/hangar/icons', None),
)

#: Paths the CLIENT reads itself, in C++, before any mod runs, so these are
#: asked of ResMgr rather than of a namelist. Leaving the Gameface declaration
#: out is how the tank page button and the Twitch window silently fail to
#: appear, and there is no second road to check it any more: openwg's res_map
#: half answers -1 on every WG realm (src/unicum/core/layouts.py). Which
#: archive must hold each is `mods.shipper()`'s answer, not a constant here.
_CLIENT_READS = ('gui/gameface/mods/unicum/TankButton/TankButton.js',
                 'gui/gen_resources/unicum.json')

_ID = re.compile(r'<id>\s*(.+?)\s*</id>')
_VERSION = re.compile(r'<version>\s*(.+?)\s*</version>')

Archive = collections.namedtuple('Archive', 'path names key version meta')


class Section(object):

    def __init__(self, path):
        self._path = path

    @property
    def asBinary(self):
        with open(self._path, 'rb') as handle:
            return handle.read()

    def keys(self):
        return os.listdir(self._path)


class FakeEventBus(object):
    """The selftest never needs one: its client has no SWFs, so views.py never installs."""

    def addListener(self, *args, **kwargs):
        pass

    def removeListener(self, *args, **kwargs):
        pass


class PackageResMgr(object):
    """ResMgr answering from the archives' res/ tree, as the client merges it."""

    root = None
    # Paths answered as absent: the SWFs, as in the selftest, whose fake client
    # cannot host views.py; they are checked for in the archives on their own.
    hidden = ('gui/flash/',)

    @classmethod
    def _path(cls, path):
        return os.path.join(cls.root, *path.split('/'))

    @classmethod
    def isFile(cls, path):
        return not path.startswith(cls.hidden) and os.path.isfile(cls._path(path))

    @classmethod
    def openSection(cls, path):
        full = cls._path(path)
        return Section(full) if os.path.exists(full) else None


class Said(logging.Handler):
    """Keeps the records a check wants to read, as well as printing them.

    A refusal is a log line and nothing else -- the entry point returns
    normally, deliberately, so the client is not handed an exception every
    tick -- so listening is the only way to assert one happened.
    """

    def __init__(self):
        logging.Handler.__init__(self)
        self.records = []

    def emit(self, record):
        self.records.append(record)


def _listing(items, limit=6):
    """`': a, b, c'` to hang off a check's label, or '' when there is nothing to say."""
    items = list(items)
    if not items:
        return ''
    shown = items[:limit]
    rest = len(items) - len(shown)
    return ': ' + ', '.join(shown) + (' and %d more' % rest if rest else '')


def _place(rel):
    """Where a repo-relative shipped path lands inside an archive, or None."""
    if rel in _RENAMED:
        return _RENAMED[rel]
    for prefix, inside in _INSIDE:
        if rel.startswith(prefix):
            return inside + rel[len(prefix):]
    return None


def _walk(prefix):
    """The repo-relative files a SHIPS prefix covers, or None when it is not built."""
    full = os.path.join(REPO, *prefix.split('/'))
    if os.path.isfile(full):
        return [prefix]
    if not os.path.isdir(full):
        return None
    found = []
    for folder, _, names in os.walk(full):
        for name in sorted(names):
            found.append(os.path.relpath(os.path.join(folder, name), REPO).replace(os.sep, '/'))
    return found


def _assets():
    """What the archives ship from outside src/, by where it lands inside one.

    Two answers: {path inside an archive: (repo path, the mod shipping it)},
    and the SHIPS prefixes that are not built. A prefix nowhere on disk is a
    build step that has not run -- the npm ones, tools/build_as3.py -- which
    checks/boundaries.py reports as "not checked" rather than failing, so this
    does the same.

    Everything a mod is given, it ships. There is no third answer for files
    that are claimed and then left out: the one that used to need it is now in
    `mods.NOT_SHIPPED`, where a build input belongs.

    Over the whole of `mods.MODS`, deliberately, and not `mods.shipped()`: this
    answers "which mod ships this file", which a mod in development has an
    answer to like any other. Restricting it would cost two things at once --
    an unfinished archive's own files (build/restyle, 5 SWFs today) would go
    unchecked, and the same files turning up in a SHIPPING archive would be
    reported as belonging to no mod rather than to the one they belong to.
    Whether a release may carry that mod is `_check_development`'s question.
    """
    placed, absent = {}, []
    for key in mods.MODS:
        for prefix in mods.SHIPS[key]:
            found = _walk(prefix)
            if found is None:
                absent.append(prefix)
                continue
            for rel in found:
                inside = _place(rel)
                if inside is None:
                    # Loud, because the alternative is a check that silently
                    # stops covering whatever was just added to SHIPS.
                    raise SystemExit('%s ships %s and this does not know where it lands inside '
                                     'an archive: add its prefix to _INSIDE' % (key, rel))
                if inside in placed and placed[inside][1] != key:
                    raise SystemExit('%s would ship from two archives, %s and %s, and a file may '
                                     'only come from one (tools/mods.py)'
                                     % (inside, placed[inside][1], key))
                placed[inside] = (rel, key)
    return placed, sorted(set(absent))


def _owned():
    """{path inside an archive: the mod that owns it} for every file of src/ that ships.

    `mods.owner()`'s answer, not a second opinion. The suffix is turned back to
    .pyc because the manifest names sources and an archive carries bytecode.
    """
    out = {}
    src = os.path.join(REPO, mods.SRC)
    for folder, _, names in os.walk(src):
        for name in sorted(names):
            rel = os.path.relpath(os.path.join(folder, name), src).replace(os.sep, '/')
            if name.endswith('.pyc') or name.endswith(_PAGES):
                continue
            # mods.unshipped(), and a developer's own overrides: owned by no
            # mod is exactly how they stay out of every archive.
            key = mods.owner(rel)
            if key is None:
                continue
            inside = _PACKAGE + rel[len('unicum/'):]
            if inside.endswith('.py'):
                inside = inside[:-len('.py')] + '.pyc'
            out[inside] = key
    return out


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


if __name__ == '__main__':
    main()
