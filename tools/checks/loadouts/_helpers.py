# -*- coding: utf-8 -*-
"""Shared by the loadout checks: the sample accounts, the record builders, and
the fake session, link and switch the uploader checks drive.

The record builders (`_with_devices`, `_with_crew`) and the fakes (`_Recorder`,
`_Link`, `_Switch`) are each used by more than one of the split modules, so
they live here rather than being copied between them.
"""
from __future__ import absolute_import

#: The account every store in here belongs to, and a second one beside it.
#:
#: Named rather than implied: the file is keyed by account, and a check that
#: did not say whose rows it was writing would be the shape the bug had. The
#: two ids are the ones `_Link` already holds secrets for, so a store and a
#: sign-in in the same check are the same account.
ACCOUNT = '7'
OTHER_ACCOUNT = '9'


def _with_devices(tank, names, extra=None, boosters=(), consumables=()):
    """A record carrying these slots in its active setups.

    Two setup groups, as the client has them and as the site reads them: the
    devices and directives of one, the consumables of the other.
    """
    record = {
        'tankId': tank,
        'setups': {'devices': {'active': 0, 'layouts': [{'optDevices': list(names),
                                                         'boosters': list(boosters)}]},
                   'ammo': {'active': 0, 'layouts': [{'shells': [],
                                                      'consumables': list(consumables)}]}},
    }
    if extra:
        record.update(extra)
    return record


def _with_crew(tank, count, skill='repair'):
    """A record whose crew has this many members."""
    return {'tankId': tank,
            'crew': [{'role': 'commander', 'skills': [skill]} for _ in range(count)]}


class _Recorder(object):
    """A session that writes down what was asked of it and answers on command.

    Deliberately not the fake client's own session: that one performs real
    HTTP, and the request under test here deletes a player's rows.
    """

    def __init__(self):
        self.calls = []
        self.answer = None

    def callback(self, delay, func):
        func()

    def subscribe(self, *args):
        pass

    def fetch(self, url, callback, headers=None, timeout=10.0, method='GET', post_data=''):
        self.calls.append((url, method))
        if self.answer is not None:
            callback(self.answer)


class _Link(object):
    """The account signed in and the secret that belongs to it, together.

    `GameLink` hands both back in one call so they cannot name two different
    accounts, which is the defect Wargaming's review refused three times. A
    double that let them disagree would let a check pass on a mod that still
    does.
    """

    def __init__(self, account='7'):
        self.signed_in = account
        self._secrets = {'7': 'a-linked-client', '9': 'another-linked-client'}

    @property
    def secret(self):
        return self._secrets.get(self.signed_in)

    def credential(self):
        return self.signed_in, self._secrets.get(self.signed_in)

    def sign_in(self, account):
        self.signed_in = account


class _Switch(object):
    """Settings reduced to the one box this is about, and who is signed in.

    The account matters as much as the box since 2026-12-10: a withdrawal is
    owed by one account, and `sign_in` is how a check switches account the way
    a player does.
    """

    def __init__(self, on=True, account='7', uploads=None):
        self.on = on
        self.listeners = []
        self.signed_in = account
        self.uploads = uploads if uploads is not None else {}

    def sends_loadouts(self):
        return self.on

    def account(self):
        return self.signed_in

    def sign_in(self, account):
        self.signed_in = account

    def __getitem__(self, key):
        if key == 'uploads':
            return self.uploads
        raise KeyError(key)

    def on_change(self, listener):
        self.listeners.append(listener)

    def set(self, on):
        self.on = on
        for listener in self.listeners:
            listener()
