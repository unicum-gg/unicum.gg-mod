# -*- coding: utf-8 -*-
"""The one sender a vehicle entering a battle drives, and the bypass it used to
have that could still publish a stripped vehicle."""
from __future__ import absolute_import

from checks.common import check
from checks.loadouts._helpers import ACCOUNT, _Link, _Recorder, _Switch, _with_devices


def check_a_vehicle_going_to_battle_stripped():
    """The one sender that could still publish a vehicle with nothing on it.

    `_on_battle` exists because a vehicle entering a battle is the moment a
    loadout is worth sending on its own. It used to send the selected vehicle
    whatever the rules said, which was the whole of the bypass this change
    removes -- and removing it is not the same as the repair covering it: the
    repair is a no-op where the store does not say what was on the vehicle,
    and that is exactly where the bypass did its damage, because what goes
    out becomes the new baseline. A player who strips a tank and takes it out
    anyway lost the build for good, on the one path `_learn` cannot reach.
    """
    import os
    import tempfile
    from unicum.core.loadouts import rules, uploader as uploading
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    held_loadout = uploading.loadout
    try:
        full = _with_devices(7169, ['rammer', 'vents', 'stabilizer'],
                             extra={'crew': [{'role': 'commander',
                                              'skills': ['repair']}]})
        stripped = _with_devices(7169, ['rammer', None, None],
                                 extra={'crew': [{'role': 'commander',
                                                  'skills': ['repair']}]})
        session, switch, link = _Recorder(), _Switch(on=True, account=ACCOUNT), _Link(ACCOUNT)
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        uploader = Uploader(session, switch, link)
        # The garage and the selected vehicle, which this check is not about:
        # `_wanted` asks the client whether a player is signed in and the
        # stand-ins have no answer, so without this the method returns at its
        # first line and every assertion below passes for that reason.
        uploader._wanted = lambda: True
        uploader._selected = lambda: object()
        uploading.loadout = lambda vehicle, items=None: stripped

        # A store that knows the vehicle but not what was on it, which is
        # every store written before the slots were kept and the first sweep
        # after it.
        uploader._sent = {7169: {'f': 'a fingerprint from an older build',
                                 'd': rules.mounted(full),
                                 'c': rules.crewed(full), 'a': None}}
        uploader._on_battle()
        check('a stripped vehicle with no build in the store sends nothing',
              session.calls == [])
        check('and the build it was played with is still in the store',
              uploader._sent[7169]['d'] == rules.mounted(full))

        # And with the slots in hand, the same departure sends the build back.
        uploader._sent[7169]['a'] = rules.carried(full)
        uploader._on_battle()
        check('once the store says what was on it, the build goes out instead',
              [method for _, method in session.calls] == ['POST'])
        check('and what the store holds is the build, not the bare vehicle',
              uploader._sent[7169]['d'] == rules.mounted(full))
    finally:
        uploading.loadout = held_loadout
        loadouts.STORE = store
