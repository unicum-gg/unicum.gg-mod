"""The mod boundaries, enforced.

`tools/mods.py` says which mod owns each file. This reads every import
in the tree and fails when one crosses a boundary it may not: a mod
reaching into another mod, or the core reaching into any of them.

Direction is the whole rule. A mod may take anything from the core, which
is why the core is the condition of installing a mod at all. The core may
take nothing from a mod, because a core that needs one is not a core: it
would ship an archive that does not work on its own and every mod's zip
would carry a dependency nobody declared.

Mods may not see each other either, and that is the rule the split is
really about. A player installs Ratings without Twitch, so a deferred import
of `twitch_panel` from a ratings module is not a style question: it is an
ImportError on a machine that does not have that archive, caught and retried
forever by exactly the kind of silent loop `checks/imports.py` was written
for.

The crossings that exist today are declared in `DEBTS`, and this asserts that
list exactly: a new crossing fails the build, and so does a debt that has
been paid and not deleted.
"""
from __future__ import absolute_import

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile

from checks.common import check, REPO
from checks.imports import _module_file, _modules

import mods


def _resolve(rel, node):
    """The dotted mod module an ImportFrom names, or None if it is not ours.

    Handles `from unicum.x import y` and the relative `from . import y` /
    `from ..x import y` forms, which resolve against the importing module's
    own package.
    """
    if not node.level:
        if node.module and node.module.split('.')[0] == 'unicum':
            return node.module
        return None
    # rel is like 'unicum/battle/flags.py'; its package is 'unicum.statistics.battle'.
    parts = rel[:-len('.py')].split('/')
    if parts[-1] == '__init__':
        parts.pop()
    package = parts[:-1] if parts[-1] != '__init__' else parts
    # One dot means this package, two means the one above it.
    up = node.level - 1
    package = package[:len(package) - up] if up else package
    if not package:
        return None
    return '.'.join(package + ([node.module] if node.module else []))


def _targets(rel, tree):
    """(line, dotted module) for every import of ours this module makes."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            dotted = _resolve(rel, node)
            if not dotted:
                continue
            for alias in node.names:
                if alias.name == '*':
                    yield node.lineno, dotted
                    continue
                # `from unicum.core.api import entry` names the submodule, not a
                # name inside the package.
                deeper = dotted + '.' + alias.name
                yield node.lineno, deeper if _module_file(deeper) else dotted
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split('.')[0] == 'unicum':
                    yield node.lineno, alias.name


def _rel_of(dotted):
    """The path under src that a dotted module resolves to, or None."""
    path = _module_file(dotted)
    if not path:
        return None
    return os.path.relpath(path, os.path.join(REPO, mods.SRC)).replace(os.sep, '/')


#: The trees the build ships from, beside the package. `build/` is generated,
#: so an absent one is a build that has not run rather than a failure.
_SHIPPED_FROM = ('res', 'build/as3', 'build/flags', 'build/icon')


def _unclaimed_outside_src():
    """(files nobody ships, roots that are not built yet)."""
    unclaimed, absent = [], []
    for root in _SHIPPED_FROM:
        base = os.path.join(REPO, *root.split('/'))
        if not os.path.isdir(base):
            absent.append(root)
            continue
        for folder, _, files in os.walk(base):
            for name in sorted(files):
                rel = os.path.relpath(os.path.join(folder, name), REPO).replace(os.sep, '/')
                if mods.not_shipped(rel) or mods.shipper(rel):
                    continue
                unclaimed.append(rel)
    return unclaimed, absent


def check_products():
    """Every file belongs to one mod, and no import crosses a boundary."""
    homeless, crossings = [], {}

    for rel, tree in _modules():
        mine = mods.owner(rel)
        if mine is None and not mods.unshipped(rel):
            homeless.append(rel)
            continue
        if mine is None:
            continue

        for line, dotted in _targets(rel, tree):
            target = _rel_of(dotted)
            if target is None:
                # `checks/imports.py` is the one that judges whether a name
                # exists; a module that does not resolve is its finding.
                continue
            theirs = mods.owner(target)
            if theirs is None or theirs == mine or theirs == 'core':
                continue
            crossings.setdefault(rel, []).append('%s:%d -> %s (%s)'
                                                 % (rel, line, dotted, theirs))

    check('every file of the package belongs to a mod%s'
          % ('' if not homeless else ': ' + ', '.join(sorted(homeless))),
          not homeless)

    # The assets are not imported, so they are checked by ownership alone.
    assets = []
    src = os.path.join(REPO, mods.SRC)
    for folder, _, files in os.walk(src):
        for name in sorted(files):
            if name.endswith('.py') or name.endswith('.pyc'):
                continue
            rel = os.path.relpath(os.path.join(folder, name), src).replace(os.sep, '/')
            if mods.owner(rel) is None and not mods.unshipped(rel):
                assets.append(rel)
    check('every asset of the package belongs to a mod%s'
          % ('' if not assets else ': ' + ', '.join(sorted(assets))), not assets)

    declared = set(mods.SEAMS) | set(mods.DEBTS)
    found = set(crossings)
    surprises = sorted(crossings[rel][0] for rel in found - declared)
    paid = sorted(declared - found)
    check('no import crosses a mod boundary undeclared%s'
          % ('' if not surprises else ': ' + '; '.join(surprises)), not surprises)
    check('every declared seam and debt still exists%s'
          % ('' if not paid else ', but these are gone and can be deleted from '
             'mods.SEAMS or mods.DEBTS: ' + ', '.join(paid)), not paid)

    unclaimed, absent = _unclaimed_outside_src()
    check('every file the build ships from outside src belongs to a mod%s'
          % ('' if not unclaimed else ': ' + ', '.join(sorted(unclaimed))), not unclaimed)
    if absent:
        print('       not built, so not checked: %s' % ', '.join(absent))

    counts = {}
    for rel, _ in _modules():
        key = mods.owner(rel)
        if key:
            counts[key] = counts.get(key, 0) + 1
    print('       ' + ', '.join('%s %d' % (key, counts.get(key, 0))
                                for key in mods.MODS))


def check_one_product(bigworld):
    """A mod installs on its own, and comes back off without the others.

    The capability the whole split rests on, exercised rather than reasoned
    about: a player who unzipped one mod has the core and that mod
    and nothing else, and the client calls `fini` on each archive in an order
    nobody controls.
    """
    import unicum

    # What stays queued with the mod down belongs to the bootstrap, not to it:
    # the source watcher outlives every load, which is the point of it. So the
    # question is never "is anything scheduled" but "is anything of the mod's
    # still scheduled", and this is the baseline that answers it.
    unicum.stop()
    outside = len(bigworld.scheduled)

    unicum.start(mod='twitch')
    check('one mod brings the core up with it', unicum._core is not None)
    check('and installs itself and nothing else', list(unicum._products) == ['twitch'])

    unicum.stop('twitch')
    check('stopping a mod leaves the core standing',
          unicum._core is not None and not unicum._products)
    unicum.stop()
    check('and stop() then closes the core, leaving nothing of its own queued',
          unicum._core is None and len(bigworld.scheduled) == outside)

    # Back to the whole mod: every check after this one expects it installed.
    unicum.start()
    check('every mod is installed again', len(unicum._products) == len(unicum._PRODUCTS))


#: What the core-alone child prints when it has done each thing asked of it.
_ALONE = ('core alone started', 'absent mod skipped', 'core alone stopped clean')

_CHILD = '''"""Run by check_core_alone in a tree stripped to the core archive."""
import os, sys
sys.path.insert(0, sys.argv[1])
from checks.client import install_fake_client
from checks.common import FLAG_CODES
from checks.engine import FakeBigWorld
work, src = sys.argv[2], sys.argv[3]
os.chdir(work)
flags = os.path.join(work, 'res_mods', '2.4.0.0', 'gui', 'maps', 'icons', 'unicum', 'flags')
os.makedirs(flags)
for code in FLAG_CODES:
    open(os.path.join(flags, code + '.png'), 'wb').close()
bigworld = FakeBigWorld()
install_fake_client(bigworld)
sys.path.insert(0, src)
import unicum
unicum.start(mod='core')
assert unicum._core is not None and not unicum._products, unicum._products
print('core alone started')
unicum.start(mod='statistics')
assert not unicum._products, unicum._products
print('absent mod skipped')
unicum.stop()
assert unicum._core is None and not bigworld.scheduled, bigworld.scheduled
print('core alone stopped clean')
'''


def check_core_alone():
    """The core starts with no mod module on disk, which is the whole point.

    The property every other piece of the split rests on, and the one a test
    inside this process cannot ask: `unicum` is already imported here, from
    the whole tree. So the tree is copied, everything a mod owns is
    deleted, and the question is put to a child interpreter.

    What it must survive is a player who unzipped the core and nothing else:
    the core comes up, asking for a mod that is not installed leaves it
    uninstalled rather than raising, and stopping leaves nothing queued.
    """
    work = tempfile.mkdtemp(prefix='unicum-core-alone-')
    try:
        src = os.path.join(work, 'src')
        shutil.copytree(os.path.join(REPO, 'src'), src)
        kept, dropped = 0, 0
        for folder, _, files in os.walk(os.path.join(src, 'unicum'), topdown=False):
            for name in files:
                path = os.path.join(folder, name)
                rel = os.path.relpath(path, src).replace(os.sep, '/')
                if rel.endswith('.pyc'):
                    os.remove(path)
                    continue
                if mods.unshipped(rel):
                    # Unclaimed is not the same as the core's: a player's
                    # install has no developer probe, and running one here is
                    # not free either.
                    os.remove(path)
                    continue
                if mods.owner(rel) in (None, 'core'):
                    kept += 1
                else:
                    os.remove(path)
                    dropped += 1
            if not os.listdir(folder):
                os.rmdir(folder)
        child = os.path.join(work, 'core_alone.py')
        with open(child, 'w') as handle:
            handle.write(_CHILD)
        done = subprocess.Popen(
            [sys.executable, child, os.path.join(REPO, 'tools'), work, src],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = done.communicate()[0]
        said = [line.strip() for line in out.splitlines()]
        missing = [want for want in _ALONE if want not in said]
        check('the core starts with no mod module on disk (%d core files, %d removed)%s'
              % (kept, dropped,
                 '' if not missing else ': ' + out[-600:].decode('utf-8', 'replace')),
              done.returncode == 0 and not missing)
    finally:
        shutil.rmtree(work, ignore_errors=True)


#: A package-relative resource path, as `resources.py` takes them: forward
#: slashes, under a mod's own `web/` or the core's.
_ASSET = re.compile(r'^(?:\w+/)?web(?:/[\w.-]+)*$')


def check_package_assets():
    """Every asset path written in the code points at a file that is there.

    The one class of reference no other check can see. `resources.read` takes
    a string relative to the package and answers None when the file is
    nowhere, and its callers log what they lost and carry on, so a path that
    moved shows up as a surface that quietly stopped drawing. Moving the
    mods' `web/` trees in with their code is exactly the move that breaks
    them, and there is no import to catch it.
    """
    src = os.path.join(REPO, mods.SRC, 'unicum')
    missing, seen = [], 0
    for folder, _, files in os.walk(os.path.join(REPO, mods.SRC)):
        for name in sorted(files):
            if not name.endswith('.py'):
                continue
            path = os.path.join(folder, name)
            with open(path) as handle:
                tree = ast.parse(handle.read(), path)
            for node in ast.walk(tree):
                value = getattr(node, 's', None)
                if not isinstance(value, str) or not _ASSET.match(value):
                    continue
                seen += 1
                if not os.path.exists(os.path.join(src, *value.split('/'))):
                    rel = os.path.relpath(path, os.path.join(REPO, mods.SRC))
                    missing.append('%s names %s' % (rel.replace(os.sep, '/'), value))
    check('every asset path the code names exists (%d checked)%s'
          % (seen, '' if not missing else ': ' + '; '.join(sorted(missing))), not missing)


def check_product_entry():
    """The entry a mod ships asks for ITS mod, by keyword.

    `start` takes the generation first, because the dev bootstrap already
    installed in a client passes it positionally. So a mod entry that
    sends its name positionally puts it in the generation and leaves `mod`
    None, which makes start() do the FULL start: every archive's entry then
    tears the others down and rebuilds them, and the log says
    `generation=reload`. That shipped, and the only sign of it was that one
    line.
    """
    path = os.path.join(REPO, 'dev', 'mod_unicum_entry.py.in')
    with open(path) as handle:
        text = handle.read()
    check('the mod entry starts its own mod by keyword',
          'unicum.start(mod=MOD)' in text
          and 'unicum.start(MOD)' not in text)
    check('and stops it by name, which stop() takes first',
          'unicum.stop(MOD)' in text)


def check_a_stale_archive_is_named_not_dropped_in_silence():
    """A present archive whose install fails is told apart from a missing one.

    Every mod's zip ships a core at the same path, so a player can end up with
    a core newer than one mod's own files (the last zip unpacked wins). The
    core then calls a module that archive does not carry, `_start_product`
    catches the ImportError, and the two cases look alike from there. A missing
    archive is the ordinary case and stays an info line; a present one whose
    install fails on an import is said once at error level with the traceback,
    so the mismatch is not lost. They are told apart by whether the mod's own
    package imports (`_archive_present`), which is what this pins -- the silent
    loss of ratings on a mixed-version install is the regression it guards. The
    probes run on their own `_products`, so a throwaway session stopped here
    never closes the live one the self-test started before this check.
    """
    import logging
    import unicum

    records = []

    class _Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    def stale(session, shared):
        # A present archive whose install fails on an import of one of its
        # own modules: the out-of-date case.
        raise ImportError('No module named discord.something_this_core_calls')

    def absent(session, shared):
        raise ImportError('No module named ghost')

    handler = _Capture()
    logger = logging.getLogger('unicum')
    logger.addHandler(handler)
    # On their OWN installer map and products dict: `_start_product` stops a mod
    # already in `_products` before it reinstalls, so probing `discord` against
    # the real dict would close the live session the self-test started before
    # this check (its callbacks, its settings section, its presence client).
    saved_installers = unicum._INSTALLERS
    saved_products = unicum._products
    unicum._INSTALLERS = dict(saved_installers)
    unicum._INSTALLERS['discord'] = stale
    unicum._INSTALLERS['ghost'] = absent
    unicum._products = {}
    try:
        # A present archive: `unicum.discord` imports with nothing of the client
        # to hand, and its install then fails on an import.
        check('a mod whose package imports is seen as installed',
              unicum._archive_present('discord') is True)
        del records[:]
        unicum._start_product('discord', 0)
        errors = [record for record in records if record.levelno >= logging.ERROR]
        check('a present archive whose install fails is named once at error level',
              len(errors) == 1)
        check('and the error names the core, so the player knows what to match',
              errors and 'core' in errors[0].getMessage())
        check('and nothing is left half-installed', 'discord' not in unicum._products)

        # An archive that is not installed at all: its package does not import.
        check('a mod whose package does not import is seen as absent',
              unicum._archive_present('ghost') is False)
        del records[:]
        unicum._start_product('ghost', 0)
        check('a missing archive says nothing above info',
              not [record for record in records if record.levelno >= logging.WARNING])
    finally:
        logger.removeHandler(handler)
        unicum._INSTALLERS = saved_installers
        unicum._products = saved_products


def check_shipped_mods_have_a_russian_listing():
    """A reminder, not a gate: a shipped mod carries its Russian hub listing.

    The build already requires a mod's English `README.md` -- it is the hub page
    and the meta.xml text. The Russian hub listing is `README.ru.md` beside it,
    and nothing enforces it yet because the Russian listings are still being
    backfilled (statistics and twitch have none). So this does not fail: it names
    the shipped mods still missing one, so a release stops forgetting the Russian
    page the way this once was. See `RELEASING.md`.
    """
    missing = sorted(
        key for key in mods.MODS
        if mods.ships(key)
        and not os.path.exists(os.path.join(REPO, mods.SRC, 'unicum', key, 'README.ru.md'))
    )
    if missing:
        print('note shipped mods still without a README.ru.md (Russian hub '
              'listing): %s' % ', '.join(missing))
    else:
        check('every shipped mod carries its Russian hub listing', True)
