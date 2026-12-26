"""Offering the link on every return to the garage.

An unlinked client is half a mod. The ratings, the flags and the markers all
work without an account and always have, so what is missing is the other
direction: nothing the player does reaches their own page. No battles, no
loadouts, no real mark percent, no garage, and no writing in Twitch chat.
A button they may ignore leaves them with that and no way to know it, and
the support question that follows is always the same one.

So the window opens on its own when the garage comes up with no account
behind it, and again each time the player comes back to it from a battle: the
offer is one per garage visit, not one per sign-in. A player who closes it
keeps everything they installed the mod for -- the garage, the minimap labels,
the ratings, the flags -- and meets the offer again the next time the garage
comes up.

A browser is never opened on a screen the player has not read first; that half
of the 2026-12-09 review stands, and nothing sends them to Wargaming's page
with nothing read. The cadence is the other half: it went from once per
sign-in back to a standing offer on 2026-12-26, a deliberate choice to put the
link in front of more players now that linking no longer starts any upload by
itself.
"""
from __future__ import absolute_import

import logging
import time

_logger = logging.getLogger('unicum.core.game_link.insist')

#: How often the garage is asked whether it still has no account behind it.
#: Also what notices a logout, which is what closes the window again.
_EVERY = 5.0

#: How long a garage that has not finished drawing itself is given before the
#: offer is dropped for this connection. The window hangs off the client's
#: main window, which the garage has within a second or two of the account
#: landing; a client that still has none after this is one that never will,
#: and the player is left alone rather than sent anywhere. The settings
#: window keeps a Connect button for whoever wants it.
_PATIENCE = 60.0


class Insist(object):

    def __init__(self, session, link):
        self._session = session
        self._link = link
        self._offered = False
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
                # Spent for this garage visit only: leaving the garage -- a
                # battle, or the login screen -- arms the offer again, so it
                # comes back on the next return to it.
                self._offered = False
                return
            if self._link.secret or self._link.linking:
                return
            if self._offered:
                # Asked already, this garage visit. Whether the player read it,
                # closed it or left it open is not this clock's business: the
                # next offer is the next time the garage comes up, which leaving
                # it arms above.
                return
        except Exception:
            _logger.exception('the link could not be offered')
            return
        from unicum.core.game_link import entry_window
        outcome = entry_window.ask(self._link, self._done, twitch=False)
        if outcome == entry_window.NOT_YET:
            # The garage is not ready this second. Do NOT spend the offer on
            # it: the next tick is five seconds away and the window costs
            # nothing to try again. Measured on 2026-12-09: spending it here
            # sent the player to Wargaming having read nothing.
            if self._waiting_since is None:
                self._waiting_since = time.time()
                _logger.info('no account behind this client; waiting for the '
                             'garage to be ready for the link window')
            elif time.time() - self._waiting_since > _PATIENCE:
                self._waiting_since = None
                self._offered = True
                _logger.info('the garage never got a main window; the link is '
                             'not offered this connection')
            return
        self._waiting_since = None
        self._offered = True
        _logger.info('no account behind this client, the link is offered (%s)', outcome)

    def _done(self, name, twitch):
        if name:
            # Linked. The window does not go: it carries the last screen, so
            # the ending is read where the beginning was. The player closes
            # it themselves, from the button on it.
            from unicum.core.game_link import entry_window
            entry_window.finished(name, self._link)
            return
        _logger.info('the link was not finished; not asked again this connection')


def install(session, link):
    from unicum.core import config
    if not config.LINKABLE:
        # Not a realm the site can sign a player in on (EU/NA/ASIA): nothing
        # opens itself to offer the link. See config.LINKABLE.
        _logger.info('the link is not offered on this realm: no supported sign-in endpoint')
        return None
    insist = Insist(session, link)
    insist.install()
    return insist
