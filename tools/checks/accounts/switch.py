# -*- coding: utf-8 -*-
"""Switching accounts mid-sign-in must not save a link under the wrong one.

This is the edge Wargaming refused the link for: the player starts a sign-in
on one account and, while it is in flight, switches the client to another. The
link and the sharing choices must never be written under an account that is no
longer the one signed in. Two moments can go wrong, and each has its own guard:

  * the TOKEN comes back for a different account than the one the trip started
    for (`link.connect`): the token is dropped, no sign-in opens;
  * the account changes while the BROWSER is open, so by the time the site
    answers `/api/game/me` a different account is signed in (`attempt._answered`):
    the attempt ends without saving the link or the sharing choice.

Both read the account live (`GameLink.signed_in`), never the value the two
second poll last saw, so a switch between the poll and the save is caught.
"""
from __future__ import absolute_import

from checks.common import check


def check_a_switch_during_the_token_fetch_opens_no_sign_in(workdir):
    """A token that names a different account than the trip started for is dropped.

    `connect` captures the account signed in now, asks for a web token, and the
    token comes back carrying the account it was minted for. If the player
    switched in between, that account is not the one the trip started for, so
    opening a sign-in on it would link under the wrong account. The token is
    dropped like a refused one; the control run, with no switch, opens as usual.
    """
    import sys
    import types as modules

    from unicum.core.game_link import link as link_module
    from unicum.core.game_link.link import GameLink

    opened = []
    ended = []
    scheduled = []

    class FakeAttempt(object):
        """Stands in for `Attempt`: records that it was made, never a browser."""

        def __init__(self, link, secret, done, twitch, account, share=True):
            self._link = link
            self.account = account

        def start(self, inside, outside):
            opened.append(self)

        def cancel(self):
            self._link._ended()

    class Answered(object):
        def __init__(self):
            self.responseCode = 200
            self.body = ('{"url": "https://eu.wargaming.net/id/openid/'
                         '?openid.mode=checkid_setup"}')

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def callback(self, delay, fn):
            scheduled.append(fn)

        def fetch(self, url, callback=None, **kwargs):
            if callback is not None:
                callback(Answered())

    class Token(object):
        """A web token the client hands back, minted for `dbid`."""

        def __init__(self, dbid):
            self._dbid = dbid

        def isValid(self):
            return True

        def getDatabaseID(self):
            return self._dbid

        def getToken(self):
            return 'WGTOKEN'

    class Requester(object):
        """Holds its callback so the token can be delivered after a switch."""

        def __init__(self):
            self._pending = []
            self._in = False

        def isInProcess(self):
            return self._in

        def request(self, timeout=None):
            self._in = True

            def answer(callback):
                self._pending.append(callback)
            return answer

        def deliver(self, dbid):
            self._in = False
            pending, self._pending = self._pending, []
            for callback in pending:
                callback(Token(dbid))

    requester = Requester()
    current = ['554095149']
    held = dict((name, sys.modules.get(name)) for name in
                ('helpers', 'constants', 'gui', 'gui.shared',
                 'gui.shared.utils', 'gui.shared.utils.requesters'))
    held_attempt = link_module.Attempt
    try:
        helpers = modules.ModuleType('helpers')
        helpers.isPlayerAccount = lambda: True
        sys.modules['helpers'] = helpers
        constants = modules.ModuleType('constants')

        class TokenType(object):
            WGNI = 'WGNI'
        constants.TOKEN_TYPE = TokenType
        sys.modules['constants'] = constants
        for name in ('gui', 'gui.shared', 'gui.shared.utils'):
            sys.modules[name] = modules.ModuleType(name)
        requesters = modules.ModuleType('gui.shared.utils.requesters')
        requesters.getTokenRequester = lambda kind: requester
        sys.modules['gui.shared.utils.requesters'] = requesters
        link_module.Attempt = FakeAttempt

        link = GameLink(Session(), store=workdir + '/switch-links.json',
                        account_id=lambda: current[0])
        link._follow_account()

        # Continue on account A. A token is asked for; the trip is pinned to A.
        link.connect(done=lambda name, twitch: ended.append((name, twitch)),
                     twitch=False, share=True)

        # THE SWITCH: the client is now on account B, and the token that comes
        # back is B's. It names an account the trip did not start for, so it is
        # dropped: no sign-in opens, and the caller is told it did not link.
        current[0] = '518080300'
        requester.deliver('518080300')
        check('a token for the switched-to account opens no sign-in',
              opened == [] and link.linking is False and ended == [(None, None)])

        # CONTROL: no switch. The token comes back for the account the trip
        # started for, and the sign-in opens as usual.
        del ended[:]
        current[0] = '554095149'
        link.connect(done=lambda name, twitch: ended.append((name, twitch)),
                     twitch=False, share=True)
        requester.deliver('554095149')
        check('a token for the same account opens the sign-in',
              len(opened) == 1 and opened[0].account == '554095149')
    finally:
        link_module.Attempt = held_attempt
        for name, module in held.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


def check_a_switch_before_the_link_saves_writes_nothing(workdir):
    """A switch while the browser is open saves neither the link nor the sharing.

    The attempt started for account A. By the time the site answers `/me`, the
    client is signed in with account B. Saving now would write A's link and A's
    sharing choice while B is the account signed in, so the attempt ends without
    saving anything. The control, with the same account still signed in, saves
    both.
    """
    from unicum.core.game_link import attempt as attempt_module
    from unicum.core.game_link import consent

    recorded = []

    class Me(object):
        def __init__(self):
            self.responseCode = 200
            self.body = ('{"name": "Easily", "twitch": "ready", '
                         '"twitchLogin": "easily"}')

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def callback(self, delay, fn):
            pass

        def fetch(self, url, callback=None, **kwargs):
            pass

    class Link(object):
        """A `GameLink` as far as `Attempt._answered` touches one."""

        def __init__(self, signed_in):
            self._session = Session()
            self.signed_in = signed_in
            self.account = signed_in
            self.linked = []
            self.ended = 0

        def _linked(self, account, secret, name, twitch, twitch_login=None):
            self.linked.append((account, secret, name))

        def _set(self, name, twitch, twitch_login=None):
            pass

        def _set_privacy(self, *privacy):
            pass

        def _ended(self):
            self.ended += 1

    held_record = consent.record
    try:
        consent.record = lambda account, share: recorded.append((account, share))

        # THE SWITCH: the attempt is account A's; account B is signed in now.
        switched = Link(signed_in='518080300')
        trip = attempt_module.Attempt(switched, 'secret', lambda name, twitch: None,
                                      twitch=False, account='554095149', share=True)
        trip._answered(Me())
        check('a switch before the save writes neither the link nor the sharing',
              switched.linked == [] and recorded == [] and switched.ended == 1)

        # CONTROL: the account that started the trip is still signed in, so the
        # link is saved under it and its sharing choice is recorded.
        same = Link(signed_in='554095149')
        trip = attempt_module.Attempt(same, 'secret', lambda name, twitch: None,
                                      twitch=False, account='554095149', share=True)
        trip._answered(Me())
        check('the same account still signed in saves the link and the sharing',
              [row[0] for row in same.linked] == ['554095149']
              and recorded == [('554095149', True)])
    finally:
        consent.record = held_record
