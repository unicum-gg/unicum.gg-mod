# -*- coding: utf-8 -*-
"""Shared by the replay checks: the fakes the uploader is built on, and the two
builders several checks want.

The uploader needs a session, a box to read sharing off, and the account link;
`_Session`, `_Settings` and `_Link` stand in for the three. `_uploader` builds
an uploader holding some entries with nothing of its own on disk, and `_copy`
builds a staged-copy entry the way the queue holds one.

Nothing here is taken from this file's `__file__`: the checks that touch disk
make their own temporary directory, so a reader of them is right wherever in
the package it lives.
"""
from __future__ import absolute_import


class _Session(object):
    """Enough of the session for the uploader, remembering what it was asked."""

    def __init__(self):
        self.subscribed = []
        self.scheduled = []
        self.fetched = []

    def subscribe(self, event, handler):
        self.subscribed.append(handler)
        return handler

    def callback(self, delay, func):
        self.scheduled.append((delay, func))

    def repeat(self, period, func):
        self.scheduled.append((period, func))

    def fetch(self, url, callback, **kwargs):
        self.fetched.append((url, callback, kwargs))


class _Settings(object):
    """The box, and the one listener the uploader registers on it.

    `on_change` is how unticking reaches the uploader at all: the real store
    notifies every listener on every change, and the uploader tells a falling
    edge from the rest. `tell()` is that notification, so a check can turn the
    box off the way a player does.
    """

    def __init__(self, sends=True):
        self.sends = sends
        self.listeners = []

    def sends_replays(self):
        return self.sends

    def on_change(self, listener):
        self.listeners.append(listener)

    def tell(self, sends):
        self.sends = sends
        for listener in list(self.listeners):
            listener()


class _Link(object):
    """The account signed in and the secret that belongs to it, together.

    One object for both, as `GameLink` hands them over, so a check cannot
    pass on a mod that reads the account from one place and the secret from
    another -- which is exactly the defect Wargaming's review named.
    """

    def __init__(self, account='7'):
        self.signed_in = account
        self._secrets = {'7': 'a-secret', '9': 'another-secret'}

    @property
    def secret(self):
        return self._secrets.get(self.signed_in)

    def credential(self):
        return self.signed_in, self._secrets.get(self.signed_in)

    def sign_in(self, account):
        self.signed_in = account


def _uploader(entries, wanted=None):
    """An uploader holding `entries`, with nothing of its own on disk."""
    from unicum.core.replays.uploader import Uploader
    up = Uploader(_Session(), _Settings(), _Link())
    up._queue = list(entries)
    up._wanted = dict(wanted or {})
    return up


def _copy(arena_id, started_at, tries=None, account='7'):
    entry = {'arenaUniqueId': arena_id,
             'startedAt': started_at,
             'account': account,
             'file': 'copy-%s' % arena_id}
    if tries is not None:
        entry['tries'] = tries
    return entry
