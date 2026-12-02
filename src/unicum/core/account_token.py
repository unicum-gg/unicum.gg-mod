"""The one place that asks the client for a token proving this account.

Four things need it -- the three uploads and the proof that trades it for a
secret -- and before this module there were three copies of the asking, which
is how the mod spent months sending a token no Wargaming API would accept
without anybody noticing: a copy that drifts is a copy nobody reads.

WHICH TOKEN, AND WHY NOT THE OTHER ONE

`constants.TOKEN_TYPE` holds five. The uploads used to ask for `WGNI`, whose
value is one half of the pair the game hands a BROWSER to sign in with at
`/id/signin/token/`: seven digits on a live client, and Wargaming answers
`INVALID_ACCESS_TOKEN` to it, echoing back the value it refused. Every upload
from every player who had not linked their account was refused for as long as
the uploads existed.

`WGNI_JWT` is the other one: a signed token (`{Time, Token1, AccountID}`,
HS256) which Wargaming's own clan gateway takes under `Authorization: JWT`.
Its signature is Wargaming's to check rather than ours, so the proof is the
gateway's answer, and unicum.gg spends it there.

WHAT MAKES THIS AWKWARD

The token is ONE-SHOT and stale within seconds: the same one earned a 403 four
minutes after minting and a 200 spent in 0.3s. And the client mints it through
a SINGLE shared requester with a ten second cooldown
(`REQUEST_COOLDOWN.REQUEST_TOKEN`), so callers arriving together find the slot
taken or the window closed. Both are worth waiting for rather than giving up
on, which is what the retry here is.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.account_token')

#: How many times the client is asked before the caller is told no.
#:
#: Three, spaced past the cooldown, which covers the case this exists for: the
#: three uploads reaching the garage within seconds of each other.
TRIES = 3

#: How long between two asks, just past the client's own ten second cooldown.
RETRY = 12.0


def ask(session, answered, tries=TRIES, retry=RETRY):
    """Call `answered` with a fresh token, or with None when there is none.

    `answered` is called exactly once, on the client's own thread, and must
    spend the token at once: holding it for a retry is holding something the
    gateway will refuse.
    """

    def attempt(left):
        try:
            from constants import TOKEN_TYPE
            from gui.shared.utils.requesters import getTokenRequester
            requester = getTokenRequester(TOKEN_TYPE.WGNI_JWT)
            if requester.isInProcess():
                # Somebody else holds the singleton's one callback slot.
                return _later(session, attempt, left, answered)

            def got(response):
                if response and response.isValid():
                    answered(str(response.getToken()))
                    return
                _later(session, attempt, left, answered)

            # `allowDelay`, which the client's own clan gateway login passes
            # for this very token type: without it the requester does not wait
            # the cooldown out, it asks anyway and comes back empty.
            requester.request(timeout=10.0, allowDelay=True)(got)
        except Exception:
            _logger.exception('could not ask the client for an account token')
            answered(None)

    attempt(tries)


def _later(session, attempt, left, answered):
    """Ask again once the cooldown has passed, or give up and say so."""
    if left <= 1:
        answered(None)
        return
    session.callback(RETRY, lambda: attempt(left - 1))
