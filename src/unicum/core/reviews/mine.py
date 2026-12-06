"""What this account has already judged, and what the site asks for.

One read per link answers both: the tanks this account has rated, so neither
half of the offer asks about one twice, and the battle threshold a vote is
measured against, which is the site's to declare and changes without the mod.
Nothing is offered before it has arrived -- a guessed threshold would nag
about a tank the site would then refuse.

WHY THIS IS A CLASS AND NOT TWO ATTRIBUTES. The first version marked the read
as done before its answer came and kept an empty set when it failed. One HTTP
500 at the wrong moment, and the threshold stayed unknown for the rest of the
session: the site could come back up a minute later and the player would never
be asked about a tank again until they restarted the client. Only a 200 is an
answer here as everywhere else in this mod, and anything else waits and asks
again.

The same read is also what a late answer can poison. A player who switches
account while it is on the wire would otherwise be handed the previous one's
ratings, so the secret the read went out with is compared with the current one
before a word of it is believed -- the guard `game_link` already uses on its
own refresh.
"""
from __future__ import absolute_import

import logging
import time

_logger = logging.getLogger('unicum.core.reviews.mine')

#: Between a failed read and the next, doubling to the ceiling. Long on
#: purpose: nothing waits on this -- the card it gates can appear a minute
#: later just as well -- and a site that is down must not be asked twice a
#: second for the rest of the evening.
FIRST_RETRY = 15.0
MAX_RETRY = 300.0


class Judged(object):
    """The one answer both halves of the offer need before they may speak."""

    def __init__(self, ratings, now=time.time):
        self._ratings = ratings
        self._now = now
        self._rated = None
        self._required = None
        # Votes this client watched the site accept. Kept apart because a read
        # that started before one of them lands would otherwise overwrite it:
        # the list was captured without that tank, `known` then stops any
        # further read, and both cards offer a tank the site has already
        # taken -- for the rest of the account's session.
        self._confirmed = set()
        self._asking = False
        self._wait = FIRST_RETRY
        self._retry_after = 0.0

    @property
    def known(self):
        """Whether the site has said. Nothing is offered until it has."""
        return self._rated is not None and self._required is not None

    @property
    def required(self):
        """Battles the site asks for before an opinion counts, or None."""
        return self._required

    def holds(self, int_cd):
        """Whether this account has already judged that tank."""
        return bool(self._rated) and int_cd in self._rated

    def add(self, int_cd):
        """Remember a vote the site has just taken, so nothing offers it again."""
        self._confirmed.add(int_cd)
        if self._rated is None:
            self._rated = set()
        self._rated.add(int_cd)

    def forget(self):
        """Another account, or none: what was read belonged to the last one."""
        self._rated = None
        self._required = None
        self._confirmed = set()
        self._wait = FIRST_RETRY
        self._retry_after = 0.0

    def ask(self):
        """Read it, unless it is known, on the wire, or waiting after a failure."""
        secret = self._ratings.secret
        if self.known or self._asking or not secret:
            return
        if self._now() < self._retry_after:
            return
        self._asking = True

        def failed():
            self._asking = False
            self._retry_after = self._now() + self._wait
            _logger.info('the tanks already rated did not arrive; asking again in %ds',
                         int(self._wait))
            self._wait = min(self._wait * 2, MAX_RETRY)

        def answered(payload):
            self._asking = False
            if secret != self._ratings.secret:
                _logger.info('an answer for another account arrived; dropped')
                return
            rows = payload.get('ratings')
            rated = set(row.get('tankId') for row in rows
                        if isinstance(row, dict)) if isinstance(rows, list) else set()
            required = payload.get('required')
            if not isinstance(required, int) or isinstance(required, bool):
                # A 200 without the threshold is not an answer either: it is
                # the one field nothing here can do without.
                _logger.warning('the site named no battle threshold: %r', payload)
                failed()
                return
            self._rated = rated | self._confirmed
            self._required = required
            self._wait = FIRST_RETRY
            _logger.info('%d tank(s) already rated, %d battles asked for',
                         len(rated), required)

        self._ratings.mine(answered, failed)
