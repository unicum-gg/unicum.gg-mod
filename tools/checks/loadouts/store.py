# -*- coding: utf-8 -*-
"""The on-disk store, keyed by account: what it reads back, and the shapes
written by other mods or older builds that it must survive without raising."""
from __future__ import absolute_import

from checks.common import check
from checks.loadouts._helpers import ACCOUNT, OTHER_ACCOUNT, _with_devices


def check_loadout_store():
    """The file survives a mod that did not write it in this shape."""
    import json
    import os
    import tempfile
    from unicum.core.loadouts import rules
    from unicum.core.loadouts import store as loadouts

    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'loadouts.json')
    store, loadouts.STORE = loadouts.STORE, path
    try:
        check('no file means nothing was ever sent', loadouts.load_sent(ACCOUNT) == {})
        # A store from before this was keyed by account. Its rows name
        # nobody, so they are not attributed to whoever is signed in: the
        # price is one full upload per account, once, and the alternative is
        # reading another account's build as this one's.
        with open(path, 'wb') as handle:
            json.dump({'sent': {'7169': 'oldfingerprint'}}, handle)
        check("a store written for the install is not read as an account's",
              loadouts.load_sent(ACCOUNT) == {})
        # Per account, which a flat file could not say. Two linked accounts
        # on one client can own the same tank, and `restored` would have put
        # one account's devices into the other's upload.
        slots = {'devices': {'at': 0, 'optDevices': ['rammer', None, None],
                             'boosters': []},
                 'ammo': {'at': 0, 'consumables': []}}
        loadouts.save_sent(OTHER_ACCOUNT,
                           {7169: {'f': 'theirs', 'd': set(['rammer']), 'c': 5,
                                   'a': slots}})
        check("one account does not read another account's fleet",
              loadouts.load_sent(ACCOUNT) == {})
        check('and the other account reads its own',
              loadouts.load_sent(OTHER_ACCOUNT).get(7169, {}).get('f') == 'theirs')
        loadouts.save_sent(ACCOUNT, {7169: {'f': 'abc', 'd': set(['rammer']),
                                            'c': 5, 'a': slots}})
        check('what a sweep saves comes back as it went in',
              loadouts.load_sent(ACCOUNT) == {7169: {'f': 'abc', 'd': set(['rammer']),
                                              'c': 5, 'a': slots}})
        check('without touching the account beside it',
              loadouts.load_sent(OTHER_ACCOUNT).get(7169, {}).get('f') == 'theirs')
        # One fact, one answer. Written as [] a missing set came back as an
        # empty one, which reads as "we know it carried nothing" and stops
        # `demounted` protecting that vehicle, while `restored` still reads
        # the same entry as unknown.
        loadouts.save_sent(ACCOUNT, {7169: {'f': 'abc', 'd': None, 'c': None,
                                            'a': None}})
        check('and what is not known stays unknown across a save',
              loadouts.load_sent(ACCOUNT) == {7169: {'f': 'abc', 'd': None,
                                                     'c': None, 'a': None}})
        # A hand edit, a half-written file, a build from the future. The
        # slots are asked for a group and a setup index, and a string
        # answers neither; the raise would come out of a sweep running
        # inside a callback, where it leaves the uploader busy and silent
        # for the rest of the session. Checked where the file is read,
        # which is the only place the shape is not ours.
        with open(path, 'wb') as handle:
            json.dump({'sent': {ACCOUNT: {'7169': {'f': 'abc', 'a': 'rammer'}}}},
                      handle)
        check('a store entry of the wrong shape is read as unknown',
              loadouts.load_sent(ACCOUNT) == {7169: {'f': 'abc', 'd': None,
                                                     'c': None, 'a': None}})
        # A network answer outlives the generation that sent it, so a reload
        # can hand the serialiser the shape the PREVIOUS build kept in memory.
        # Raising there runs inside a fetch callback: it loses the whole store
        # and reports an error the player can do nothing about. Seen live.
        loadouts.save_sent(ACCOUNT, {7169: 'a bare fingerprint from before the reload'})
        back = loadouts.load_sent(ACCOUNT)
        check('a store handed the shape an older generation held is still written',
              back[7169]['f'] == 'a bare fingerprint from before the reload')
        # What matters is not which empty it round-trips to but what that
        # empty means: nothing is known about the devices, so nothing is
        # protected, and the vehicle is recorded again on its next change.
        check('and the vehicle it names is simply unprotected until it changes',
              not rules.demounted(_with_devices(7169, ['rammer']), back[7169]))
        check('unprotected against a crew that left, too',
              not rules.uncrewed({'tankId': 7169, 'crew': []}, back[7169]))

        # A withdrawal has to survive both a failed request and a closed game,
        # so it lives in the same file and must not be written over by the
        # fingerprints, nor they by it.
        check('nothing is owed to a player who never asked',
              loadouts.load_withdrawals() == set())
        loadouts.save_withdrawal('7', True)
        check('an unticked box is remembered, under the account that unticked it',
              loadouts.load_withdrawals() == set(['7']))
        loadouts.save_sent(ACCOUNT, {7169: {'f': 'abc', 'd': set(), 'c': 5}})
        check('and survives a sweep saving over the same file',
              loadouts.load_withdrawals() == set(['7']))
        loadouts.save_withdrawal('9', True)
        check('a second account asking is a second request, not the same one',
              loadouts.load_withdrawals() == set(['7', '9']))
        loadouts.save_withdrawal('7', False)
        check('and a server that confirmed one clears only that one',
              loadouts.load_withdrawals() == set(['9']))
        loadouts.save_withdrawal('9', False)
        check('until the server confirms it', loadouts.load_withdrawals() == set())
        loadouts.save_withdrawal(None, True)
        check('a withdrawal with no account on it is not written at all',
              loadouts.load_withdrawals() == set())
        check('which leaves the fingerprints alone',
              loadouts.load_sent(ACCOUNT) == {7169: {'f': 'abc', 'd': set(), 'c': 5,
                                              'a': None}})
    finally:
        loadouts.STORE = store
