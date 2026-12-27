# -*- coding: utf-8 -*-
"""Whether the client is somewhere an upload may happen at all.

The mod promises, in its own description, that nothing is sent during a
battle. Every upload checks it before it starts -- `isPlayerAccount()` is the
client's own answer, true in the garage and false once the player is an
avatar in an arena -- and until now that was the whole of it.

It is not enough, because the uploads do not finish where they start. A
replay goes out in up to four pieces, each begun by the answer to the one
before, and a fleet of loadouts or a queue of battles goes out a batch at a
time the same way. A player who leaves the garage for a battle while one of
those is in flight took the client somewhere the promise says nothing is
sent, and the remaining pieces went anyway.

Wargaming's review put it plainly on 2026-12-10: "remove the promise that
nothing is sent during battle unless the sender enforces it". This is the
sender enforcing it, asked again before every piece and every batch rather
than once at the start.

True when the client cannot be asked at all, which is the checks' own
environment and a client without the module: a question that cannot be put
is not an answer of no, and the callers each have their own reasons not to
run outside a client.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.runtime.lobby')


def in_the_lobby():
    """Whether the player is in the garage rather than in a battle."""
    try:
        from helpers import isPlayerAccount
    except ImportError:
        return True
    try:
        return bool(isPlayerAccount())
    except Exception:
        _logger.exception('could not read whether the client is in the garage')
        return True


def in_a_battle():
    """Whether the player is an avatar in an arena.

    False at the login screen and in the space between, where the player is
    neither a garage account nor an avatar -- which is where a battle-only
    reading would otherwise read as "loading into battle".
    """
    try:
        from helpers import isPlayerAvatar
    except ImportError:
        return False
    try:
        return bool(isPlayerAvatar())
    except Exception:
        _logger.exception('could not read whether the client is in a battle')
        return False
