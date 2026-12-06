"""The site's own replay of a battle, handed to the screen showing it.

Apart from the view because it is a request and a retry and nothing else: the
screen's own code decides what a tab looks like, and this decides when there is
anything to put in one.
"""
from __future__ import absolute_import

import logging
import weakref

from unicum.core import config

_logger = logging.getLogger('unicum.statistics.battle_results.replay')

#: Positions per second per vehicle to ask for. See `want`.
_REPLAY_EVERY = 1

#: Between tries, and how many. A battle reaches the site about a minute after
#: it ends, so the first ask almost always misses. Measured over ten battles:
#: 66 to 79 seconds for most, a few minutes for the stragglers.
_REPLAY_RETRY = 15.0
_REPLAY_TRIES = 12


class Replays(object):
    """One ask per screen, retried until the site has the battle."""

    def __init__(self, session, prop):
        self._session = session
        # The property the replay goes into, handed over rather than imported:
        # the model's property numbers belong to the view that declares them.
        self._prop = prop
        # Weak: a screen's state dies with the screen.
        self._state = weakref.WeakKeyDictionary()

    def want(self, model, arena_id):
        """Ask the site for this battle's replay, once, and hand it over.

        **Through Python and not from the page.** The results screen is
        Coherent Gameface, which hands a script the body of a same-origin
        response and an empty string for anything else -- measured, not
        assumed: a local file came back with its 526 characters while our own
        API came back 200 and nothing, with and without CORS. Python has no
        such limit.

        **Thinned on the way out.** `every=1` asks for one position a second
        per vehicle instead of four, which is 100 KB rather than 730. A map
        this size cannot show the difference, and the full answer is still
        what the site's own viewer gets.

        **A battle takes about a minute to reach the site**, so the first ask
        usually finds nothing. That is why this retries a few times rather
        than giving up: the screen is open for longer than that, and a tab
        that fills itself while the player reads their credits is the whole
        point. It stops asking once it has an answer, or after the last try.
        """
        state = self._state.get(model)
        if state is not None and (state['done'] or state['tries'] >= _REPLAY_TRIES):
            return
        if state is None:
            state = {'tries': 0, 'done': False}
            self._state[model] = state
        state['tries'] += 1
        url = '%s/api/%s/battles/%s/replay?every=%d' % (
            config.API_BASE.rstrip('/'), config.REGION, arena_id, _REPLAY_EVERY)

        def answered(response):
            code = getattr(response, 'responseCode', None)
            body = getattr(response, 'body', '') or ''
            if code != 200 or not body:
                # 404 is the ordinary case for the first minute: the battle is
                # on its way up. Anything else is worth a line, once.
                if code not in (200, 404):
                    _logger.info('replay for %s: HTTP %s', arena_id, code)
                self._session.callback(_REPLAY_RETRY, lambda: self.want(model, arena_id))
                return
            state['done'] = True
            try:
                model._setString(self._prop, body)
            except Exception:
                _logger.debug('a results model gone before its replay', exc_info=True)

        try:
            self._session.fetch(url, answered, timeout=config.API_TIMEOUT)
        except Exception:
            _logger.exception('could not ask for the replay of %s', arena_id)
