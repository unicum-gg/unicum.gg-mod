"""Opening the link itself, because waiting for a click was never the deal.

An unlinked client is half a mod. The ratings, the flags and the markers all
work without an account and always have, so what is missing is the other
direction: nothing the player does reaches their own page. No battles, no
loadouts, no real mark percent, no garage, and no writing in Twitch chat.
A button they may ignore leaves them with that and no way to know it, and
the support question that follows is always the same one.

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

#: How long a garage that has not finished drawing itself is given before the
#: browser is opened without the screen. The window hangs off the client's
#: main window, which the garage has within a second or two of the account
#: landing; a client that still has none after this is one that never will,
#: and a player on it must still be able to link.
_PATIENCE = 60.0


class Insist(object):

    def __init__(self, session, link):
        self._session = session
        self._link = link
        self._not_before = 0.0
        self._waiting_since = None

    def install(self):
        from unicum.core.game_link import entry_window
        self._session.repeat(_EVERY, self._tick)
        self._session.on_close(entry_window.forget)
        _logger.info('installed')

    def _tick(self):
        try:
            from helpers import isPlayerAccount
            if not isPlayerAccount():
                # No account behind this client at all: the login screen, or
                # a battle. The window is asked for FIRST and closed here
                # rather than only opened, because it outlives whatever it
                # was hung on: a player who logged out sat looking at a
                # question about an account they no longer had, over the
                # client's own sign-in form, with no way to answer it.
                from unicum.core.game_link import entry_window
                entry_window.forget()
                self._waiting_since = None
                return
            if self._link.secret or self._link.linking:
                return
            if time.time() < self._not_before:
                return
        except Exception:
            _logger.exception('the link could not be offered')
            return
        from unicum.core.game_link import entry_window
        outcome = entry_window.ask(self._link, self._done, twitch=False)
        if outcome == entry_window.NOT_YET:
            # The garage is not ready this second. Do NOT spend the attempt on
            # it: the next tick is five seconds away and the window costs
            # nothing to try again. Measured on 2026-12-09: spending it here
            # sent the player to Wargaming having read nothing.
            if self._waiting_since is None:
                self._waiting_since = time.time()
                _logger.info('no account behind this client; waiting for the '
                             'garage to be ready for the link window')
            elif time.time() - self._waiting_since > _PATIENCE:
                self._waiting_since = None
                self._not_before = time.time() + _AFTER_A_MISS
                _logger.info('the garage never got a main window; opening the '
                             'link without the window')
                self._link.connect(self._done, twitch=False)
            return
        self._waiting_since = None
        self._not_before = time.time() + _AFTER_A_MISS
        _logger.info('no account behind this client, the link is open (%s)', outcome)

    def _done(self, name, twitch):
        if name:
            # Linked. The window does not go: it carries the last screen, so
            # the ending is read where the beginning was. The player closes
            # it themselves, from the button on it.
            self._not_before = 0.0
            from unicum.core.game_link import entry_window
            entry_window.finished(name, self._link)
            return
        _logger.info('the link was not finished; asking again in %gs', _AFTER_A_MISS)


def install(session, link):
    insist = Insist(session, link)
    insist.install()
    return insist
