"""Exercise the reload harness outside the game.

The client is a slow place to find out that a hook did not come back off.
This stands in fake BigWorld and client GUI modules, drives the bootstrap
through a full edit-and-reload cycle, and checks the one property the whole
design rests on: after stop(), the game's own function is back, by identity.

    python2.7 tools/selftest.py

Python 2.7, same as the client.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mods

from checks.agent import check_user_agent
from checks.api import check_browser_scope, check_entries, check_lookup, check_scales
from checks.client import install_fake_client
from checks.common import FLAG_CODES, REPO, check, render_stub
from checks.engine import FakeBigWorld
from checks.fakes import (
    FakeContact,
    FakeContactConverter,
    FakeContactsDataProvider,
    FakeProfileWindow,
    FakeSortieCandidatesLegionariesDP,
    FakeStrongholdBattleRoom,
    FakeVInfo,
    ORIGINAL_ADD_VEHICLE_INFO,
    ORIGINAL_BUILD_LIST,
    SENTINEL_REGION)
from suite import run_checks


def main():
    import imp
    import logging
    logging.basicConfig(level=logging.INFO,
                        format='       %(name)s: %(message)s')

    workdir = tempfile.mkdtemp(prefix='unicum-selftest-')
    original_cwd = os.getcwd()
    try:
        # A copy, so a test run never writes .pyc into the checkout. Without
        # what is never shipped, read from the manifest the release build
        # reads: a developer who turned a mod off in their own
        # `local_settings.py` otherwise tested a package no player has, and
        # the first assertion of this file failed on a hook the suite had
        # itself asked not to install.
        src_root = os.path.join(workdir, 'src')
        # Both spellings of each one. Python 2 imports a lone .pyc, and
        # `imp.load_source` leaves one beside the source, so excluding the
        # module by name alone let a developer's probe install itself into
        # every run of the suite -- where its own cost then landed in the
        # table the measuring check reads.
        names = [path.split('/')[-1] for path in mods.UNSHIPPED]
        unshipped = names + [name + 'c' for name in names if name.endswith('.py')]
        shutil.copytree(os.path.join(REPO, 'src'), src_root,
                        ignore=shutil.ignore_patterns(*unshipped))

        # The mod resolves its caches against the client's working directory.
        # Running from a scratch one keeps a test run from reading or writing
        # anything under the checkout.
        os.chdir(workdir)

        # Flags the mod can resolve, laid out as the client sees them. Only
        # their names matter: the cache offers what was on disk at startup.
        flags_dir = os.path.join(workdir, 'res_mods', '2.4.0.0', 'gui', 'maps',
                                 'icons', 'unicum', 'flags')
        os.makedirs(flags_dir)
        for code in FLAG_CODES:
            open(os.path.join(flags_dir, code + '.png'), 'wb').close()

        bigworld = FakeBigWorld()
        target = install_fake_client(bigworld)
        stub = imp.load_source('mod_unicum_dev', render_stub(workdir, src_root))

        def hooked():
            return target.__dict__['addVehicleInfo'] is not ORIGINAL_ADD_VEHICLE_INFO

        def delegates():
            # Account id 0 is a player the server will not name, and the mod
            # now puts its own badge on that row, so what this proves is that
            # the original ran and its value survived underneath -- not that
            # nothing was added.
            component = target()
            component.addVehicleInfo(FakeVInfo(0), None)
            return component.get()['region'].startswith(SENTINEL_REGION)

        stub.init()
        check('load installed the hook', hooked())
        check('hook delegates to the original', delegates())
        check('watcher armed', bool(bigworld.pending))

        run_checks(workdir, bigworld)

        first_hook = target.__dict__['addVehicleInfo']
        generation_before = stub._generation

        # Touch a source file the way an editor would. This one because it
        # holds the hook the checks below look at; any source file triggers
        # the same reload.
        edited = os.path.join(src_root, 'unicum', 'statistics', 'battle', 'drawing.py')
        os.utime(edited, (os.path.getatime(edited), os.path.getmtime(edited) + 10))

        bigworld.run_pending()
        check('reload happened', stub._generation == generation_before + 1)
        check('hook was reinstalled, not stacked',
              target.__dict__['addVehicleInfo'] is not first_hook)
        check('still delegates to the game original', delegates())

        bigworld.run_pending()
        check('watcher still running after reload', bool(bigworld.pending))

        # A reload with a broken file must not take the watcher down.
        with open(edited) as handle:
            intact = handle.read()
        with open(edited, 'a') as handle:
            handle.write('\nthis is not python\n')
        bigworld.run_pending()
        check('broken source leaves the original restored', not hooked())
        bigworld.run_pending()
        check('watcher survived the failed load', bool(bigworld.pending))

        # And the fix lands without a restart, which is the whole point.
        with open(edited, 'w') as handle:
            handle.write(intact)
        bigworld.run_pending()
        check('saving a fix recovers in place', hooked())

        stub.fini()
        check('fini leaves the game function untouched', not hooked())
        # Not `pending`: a response the fake client is still about to deliver
        # is its own, and the session's alive gate already makes it a no-op.
        check('fini cancelled every callback', not bigworld.scheduled)

        # Undoing a patch has to put back what was *stored*, which is not
        # always what getattr returned.
        check('classmethod restored as a descriptor, not a bound method',
              isinstance(FakeContactConverter.__dict__['makeBaseUserProps'],
                         classmethod))
        check('classmethod still callable off the class',
              FakeContactConverter.makeBaseUserProps(
                  FakeContact(1))['region'] is None)
        check('inherited method left inherited, not shadowed',
              'as_setInitDataS' not in FakeProfileWindow.__dict__)
        check('plain method restored to the original function',
              FakeContactsDataProvider.__dict__['buildList'] is ORIGINAL_BUILD_LIST)
        check('skirmish room patches undone',
              'as_setMembersS' not in FakeStrongholdBattleRoom.__dict__
              and 'as_updateRallyS' not in FakeStrongholdBattleRoom.__dict__
              and '_makePlayerVO' not in FakeSortieCandidatesLegionariesDP.__dict__)

        check_browser_scope(src_root)
        check_entries(src_root)

        from unicum.core import config
        check_user_agent(bigworld)
        check_lookup(bigworld, src_root, config.API_BASE, 'resolve')
        check_scales(bigworld, src_root, config.API_BASE)

        print('\nall checks passed')
    finally:
        # Windows will not remove the directory a process is standing in.
        os.chdir(original_cwd)
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == '__main__':
    main()
