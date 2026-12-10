"""Getting the account linked, and keeping it that way.

Opens the browser once, then polls until the site says the hash is claimed,
backing off as it goes. Everything about what is being proved is in `proof`;
this is the part that waits.
"""
from __future__ import absolute_import

import json
import logging
import os
import time

from unicum.core import config
from unicum.core.game_link.attempt import Attempt
from unicum.core.game_link.proof import (ME_PATH, STORE, authorize_url, bearer,
                                    connect_url, current_account_id,
                                    game_link_url, new_secret, read_me,
                                    read_privacy, read_store, secret_hash,
                                    signed_in_url)

_logger = logging.getLogger('unicum.core.game_link.link')

# How often a linked game asks the site who it is, so a link revoked elsewhere shows.
_REFRESH_SECONDS = 600.0
# How soon it asks again when the site did not answer.
_RETRY_SECONDS = 30.0
# How often the account logged in is looked at, to follow a switch.
_ACCOUNT_SECONDS = 2.0

class GameLink(object):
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
        """Whether a trip through the browser is on, so nobody starts another."""
        return self._attempt is not None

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

        What an upload asks before sending: the two cannot disagree, since the
        secret is looked up under that very account. Check the work against
        that account too and the review's demand is met whole.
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

    def refresh(self):
        """Ask the account who it is; a link the site no longer knows is forgotten.

        When the site does not answer, it is asked again soon rather than at the
        next refresh: the name and the Twitch channel shown wait on it.
        """
        secret, account = self.secret, self._account
        if not secret:
            return

        def answered(response):
            if account != self._account or secret != self.secret:
                return
            me = read_me(response)
            if me is not None:
                self._set(*me)
                self._set_privacy(*read_privacy(response))
            elif getattr(response, 'responseCode', None) == 401:
                _logger.info('the site no longer knows this link, forgetting it')
                self._forget()
            elif not self._retrying:
                _logger.info('the site did not answer who this account is (HTTP %s), asking again soon',
                             getattr(response, 'responseCode', None))
                self._retrying = True
                self._session.callback(_RETRY_SECONDS, self._retry)

        self._session.fetch(ME_PATH % config.API_BASE.rstrip('/'), answered, headers=bearer(secret),
                            timeout=config.API_TIMEOUT)

    def _retry(self):
        self._retrying = False
        self.refresh()

    def unlink(self, done=None):
        """Revoke this account's link on the site and forget it here, whatever the site answers."""
        secret = self.secret
        if not secret:
            if done:
                done()
            return
        self._forget()

        def answered(response):
            _logger.info('unlinked (site answered HTTP %s)', getattr(response, 'responseCode', None))
            if done:
                done()

        self._session.fetch(ME_PATH % config.API_BASE.rstrip('/'), answered, headers=bearer(secret),
                            timeout=config.API_TIMEOUT, method='DELETE', post_data='')

    def _set(self, name, twitch, twitch_login=None):
        if (name, twitch, twitch_login) != (self.name, self.twitch, self.twitch_login):
            self.name, self.twitch, self.twitch_login = name, twitch, twitch_login
            self._changed()

    def _set_privacy(self, supporter, loadouts_hidden, battles_hidden):
        privacy = (supporter, loadouts_hidden, battles_hidden)
        if privacy != (self.supporter, self.loadouts_hidden, self.battles_hidden):
            self.supporter, self.loadouts_hidden, self.battles_hidden = privacy
            self._changed()

    def hide_loadouts(self, hidden, done=None):
        """Take this player's loadouts off their page, or put them back.

        The site owns the answer, so this asks rather than decides: the local
        flag only moves once the site says it has. A switch that flipped on
        the spot and silently failed would be the worst of both, telling the
        player they are hidden while their page still shows everything.
        """
        self._hide('loadoutsHidden', hidden, done)

    def hide_battles(self, hidden, done=None):
        """Take this player's battle list off their page, or put it back.

        The same exchange as `hide_loadouts`, for every linked account rather
        than supporters alone. It hides the list and nothing else.
        """
        self._hide('battlesHidden', hidden, done)

    def _hide(self, field, hidden, done):
        """Either of the site's two privacy switches, which are one exchange.

        Written once rather than twice: they differ by a field name, and two
        copies of a request that signs itself with an account's link is two
        places to get that link wrong.
        """
        secret = self.secret
        if not secret:
            if done:
                done(False)
            return

        def answered(response):
            code = getattr(response, 'responseCode', None)
            if code != 200:
                _logger.warning('the site would not change %s (HTTP %s)', field, code)
                if done:
                    done(False)
                return
            self._set_privacy(
                self.supporter,
                bool(hidden) if field == 'loadoutsHidden' else self.loadouts_hidden,
                bool(hidden) if field == 'battlesHidden' else self.battles_hidden)
            if done:
                done(True)

        self._session.fetch(ME_PATH % config.API_BASE.rstrip('/'), answered,
                            headers=bearer(secret), timeout=config.API_TIMEOUT,
                            method='PATCH', post_data=json.dumps({field: bool(hidden)}))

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

    def connect(self, done=None, twitch=True):
        """Open the linking page in the player's browser. done(name, twitch) or done(None, None).

        With `twitch`, it goes on to Twitch when the chat scope is missing, and
        ends once the chat can be written to; without, once the account is linked.
        """
        from helpers import isPlayerAccount
        if config.PREVIEW_SIGNED_OUT:
            # A link made now would replace the real one, which the preview keeps.
            _logger.warning('linking is off while previewing signed out')
            return
        if not isPlayerAccount() or not self._account:
            _logger.warning('linking needs the garage')
            return
        if self._attempt is not None:
            # Clicking again starts over: the player closed the page, or it
            # got stuck.
            self._attempt.cancel()
        account = self._account

        def begin(account_id, token):
            """Start the attempt, with the chain each browser can walk.

            `token` is the game's Wargaming web token, and the ONLY address
            it is ever put in is wargaming.net's own (`signed_in_url`). Our
            page is handed none, in no part of the address, fragment
            included: see `proof.connect_url` for why that line is not to be
            put back. `token` is None when no window is to be opened, and
            then nothing was asked of the client at all.
            """
            secret = new_secret()
            self._attempt = Attempt(self, secret, done, twitch, account)
            # Two shapes of the same chain, because the two browsers reach
            # Wargaming by opposite ends.
            #
            # In the GAME's browser the first stop has to be Wargaming's,
            # since it opens their domains and no other, so the token is
            # their query parameter and our page is where they forward to:
            # the token never passes through our page.
            #
            # In the PLAYER's browser our page is the first stop, and it
            # starts Wargaming's sign-in the ordinary way, with nothing of
            # Wargaming's in the address it was opened on.
            inside = None if token is None else signed_in_url(
                config.REGION, account_id, token,
                authorize_url(config.WG_API.get(config.REGION, config.WG_API['eu']),
                              config.WG_APPLICATION_ID,
                              game_link_url(config.API_BASE, config.REGION,
                                            secret, account_id)))
            outside = connect_url(config.API_BASE, config.REGION, secret,
                                  account_id, twitch)
            self._attempt.start(inside, outside)

        if twitch:
            # A chain that goes on to Twitch never opens the game's browser
            # (`Attempt.start`: twitch.tv is not an address that browser will
            # load), so there is no window to sign in and no reason to ask
            # the client for a web token. One request fewer, one failure mode
            # fewer -- the requester is a process-wide singleton with a
            # single callback slot -- and nothing to keep out of our own
            # address, since there is nothing to keep.
            #
            # The account id is the client's own (`current_account_id`), the
            # same value the token response would have carried.
            begin(account, None)
            return
        from constants import TOKEN_TYPE
        from gui.shared.utils.requesters import getTokenRequester
        requester = getTokenRequester(TOKEN_TYPE.WGNI)
        if requester.isInProcess():
            return

        def received(response):
            if not (response and response.isValid()):
                _logger.warning('Wargaming did not hand out a web token')
                if done:
                    done(None, None)
                return
            begin(str(response.getDatabaseID()), str(response.getToken()))

        requester.request(timeout=10.0)(received)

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
            # No `proofs` any more. They were secrets the site minted in
            # exchange for a Wargaming token, which is the exchange that had
            # to go; an old file keeps the key and nothing reads it.
            with open(self._store, 'w') as handle:
                json.dump({'links': links, 'cardHidden': self._hidden}, handle)
        except (IOError, OSError):
            _logger.exception('could not save the account links')
