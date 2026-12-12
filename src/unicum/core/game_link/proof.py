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
    is not to be passed to a third party, and we are the third party. No
    address the mod opens holds one at all now, this one or Wargaming's:
    `check_no_sign_in_token_is_ever_opened` is what keeps that true.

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
    """Where Wargaming sends the GAME's browser back, once it knows the player.

    Not the address the player's own browser is given. That one lands on a
    page of ours that wants a session of ours, and the game's browser has
    none: its cookies are its own. This is the callback itself, which needs
    no session and no cookie, so the redirect lands on it and the mod's own
    window draws the ending.

    It can only be reached as the destination of a redirect from a Wargaming
    address. Measured on 2026-12-09: the client's browser answers 418 to our
    domain even in a window it has already opened, so a navigation of ours is
    refused however the window got there, while their redirect is let
    through (`in_game`, which has the whitelist as the client logged it).

    It carries the hash of OUR secret and the account the client is logged in
    with, and no credential of Wargaming's. The site compares that account
    against the one Wargaming confirmed, so a browser answering for somebody
    else cannot get this client linked to them.
    """
    return '%s/api/auth/callback/wargaming-game/%s?region=%s&account=%s' % (
        api_base.rstrip('/'), secret_hash(secret), region, account_id)

def authorize_url(api, application_id, redirect_uri):
    """Wargaming's own sign-in for third parties, pointed back at us.

    `wot/auth/login/` is the documented Public API endpoint whose whole
    purpose is telling an application which account a player is: it runs
    Wargaming's OpenID and redirects to `redirect_uri` with the answer. Rule
    1.2 of their developer rules says collection goes through the Public API,
    and this is that API's own front door. It is also a Wargaming domain,
    which is what lets the game's own window open it.

    THIS IS THE FIRST ADDRESS THAT WINDOW IS OPENED ON, AND IT HOLDS NO
    CREDENTIAL. There was a hop before it, their sign-in-by-token endpoint,
    whose only job was to make the window arrive already signed in. The token went
    to Wargaming alone and no server of ours ever saw it, and it leaked
    anyway: the client writes the address it opens into game.log in full,
    four lines an attempt. Measured on this machine 2026-12-12, 308 such
    lines with the token in clear, and Wargaming's review refused the release
    for it on 2026-12-11.

    Dropping the hop costs a sign-in when the game's browser holds no
    Wargaming session, and nothing when it holds one. Measured in that
    browser's own cookie store on 2026-12-12: it keeps wargaming.net cookies
    across launches, the client establishing them whenever it opens the shop
    or an event hub, and the central session lives days rather than months.
    So both cases are real, and the window carries a way out to the player's
    own browser for the second.
    """
    return '%s/wot/auth/login/?application_id=%s&redirect_uri=%s' % (
        api.rstrip('/'), application_id, urllib.quote(redirect_uri, safe=''))

#: Wargaming's own sign-in-by-token, per region. The client opens the premium
#: shop through this exact endpoint (`paymentURL` in its own gui_settings.xml,
#: with the $DB_ID and $WGNI_TOKEN macros), which is why it takes the game's
#: web token and why `next` may be anywhere.
SIGN_IN = 'https://%s.wargaming.net/id/signin/token/'

def signed_in_url(region, account_id, token, destination):
    """Wargaming signs the browser in, then sends it to `destination`.

    THIS ADDRESS IS NEVER GIVEN TO `BrowserController.load()`. That is the
    whole point of it, and `in_game.open_window` is where the rule lives: the
    client writes the address handed to `load()` into game.log five times over
    (INIT, CTRL Creating, CREATE, READY, CTRL Showing) and once more at
    DESTROYED, and it writes NOTHING for a `navigate()`. Measured on this
    machine 2026-12-12: of 424 INFO lines from `WebBrowser`, not one is a
    navigation, and no address the browser reached by redirect appears
    anywhere -- not Wargaming's OpenID, not our own callback, both of which
    were visited. So the window opens blank and this is navigated to.

    Wargaming's review refused the release on 2026-12-11 because this address
    went to `load()`: "the in-game account link puts a Wargaming sign-in token
    into a URL that the game logs in full." It is the logging that is the
    defect, and it is the logging that is fixed; the token itself goes to
    wargaming.net and to nowhere else, as it always did, and no server of ours
    ever sees it.

    `continue_on_failure` is what makes a stale token harmless: without it a
    refused token ends the chain, with it the player simply gets the ordinary
    sign-in page and carries on by hand.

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

# Nothing here describes a secret minted in exchange for a Wargaming token any
# more, and nothing should: that exchange was the rejected one. The pattern a
# minted secret matched and the address it was fetched from were still sitting
# here, read by nobody, which is exactly the kind of leftover somebody reading
# this file would take for a live path.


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
