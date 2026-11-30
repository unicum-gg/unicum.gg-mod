"""The half of the uploader that puts loadouts on the wire.

A mixin rather than an object of its own, for the reason the battles package
gives: the fingerprints, the batch in flight and the quiet-until stamp are
read and written by both halves, so a second object would be ceremony without
separation. What the split buys is a file that holds one subject.

What is sent is only ever the difference. A full carousel is a quarter of a
megabyte of which almost nothing moves between two garage visits, so the
server is told what it already holds and answers with what it is missing.
"""
from __future__ import absolute_import

import json
import logging
import time

from unicum import build, config, game_link
from unicum.api.http import said
from unicum.loadouts.reading import (crewed, fingerprint, fleet_garage,
                                     mounted)
from unicum.loadouts.store import (_keep_rejected, changed, garage_hash,
                                   load_garage_hash, load_marks_hash,
                                   load_sent, marks_hash, save_garage_hash,
                                   save_marks_hash, save_sent, save_withdraw)

# How many times a token is asked for before the batch waits for the next
# garage, and how long between two asks.
#
# The client mints WGNI_JWT once every ten seconds
# (`REQUEST_COOLDOWN.REQUEST_TOKEN`) through ONE shared requester, and the
# three uploads reach the garage within seconds of each other. Measured on a
# live client: the loadout sweep took the slot and the battle flush, nine
# seconds behind it, came back empty and left five battles for the next
# garage. Asking again a few times beats giving up, and three tries stay well
# inside the flush deadline that guards against a batch stuck in flight.
_TOKEN_TRIES = 3
_TOKEN_RETRY = 12.0

_logger = logging.getLogger('unicum.loadouts.sending')

# Vehicles per request. The endpoint accepts far more, but a request carrying
# a whole carousel is a quarter of a megabyte on a connection we know nothing
# about, and a failure throws all of it away rather than a fifth of it.
_BATCH = 50


class Sending(object):
    """The wire; see the module docstring."""

    def _send(self, records):
        self._learn(records)
        pending = changed(records, self._sent, self._held)
        # The fleet's marks, read once and compared to what the server took.
        # They travel with this upload whether or not a loadout changed, which
        # is why an upload can be worth making with no loadout at all.
        try:
            self._marks = build.fleet_marks()
            fresh_marks = marks_hash(self._marks) != load_marks_hash()
        except Exception:
            _logger.exception('could not read the fleet marks')
            self._marks, fresh_marks = {}, False
        # The garage itself, for the same reason and on the same terms: it is
        # the only statement of what is owned that anyone can make, since
        # Wargaming has no row for a vehicle that was never played.
        try:
            self._garage = fleet_garage()
            fresh_garage = (bool(self._garage)
                            and garage_hash(self._garage) != load_garage_hash())
        except Exception:
            _logger.exception('could not read the garage')
            self._garage, fresh_garage = [], False
        # A vehicle the player parted with: we hold a fingerprint for it and
        # it is no longer in the carousel.
        owned = set(record['tankId'] for record in records)
        sold = [tank for tank in self._sent if tank not in owned]
        if not pending and not sold and not fresh_marks and not fresh_garage:
            self._busy = False
            _logger.info('nothing to send: %d vehicles, all of them unchanged', len(records))
            return
        _logger.info('sending %d of %d vehicles, and %d sold', len(pending), len(records), len(sold))
        self._post(pending, sold)

    def _learn(self, records):
        """Fill in what vehicles we only hold a fingerprint for were carrying.

        Without this neither the demount rule nor the crew rule would protect
        a single vehicle a player already owns: a store written by an earlier
        build says what was sent but not what was on it, and a vehicle would
        only be protected once it changes, which is exactly the moment the
        protection was meant to cover.

        Safe because the fingerprint is what decides: if it still matches, the
        vehicle in the carousel IS the one we sent, so what it carries now is
        what it carried then.
        """
        learned = 0
        for record in records:
            entry = self._sent.get(record['tankId'])
            if not entry or (entry.get('d') is not None and entry.get('c') is not None):
                continue
            if entry.get('f') != fingerprint(record):
                continue
            if entry.get('d') is None:
                entry['d'] = mounted(record)
            if entry.get('c') is None:
                entry['c'] = crewed(record)
            learned += 1
        if learned:
            _logger.info('learned what %d vehicle(s) sent by an earlier build were carrying',
                         learned)
            save_sent(self._sent)

    def _post(self, pending, sold, at=0):
        """One batch, then the next. Stops at the first failure."""
        batch = pending[at:at + _BATCH]
        if not batch and (at > 0 or (not sold
                                     and not getattr(self, '_marks', None)
                                     and not getattr(self, '_garage', None))):
            self._busy = False
            save_sent(self._sent)
            return
        # The whole fleet's marks ride with the FIRST batch, once.
        #
        # Separate from `loadouts` because they describe a different set: a
        # loadout is what is bolted to a tank the player owns, a mark is what
        # they achieved on a tank they may since have sold. Folding the second
        # into the first would put sold tanks through the `sold` rule below and
        # have each sweep add then remove the same rows.
        #
        # Only on the first batch so a carousel split into five uploads does
        # not send the same two hundred entries five times. It resolves the
        # inventory service itself rather than taking the sweep's: this runs
        # once per upload, not once per vehicle, so the lookup is free here
        # and the uploader does not need to hold the sweep's state.
        marks = []
        garage = []
        if at == 0:
            marks = [{'tankId': intCD, 'marks': found[0], 'markPercent': found[1]}
                     for intCD, found in getattr(self, '_marks', {}).items()]
            # The garage rides with the first batch too, and for a third set
            # again: `loadouts` is what is bolted to a vehicle, `marks` what
            # was achieved on one the player may have sold, and this is simply
            # what is held. It is the only one of the three that can be
            # stated as a whole, so it is stated as a whole or not at all.
            garage = getattr(self, '_garage', None) or []
        body = json.dumps({'loadouts': batch, 'sold': sold if at == 0 else [],
                           'marks': marks, 'garage': garage})

        def answered(response):
            code = getattr(response, 'responseCode', None)
            if code != 200:
                # Stop rather than push on: a quota answer (429) means the
                # rest of the batches would be refused too, and any other
                # failure is as likely to hit them. What was accepted is
                # remembered, so the next sweep carries on where this left.
                self._busy = False
                save_sent(self._sent)
                _logger.warning('loadout upload stopped on HTTP %s after %d vehicle(s): %s',
                                code, at, said(getattr(response, 'body', None)))
                _keep_rejected(code, batch)
                return
            if at == 0 and marks:
                # Only once the server has taken them, like the loadouts: a
                # refused batch must leave the fleet looking unsent so the next
                # sweep offers it again.
                save_marks_hash(marks_hash(getattr(self, '_marks', {})))
            if at == 0 and garage:
                save_garage_hash(garage_hash(garage))
            for record in batch:
                self._sent[record['tankId']] = {'f': fingerprint(record),
                                                'd': mounted(record),
                                                'c': crewed(record)}
            if at == 0:
                for tank in sold:
                    self._sent.pop(tank, None)
            self._post(pending, sold, at + _BATCH)

        self._request('%s/api/game/loadouts' % config.API_BASE.rstrip('/'), answered,
                      method='POST', post_data=body)

    def _read_held(self, then):
        """What the server already holds, so a lost database is refilled."""

        def answered(response):
            payload = None
            if getattr(response, 'responseCode', None) == 200:
                try:
                    payload = json.loads(response.body)
                except (TypeError, ValueError):
                    payload = None
            tanks = payload.get('tanks') if isinstance(payload, dict) else None
            self._held = set(int(key) for key in tanks) if isinstance(tanks, dict) else set()
            then()

        self._request('%s/api/game/loadouts' % config.API_BASE.rstrip('/'), answered)

    def _request(self, url, answered, method='GET', post_data=''):
        """Signed with whatever proves this account, and nothing if neither does.

        The link's secret when the player has one, because it costs the server
        no call to Wargaming. Otherwise the game's own WGNI_JWT, which it
        mints without asking the player anything and which unicum.gg proves
        by spending it at Wargaming's clan gateway. Either way the account is
        proven rather than claimed: a nickname in the body would let anyone
        publish a loadout under somebody else's name, and the whole value of
        this rests on that being impossible.

        Not `TOKEN_TYPE.WGNI`, which is what this sent until 2026-11-30 and
        which never once worked: that token is half of the pair the game
        hands a BROWSER to sign in with, seven digits, and Wargaming answered
        `INVALID_ACCESS_TOKEN` to every upload from every player who had not
        linked their account. Nobody saw it, because a linked client takes
        the branch above and the author's own account is linked. `WGNI_JWT`
        is the form Wargaming's own clan gateway accepts, measured end to end
        the day it was found.

        The JWT is ONE-SHOT and stale within seconds -- the same token spent
        four minutes after minting earned a 403, and 0.3s after minting a
        200 -- so it is minted per request, here, and spent at once. A copy
        kept for a retry is a copy the gateway refuses.
        """
        secret = getattr(self._link, 'secret', None)
        if secret:
            self._fetch(url, answered, {'Authorization': 'Bearer %s' % secret},
                        method, post_data)
            return

        def with_token(response, attempt=1):
            if not (response and response.isValid()):
                if attempt < _TOKEN_TRIES:
                    self._session.callback(
                        _TOKEN_RETRY, lambda: ask(attempt + 1))
                    return
                _logger.info('no account token after %d tries; loadouts wait for '
                             'the next garage', attempt)
                self._busy = False
                return
            self._fetch(url, answered, {
                'X-Wargaming-JWT': str(response.getToken()),
                'X-Wargaming-Region': config.REGION,
            }, method, post_data)

        def ask(attempt=1):
            """Mint a token for this request, waiting the cooldown out.

            The requester is ONE shared slot and the token carries a ten
            second cooldown, so the upload that arrives second finds either
            the slot taken or the window closed. Both are worth waiting for:
            the queue is on disk and nothing here is urgent.
            """
            try:
                from constants import TOKEN_TYPE
                from gui.shared.utils.requesters import getTokenRequester
                requester = getTokenRequester(TOKEN_TYPE.WGNI_JWT)
                if requester.isInProcess():
                    if attempt < _TOKEN_TRIES:
                        self._session.callback(
                            _TOKEN_RETRY, lambda: ask(attempt + 1))
                        return
                    self._busy = False
                    return
                # `allowDelay`, which the client's own clan gateway login also
                # passes for this very token type: without it the requester
                # does not wait the cooldown out, it asks anyway and comes
                # back empty.
                requester.request(timeout=10.0, allowDelay=True)(
                    lambda response: with_token(response, attempt))
            except Exception:
                _logger.exception('could not ask for an account token')
                self._busy = False

        ask()

    def _fetch(self, url, answered, headers, method, post_data):
        headers = dict(headers)
        headers['Content-Type'] = 'application/json'
        self._session.fetch(url, answered, headers=headers,
                            timeout=config.API_TIMEOUT, method=method,
                            post_data=post_data)
