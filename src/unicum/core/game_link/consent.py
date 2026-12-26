# -*- coding: utf-8 -*-
"""The one consent the link screen records.

The three uploads -- the battles this client plays, their replay files, and
how the player sets their vehicles up -- are off for every account until the
player ticks the box on the link screen and links. That tick is the whole of
the opt-in Wargaming's review asked for on 2026-12-26: linking by itself starts
nothing, and a client linked only for Twitch sends none of its play.

Kept out of `entry_window.py` so that file stays within the line limit, and
because it is one idea: the screen says yes, this writes it down, and
`settings/store.py` reads it back off the account id.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.game_link.consent')

#: The settings, handed over by the bootstrap. The screen cannot reach them
#: itself, and nothing else here touches them.
_settings = None


def set_settings(settings):
    global _settings
    _settings = settings


def record(link):
    """Turn the three uploads on for the account being linked.

    Called from the link screen's Continue, which the box above it gates: the
    box is unticked and the button does nothing until it is set, so a player who
    reaches here has said yes. The three boxes in the settings adjust it after.
    """
    if _settings is None:
        return
    account = link.signed_in
    if not account:
        _logger.info('no account signed in to record the upload consent for')
        return
    try:
        from unicum.core.settings.defaults import UPLOAD_KINDS
        _settings.update({'uploads': {
            str(account): dict((kind, True) for kind in UPLOAD_KINDS)}})
        _logger.info('account %s opted in to the three uploads', account)
    except Exception:
        _logger.exception('could not record the upload consent')
