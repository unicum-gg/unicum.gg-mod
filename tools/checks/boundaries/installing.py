# -*- coding: utf-8 -*-
"""A mod installs on its own and comes back off without the others, the core
starts with no mod module on disk, and a present archive whose install fails
is told apart from a missing one rather than lost in silence.

Paths are taken off `checks.common.REPO` rather than this file's `__file__`,
so they stay right wherever in the package a reader of them lives.
"""
from __future__ import absolute_import

import os
import shutil
import subprocess
import sys
import tempfile

from checks.common import check, REPO

import mods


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
    check('every mod is installed again',
          len(unicum._products) == len(unicum.products.discovered()))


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

    def fails(key, session, shared):
        # The install raises ImportError whatever the mod: the two cases are
        # told apart by `_archive_present`, not by this.
        raise ImportError('No module named %s.something_this_core_calls' % key)

    handler = _Capture()
    logger = logging.getLogger('unicum')
    logger.addHandler(handler)
    # On their OWN install hook and products dict: `_start_product` stops a mod
    # already in `_products` before it reinstalls, so probing `discord` against
    # the real dict would close the live session the self-test started before
    # this check (its callbacks, its settings section, its presence client).
    saved_install = unicum.products.install
    saved_products = unicum._products
    unicum.products.install = fails
    unicum._products = {}
    try:
        # A present archive: `unicum.discord` imports with nothing of the client
        # to hand, and its install (stubbed to fail here) then raises.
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
        unicum.products.install = saved_install
        unicum._products = saved_products
