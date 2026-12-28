# -*- coding: utf-8 -*-
"""A replay is owned by the account that played it, so a cleanup or a refusal
touches only that account's copies and never another's on the same install.

  - `check_replays_go_to_the_account_that_played_them` -- a copy is sent, and a
    battle waited for, only under the account that played it.
  - `check_a_box_off_drops_only_the_account_that_set_it` -- one account's box
    off keeps another account's copies.
  - `check_a_closed_archive_drops_only_that_account` -- a full or closed archive
    for one account keeps another's.
  - `check_a_box_off_is_caught_after_an_account_switch` -- a second account's
    box off is still a falling edge after a switch.
"""
from __future__ import absolute_import

import time

from checks.common import check
from checks.replays._helpers import _Link, _Session, _Settings, _copy, _uploader


def check_replays_go_to_the_account_that_played_them():
    """A replay copied for one account is never sent under another's link.

    The same defect as the battles it rides with, on a file: the queue and the
    list of battles still wanted both outlive the session that filled them,
    and the upload is signed with the link of whoever is signed in when it
    goes out. The mod ships an account selector on the login screen, so the
    switch is one click.

    Driven account by account: what the session was asked to send is counted,
    and what is copied off disk is counted too.
    """
    # The client is in the garage here: `helpers.isPlayerAccount` is shared
    # between checks through sys.modules, and an upload refuses to continue
    # into a battle (`runtime/lobby.in_the_lobby`).
    import sys, types as _modules
    _helpers = sys.modules.get('helpers') or _modules.ModuleType('helpers')
    sys.modules['helpers'] = _helpers
    _helpers.isPlayerAccount = lambda: True
    import os
    import shutil
    import tempfile
    from unicum.core.replays.uploader import Uploader

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        session, link = _Session(), _Link('7')
        up = Uploader(session, _Settings(), link)
        up._queue = [_copy('1', now, account='7'), _copy('2', now, account='9')]
        up._known = set(['1', '2'])

        check('the account signed in sends its own copy',
              up._next('7').get('arenaUniqueId') == '1')
        check('and never the copy another account made',
              up._next('9').get('arenaUniqueId') == '2')

        # What a battle offered by one account is waited for under.
        up._wanted = {}
        up.offer('33', now)
        check('a battle is waited for under the account that played it',
              up._wanted.get('33', {}).get('account') == '7')
        link.sign_in('9')
        up.offer('44', now)
        check('and the next account signs its own the same way',
              up._wanted.get('44', {}).get('account') == '9')
        link.sign_in(None)
        up.offer('55', now)
        check('a battle offered with nobody signed in is not waited for',
              '55' not in up._wanted)

        # The collection pass: it must not copy somebody else's file for the
        # account that happens to be at the garage.
        link.sign_in('9')
        up._queue = []
        up._wanted = {'33': {'at': now, 'account': '7'}}
        up._collect()
        check('the pass leaves a battle of the other account waiting for it',
              '33' in up._wanted and up._queue == [])
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_box_off_drops_only_the_account_that_set_it():
    """One account turning the box off keeps another account's copies.

    Wargaming's review, 2026-12-23: "replay cleanup can remove pending
    uploads for other accounts on the same installation ... remove only the
    pending entries and staged copies belonging to the account whose sharing
    is disabled." The queue, the wanted list and the staged files all outlive
    the session that filled them and hold more than one account's battles, so
    the cleanup a falling box triggers has to name the account whose box fell
    and leave every other account's data exactly where it was.

    Both cleanup paths are driven here: `_on_setting`, which the falling box
    reaches through `on_change`, and the collector's own short-circuit when it
    finds the signed-in account's box already off.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.replays.uploader import Uploader

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        mine = os.path.join(workdir, 'copy-1')
        theirs = os.path.join(workdir, 'copy-2')
        for path in (mine, theirs):
            with open(path, 'wb') as handle:
                handle.write(b'replay')
        session, settings, link = _Session(), _Settings(), _Link('7')
        up = Uploader(session, settings, link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': now, 'account': '7', 'file': mine},
                     {'arenaUniqueId': '2', 'startedAt': now, 'account': '9', 'file': theirs}]
        up._wanted = {'33': {'at': now, 'account': '7'},
                      '44': {'at': now, 'account': '9'}}

        # Account 7, signed in, unticks the box.
        settings.tell(False)
        check('the box off drops the signed-in account\'s copy',
              [row['arenaUniqueId'] for row in up._queue] == ['2'])
        check('and deletes the signed-in account\'s staged file',
              not os.path.exists(mine))
        check('but the other account\'s copy is left on disk',
              os.path.exists(theirs))
        check('and the other account\'s queue entry is left in place',
              len(up._queue) == 1 and up._queue[0]['account'] == '9')
        check('the signed-in account\'s wanted battle is dropped',
              '33' not in up._wanted)
        check('the other account\'s wanted battle is kept',
              up._wanted.get('44', {}).get('account') == '9')

        # The collector's own sharing-off short-circuit scopes the same way.
        up._wanted = {'33': {'at': now, 'account': '7'},
                      '44': {'at': now, 'account': '9'}}
        up._collect()
        check('the collector drops only the signed-in account\'s wanted battles',
              list(up._wanted.keys()) == ['44'])

        # Nobody signed in: there is no owner to act for, so nothing is removed.
        link.sign_in(None)
        up._queue = [{'arenaUniqueId': '2', 'startedAt': now, 'account': '9', 'file': theirs}]
        up._wanted = {'44': {'at': now, 'account': '9'}}
        up._sending = True
        settings.tell(False)
        check('a falling box with no account signed in removes nothing',
              len(up._queue) == 1 and '44' in up._wanted and os.path.exists(theirs))
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_closed_archive_drops_only_that_account():
    """A full or closed archive for one account keeps another's copies.

    Wargaming's review, 2026-12-23: a refusal because the replay archive is
    full or the replay was not collected cleared the pending replays and staged
    copies of EVERY account on the computer, and paused them all. `_drop_all`
    now names the account that owned the refused upload (read off its entry, so
    a switch before the response lands does not move it), drops only that
    account's copies and wanted battles, and pauses only that account.
    """
    import os
    import shutil
    import tempfile

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        mine = os.path.join(workdir, 'copy-1')
        theirs = os.path.join(workdir, 'copy-2')
        for path in (mine, theirs):
            with open(path, 'wb') as handle:
                handle.write(b'replay')
        up = _uploader(
            [{'arenaUniqueId': '1', 'startedAt': now, 'account': '7', 'file': mine},
             {'arenaUniqueId': '2', 'startedAt': now, 'account': '9', 'file': theirs}],
            wanted={'33': {'at': now, 'account': '7'},
                    '44': {'at': now, 'account': '9'}})

        up._drop_all('archive_full', '7')
        check('the refused account\'s copy is dropped',
              [row['arenaUniqueId'] for row in up._queue] == ['2'])
        check('and its staged file is deleted', not os.path.exists(mine))
        check('the other account\'s copy is kept on disk', os.path.exists(theirs))
        check('the other account\'s queue entry is left in place',
              up._queue[0]['account'] == '9')
        check('the refused account\'s wanted battle is dropped', '33' not in up._wanted)
        check('the other account\'s wanted battle is kept',
              up._wanted.get('44', {}).get('account') == '9')
        check('only the refused account is paused',
              up._quiet_for('7') > time.time() and up._quiet_for('9') == 0.0)

        # A response with no account to attribute drops nothing at all.
        up2 = _uploader([{'arenaUniqueId': '5', 'startedAt': now, 'account': '9',
                          'file': theirs}], wanted={'44': {'at': now, 'account': '9'}})
        up2._drop_all('not_collected', None)
        check('a refusal with no account named drops nothing',
              len(up2._queue) == 1 and '44' in up2._wanted and up2._quiet_for('9') == 0.0)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_box_off_is_caught_after_an_account_switch():
    """A second account turning its box off after a switch still has its copies dropped.

    The falling edge used to be read from one shared flag: account 7 turning
    sharing off left it false, so when account 9 then signed in and turned its
    own box off, the uploader saw false following false, found no edge, and left
    9's staged copy on disk -- ready to upload if 9 re-enabled. CodeRabbit
    flagged it on 2026-12-23. The flag is per account now, defaulting to on, so
    9's own off is a falling edge whatever the account before it did.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.replays.uploader import Uploader

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        seven = os.path.join(workdir, 'copy-7')
        nine = os.path.join(workdir, 'copy-9')
        for path in (seven, nine):
            with open(path, 'wb') as handle:
                handle.write(b'replay')
        session, settings, link = _Session(), _Settings(), _Link('7')
        up = Uploader(session, settings, link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': now, 'account': '7', 'file': seven},
                     {'arenaUniqueId': '2', 'startedAt': now, 'account': '9', 'file': nine}]
        up._wanted = {'71': {'at': now, 'account': '7'},
                      '91': {'at': now, 'account': '9'}}

        # Account 7, signed in with the box on, turns it off: its own goes.
        settings.tell(False)
        check('the first account\'s copy is dropped on its own box off',
              [row['arenaUniqueId'] for row in up._queue] == ['2'] and not os.path.exists(seven))
        check('and the second account\'s copy is left alone', os.path.exists(nine))

        # Account 9 signs in with the box on, then turns it off. The shared flag
        # is still the first account's off; per account, 9 defaults to on, so
        # this is a falling edge for 9.
        link.sign_in('9')
        settings.sends = True
        settings.tell(False)
        check('the second account\'s copy is dropped when it turns its own box off',
              up._queue == [] and not os.path.exists(nine))
        check('and so is its wanted battle', '91' not in up._wanted)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)
