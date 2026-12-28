# -*- coding: utf-8 -*-
"""A battle played by one account is never sent under another's link."""
from __future__ import absolute_import

from checks.common import check
from checks.battles._helpers import _FakeSession, _Link, _Settings


def check_battles_go_to_the_account_that_played_them():
    """A battle played by one account is never sent under another's link.

    The defect this stands guard over, and it is worse than the one Wargaming's
    review named on 2026-12-10: the queue outlives the session that filled it,
    which is what it is for, and the upload is signed with the link of whoever
    is signed in when it finally goes out. A battle played by one account and
    sent after a switch went out under the other account's link, and landed on
    the other player's page. The mod ships an account selector on the login
    screen, so that switch is one click.

    Driven to the wire: what the session was asked to send is what is counted.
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
    from unicum.core.battles.sending import Sending
    from unicum.core.battles.store import QUEUE, save_queue

    workdir = tempfile.mkdtemp(prefix='unicum-battles-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        session, settings, link = _FakeSession(), _Settings(), _Link()
        sender = Sending.__new__(Sending)
        sender._session, sender._settings, sender._link = session, settings, link
        sender._queue = [{'arenaUniqueId': '1', 'account': '7'},
                         {'arenaUniqueId': '2', 'account': '9'}]
        #  lives on the reporter that mixes this in; the box itself
        # is read elsewhere (), so it is simply on here.
        sender._sends = lambda: True
        sender._batch = 10
        sender._busy_since = None
        sender._quiet_until = 0.0
        sender._last_flush = 0.0
        sender._settled = []
        sender._replays = None
        save_queue(sender._queue)

        sender._post()
        check('the account signed in sends its own battles',
              len(session.fetched) == 1
              and '"arenaUniqueId": "1"' in session.fetched[0][2].get('post_data', '')
              .replace('"arenaUniqueId":"1"', '"arenaUniqueId": "1"'))
        sent = session.fetched[0][2].get('post_data', '')
        check('and not the one the other account played',
              '"2"' not in sent)
        check('whose battle stays on disk for it, rather than being dropped',
              [row['arenaUniqueId'] for row in sender._queue] == ['1', '2'])
        check('the request is signed by the link of that same account',
              session.fetched[0][2].get('headers', {}).get('Authorization')
              == 'Bearer secret-7')
        check('and the account is ours, not something the wire carries',
              'account' not in sent)

        # The switch the reviewer described, one click on the login screen.
        session.fetched = []
        link.sign_in('9')
        sender._busy_since = None
        sender._post()
        check('after a switch, the other account sends only what it played',
              len(session.fetched) == 1 and '"2"' in session.fetched[0][2].get('post_data', '')
              and '"1"' not in session.fetched[0][2].get('post_data', ''))
        check('under its own link', session.fetched[0][2].get('headers', {}).get('Authorization')
              == 'Bearer secret-9')

        # Signed out: nothing is sent at all, rather than sent under the last
        # link the client happened to hold.
        session.fetched = []
        link.sign_in(None)
        sender._busy_since = None
        sender._post()
        check('signed out, nothing goes anywhere', session.fetched == [])
        check('and the pass ends rather than staying in flight',
              sender._busy_since is None)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)
