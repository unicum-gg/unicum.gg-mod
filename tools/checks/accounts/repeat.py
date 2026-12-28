# -*- coding: utf-8 -*-
"""A second Continue, while Wargaming is still handing out the sign-in token,
is ignored rather than cancelling and restarting the link."""
from __future__ import absolute_import

from checks.common import check


def check_a_repeat_continue_while_signing_in_is_ignored(workdir):
    """A second Continue, while Wargaming is still handing out the sign-in
    token, is ignored rather than cancelling and restarting the link.

    This is the exact edge Wargaming refused the link for TWICE -- 0.21.2 and
    0.21.3 -- and no test caught it, because the token requester the other link
    checks fake answers synchronously, so the window where a token is still
    being fetched never stays open across a second click. This one HOLDS the
    token: the first click asks for it and the answer is kept back, a second
    click lands while it is pending, and only then is the token delivered.

    The old guard cancelled the request in flight on the second click and then
    bailed on `isInProcess`, so both clicks died and account linking sat idle.
    The fix: the repeat is a no-op, the first request lands with the sharing
    choice it began with, and Back still cancels even mid-fetch.
    """
    import sys
    import types as modules

    from unicum.core.game_link import link as link_module
    from unicum.core.game_link.link import GameLink

    #: A real Wargaming sign-in address, so `read_sign_in` accepts it and the
    #: attempt starts; the same shape as the other link check uses.
    SIGN_IN = ('https://eu.wargaming.net/id/openid/?openid.mode=checkid_setup'
               '&openid.return_to=https%3A%2F%2Funicum.gg%2Fapi%2Fid%2Fcomplete')
    opened = []
    #: The deadlines connect() arms, captured so the dropped-callback case can
    #: fire one by hand (the shared WGNI slot could leave `received` uncalled).
    scheduled = []

    class FakeAttempt(object):
        """Stands in for `Attempt`: records the sharing choice it was made with
        and whether it was cancelled, and never opens a browser."""

        def __init__(self, link, secret, done, twitch, account, share=True):
            self._link = link
            self.share = share
            self.cancelled = False

        def start(self, inside, outside):
            opened.append(self)

        def cancel(self):
            # The real Attempt ends itself on cancel, which nulls link._attempt
            # (attempt.py); the fake must too, or `linking` never clears.
            self.cancelled = True
            self._link._ended()

    class Answered(object):
        def __init__(self):
            self.responseCode = 200
            self.body = '{"url": "%s"}' % SIGN_IN

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def callback(self, delay, fn):
            scheduled.append(fn)

        def fetch(self, url, callback=None, **kwargs):
            # The site resolves the sign-in address synchronously; that is not
            # the asynchrony this test is about (the token requester is).
            if callback is not None:
                callback(Answered())

    class DeferredRequester(object):
        """The client's token requester, but HOLDING its callback instead of
        answering at once, so a click can arrive while a token is still being
        fetched -- the real client's asynchrony, which the synchronous fake in
        the other link checks cannot show."""

        def __init__(self):
            self.asked = 0
            self._pending = []
            self._in = False

        def isInProcess(self):
            return self._in

        def request(self, timeout=None):
            self.asked += 1
            self._in = True

            def answer(callback):
                self._pending.append(callback)
            return answer

        def deliver(self):
            self._in = False
            pending, self._pending = self._pending, []
            for callback in pending:
                callback(Token())

    class Token(object):
        def isValid(self):
            return True

        def getDatabaseID(self):
            return 554095149

        def getToken(self):
            return 'WGTOKEN'

    requester = DeferredRequester()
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

        link = GameLink(Session(), store=workdir + '/repeat-links.json',
                        account_id=lambda: '554095149')
        link._follow_account()

        # First Continue, sharing ON: the token is asked for and held back.
        link.connect(twitch=False, share=True)
        check('the first Continue asks Wargaming for exactly one token',
              requester.asked == 1)
        check('and nothing opens while that token is still being fetched',
              opened == [])

        # Second Continue, sharing OFF, while the first token is still pending:
        # it must be ignored -- no second token, the first request untouched.
        link.connect(twitch=False, share=False)
        check('a repeat Continue mid-fetch asks for no second token',
              requester.asked == 1)

        # The held token lands: exactly one sign-in opens, and it carries the
        # FIRST click's sharing choice, not the repeat's.
        requester.deliver()
        check('exactly one sign-in opens when the held token lands',
              len(opened) == 1)
        check('and it keeps the sharing choice the first click began with',
              bool(opened) and opened[0].share is True)

        # Back still cancels, even mid-fetch: a token that lands after it
        # opens nothing.
        del opened[:]
        link.connect(twitch=False, share=True)
        check('a fresh Continue starts another token fetch',
              requester.asked == 2)
        link.cancel_connect()
        requester.deliver()
        check('Back mid-fetch cancels: a token landing after it opens nothing',
              opened == [])

        # A DROPPED token callback must not lock the link out. The WGNI slot is
        # shared (battles/sending.py): another caller can take `received` over,
        # so it never fires and never clears `_requesting`. The deadline is the
        # only release then -- without it every later Continue was a silent
        # no-op until the player pressed Back. So: start a fetch, never deliver
        # its token, fire the deadline, and the link must free itself.
        del opened[:]
        scheduled[:] = []
        link.connect(twitch=False, share=True)
        asked_then = requester.asked
        check('a fresh Continue arms a token fetch with a deadline',
              requester.isInProcess() and len(scheduled) == 1)
        scheduled[0]()
        check('the deadline frees the link when the token callback never comes',
              link.linking is False)
        # The shared slot is free again (its other user finished), so the next
        # Continue -- sharing OFF this time -- can retry rather than being stuck.
        requester._in = False
        link.connect(twitch=False, share=False)
        check('a retry after the deadline asks for a new token',
              requester.asked == asked_then + 1)
        # When both the abandoned and the retry tokens land, only the retry
        # opens a sign-in, with the retry's OWN sharing choice (off).
        requester.deliver()
        check('the deadlined request opens nothing; only the retry does, with its own choice',
              len(opened) == 1 and opened[0].share is False)
    finally:
        link_module.Attempt = held_attempt
        for name, module in held.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
