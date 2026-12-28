# -*- coding: utf-8 -*-
"""A timed-out sign-in request must not cancel the retry that follows it.

This is the edge Wargaming refused the link for on 0.21.4 and AGAIN on 0.21.5,
the two reviews running the same test: a sign-in that times out, then a retry.

It is a different edge from the one `repeat.py` holds. There the second click
lands while the FIRST token is still in flight, and the guard that answers it
is `if self._requesting: return`. Here the first request has already FINISHED
-- failed, its token came back invalid -- so `_requesting` is clear and the
retry is allowed to start. What then kills it is not a guard but a leftover:
the first request armed a 15s deadline (`_TOKEN_DEADLINE`) that nothing
cancelled, and that deadline, firing late, used to find the retry's own
`_requesting` under a generation it still matched and cancel the retry.

So this holds the exact sequence: start a fetch, fail it, retry, then fire the
FIRST request's stale deadline by hand and prove the live retry survives it and
still completes. With the per-request generation the deadline is retired with
its own request and the retry stands; without it the retry is cancelled and
account linking sits stalled, which is what the player and the reviewer saw.
"""
from __future__ import absolute_import

from checks.common import check


def check_a_stale_sign_in_timer_does_not_cancel_a_retry(workdir):
    """A timed-out sign-in request's deadline must not cancel the retry.

    The first fetch fails (an invalid token), which clears `_requesting`
    without going through `cancel_connect`, so nothing bumps the generation on
    that path. The player retries. Then the first request's 15s deadline, still
    pending because no one cancelled it, fires. It must be a no-op: the retry is
    a newer request under a newer generation, and only a request still in flight
    is ever freed.
    """
    import sys
    import types as modules

    from unicum.core.game_link import link as link_module
    from unicum.core.game_link.link import GameLink

    #: A real Wargaming sign-in address, so `read_sign_in` accepts it and the
    #: attempt starts; the same shape the other link checks use.
    SIGN_IN = ('https://eu.wargaming.net/id/openid/?openid.mode=checkid_setup'
               '&openid.return_to=https%3A%2F%2Funicum.gg%2Fapi%2Fid%2Fcomplete')
    opened = []
    #: The deadlines connect() arms, captured so the first request's own one can
    #: be fired by hand after a retry has started -- the whole point of the test.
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

    class Token(object):
        """A token the client hands back; `valid` False is Wargaming refusing
        one, which is how a request fails without the deadline ever firing."""

        def __init__(self, valid):
            self._valid = valid

        def isValid(self):
            return self._valid

        def getDatabaseID(self):
            return 554095149

        def getToken(self):
            return 'WGTOKEN'

    class DeferredRequester(object):
        """The client's token requester, HOLDING its callback so a request can
        be left pending across a retry and then delivered valid or invalid."""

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

        def deliver(self, valid=True):
            self._in = False
            pending, self._pending = self._pending, []
            for callback in pending:
                callback(Token(valid))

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

        link = GameLink(Session(), store=workdir + '/retry-links.json',
                        account_id=lambda: '554095149')
        link._follow_account()

        # First Continue, sharing ON: a token is asked for, and a deadline is
        # armed for it.
        link.connect(twitch=False, share=True)
        check('the first Continue asks for a token and arms its own deadline',
              requester.asked == 1 and len(scheduled) == 1)

        # It FAILS: Wargaming hands back an invalid token. `received` runs,
        # clears `_requesting`, and this path bumps no generation -- but the
        # deadline it armed is still pending, uncancelled.
        requester.deliver(valid=False)
        check('a failed token frees the link so Continue can retry',
              link.linking is False and opened == [])

        # The player retries before that stale deadline fires. A new token is
        # asked for, under a new generation, with its own deadline.
        link.connect(twitch=False, share=False)
        check('the retry asks for a second token and arms a second deadline',
              requester.asked == 2 and len(scheduled) == 2)

        # THE EDGE: the FIRST request's deadline fires now, while the retry is
        # live. It must do nothing -- the retry is a newer generation.
        scheduled[0]()
        check("the first request's stale deadline does not cancel the retry",
              link.linking is True)

        # The retry's own token lands: exactly one sign-in opens, and it carries
        # the retry's OWN sharing choice (off), not the failed first click's.
        requester.deliver(valid=True)
        check('the retry completes and opens its sign-in, with its own choice',
              len(opened) == 1 and opened[0].share is False
              and opened[0].cancelled is False)

        # And the retry's own deadline, firing after it has finished, is a
        # no-op in its turn: the request is done, `_requesting` is clear.
        scheduled[1]()
        check('the retry\'s own deadline, after it finished, cancels nothing',
              len(opened) == 1 and opened[0].cancelled is False)
    finally:
        link_module.Attempt = held_attempt
        for name, module in held.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
