"""What proves an account, and where that proof is kept.

The mod draws a random secret and sends only its SHA-256 along the chain the
player follows in a browser. Once the site has linked the hash, the secret is
the mod's bearer token, and the mod learns that by polling GET /api/game/me
with it. The secret itself never crosses anything but this machine and the
Authorization header.

Pure, which is the point: the hash, the URL and the reading of an answer are
all testable with no client and no network.
"""
from __future__ import absolute_import

import binascii
import hashlib
import json
import logging
import os
import re
import random
import string
import urllib

_logger = logging.getLogger('unicum.core.game_link.proof')

STORE = os.path.join('mods', 'configs', 'unicum', 'account.json')

TWITCH_READY = 'ready'

ME_PATH = '%s/api/game/me'

def new_secret():
    return binascii.hexlify(os.urandom(32))

def secret_hash(secret):
    return hashlib.sha256(secret).hexdigest()

def connect_url(api_base, region, secret, account_id=None, twitch=True):
    """The page that links this client. It carries NO Wargaming credential.

    Not an oversight, and not to be put back: no address of ours may hold the
    game's web token, not even in a fragment. A fragment is never put in a
    request, so the token did not reach our server when it rode in one here --
    and that is not the point. A reviewer reads the code, sees our domain and
    a Wargaming token in the same string, and is right to stop there;
    Wargaming's own developer rules say in as many words that an access token
    is not to be passed to a third party, and we are the third party. The one
    place a token still belongs is `signed_in_url`, which is wargaming.net's
    own address and nobody else's.

    What this costs, measured against what it buys: the page starts the
    ordinary Wargaming sign-in instead of arriving already signed in, so a
    player whose browser holds a wargaming.net session (the common case: the
    portal, the shop, the forum all leave one) sees exactly what they saw
    before, and a player whose browser holds none signs in on Wargaming's own
    page rather than silently. The site needs no change for it: with no
    fragment its page goes straight to the sign-in it resolved
    (`apps/web/src/services/game/sign-in.ts`), which is what it has always
    done when the mod had no token to give.

    Without `twitch`, the account alone is linked and the page never goes on
    to Twitch. `account` names the game's Wargaming account, which the site
    checks the browser's session against before linking.
    """
    url = '%s/api/connect/game/%s?region=%s' % (api_base.rstrip('/'), secret_hash(secret), region)
    if account_id:
        url += '&account=%s' % account_id
    if not twitch:
        url += '&twitch=0'
    return url

def game_link_url(api_base, region, secret, account_id):
    """Where Wargaming sends the game's browser back, for the in-game link.

    Not the same address as the player's own browser uses, and not an
    oversight. That one lands on a page of ours that wants a session, and
    the game's browser has none: its cookies are its own, separate from
    any browser the player has ever signed in with. The page then started
    a second sign-in, and Wargaming's single-use notification cookie had
    already been spent getting us here, so the second one could not be
    silent and the player was asked to confirm twice for one click.

    This address is a page of ours, and it is the only place one can be
    put. Measured on 2026-12-09: the client's browser answers 418 to our
    domain even on a window it has already opened, so the whitelist filters
    every navigation and not only the first. A page of ours can therefore
    only be reached as the destination of a redirect from a Wargaming
    address, and the only redirector they offer signs the player in on the
    way.

    It points at the callback itself rather than at a page. There WAS a page
    here, `/connect/start`, reading "nothing is linked yet, press this": the
    last web screen in a flow the mod now draws itself, arriving in the mod's
    own window under a second header and asking for a third consent after
    "Continue with Wargaming" and Wargaming's own CONFIRM. The callback needs
    no session and no cookie, which is why it was built that way, so the
    redirect lands on it and the window shows the ending the mod draws.

    Measured end to end in the client on 2026-12-09, 06:50: Wargaming
    redirects here, the callback answers, and the window shows the ending.
    It appeared to fail for half an hour first, and that was something else
    entirely -- the hosted browser was not taking the focus, so it ignored
    every click -- which is worth writing down because the failure looked
    exactly like a rejected address: nothing happened, and nothing was
    logged anywhere.

    The page is NOT gone from the site and must not be: every published
    version uses a different route that ends on `/connect/done`, and the
    endings the mod cannot see still need it.

    `account` is the Wargaming account the game is logged in with, which
    the site compares against the one Wargaming confirmed: a browser that
    answers for somebody else must not get this client linked to them.
    """
    return '%s/api/auth/callback/wargaming-game/%s?region=%s&account=%s' % (
        api_base.rstrip('/'), secret_hash(secret), region, account_id)

def authorize_url(api, application_id, redirect_uri):
    """Wargaming's own sign-in for third parties, pointed back at us.

    `wot/auth/login/` is the documented Public API endpoint whose whole
    purpose is telling an application which account a player is: it runs
    Wargaming's OpenID and redirects to `redirect_uri` with the answer. Rule
    1.2 of their developer rules says collection goes through the Public API,
    and this is that API's own front door.

    It matters here for a second reason. The game's browser refuses our
    domain, so the page it is given has to be Wargaming's, and this one is:
    `api.worldoftanks.*` is theirs. They sign the player in, they ask for the
    confirmation, and they send the browser on to us.
    """
    return '%s/wot/auth/login/?application_id=%s&redirect_uri=%s' % (
        api.rstrip('/'), application_id, urllib.quote(redirect_uri, safe=''))

#: Wargaming's own sign-in-by-token, per region. The client opens the premium
#: shop through this exact endpoint (`paymentURL` in the client's
#: gui_settings.xml, with its $DB_ID and $WGNI_TOKEN macros), which is why it
#: takes the game's web token and why `next` may be anywhere.
SIGN_IN = 'https://%s.wargaming.net/id/signin/token/'

def signed_in_url(region, account_id, token, destination):
    """Wargaming signs the browser in, then sends it to `destination`.

    For the game's OWN browser, which opens Wargaming's domains and refuses
    every other, including ours. It is checked against the URL this hands to
    the browser and not against where that page redirects, so the first hop
    belongs to Wargaming and Wargaming forwards the rest.

    `continue_on_failure` is what makes a stale token harmless: without it a
    refused token ends the chain, with it the player simply gets the ordinary
    sign-in page and carries on by hand.

    The token goes to wargaming.net and nowhere else, which is the whole
    reason this shape is the one used.

    `destination` has to be WARGAMING's, measured on 2026-12-08: given our own
    URL this endpoint ignores it and drops the player on wargaming.net's home
    page, signed in and going nowhere. Hand it `authorize_url` instead, which
    is theirs, and let their own sign-in be what redirects to us.
    """
    return '%s?%s' % (SIGN_IN % region, urllib.urlencode([
        ('account_id', str(account_id)),
        ('token', str(token)),
        ('continue_on_failure', '1'),
        ('next', destination)]))

def bearer(secret):
    return {'Authorization': 'Bearer %s' % secret}

def read_me(response):
    """(name, twitch access, twitch login) from GET /api/game/me; None when not linked or unreadable."""
    if getattr(response, 'responseCode', None) != 200:
        return None
    try:
        payload = json.loads(response.body)
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    login = payload.get('twitchLogin')
    login = str(login).lower() if isinstance(login, basestring) and login else None
    return payload.get('name'), payload.get('twitch'), login


def read_privacy(response):
    """(supports the site, loadouts hidden, battles hidden) from the same answer as `read_me`.

    Read apart from the identity rather than widened into it: the identity
    tuple is unpacked at four call sites, and growing it to carry two more
    fields would have meant changing every one of them for a switch only the
    settings window looks at.

    All default to false, which is the safe way round. A client that cannot
    read the answer draws no switch rather than an inert one, and treats the
    loadouts and battles as shown rather than claiming they are hidden.
    """
    if getattr(response, 'responseCode', None) != 200:
        return False, False, False
    try:
        payload = json.loads(response.body)
    except (TypeError, ValueError):
        return False, False, False
    if not isinstance(payload, dict):
        return False, False, False
    return (bool(payload.get('supporter')), bool(payload.get('loadoutsHidden')),
            bool(payload.get('battlesHidden')))

def current_account_id():
    """The Wargaming account id the client is logged in with, or None (the login screen).

    The lobby answers for itself. In a battle the avatar carries no
    database id, so the arena answers instead, with the account the
    server named on the player's own vehicle. A client that starts in a
    battle, which is a reconnect after a crash or a restart, has had no
    lobby to ask and would otherwise hold no link at all until the battle
    ended: no name, no card, and a chat it could read but not write in.
    """
    try:
        import BigWorld
        account_id = getattr(BigWorld.player(), 'databaseID', None)
    except Exception:
        return None
    return str(account_id) if account_id else _arena_account_id()

def _arena_account_id():
    """The account id the arena gives the player's own vehicle, or None.

    Never a replay's: there the player's own vehicle is whoever recorded
    it, and watching one is no reason to read another account's link.
    """
    try:
        import BattleReplay
        if BattleReplay.g_replayCtrl.isPlaying:
            return None
        from helpers import dependency
        from skeletons.gui.battle_session import IBattleSessionProvider
        arena_dp = dependency.instance(IBattleSessionProvider).getArenaDP()
        account_id = arena_dp.getVehicleInfo().player.accountDBID
    except Exception:
        return None
    return str(account_id) if account_id else None

#: What a secret minted by the site looks like, against a link's 64 hex
#: characters: `u1.<claims>.<signature>`, base64url throughout. Shape only,
#: since only the site can tell a real one from a forgery.
MINTED = re.compile(r'^u1\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$')

#: Where a client trades the game's one-shot token for a secret it can keep.



def read_store(raw):
    """(links {account id: secret}, card hidden for [account ids]) from account.json's content.

    An account.json from before links were per account holds one `secret`,
    returned under None for the first account the game logs in with.
    """
    links, hidden = {}, []
    if not isinstance(raw, dict):
        return links, hidden
    for account_id, secret in (raw.get('links') or {}).items():
        if isinstance(secret, basestring) and len(secret) == 64:
            links[str(account_id)] = str(secret)
    legacy = raw.get('secret')
    if isinstance(legacy, basestring) and len(legacy) == 64:
        links[None] = str(legacy)
    hidden = [str(account_id) for account_id in raw.get('cardHidden') or [] if account_id]
    return links, hidden
