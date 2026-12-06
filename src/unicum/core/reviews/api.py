"""unicum.gg's rating endpoints, as this client speaks to them.

Three calls, all on the game's own doors (`/api/game/tanks/...`) rather than
the public ones the site's own form posts to: those read a browser session and
a client has none. What they answer is the same, through the same code on the
server, so a tank rated in the garage and the same tank opened on the site tell
one story.

A vote needs the account LINK and not the minted proof the uploads fall back
to. One opinion belongs to one unicum.gg account -- the row is unique per
(tank, account), the moderation queue hangs its verdict on it and tells the
author on Discord -- and the minted proof names a Wargaming account and no
account here. So an unlinked client is never asked to fill a form it could not
send: it is offered the link, which is one click in the garage's account card.
"""
from __future__ import absolute_import

import json
import logging

from unicum.core import config
from unicum.core.api.http import parse, said

_logger = logging.getLogger('unicum.core.reviews.api')

#: The optional axes a vote may carry, by the names the site's body gives them.
#:
#: Here rather than in the panel because they are the request's shape: the
#: endpoint takes `overall` and `fun` and these seven, and anything else in the
#: body is refused with the field named.
AXES = ('firepower', 'armour', 'mobility', 'gunHandling', 'concealment',
        'beginnerFriendliness', 'versatility')

#: One vehicle's rating, GET and POST, with the client's compact descriptor
#: in the path. The site puts the thing a route is about there, the game's
#: own `game/battles/{id}/replay` included: having no slug to offer is a
#: reason to be keyed by the id, not a reason to carry it in the body.
TANK_PATH = '/api/game/tanks/%d/rating'
MINE_PATH = '/api/game/tanks/ratings/mine'

#: Longer than a lookup's: this is one row written while a player waits on a
#: button, and it is better to hear late than to be told it failed when it did
#: not.
TIMEOUT = 20.0


class Ratings(object):
    """One account's opinions, read and written with its link's own secret."""

    def __init__(self, session, link):
        self._session = session
        self._link = link

    @property
    def secret(self):
        """The link's bearer secret, or None when this client is not linked."""
        return getattr(self._link, 'secret', None)

    def tank(self, int_cd, then, failed=None):
        """What this account may say about one vehicle: `then(answer)` on a 200.

        Never called without a link, so `linked: false` in the answer means the
        site no longer knows this secret -- a link revoked on the website --
        rather than a client that never had one.

        `failed()` for anything that is not an answer, because the caller has
        a form open on this tank: without it the editor waits for a 500 for as
        long as the player leaves it open.
        """
        self._get('%s%s' % (config.API_BASE, TANK_PATH % int_cd),
                  'the rating of %d' % int_cd, then, failed)

    def mine(self, then, failed=None):
        """Every vehicle this account has already judged: `then(answer)` on a 200."""
        self._get('%s%s' % (config.API_BASE, MINE_PATH),
                  'the tanks already rated', then, failed)

    def rate(self, int_cd, vote, then):
        """Send one opinion. `then(code, payload)`, the site's own verdict.

        The code is handed over rather than swallowed because the refusals are
        the interesting half: too few battles on the tank, prose below the
        minimum, one edit too many in a minute. Each has its own status and its
        own body, and the panel turns them into a sentence (`wording.py`).
        """
        secret = self.secret
        if not secret:
            _logger.info('not linked, so there is nothing to vote as')
            then(None, None)
            return

        def answered(response):
            code = getattr(response, 'responseCode', None)
            raw = getattr(response, 'body', None)
            payload = _payload(raw)
            if code != 200:
                _logger.warning('rating %d refused with HTTP %s: %s', int_cd, code, said(raw))
            else:
                # The outcome of the written half and nothing else: the
                # text itself must not reach `game.log`, which players paste
                # into bug reports.
                _logger.info('rating %d accepted, review %s', int_cd,
                             (payload or {}).get('review'))
            then(code, payload)

        self._session.fetch(
            '%s%s' % (config.API_BASE, TANK_PATH % int_cd), answered,
            headers={'Authorization': 'Bearer %s' % secret,
                     'Content-Type': 'application/json'},
            timeout=TIMEOUT, method='POST', post_data=json.dumps(vote))

    def _get(self, url, what, then, failed=None):
        """One read, and both of its ends.

        Nothing is learned and nothing is forgotten on a failure: a timeout
        cached as "you cannot rate this" is exactly the mistake that once
        blanked every flag. But the caller has to HEAR the failure, which the
        first version of this did not tell it: a read whose failure arrives as
        an empty answer leaves the site's threshold unknown, and a threshold
        that is never known silences the offer for the rest of the session.
        """
        secret = self.secret
        if not secret:
            _logger.info('not linked, so %s cannot be read', what)
            if failed is not None:
                failed()
            return

        def answered(response):
            payload = parse(response, what)
            if payload is None:
                if failed is not None:
                    failed()
                return
            then(payload)

        self._session.fetch(url, answered,
                            headers={'Authorization': 'Bearer %s' % secret},
                            timeout=TIMEOUT)


def _payload(raw):
    """The JSON object in a body, whatever its status, or None."""
    try:
        found = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return found if isinstance(found, dict) else None
