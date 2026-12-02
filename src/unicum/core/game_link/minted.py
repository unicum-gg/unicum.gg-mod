"""Proving which account a client plays on, for a player who never signed in.

A link means a player signed in on unicum.gg and is what the settings window,
the account card and the Twitch sender read. Most people running the mod never
will, and their uploads still have to prove whose they are: the game mints a
one-shot token, the site spends it at Wargaming's clan gateway, and hands back
a secret of its own that this client keeps.

Split out of `link.py` when that module went past the size this repo holds its
modules to. It is a mixin rather than a module of functions because every line
of it reads the account logged in NOW, which is `GameLink`'s to know.
"""
from __future__ import absolute_import

import logging

from unicum.core import account_token, config
from unicum.core.game_link.proof import PROOF_PATH, read_minted

_logger = logging.getLogger('unicum.core.game_link.minted')


class MintedProof(object):
    """The secret the site mints for a client it has had Wargaming confirm."""

    @property
    def upload_secret(self):
        """What an upload signs itself with: the link's secret, else a minted one.

        Not `secret`, which means "this player signed in on unicum.gg" and is
        what the settings window, the account card and the Twitch sender read.
        This one means only that Wargaming confirmed which account this client
        plays on, which is all an upload needs and is true of every client,
        linked or not.
        """
        if config.PREVIEW_SIGNED_OUT:
            return None
        if self.secret:
            return self.secret
        return self._proofs.get(self._account) if self._account else None

    def prove(self):
        """Trade the game's one-shot token for a secret this client can keep.

        Once per account, and only for an account with no link: the token is
        minted by the client every ten seconds through one shared requester
        and is spent by the site at Wargaming's clan gateway, so paying that
        on every upload would put Wargaming between a player and their own
        data. The secret the site hands back is signed rather than stored, so
        losing it costs nothing: the next upload refused for it asks again.
        """
        account = self._account
        if not account or self._proving or self.secret or self._proofs.get(account):
            return
        self._proving = True
        _logger.info('proving account %s to the site', account)

        def answered(response):
            self._proving = False
            if account != self._account:
                return
            code = getattr(response, 'responseCode', None)
            secret = read_minted(response)
            if secret:
                self._proofs[account] = secret
                self._save()
                _logger.info('account %s proven to the site, uploads carry its '
                             'own secret now', account)
            else:
                _logger.info('the site minted no secret for account %s (HTTP %s); '
                             'uploads keep proving themselves one at a time',
                             account, code)

        def minted(token):
            if not token:
                self._proving = False
                # Said rather than swallowed: the client mints this token
                # once every ten seconds through one shared requester, so
                # losing it to an upload is ordinary and losing it for good
                # is not, and only a line here tells the two apart.
                _logger.info('the client minted no token to prove account %s; '
                             'asking again at the next account change', account)
                return
            self._session.fetch(
                PROOF_PATH % config.API_BASE.rstrip('/'), answered,
                headers={'X-Wargaming-JWT': token,
                         'X-Wargaming-Region': config.REGION,
                         'Content-Type': 'application/json'},
                timeout=config.API_TIMEOUT, method='POST', post_data='')

        account_token.ask(self._session, minted)

    def forget_proof(self):
        """Drop the minted secret of this account: the site has refused it.

        An upload that is refused while carrying one has nothing else to
        learn from it; the next one asks the client for a token again and
        earns a fresh secret.
        """
        account = self._account
        if account and self._proofs.pop(account, None) is not None:
            self._save()
            _logger.info('the site refused the minted secret of account %s, '
                         'forgetting it', account)
