# -*- coding: utf-8 -*-
"""Who asked to be forgotten, and the proof that it is them asking.

Unticking "Send my vehicle loadouts" is not a pause. It takes the setups
already on the player's page off it, which means a DELETE that destroys what
an account published -- the one request in this mod that cannot be taken back
and the one that must never run for the wrong person.

Everything here is about that "wrong person", because Wargaming's review
refused three releases over it in one day, 2026-12-10, and each refusal named
a different way the same thing happened:

  * the request was one flag for the whole install, so a retry under another
    account deleted ITS loadouts and marked the real request done;
  * the retry is scheduled at the garage and runs seconds later, and a player
    can sign out and in as somebody else in between;
  * the account was read from the client while the link that signs the
    request came from a two second poll, so the two could name different
    accounts.

So: requests are kept per account (`loadouts/store.load_withdrawals`), the
account and its link are read together and checked against the pending set at
the moment the request goes out, and the reply clears that account alone.
"""
from __future__ import absolute_import

import logging

from unicum.core import config
from unicum.core.loadouts.store import (drop_legacy_withdraw, load_legacy_withdraw,
                                   load_withdrawals, save_sent, save_withdrawal)

_logger = logging.getLogger('unicum.core.loadouts.withdrawal')

#: How long after the garage a withdrawal owed from an earlier session waits.
#: The same delay the sweep takes, and for the same reason: the garage has
#: everything else to draw first.
_START_DELAY = 8.0


class Withdrawing(object):
    """The consent half of the loadout uploader, mixed into it."""

    def _adopt_legacy_withdrawal(self):
        """The install-wide flag older builds wrote, and why it is not acted on.

        It names nobody. The last attempt gave it to the one account whose
        loadout box is off, reasoning that the request was written on that
        box's falling edge, and Wargaming's review refused that too, in as
        many words: "For old requests without an account, ask the player to
        confirm again instead of inferring the owner from a sharing setting."

        Which is fair. The box being off says this account does not share any
        more; it does not say this account asked for what it already shared to
        be deleted, and the two are different requests. A client where two
        accounts have the box off, or where the asker turned theirs back on,
        makes the guess plainly wrong.

        So nothing is inferred and nothing is delivered. The flag is left on
        disk, untouched, waiting for the one thing that can settle it: asking
        the player. The mod can ask -- the client's own dialog carries a
        yes/no (`settings_window/labels.supporter_dialog`) -- and what it
        should say is the author's to write, so this logs once and stops.
        """
        if load_legacy_withdraw():
            _logger.info('an older build left a withdrawal with no account on it. '
                         'It is not delivered and not guessed at: whose it is can '
                         'only be settled by asking the player, which this build '
                         'does not yet do.')

    def _watch_box(self):
        """Note what this account's box says, so a later change IS a change.

        Taken when the account is first seen -- at startup if one is already
        signed in, and at every garage otherwise -- rather than once for the
        install. One memory for the install made "A had it on, B has it off"
        look like "B just turned it off"; no memory at all would make the
        first untick of a session look like a first look and drop a
        withdrawal the player really asked for.
        """
        account = self._account()
        if account and account not in self._sharing:
            self._sharing[account] = self._shares()

    def _owe_withdrawal(self):
        """Deliver the withdrawal of the account signed in, and no other.

        The one request here owed to somebody, and the one that must never be
        delivered on the wrong person's behalf: it deletes what an account has
        published, signed with the link of whoever is signed in NOW
        (`sending._request`). So only that account's own request may run.

        It was one flag for the install until 2026-12-10, retried under
        whatever link was there: switching accounts deleted the loadouts of an
        account that had asked for nothing and marked the real request done.
        `loadouts/store.load_withdrawals` quotes the review that refused it.
        """
        self._watch_box()
        account = self._account()
        if account and account in load_withdrawals():
            self._session.callback(_START_DELAY, self._withdraw)

    def _account(self):
        try:
            return str(self._settings.account() or '') or None
        except Exception:
            _logger.exception('could not read which account is signed in')
            return None

    def _shares(self):
        """What the setting says, on its own: no garage, no account, just the box."""
        try:
            return self._settings.sends_loadouts()
        except Exception:
            _logger.exception('could not read the loadout setting')
            return False

    def _on_setting(self):
        """Unticking the box is a withdrawal, not merely a pause.

        Stopping the uploads was all this used to do, which left everything
        already sent on the player's page for good. Someone who unticks a box
        that says they share their configurations has not asked us to freeze
        their page, they have asked to be off it.

        Only the falling edge. The setting is notified on every change of any
        setting, so the previous value is what makes this a moment.
        """
        account = self._account()
        if not account:
            # No account signed in, so no account's box moved. The settings
            # window cannot write one either (`settings_window/codec`).
            return
        sharing = self._shares()
        before = self._sharing.get(account)
        self._sharing[account] = sharing
        if before is None:
            # First look at this account's box. A first look is not a change,
            # and reading it as one is what manufactured withdrawals.
            return
        if before and not sharing:
            _logger.info('loadout sharing turned off for account %s; asking the '
                         'server to forget it', account)
            save_withdrawal(account, True)
            self._withdraw()
        elif sharing and not before and account in load_withdrawals():
            # Ticked back on before the request went out. They changed their
            # mind, and a withdrawal delivered afterwards would delete the
            # page they have just asked to keep.
            _logger.info('loadout sharing turned back on for account %s before its '
                         'withdrawal went out; the request is dropped', account)
            save_withdrawal(account, False)

    def _withdraw(self):
        """Ask the server to forget this account, and keep asking until it has.

        The pending request outlives the attempt and the session: a refusal
        here leaves rows published that the player believes are gone, so this
        is the one request in the file that must not be allowed to fail
        quietly. It is also the one that must not be delivered for anybody
        else, so the account is read here and the answer clears that account
        and no other: the player may have signed out and in as somebody else
        between the request and this reply.
        """
        # Read together, so the account and the link that signs for it cannot
        # be two different accounts, and checked against the pending requests
        # HERE rather than only where this was scheduled: `_owe_withdrawal`
        # runs at the garage and hands this to a callback seconds later, and a
        # player can sign out and in as somebody else in between. That gap is
        # what Wargaming's review refused on 2026-12-10: "a delayed loadout
        # withdrawal can run under a different account after a switch".
        account, secret = self._link.credential() if self._link is not None else (None, None)
        if not account or not secret:
            _logger.info('no linked account signed in; the withdrawal waits for one')
            return
        if account not in load_withdrawals():
            _logger.info('account %s is owed no withdrawal; nothing is asked of the '
                         'server', account)
            return

        def answered(response):
            code = getattr(response, 'responseCode', None)
            if code != 200:
                _logger.warning('the server would not forget this account (HTTP %s); '
                                'asked again at the next garage', code)
                return
            # Both halves, or a re-tick would upload nothing: the fingerprints
            # say the server already holds a carousel it has just dropped.
            #
            # This account's half. The fingerprints are keyed by account, and
            # emptying the file would drop the rows of every other account
            # linked on this client -- which is what this whole method exists
            # not to do.
            self._sent = {}
            self._held = None
            save_sent(account, {})
            # That account's request, and nobody else's: another account on
            # this client may be owed one too, and it is not this reply.
            save_withdrawal(account, False)
            _logger.info('the server forgot account %s', account)

        self._request('%s/api/game/loadouts' % config.API_BASE.rstrip('/'), answered,
                      method='DELETE')
