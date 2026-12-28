# -*- coding: utf-8 -*-
"""The box that stops the upload, per account, and the hiding box that stops
nothing."""
from __future__ import absolute_import

from checks.common import check


def check_battle_setting():
    """The box that stops the upload, and the hiding box that stops nothing."""
    from unicum.core.settings import DEFAULTS, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.labels import HIDE_BATTLES_VAR

    # The battles are what the site is built on, and the box that stops them
    # is the player's, per Wargaming account, since Wargaming's review asked
    # for one (2026-12-09). The mod's own master switch is still not it: that
    # one is about what it draws.
    #
    # A flat `sendBattles` left in a file by the builds that had one (up to
    # 0.7.1) names no account, and until 2026-12-10 that was taken as reason
    # enough to drop it, which turned the player's no into a yes the first
    # time they updated. Wargaming's review refused the release over it: an
    # answer that cannot be addressed to an account holds the upload off for
    # every account that has not answered for itself.
    check('the setting that stops them is one entry per account',
          DEFAULTS['uploads'] == {} and 'sendBattles' not in DEFAULTS)
    held = validate({'sendBattles': False})
    check('an old settings.json that turned them off is still honoured',
          'sendBattles' not in held
          and held['uploadsBefore'] == {'battles': False}
          and _sends(held) is False)
    check('and an account it was never asked about sends nothing either',
          _uploads(held, '9') == {'battles': False, 'replays': False, 'loadouts': False})
    answered = validate({'sendBattles': False, 'uploads': {'7': {'battles': True}}})
    check('an account that answers for itself is what wins, and only for itself',
          _uploads(answered, '7')['battles'] is True
          and _uploads(answered, '9')['battles'] is False)
    check('and the answer survives the pass that normalises the file',
          validate(held)['uploadsBefore'] == {'battles': False})
    check('the window carries the box only when it is handed an account',
          'sendBattles' not in to_window(validate({}))
          and to_window(validate({}), uploads={'battles': False, 'replays': True,
                                               'loadouts': True})['sendBattles'] is False)
    check('and it is not a flat setting on the way back either',
          'sendBattles' not in from_window({'sendBattles': False}))
    check('the mod being off starts no upload a fresh install would not',
          _sends(validate({'enabled': False})) is False and _sends(validate({})) is False)

    # What a player gets instead: their own list out of sight, owned by the
    # site, so it never lands in settings.json.
    values = validate({})
    check('the battle-hiding box follows the site rather than settings.json',
          to_window(values)[HIDE_BATTLES_VAR] is False
          and to_window(values, True, False, True)[HIDE_BATTLES_VAR] is True
          and HIDE_BATTLES_VAR not in from_window({HIDE_BATTLES_VAR: True}))
    check('and hiding the battles, the site\'s own box, does not stop a send',
          _sends(validate({'uploads': {'7': {'battles': True}}}), '7') is True)


def _sends(values, account=None):
    """`sends_battles` read off a validated dictionary, without a session."""
    from unicum.core.settings import Settings
    settings = Settings.__new__(Settings)
    settings._values = values
    if account is not None:
        settings.account = lambda: account
    return settings.sends_battles()


def _uploads(values, account):
    """What one account is answered about the three, off a validated dictionary."""
    from unicum.core.settings import Settings
    settings = Settings.__new__(Settings)
    settings._values = values
    return settings.uploads(account)
