"""One linking, from opening a browser to the account answering.

Split out of `link.py` because it is a different thing from the link itself:
the link is the lasting state of this client, an attempt is one trip through
a browser that ends one way or another within ten minutes.
"""
from __future__ import absolute_import

import logging

from unicum.core import config
from unicum.core.game_link import in_game
from unicum.core.game_link.proof import (ME_PATH, TWITCH_READY, bearer,
                                    read_me, read_privacy)

_logger = logging.getLogger('unicum.core.game_link.attempt')

#: How often the mod asks the site whether the page has been through yet.
POLL_SECONDS = 3.0

#: And for how long. Past this the player has walked away from the page, or
#: closed it, and the attempt stops asking rather than polling forever.
GIVE_UP_SECONDS = 600.0

#: Once the browser is back, the link is a moment from registering on the site,
#: not three seconds. The ordinary POLL_SECONDS cadence left the player looking
#: at the finishing bridge for the 3-4s it takes the next poll to come round,
#: which reads as a hang. So a short burst of quick asks right after the
#: browser comes home catches the link the instant it lands; they stop the
#: moment it does (`_linked`), and the ordinary countdown is untouched.
_QUICK_SECONDS = 0.4
_QUICK_TRIES = 6


class Attempt(object):
    """One linking: from opening the player's browser to the account answering."""

    def __init__(self, link, secret, done, twitch=True, account=None, share=True):
        self._twitch = twitch
        self._account = account
        # Whether this link shares: "Continue with Wargaming" is True and turns
        # the three uploads on when it lands; "Continue without sharing" is
        # False and links the account with them left off.
        self._share = share
        self._link = link
        self._session = link._session
        self._secret = secret
        self._done = done
        self._window = None
        self._linked = False
        self._left = GIVE_UP_SECONDS / POLL_SECONDS
        self._over = False
        # The quick-retry burst is armed once, on the first return home: the
        # trip can land on our domain more than once (/connect/done, then the
        # player's own page), and each landing must not fire its own burst.
        self._burst_armed = False

    def start(self, inside, outside):
        """The game's own browser for the account, the player's for Twitch.

        The point of the first is that the player never leaves the game,
        which is the whole reason most of them never linked, and it is the
        one the garage card uses: linking the account alone.

        The second is not a worse version of it. It is what runs when there
        is no client browser to be had, and it is the ONLY one that can go on
        to Twitch, because the game's browser opens Wargaming's domains and
        twitch.tv is not one of them. So an attempt that chains to Twitch
        takes it on purpose rather than stranding the player on a page their
        client refuses, halfway through.
        """
        # `inside` is None when no token was asked for, which is the same
        # case as `_twitch` and is spelled out rather than assumed: a window
        # opened on nothing would be a blank browser over the garage.
        def outside_instead():
            """The way out if the window opens but cannot be sent on.

            `in_game` opens the window blank and navigates it, so the address
            can fail after `open_window` has already returned a window, and a
            window stranded on a blank page is worse than a trip outside.
            """
            import BigWorld
            BigWorld.wg_openWebBrowser(outside)
            _logger.info("linking: sent to the player's own browser instead")

        self._window = None if (self._twitch or inside is None) else in_game.open_window(
            inside, arrived=self._came_back, home=config.API_BASE.rstrip("/"),
            instead=outside_instead)
        if self._window is None:
            import BigWorld
            BigWorld.wg_openWebBrowser(outside)
            _logger.info("linking: opened in the player's own browser")
        else:
            _logger.info("linking: opened in the game")
        self._session.repeat(POLL_SECONDS, self._poll)

    def cancel(self):
        """End this attempt quietly."""
        if not self._over:
            self._over = True
            self._shut()
            self._link._ended()

    def _shut(self):
        """Take the window away, whatever ended the attempt.

        Every ending comes through here: linked, gave up, clicked again.
        A window left standing on a finished link is the player being
        asked to tidy up after us.
        """
        window, self._window = self._window, None
        if window is not None:
            window.close()

    def _came_back(self):
        """The browser is back from Wargaming, so ask the site now, and keep
        asking quickly until the link registers.

        Without this the window sits on the finished page for up to a poll,
        which is three seconds of the player looking at a window that has
        nothing left to say. It does not shorten the attempt's life: the
        countdown is in `_poll`, and this deliberately does not touch it.

        The first ask often comes back empty -- the site has the browser's
        callback but has not finished writing the link -- and the ordinary
        cadence would then wait POLL_SECONDS for the next one, which is the
        3-4s that reads as a hang. So a short burst of quick asks follows,
        stopping the moment the link lands (`_linked`).
        """
        if self._over:
            return
        self._ask()
        if self._burst_armed:
            return
        self._burst_armed = True
        for n in range(1, _QUICK_TRIES + 1):
            self._session.callback(n * _QUICK_SECONDS, self._ask_if_waiting)

    def _ask_if_waiting(self):
        """A quick retry after the browser came home, until the link registers."""
        if not self._over and not self._linked:
            self._ask()

    def _poll(self):
        if self._over:
            return
        self._left -= 1
        if self._left < 0:
            _logger.warning('linking: gave up waiting')
            self._finish(None, None)
            return
        self._ask()

    def _ask(self):
        self._session.fetch(ME_PATH % config.API_BASE.rstrip('/'), self._answered,
                            headers=bearer(self._secret), timeout=config.API_TIMEOUT)

    def _answered(self, response):
        if self._over:
            return
        me = read_me(response)
        if me is None:
            return
        name, twitch, twitch_login = me
        if not self._linked:
            if self._account != self._link.signed_in:
                # The account logged in changed while the browser was open.
                # Saving now would write the link and the sharing choice under
                # the account that started the trip while a different one is
                # signed in, so the attempt ends without saving anything -- the
                # same non-link ending as giving up.
                _logger.warning('linking: the signed-in account changed during '
                                'the trip; nothing is saved')
                self._finish(None, None)
                return
            self._linked = True
            self._link._linked(self._account, self._secret, name, twitch, twitch_login)
            if not self._twitch:
                # Write the player's sharing choice for this account: "Continue
                # with Wargaming" (share=True) turns the three uploads on,
                # "Continue without sharing" (share=False) writes them off,
                # overwriting a choice the account kept from before an unlink.
                # The attempt's OWN account, so a switch mid-sign-in cannot
                # apply it to whoever is signed in now instead.
                from unicum.core.game_link import consent
                consent.record(self._account, self._share)
            _logger.info('linking: linked to %s', name)
        elif self._account == self._link.account:
            self._link._set(name, twitch, twitch_login)
        if self._account == self._link.account:
            self._link._set_privacy(*read_privacy(response))
        if twitch == TWITCH_READY or not self._twitch:
            self._finish(name, twitch)

    def _finish(self, name, twitch):
        self._over = True
        # A link that worked ends on a screen with something on it: what
        # happened, and where the Discord is. Closing the window from
        # under the player as they start reading would be worse than
        # never showing it.
        #
        # Which screen depends on who drew the window, and so does what
        # happens to the BROWSER. On the fallback path the client's modal
        # browser shows `/connect/done` and that page IS the ending -- its
        # close cross is NOT there, `no_exit` takes it off, so the page's own
        # button is the only way out -- and the browser stays for it. Hosted
        # in the mod's own window (`entry_window`), the ending is the mod's
        # last screen, drawn over the browser, which then has nothing left to
        # show and goes.
        #
        # It used to stay on both paths. Invisible behind the last screen,
        # still holding the navigation filter and still holding the mouse, it
        # took every click in the garage through to the `/connect/done` page's
        # own Discord link: 190 tabs in 20 minutes, until the player
        # uninstalled the mod (Uriel-panik-id's game.log, 2026-12-17).
        #
        # Anything else ends on a page that says what went wrong and
        # nothing more, or on nothing at all when the attempt simply ran
        # out of time, and those are taken away before the ending is drawn.
        hosted = self._window is not None and self._window.hosted()
        if name is None:
            self._shut()
        self._link._ended()
        _logger.info('linking: done (%s, Twitch %s)', name, twitch)
        shown = None
        try:
            if self._done:
                shown = self._done(name, twitch)
        finally:
            if name is not None and hosted and shown is not False:
                # The last screen is up, so whatever the browser was showing
                # is behind it. `finally` because a listener that raises is
                # not a reason to leave a browser in somebody's garage.
                #
                # `shown is False` is the one case that keeps it: the window
                # said it could not draw the ending, so the page underneath
                # is still the site's own `/connect/done` and still visible,
                # and taking it away would leave a player whose account IS
                # linked looking at the screen that offers to link it. Only
                # an explicit False counts -- every other caller of `done`
                # answers None, and means nothing by it.
                self._shut()
