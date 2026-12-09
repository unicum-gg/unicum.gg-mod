"""The link between this client and the player's unicum.gg account.

It lets the mod act for the player where that needs their account: today,
writing in their Twitch chat (see twitch/sending.py). Nothing is typed.

Linking happens in one of two browsers, and the difference is which end of
the chain Wargaming is at.

In the GAME's own window (`in_game`, the usual way: the player never leaves
the garage) the first address has to be Wargaming's, because that browser only
opens the domains Wargaming's servers list (wargaming.net, worldoftanks.eu...)
and refuses any other with a 418 before a request is made. So the chain starts
at Wargaming's sign-in-by-token -- the one the client itself uses to open the
shop signed in -- which signs the browser in and forwards it to Wargaming's
OpenID page and from there to us. The game's web token is a parameter of that
Wargaming address and appears nowhere else.

In the PLAYER's own browser (BigWorld.wg_openWebBrowser), which is the only
one that can go on to Twitch, the first address is ours:
/api/connect/game/<hash>?region=...&account=..., and it carries NO Wargaming
credential, not in the query and not in a fragment (`proof.connect_url` is
where that is argued, and it is not to be undone). Our page starts Wargaming's
ordinary sign-in, which is silent for a browser that already holds a
wargaming.net session and otherwise asks on Wargaming's own page. It then
links the account and, when Twitch is not linked with the chat scope yet, goes
on to Twitch, where the player's browser is usually signed in too.

The mod draws a random secret and sends only its SHA-256 along that chain.
Once the site has linked the hash, the secret is the mod's bearer token; the
mod learns that by polling GET /api/game/me with it. The secrets live in
mods/configs/unicum/account.json, one per Wargaming account the game has been
linked on, and nowhere else.
"""

from __future__ import absolute_import

from unicum.core.game_link.link import GameLink
from unicum.core.game_link.proof import (ME_PATH, STORE, TWITCH_READY, bearer,
                                    connect_url, current_account_id,
                                    new_secret, read_me, read_privacy,
                                    read_store, secret_hash)
