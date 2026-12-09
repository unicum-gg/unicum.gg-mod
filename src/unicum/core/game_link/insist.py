"""Opening the link itself, because waiting for a click was never the deal.

An unlinked client is a mod that does nothing: no ratings on the panel, no
uploads, no page for any of it to reach. A button the player may ignore
leaves them with an installed mod that is switched off and has not said so,
and the support question that follows is always the same one.

So the window opens on its own when the garage comes up with no account
behind it. What the player cannot do is dismiss it on our pages, where it
always carries a way forward; on Wargaming's, where we control nothing, it
can be left, and this is what brings it back.
"""
from __future__ import absolute_import

import logging
import time

_logger = logging.getLogger('unicum.core.game_link.insist')

#: How often the garage is asked whether it still has no account behind it.
_EVERY = 5.0

#: And how long to leave the player alone after a trip they did not finish.
#: Long enough not to be a wall they cannot read past, short enough that
#: coming back to the garage puts the question in front of them again.
_AFTER_A_MISS = 120.0


class Insist(object):

    def __init__(self, session, link):
        self._session = session
        self._link = link
        self._not_before = 0.0

    def install(self):
        from unicum.core.game_link import entry_window
        self._session.repeat(_EVERY, self._tick)
        self._session.on_close(entry_window.forget)
        _logger.info('installed')

    def _tick(self):
        try:
            if self._link.secret or self._link.linking:
                return
            if time.time() < self._not_before:
                return
            from helpers import isPlayerAccount
            if not isPlayerAccount():
                return
        except Exception:
            _logger.exception('the link could not be offered')
            return
        self._not_before = time.time() + _AFTER_A_MISS
        _logger.info('no account behind this client, opening the link')
        from unicum.core.game_link import entry_window
        entry_window.ask(self._link, self._done, twitch=False)

    def _done(self, name, twitch):
        if name:
            # Linked: nothing left to insist about.
            self._not_before = 0.0
            return
        _logger.info('the link was not finished; asking again in %gs', _AFTER_A_MISS)


def install(session, link):
    insist = Insist(session, link)
    insist.install()
    return insist
