# -*- coding: utf-8 -*-
"""Turning an account's uploads on when it links.

The three uploads -- the battles this client plays, their replay files, and
how the player sets their vehicles up -- are off for every account until that
account links, and linking is what turns them on. A client linked only for
Twitch never comes through here, so it sends none of its play. The switch in
the settings turns sharing back off, per account.

Kept out of `entry_window.py` so that file stays within the line limit, and
because it is one idea: the link lands, this writes it down, and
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


def record(account, share=True):
    """Write the account's sharing choice for the three uploads.

    Called from the link attempt the moment a non-Twitch link lands, with the
    attempt's OWN account -- never the one merely signed in now, which a switch
    mid-sign-in could make a different account (CodeRabbit, PR #66). `share`
    True is "Continue with Wargaming" and turns the three on; False is
    "Continue without sharing" and writes them OFF. False has to WRITE, not
    merely skip: an account that shared before keeps that saved choice across
    an unlink, so linking without sharing must overwrite it (CodeRabbit, PR
    #67). The settings boxes change it afterwards.
    """
    if _settings is None:
        return
    if not account:
        _logger.info('no account to record the sharing choice for')
        return
    try:
        from unicum.core.settings.defaults import UPLOAD_KINDS
        _settings.update({'uploads': {
            str(account): dict((kind, bool(share)) for kind in UPLOAD_KINDS)}})
        _logger.info('account %s sharing choice recorded: %s', account, bool(share))
    except Exception:
        _logger.exception('could not record the sharing choice')
