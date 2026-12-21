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

from unicum.core import build, config
from unicum.core.api.http import said
from unicum.core.runtime.lobby import in_the_lobby
from unicum.core.loadouts.reading import fleet_garage
from unicum.core.loadouts.rules import (carried, changed, crewed, fingerprint,
                                   mounted)
from unicum.core.loadouts.store import (_keep_rejected, garage_hash,
                                   load_garage_hash, load_marks_hash,
                                   marks_hash, save_garage_hash,
                                   save_marks_hash, save_sent)

_logger = logging.getLogger('unicum.core.loadouts.sending')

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

        Without this neither the demount rule, the crew rule nor the repair
        would protect a single vehicle a player already owns: a store written
        by an earlier build says what was sent but not what was on it, and a
        vehicle would only be protected once it changes, which is exactly the
        moment the protection was meant to cover.

        Safe because the fingerprint is what decides: if it still matches, the
        vehicle in the carousel IS the one we sent, so what it carries now is
        what it carried then.
        """
        learned = 0
        for record in records:
            entry = self._sent.get(record['tankId'])
            if not entry or all(entry.get(key) is not None for key in ('d', 'c', 'a')):
                continue
            if entry.get('f') != fingerprint(record):
                continue
            if entry.get('d') is None:
                entry['d'] = mounted(record)
            if entry.get('c') is None:
                entry['c'] = crewed(record)
            if entry.get('a') is None:
                entry['a'] = carried(record)
            learned += 1
        if learned:
            _logger.info('learned what %d vehicle(s) sent by an earlier build were carrying',
                         learned)
            save_sent(self._sent_for, self._sent)

    def _post(self, pending, sold, at=0):
        """One batch, then the next. Stops at the first failure.

        And stops at the box being unticked, which is read here rather than
        once per sweep. A fleet split into batches goes out over as many round
        trips as it has batches, each started by the answer to the one before,
        so the sweep that was allowed to begin can still be running minutes
        later. `uploader.py` already treats unticking as a withdrawal and asks
        the server to forget this account; without this guard the batches
        still in hand would carry on arriving AFTER that request, which is the
        plainest way there is of making a box a lie.

        `_shares` is the box on its own, not `_sends`: whether the player is
        in the garage and the client is signed in decided whether this sweep
        could start, and neither has any business keeping it running once the
        answer to "may this be sent" has changed to no.
        """
        if not self._shares():
            _logger.info('loadout sharing was turned off with %d vehicle(s) still to '
                         'send; sending no more of them', max(0, len(pending) - at))
            self._busy = False
            save_sent(self._sent_for, self._sent)
            return
        owner = getattr(self, '_sweeping_for', None)
        if owner is not None and self._account() != owner:
            _logger.info('account %s no longer holds this client with %d vehicle(s) '
                         'still to send; they wait for the next sweep', owner,
                         max(0, len(pending) - at))
            self._busy = False
            save_sent(self._sent_for, self._sent)
            return
        if not in_the_lobby():
            # A sweep that began in the garage does not follow the player into
            # a battle: the fleet is read there and sent there, or not at all.
            _logger.info('a battle started with %d vehicle(s) still to send; they wait '
                         'for the next sweep', max(0, len(pending) - at))
            self._busy = False
            save_sent(self._sent_for, self._sent)
            return
        batch = pending[at:at + _BATCH]
        if not batch and (at > 0 or (not sold
                                     and not getattr(self, '_marks', None)
                                     and not getattr(self, '_garage', None))):
            self._busy = False
            save_sent(self._sent_for, self._sent)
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
                save_sent(self._sent_for, self._sent)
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
                                                'c': crewed(record),
                                                'a': carried(record)}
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
        """Signed by the account link, and not sent at all without one.

        The account is proven rather than claimed: a nickname in the body
        would let anyone publish a loadout under somebody else's name, and
        the whole value of this rests on that being impossible. The link's
        secret is the only proof left, so a client nobody signed in for
        publishes nothing.

        Until 2026-12-08 an unlinked client sent a Wargaming token instead,
        which unicum.gg spent at Wargaming's clan gateway to learn whose
        upload it was. That is forbidden outright by Wargaming's own
        developer rules -- "It is strictly prohibited to pass access token or
        any private user data to third parties" -- and a release was rejected
        over it. Weeks of research went looking for a replacement that proves
        an account without the token leaving the device, and there is none:
        every mechanism the client has for saying who it is either hands over
        the credential or is forgeable by anyone who read this file. So the
        answer is the link, or nothing.
        """
        # The link's secret, and nothing else. There used to be a fallback
        # here that asked the client for a Wargaming token and sent it with
        # the upload, for clients that had never linked. Wargaming's own
        # developer rules forbid it in as many words -- "It is strictly
        # prohibited to pass access token or any private user data to third
        # parties" -- and a moderator rejected a release over it on
        # 2026-12-08.
        secret = getattr(self._link, 'secret', None)
        if not secret:
            _logger.info('no linked account; loadouts wait for one')
            self._busy = False
            return
        self._fetch(url, answered, {'Authorization': 'Bearer %s' % secret},
                    method, post_data)

    def _fetch(self, url, answered, headers, method, post_data):
        headers = dict(headers)
        headers['Content-Type'] = 'application/json'
        self._session.fetch(url, answered, headers=headers,
                            timeout=config.API_TIMEOUT, method=method,
                            post_data=post_data)
