# -*- coding: utf-8 -*-
"""The per-account loadout box: what `validate` makes of it, how an older
install-wide key is read, and that it stops the sending rather than the drawing."""
from __future__ import absolute_import

from checks.common import check


def check_loadout_setting():
    import os
    import tempfile
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate

    # The box is back since 2026-12-09, one entry per Wargaming account under
    # `uploads`, and it stops the sending rather than hiding the page. The
    # site's own Hide my loadouts from my page is the other question and
    # keeps them counting; these assertions hold the two apart.
    check('the switch is kept per account, not per install',
          validate({})['uploads'] == {}
          and validate({'uploads': {'7': {'loadouts': False}}})['uploads']
          == {'7': {'loadouts': False}})
    # The flat key the builds up to 0.11.1 wrote names no account, and that
    # was taken as reason to drop it until 2026-12-10, so a player who had
    # turned sharing off found it on again after updating. Wargaming's review
    # refused the release over it. The answer is kept apart from `uploads`,
    # whose keys are account ids, and holds the kind off for every account
    # that has not answered for itself.
    check('and the flat key an older build wrote is still read as a refusal',
          'sendLoadouts' not in validate({'sendLoadouts': False})
          and validate({'sendLoadouts': False})['uploads'] == {}
          and validate({'sendLoadouts': False})['uploadsBefore'] == {'loadouts': False})
    settings = Settings(Session(generation=0),
                        store=os.path.join(tempfile.mkdtemp(), 'settings.json'))
    check('a fresh install sends nothing until the player turns it on',
          not settings.sends_loadouts())
    settings.account = lambda: '7'
    settings.update({'uploads': {'7': {'loadouts': True}}})
    check('an account that turned the loadouts on sends them',
          settings.sends_loadouts())
    settings.update({'enabled': False})
    check('and the mod turned off still sends them, because that switch is '
          'about what it draws', settings.sends_loadouts())
    settings.update({'uploads': {'7': {'loadouts': False}}})
    check('turning the loadouts back off stops them',
          not settings.uploads('7')['loadouts'])
    check('and the battles and replays it never turned on stay off',
          not settings.uploads('7')['battles'] and not settings.uploads('7')['replays'])
    check('and another account that has not opted in sends none',
          not settings.uploads('8')['loadouts'])
