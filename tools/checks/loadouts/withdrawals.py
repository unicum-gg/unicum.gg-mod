# -*- coding: utf-8 -*-
"""The withdrawal a player owes when they untick the box: that it stays tied to
the account that asked, survives a switch, can be taken back, is never guessed
at for an account-less legacy flag, and stops the batches still in hand."""
from __future__ import absolute_import

from checks.common import check
from checks.loadouts._helpers import ACCOUNT, _Link, _Recorder, _Switch, _with_crew


def check_withdrawal_survives_a_switch_mid_delay():
    """The gap between asking for the retry and making it, which was the refusal.

    Wargaming refused 0.14.4 over this: "a delayed loadout withdrawal can run
    under a different account after a switch. Please keep each retry tied to
    the account that requested it, and send it only if that same account is
    still linked and its withdrawal is still pending."

    The retry IS delayed: `_owe_withdrawal` runs at the garage and hands the
    request to a callback seconds later. The check drives that gap by hand.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        session, switch, link = _Recorder(), _Switch(on=True, account='7'), _Link('7')
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        uploader = Uploader(session, switch, link)
        loadouts.save_withdrawal('7', True)

        # The switch happens between the two, which is the whole point.
        switch.sign_in('9')
        link.sign_in('9')
        before = len(session.calls)
        uploader._withdraw()
        check('the retry made after a switch asks nothing of the server',
              len([c for c in session.calls[before:] if c[1] == 'DELETE']) == 0)
        check('and the account that asked is still owed it',
              loadouts.load_withdrawals() == set(['7']))

        # And a link that is not that account's cannot carry it either.
        switch.sign_in('7')
        link.sign_in(None)
        before = len(session.calls)
        uploader._withdraw()
        check('with no link signed in, nothing is sent',
              len([c for c in session.calls[before:] if c[1] == 'DELETE']) == 0)

        switch.sign_in('7')
        link.sign_in('7')
        uploader._withdraw()
        check('the account that asked, back with its own link, is served',
              loadouts.load_withdrawals() == set())
    finally:
        loadouts.STORE = store
        shutil.rmtree(folder, ignore_errors=True)


def check_withdrawal_is_cancelled_by_ticking_back():
    """Changing their mind before it goes out takes the request back.

    Unticking writes a request that outlives the session; ticking the box back
    on said nothing, so the next garage deleted the page the player had just
    asked to keep.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        session, switch, link = _Recorder(), _Switch(on=True, account='7'), _Link('7')
        session.answer = type('R', (object,), {'responseCode': 502, 'body': ''})()
        uploader = Uploader(session, switch, link)
        switch.set(False)
        check('unticking owes the request', loadouts.load_withdrawals() == set(['7']))
        switch.set(True)
        check('ticking it back on before it goes out takes it back',
              loadouts.load_withdrawals() == set())
        before = len(session.calls)
        uploader._owe_withdrawal()
        check('so the next garage asks the server for nothing',
              len([c for c in session.calls[before:] if c[1] == 'DELETE']) == 0)
    finally:
        loadouts.STORE = store
        shutil.rmtree(folder, ignore_errors=True)


def check_withdrawal_is_per_account():
    """A withdrawal one account asked for is never delivered for another.

    The defect this stands guard over, refused by Wargaming's review on
    2026-12-10: "a pending request to remove one account's shared loadouts can
    be retried under another account after switching. Please save each pending
    withdrawal against the account that requested it, retry it only with that
    account's link, and clear only that account's request when it succeeds."

    It was true, and it had two halves, both of them this file's fault: the
    request was one flag for the whole install, and every garage retried it
    with whatever link was signed in. So signing in as somebody else deleted
    THEIR published loadouts, and marked the request that was really owed as
    done. Driven here account by account, the way a player switches.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        session = _Recorder()
        switch = _Switch(on=True, account='7', uploads={'7': {'loadouts': True}})
        link = _Link('7')
        uploader = Uploader(session, switch, link)
        uploader._sent = {7169: {'f': 'abc', 'd': set(), 'c': 5}}
        loadouts.save_sent(ACCOUNT, uploader._sent)

        # Account 7 unticks, and the network refuses: the request is owed.
        session.answer = type('R', (object,), {'responseCode': 502, 'body': ''})()
        switch.set(False)
        check('the account that unticked the box is the one that owes it',
              loadouts.load_withdrawals() == set(['7']))

        # The player signs out and in as somebody else. This is the moment
        # the reviewer described.
        switch.sign_in('9')
        link.sign_in('9')
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        before = len(session.calls)
        uploader._on_garage()
        check('another account signing in sends no DELETE at all',
              len([c for c in session.calls[before:] if c[1] == 'DELETE']) == 0)
        check('and the request stays owed by the account that made it',
              loadouts.load_withdrawals() == set(['7']))
        check('whose published loadouts are therefore still there to delete',
              loadouts.load_sent(ACCOUNT) != {})

        # Account 9 unticking is its own request, not the same one. Refused
        # again, so both are owed at once and neither can stand in for the
        # other.
        session.answer = type('R', (object,), {'responseCode': 502, 'body': ''})()
        switch.on = True
        # Account 9 arrives with its box on, which is what the mod notes the
        # first time it sees an account; the untick after that is a change.
        uploader._sharing['9'] = True
        switch.set(False)
        check('a second account unticking owes a second request',
              loadouts.load_withdrawals() == set(['7', '9']))
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()

        # Back as 7, and this time it lands: only 7 is cleared.
        switch.sign_in('7')
        link.sign_in('7')
        uploader._withdraw()
        check('the account that comes back has its request delivered',
              '7' not in loadouts.load_withdrawals())
        check('and the other account is still owed its own',
              loadouts.load_withdrawals() == set(['9']))
    finally:
        loadouts.STORE = store
        shutil.rmtree(folder, ignore_errors=True)


def check_legacy_withdrawal_is_never_guessed_at():
    """The install-wide flag older builds wrote is acted on for nobody.

    It names no account. Attributing it to the one account whose loadout box
    is off was refused by Wargaming on 2026-12-10: "For old requests without
    an account, ask the player to confirm again instead of inferring the owner
    from a sharing setting." The box says this account shares no more; it does
    not say this account asked for what it already shared to be deleted.

    So the flag is left exactly where it is, and nothing is owed because of
    it. Asking the player is what can settle it, and this build does not ask.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    store = loadouts.STORE
    folders = []
    try:
        for uploads in ({'9': {'loadouts': False}},
                        {'7': {'loadouts': False}, '9': {'loadouts': False}},
                        {}):
            folder = tempfile.mkdtemp()
            folders.append(folder)
            loadouts.STORE = os.path.join(folder, 'loadouts.json')
            loadouts._write_store({'withdraw': True})
            Uploader(_Recorder(), _Switch(on=True, uploads=uploads), _Link('7'))
            check('an old withdrawal is owed by nobody, whoever has the box off',
                  loadouts.load_withdrawals() == set())
            check('and it is left on disk rather than quietly thrown away',
                  loadouts.load_legacy_withdraw())
    finally:
        loadouts.STORE = store
        for folder in folders:
            shutil.rmtree(folder, ignore_errors=True)


def check_loadouts_stop_mid_sweep():
    """Unticking the box stops the batches that had not gone yet.

    The same defect the replay upload was refused for on 2026-12-10, on the
    other upload and over a longer window: a fleet goes out in batches of
    fifty, each started by the answer to the one before, and the box was read
    once when the sweep began. `uploader.py` has always treated unticking as a
    withdrawal and asked the server to forget the account, which made it
    worse rather than better -- the batches still in hand carried on arriving
    AFTER that request, refilling what it had just emptied.

    The batch size is cut to one for the length of the check, so three
    vehicles are three batches instead of a hundred and fifty.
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
    from unicum.core.loadouts import sending
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    held_batch = sending._BATCH
    try:
        sending._BATCH = 1
        session, switch = _Recorder(), _Switch(on=True)
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        link = _Link()
        uploader = Uploader(session, switch, link)
        uploader._sent = {}
        fleet = [_with_crew(tank, 3) for tank in (7169, 7170, 7171)]
        uploader._post(fleet, [])
        check('a fleet bigger than one batch goes out in several',
              len([call for call in session.calls if call[1] == 'POST']) == 3)

        # And now the moment: the box goes off between two batches. The
        # recorder answers each request as it is made, so unticking has to be
        # done from inside the answer to the first.
        session, switch = _Recorder(), _Switch(on=True)
        link = _Link()
        uploader = Uploader(session, switch, link)
        uploader._sent = {}
        answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()

        posts = []

        def answering(url, callback, headers=None, timeout=10.0, method='GET', post_data=''):
            session.calls.append((url, method))
            if method == 'POST':
                posts.append(url)
                if len(posts) == 1:
                    switch.set(False)
            callback(answer)

        session.fetch = answering
        uploader._post([_with_crew(tank, 3) for tank in (7169, 7170, 7171)], [])
        check('unticking it stops the batches that had not gone yet',
              len(posts) == 1)
        check('and the withdrawal it asks for is the last word, not the first',
              [call[1] for call in session.calls] == ['POST', 'DELETE'])
        check('the sweep ends rather than holding the next one out',
              uploader._busy is False)
    finally:
        sending._BATCH = held_batch
        loadouts.STORE = store
        shutil.rmtree(folder, ignore_errors=True)


def check_withdrawal():
    """Unticking the box has to take the player off the site, not freeze them there."""
    import os
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        session, switch = _Recorder(), _Switch(on=True)
        link = _Link()
        uploader = Uploader(session, switch, link)
        uploader._sent = {7169: {'f': 'abc', 'd': set(), 'c': 5}}
        loadouts.save_sent(ACCOUNT, uploader._sent)

        switch.set(True)
        check('a setting that did not change asks for nothing', session.calls == [])

        # Refused: the rows are still published, so the ask must survive.
        session.answer = type('R', (object,), {'responseCode': 502, 'body': ''})()
        switch.set(False)
        check('unticking the box asks the server to forget the account',
              len(session.calls) == 1 and session.calls[0][1] == 'DELETE')
        check('and it is the loadouts endpoint it asks',
              session.calls[0][0].endswith('/api/game/loadouts'))
        check('a refusal leaves the withdrawal owed',
              loadouts.load_withdrawals() == set(['7']))
        check('and leaves the fingerprints alone, so nothing is silently re-sent',
              loadouts.load_sent(ACCOUNT) != {})

        # The retry, as a new garage would make it, and this time it lands.
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        uploader._withdraw()
        check('a confirmed withdrawal is no longer owed',
              loadouts.load_withdrawals() == set())
        check('and the fingerprints go with it', loadouts.load_sent(ACCOUNT) == {})
        check('so that re-ticking the box uploads the carousel afresh',
              uploader._sent == {} and uploader._held is None)

        # Ticking it back on is not a second withdrawal.
        before = len(session.calls)
        switch.set(True)
        check('ticking the box back on asks the server for nothing',
              len(session.calls) == before)
    finally:
        loadouts.STORE = store
