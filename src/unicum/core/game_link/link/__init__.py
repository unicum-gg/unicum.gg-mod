"""Getting the account linked, and keeping it that way.

Opens the browser once, then polls until the site says the hash is claimed,
backing off as it goes. Everything about what is being proved is in `proof`;
this is the part that waits.

The class is split across this package to keep each file short: the sign-in
flow and the account's own state live here, and the site's `/me` exchange
(refresh, unlink, the privacy switches) is mixed in from `privacy.py`.
"""
from __future__ import absolute_import

import json
import logging
import os

from unicum.core import config
from unicum.core.game_link import sign_in
from unicum.core.game_link.attempt import Attempt
from unicum.core.game_link.link.privacy import _SitePrivacy
from unicum.core.game_link.proof import (STORE, connect_url, current_account_id,
                                    new_secret, read_store)

_logger = logging.getLogger('unicum.core.game_link.link')

# How often a linked game asks the site who it is, so a link revoked elsewhere shows.
_REFRESH_SECONDS = 600.0
# How often the account logged in is looked at, to follow a switch.
_ACCOUNT_SECONDS = 2.0
# How long a sign-in waits for its web token before the link is freed. Longer
# than the requester's own 10s: the WGNI token requester has ONE callback slot,
# shared with the loadout upload and the client's portal code (battles/sending),
# and whoever asks last drops the pending callback AND cancels its timeout. So a
# deadline of our own frees `_requesting` -- without it one unlucky overlap left
# every Continue a silent no-op until the player pressed Back.
_TOKEN_DEADLINE = 15.0


class GameLink(_SitePrivacy, object):
    """The links of this client, one per Wargaming account it has been logged in with.

    Everything reads the account logged in now: switching accounts in the
    client switches the link, and an account never linked reads as not linked,
    so its messages can never go out as another account's.
    """

    def __init__(self, session, store=STORE, account_id=current_account_id):
        self._session = session
        self._store = store
        self._account_id = account_id
        self._links, self._hidden = self._load()
        self._attempt = None
        self._requesting = False
        self._request_gen = 0
        # The account last seen logged in, kept through a battle, where the
        # avatar carries no database id.
        self._account = None
        # What the account answered last: its name, Twitch access and channel.
        self.name = None
        self.twitch = None
        self.twitch_login = None
        # Whether this account supports the site, and whether it has taken its
        # loadouts and its battles off its public page. All the site's answer
        # rather than a local setting: the first is a subscription and the
        # others a row the site owns, so none belongs in settings.json.
        self.supporter = False
        self.loadouts_hidden = False
        self.battles_hidden = False
        self._retrying = False
        self._listeners = []

    @property
    def account(self):
        return self._account

    @property
    def linking(self):
        """Whether a trip is on, so nobody starts another -- true from when the
        token is first asked for, not only once the attempt exists."""
        return self._attempt is not None or self._requesting

    @property
    def secret(self):
        """The bearer secret of the account signed in RIGHT NOW, or None.

        Asked of the client at every call, not read off `_account`, which a
        two second poll leaves naming the PREVIOUS account for that long after
        a switch -- long enough to sign one account's upload with another
        account's link, since callers read who they act for from the client
        and the secret from here. Both now come from one question, and the key
        of `_links` is what makes the secret provably that account's, which is
        what Wargaming's review asked for on 2026-12-10: "verify that the
        pending request and the link used to send it both belong to that
        account".
        """
        if config.PREVIEW_SIGNED_OUT:
            return None
        account = self.signed_in
        return self._links.get(account) if account else None

    @property
    def signed_in(self):
        """The account the client is signed in with, asked of the client now."""
        try:
            return self._account_id()
        except Exception:
            _logger.exception('could not read which account is signed in')
            return None

    def credential(self):
        """(account, secret), either half possibly None, read in one breath.

        The two cannot disagree: the secret is looked up under that account.
        """
        account = self.signed_in
        if not account or config.PREVIEW_SIGNED_OUT:
            return None, None
        return account, self._links.get(account)

    @property
    def card_hidden(self):
        """Whether the player closed the account card for this account."""
        if config.PREVIEW_SIGNED_OUT:
            return False
        return self._account in self._hidden

    def hide_card(self):
        if self._account and self._account not in self._hidden:
            self._hidden.append(self._account)
            self._save()
            self._changed()

    def show_card(self):
        """Bring the card back for the account logged in, the settings window's way."""
        if self._account and self._account in self._hidden:
            self._hidden.remove(self._account)
            self._save()
            self._changed()

    def on_change(self, callback):
        self._listeners.append(callback)

    def install(self):
        # First, and whatever else happens: the token must never reach
        # game.log, and the filter that guarantees it is cheap and standing
        # from the moment the mod is up, not only while a link is open.
        from unicum.core.game_link import redact
        redact.install(self._session)
        self._follow_account()
        self._session.repeat(_ACCOUNT_SECONDS, self._follow_account)
        self._session.repeat(_REFRESH_SECONDS, self.refresh)

    def _follow_account(self):
        account = self._account_id()
        if not account or account == self._account:
            return
        self._account = account
        if None in self._links:
            # A link saved before links were per account names nobody. It
            # used to go to the first account that signed in, on the thought
            # that refresh() would drop it otherwise. It does not: the site
            # answers 200 with its real owner's name, nothing compares that
            # name to this client, and the secret stays bolted to the wrong
            # account -- signing its uploads, and the deletion of its
            # published loadouts. Left here unused: the account links itself,
            # one click in the garage, and that link is theirs by construction.
            _logger.info('a link from before links named an account is on disk; '
                         'it is not given to account %s, which can link itself', account)
        self.name = self.twitch = self.twitch_login = None
        self.supporter = self.loadouts_hidden = self.battles_hidden = False
        _logger.info('account %s, %s', account, 'linked' if self.secret else 'not linked')
        self._changed()
        self.refresh()

    def _set(self, name, twitch, twitch_login=None):
        if (name, twitch, twitch_login) != (self.name, self.twitch, self.twitch_login):
            self.name, self.twitch, self.twitch_login = name, twitch, twitch_login
            self._changed()

    def _forget(self):
        self._links.pop(self._account, None)
        self.name = self.twitch = self.twitch_login = None
        self.supporter = self.loadouts_hidden = self.battles_hidden = False
        self._save()
        self._changed()

    def _changed(self):
        for callback in list(self._listeners):
            try:
                callback()
            except Exception:
                _logger.exception('an account link listener failed')

    def connect(self, done=None, twitch=True, share=True):
        """Open the linking page in the player's browser. done(name, twitch).

        With `twitch`, goes on to Twitch when the chat scope is missing.
        """
        from helpers import isPlayerAccount
        if config.PREVIEW_SIGNED_OUT or not config.LINKABLE:
            # Off while previewing, or on a realm with no supported sign-in.
            _logger.warning('linking is off: preview or unsupported realm')
            return
        if not isPlayerAccount() or not self._account:
            _logger.warning('linking needs the garage')
            return
        if self._requesting:
            return  # repeat click mid token-fetch: ignore, keep the 1st request
        if self._attempt is not None:
            self.cancel_connect()  # token in, attempt live: restart cleanly
        # The account the client is signed in with right now, not the value the
        # two-second poll last saw: the sign-in starts from the live account, so
        # a switch between the last poll and this click cannot begin a trip for
        # the account that has just left.
        account = self.signed_in or self._account

        # Two browsers, one chain. The GAME's own window (the garage card's
        # path, `sign_in`): opens Wargaming's address, the web token a
        # parameter of theirs, kept out of game.log by `blank_first`. The
        # PLAYER's own browser: our page first, the only chain that reaches
        # Twitch, and the fallback when no window can be made or sent on.
        def begin(account_id, token):
            secret = new_secret()
            # `share` is THIS request's choice, fixed when it started.
            attempt = Attempt(self, secret, done, twitch, account, share=share)
            self._attempt = attempt
            outside = connect_url(config.API_BASE, config.REGION, secret,
                                  account_id, twitch)
            if token is None:
                # No token asked for, which is the chain that goes on to
                # Twitch: it takes the player's own browser on purpose.
                attempt.start(None, outside)
                return

            def ready(inside):
                """The address to open, or None for the player's own browser."""
                if self._attempt is not attempt:
                    # Clicked again while we were asking: that click made its
                    # own attempt, and this answer belongs to a dead one.
                    return
                attempt.start(inside, outside)

            sign_in.resolve(self._session, secret, account_id, token, ready)

        if twitch:
            # Twitch never opens the game's window, so no token is needed.
            begin(account, None)
            return
        from constants import TOKEN_TYPE
        from gui.shared.utils.requesters import getTokenRequester
        requester = getTokenRequester(TOKEN_TYPE.WGNI)
        if requester.isInProcess():
            return
        self._requesting = True
        # A generation of this fetch's own, so the deadline below acts on THIS
        # request and no other. Bumped here, at the start of every token fetch,
        # not only in cancel_connect -- because a request can end without going
        # through cancel_connect at all: a token that comes back invalid clears
        # `_requesting` in `received` and bumps nothing. Were the generation
        # shared across requests, that first request's 15s deadline would still
        # be pending when the player retried, would find the retry's
        # `_requesting` True under the very same generation, and would cancel the
        # retry -- leaving account linking stalled. Wargaming's review refused
        # the link for exactly that on 0.21.4 and again on 0.21.5. A per-request
        # generation retires each deadline with the request that armed it.
        self._request_gen += 1
        gen = self._request_gen

        def received(response):
            if gen != self._request_gen:
                # Superseded or cancelled: a newer request, or Back, bumped the
                # generation, so this answer belongs to a request no longer live
                # and must not open a sign-in.
                return
            self._requesting = False
            if not (response and response.isValid()):
                _logger.warning('Wargaming did not hand out a web token')
                if done:
                    done(None, None)
                return
            if str(response.getDatabaseID()) != account:
                # The account logged in changed while the token was being
                # fetched, so this token names a different account than the one
                # the sign-in started for. Opening a sign-in on it would link
                # under the wrong account, so it is dropped like a refused one.
                _logger.warning('linking: the signed-in account changed during '
                                'the token fetch; its token is not used')
                if done:
                    done(None, None)
                return
            begin(str(response.getDatabaseID()), str(response.getToken()))

        def expire():
            # The shared callback slot can drop `received` (see _TOKEN_DEADLINE),
            # leaving `_requesting` set with no token ever delivered; the deadline
            # is the only release then, freeing the link so Continue can retry.
            # The generation guard keeps that to THIS request: a later request has
            # bumped `_request_gen`, so a stale deadline finds a mismatch and does
            # nothing, and only a request still genuinely in flight is freed.
            if gen == self._request_gen and self._requesting:
                self.cancel_connect()

        requester.request(timeout=10.0)(received)
        self._session.callback(_TOKEN_DEADLINE, expire)

    def _linked(self, account, secret, name, twitch, twitch_login=None):
        self._links[account] = secret
        if account in self._hidden:
            # Linked again: the card shows who it is linked to until closed again.
            self._hidden.remove(account)
        self._save()
        if account == self._account:
            self.name = self.twitch = self.twitch_login = None
            self._set(name, twitch, twitch_login)

    def _ended(self):
        self._attempt = None

    def cancel_connect(self):
        """Stop a sign-in being set up; a late token then opens nothing."""
        self._request_gen += 1
        self._requesting = False
        if self._attempt is not None:
            self._attempt.cancel()

    def _load(self):
        try:
            with open(self._store) as handle:
                raw = json.load(handle)
        except (IOError, OSError, ValueError):
            return {}, []
        return read_store(raw)

    def _save(self):
        try:
            directory = os.path.dirname(self._store)
            if directory and not os.path.isdir(directory):
                os.makedirs(directory)
            links = dict((account, secret) for account, secret in self._links.items() if account)
            # No `proofs` any more; an old file keeps the key, nothing reads it.
            with open(self._store, 'w') as handle:
                json.dump({'links': links, 'cardHidden': self._hidden}, handle)
        except (IOError, OSError):
            _logger.exception('could not save the account links')
