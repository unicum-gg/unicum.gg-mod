# -*- coding: utf-8 -*-
"""The sending itself: a transfer stops the moment the player unticks the box,
switches account, or queues up for a battle, and a paused account does not send
on a drain continuation.

  - `check_a_paused_account_does_not_send_on_the_drain`
  - `check_a_switch_stops_the_transfer`
  - `check_nothing_is_sent_during_a_battle`
  - `check_replay_stops_mid_upload`

`_Answered`, the client's response object the sending reads its answers off,
lives here with the only checks that drive it.
"""
from __future__ import absolute_import

import os
import shutil
import tempfile
import time

from checks.common import check
from checks.replays._helpers import _Link, _Session, _Settings


class _Answered(object):
    """The client's response object, cut to what `answered` reads off it."""

    def __init__(self, code=200, body=None):
        self.responseCode = code
        self.body = body


def check_a_paused_account_does_not_send_on_the_drain():
    """A drain continuation does not restart a paused account's upload.

    `_post` is reached from `answered` when a replay is stored, not only from
    `flush`. The per-account backoff was checked in `flush` and `_collect` but
    not here, so another account's answer arriving while a paused account was
    signed in could start its upload before the pause expired. CodeRabbit
    flagged it on 2026-12-23.
    """
    import os
    import shutil
    import sys
    import tempfile
    import types as modules
    from unicum.core.replays.uploader import Uploader

    helpers = sys.modules.get('helpers') or modules.ModuleType('helpers')
    sys.modules['helpers'] = helpers
    helpers.isPlayerAccount = lambda: True

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        path = os.path.join(workdir, 'copy-1')
        with open(path, 'wb') as handle:
            handle.write(b'replay')
        session, link = _Session(), _Link('7')
        up = Uploader(session, _Settings(), link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': now, 'account': '7', 'file': path}]
        up._known = set(['1'])

        up._pause('7', 1000.0)
        up._post()
        check('a paused account sends no piece from the drain', session.fetched == [])
        check('and its copy is kept, not dropped', len(up._queue) == 1)

        # Pause over: the same drain sends.
        up._quiet_until = {}
        up._busy_since = None
        up._post()
        check('and once the pause is over the piece goes out', len(session.fetched) == 1)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_switch_stops_the_transfer():
    """Switching account mid-transfer stops it; it does not re-sign it.

    Wargaming's review, 2026-12-11: "Before sending another replay part or
    loadout batch, check that sharing is still enabled and that the same
    account is still signed in. If the account changed, stop the transfer
    instead of sending the remaining data with the new account's link."

    The piece after the switch is the one that mattered: the account was read
    when the replay was picked, and the link is read again for every request,
    so the remaining pieces of one account's replay went out signed by the
    next account's link.
    """
    import os
    import shutil
    import sys
    import tempfile
    import types as modules
    from unicum.core.replays import sending
    from unicum.core.replays.uploader import Uploader

    helpers = sys.modules.get('helpers') or modules.ModuleType('helpers')
    sys.modules['helpers'] = helpers
    helpers.isPlayerAccount = lambda: True

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    held = sending._MAX_PART_BYTES
    try:
        os.chdir(workdir)
        sending._MAX_PART_BYTES = 4
        path = os.path.join(workdir, 'copy-1')
        with open(path, 'wb') as handle:
            handle.write(b'0123456789')
        session, link = _Session(), _Link('7')
        up = Uploader(session, _Settings(), link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': int(time.time()),
                      'account': '7', 'file': path}]
        up._known = set(['1'])
        up._post()
        check('the first piece goes out under its own account',
              len(session.fetched) == 1
              and session.fetched[0][2]['headers']['Authorization'] == 'Bearer a-secret')
        session.fetched[0][1](_Answered())
        check('and so does the second', len(session.fetched) == 2)

        # The player signs out and in as somebody else mid-transfer.
        link.sign_in('9')
        session.fetched[1][1](_Answered())
        check('a switch stops the pieces that had not gone yet',
              len(session.fetched) == 2)
        check('the copy is kept for the account that played it',
              len(up._queue) == 1 and up._queue[0]['account'] == '7')

        # And an unlinked client sends nothing either.
        link.sign_in('7')
        up._busy_since = None
        link._secrets = {}
        up._post()
        check('an unlinked account sends no piece at all',
              len(session.fetched) == 2)
    finally:
        sending._MAX_PART_BYTES = held
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_nothing_is_sent_during_a_battle():
    """A transfer that began in the garage does not follow the player into a battle.

    The mod's own description says nothing is sent during a battle. Every
    upload checked that before it started and never again, and an upload does
    not finish where it starts: a replay goes out in up to four pieces, each
    begun by the answer to the one before. A player who queued up mid-upload
    took the client somewhere the promise says nothing is sent, and the rest
    went anyway.

    Wargaming's review on 2026-12-10: "remove the promise that nothing is sent
    during battle unless the sender enforces it". This is the sender enforcing
    it, so the sentence can stay.
    """
    import os
    import shutil
    import sys
    import tempfile
    import types as modules
    from unicum.core.replays import sending
    from unicum.core.replays.uploader import Uploader

    helpers = sys.modules.get('helpers') or modules.ModuleType('helpers')
    sys.modules['helpers'] = helpers
    in_garage = [True]
    helpers.isPlayerAccount = lambda: in_garage[0]

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    held = sending._MAX_PART_BYTES
    try:
        os.chdir(workdir)
        sending._MAX_PART_BYTES = 4
        path = os.path.join(workdir, 'copy-1')
        with open(path, 'wb') as handle:
            handle.write(b'0123456789')
        session, link = _Session(), _Link('7')
        up = Uploader(session, _Settings(), link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': int(time.time()),
                      'account': '7', 'file': path}]
        up._known = set(['1'])
        up._post()
        check('in the garage, the first piece goes out', len(session.fetched) == 1)
        session.fetched[0][1](_Answered())
        check('and the next follows it', len(session.fetched) == 2)

        # The player queues up while the rest is still to go.
        in_garage[0] = False
        session.fetched[1][1](_Answered())
        check('a battle stops the pieces that had not gone yet',
              len(session.fetched) == 2)
        check('and the pass ends rather than sitting in flight',
              up._busy_since is None)

        # Back in the garage, what was owed is still owed.
        in_garage[0] = True
        check('the copy is kept, not dropped', len(up._queue) == 1)
    finally:
        sending._MAX_PART_BYTES = held
        helpers.isPlayerAccount = lambda: True
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_replay_stops_mid_upload():
    """Unticking the box while a replay is going out stops the rest of it.

    The defect this stands guard over, refused by Wargaming's review on
    2026-12-10 in these words: "a replay can keep uploading after the player
    turns off replay sharing or battle-result sharing. Please recheck the
    sharing settings before sending each replay part and stop sending further
    parts as soon as either option is off."

    It was true. A replay goes out in up to four pieces, each started by the
    answer to the one before, and the box was read once per replay rather
    than once per piece. The window was as long as three round trips.

    Driven to the wire here, which nothing in this suite did before: the
    pieces are counted off the session's own record of what it was asked to
    send. The piece size is cut down to four bytes for the length of the
    check, so a ten byte file is three pieces instead of 17 MB.
    """
    # The client is in the garage here: `helpers.isPlayerAccount` is shared
    # between checks through sys.modules, and an upload refuses to continue
    # into a battle (`runtime/lobby.in_the_lobby`).
    import sys, types as _modules
    _helpers = sys.modules.get('helpers') or _modules.ModuleType('helpers')
    sys.modules['helpers'] = _helpers
    _helpers.isPlayerAccount = lambda: True
    from unicum.core.replays import sending
    from unicum.core.replays.store import QUEUE

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    held_size = sending._MAX_PART_BYTES
    try:
        os.chdir(workdir)
        sending._MAX_PART_BYTES = 4
        path = os.path.join(workdir, 'copy-1')
        with open(path, 'wb') as handle:
            handle.write(b'0123456789')
        entry = {'arenaUniqueId': '1', 'startedAt': int(time.time()),
                 'account': '7', 'file': path}
        session, settings = _Session(), _Settings()
        from unicum.core.replays.uploader import Uploader
        up = Uploader(session, settings, _Link())
        up._queue = [entry]
        # Named by the server, which is what `_next` waits for.
        up._known = set(['1'])
        up._post()
        check('a replay too big for one request goes out in pieces',
              len(session.fetched) == 1 and 'part=0&parts=3' in session.fetched[0][0])
        session.fetched[0][1](_Answered())
        check('and the next piece follows the answer to the one before',
              len(session.fetched) == 2 and 'part=1&parts=3' in session.fetched[1][0])

        # The moment that matters: the player unticks between two pieces.
        settings.tell(False)
        session.fetched[1][1](_Answered())
        check('unticking it stops the pieces that had not gone yet',
              len(session.fetched) == 2)
        check('and the pass ends rather than sitting in flight for ever',
              up._busy_since is None)
        check('the copy is dropped rather than kept for the next tick',
              up._queue == [] and not os.path.exists(path))
        check('which is written away, so a restart does not bring it back',
              not (os.path.exists(QUEUE) and 'copy-1' in open(QUEUE).read()))

        # The same guard covers the first piece, so a box unticked while a
        # replay waits in the queue sends nothing at all.
        quiet = _Settings(sends=False)
        session = _Session()
        up = Uploader(session, quiet, _Link())
        up._queue = [dict(entry)]
        up._known = set(['1'])
        up._post()
        check('and a replay whose box is already off sends no piece at all',
              session.fetched == [])
    finally:
        sending._MAX_PART_BYTES = held_size
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)
