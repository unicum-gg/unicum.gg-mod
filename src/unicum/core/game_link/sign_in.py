# -*- coding: utf-8 -*-
"""Where the game's own window starts, which only the site can say.

The window the garage card opens takes a Wargaming address first, because
that browser refuses ours (a native whitelist of nine Wargaming domains, see
`in_game`). Their sign-in-by-token is that address: the game's own web token
is a parameter of it, our page is where it forwards to, and the token passes
through no address of ours, not even a fragment. No server of ours ever sees
it, and the client does not journal it either, which is what Wargaming's
review refused on 2026-12-11 and what `blank_first` fixes by navigating a
blank window instead of opening one on the address.

What it forwards TO is the part the mod cannot work out for itself. It is
Wargaming's OpenID, minted by their Public API for an application, and their
API refuses to mint it for a player: our applications are "Server" type, so
the five addresses registered for the application are the only ones that may
call `/wot/auth/login/`, and the game's browser calls it from the player's
own machine. A developer's line is on that list. A player's is not, and a
player got the refusal in the window instead of a sign-in
(`proof.sign_in_url` has it in full).

So the address is asked for, once per click, and the window opens on the
answer. Nothing here falls back to composing one: an answer that does not
come, or does not name a Wargaming address, ends at the player's own browser,
which is a chain that works and has no application in it at all.
"""
from __future__ import absolute_import

import logging

from unicum.core import config
from unicum.core.game_link.proof import read_sign_in, sign_in_url, signed_in_url

_logger = logging.getLogger('unicum.core.game_link.sign_in')

#: How long a click waits for the answer before the player's own browser is
#: used instead. Short on purpose: the player has clicked and the garage has
#: not opened anything yet, so a site that is slow must not look like a mod
#: that is broken.
SECONDS = 8.0


def resolve(session, secret, account_id, token, then):
    """Ask the site where Wargaming's sign-in is; `then(address)` opens it.

    `then(None)` for every way this can fail -- no answer, an answer that is
    not ours to read, an address that is not Wargaming's -- because the caller
    treats all of them the same way and the player never sees a window on an
    error page.

    `token` is the game's own web token and goes into the address `then` is
    given, Wargaming's and nobody else's. It is never sent here: this request
    goes to our server, and the one thing our server answers with is where
    Wargaming is.
    """
    def answered(response):
        theirs = read_sign_in(response)
        if theirs is None:
            _logger.warning('no sign-in address came back from the site, '
                            "so the player's own browser it is")
            then(None)
            return
        then(signed_in_url(config.REGION, account_id, token, theirs))

    session.fetch(sign_in_url(config.API_BASE, config.REGION, secret, account_id),
                  answered, timeout=SECONDS)
