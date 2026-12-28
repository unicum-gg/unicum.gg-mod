# -*- coding: utf-8 -*-
"""The site's answer about an account: who it is, and the two privacy switches
it owns.

Split out of the GameLink class to keep each file under the line limit and
mixed back in by `__init__.py`. Everything here works through the `self`
GameLink sets up (the secret, the account, the session) and speaks to the
site's `/me`; it holds no state of its own.
"""
from __future__ import absolute_import

import json
import logging

from unicum.core import config
from unicum.core.game_link.proof import ME_PATH, bearer, read_me, read_privacy

_logger = logging.getLogger('unicum.core.game_link.link.privacy')

# How soon the account is asked again when the site did not answer.
_RETRY_SECONDS = 30.0


class _SitePrivacy(object):
    """The `/me` exchange, as a mixin of GameLink: refresh, unlink, and the
    loadouts and battles switches the site owns."""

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
