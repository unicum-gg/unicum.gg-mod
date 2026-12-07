"""The "Open Game Center" button on the login screen's Game Center form.

The button itself is AS3 (`as3/src/unicum/LoginGameCenter.as`), a native button
added to the client's own Game Center form. What stays here is what AS3 cannot
do: decide when to show it, name it, and act on the click.

WHY A BUTTON THAT OPENS THE GAME CENTER

The client already shows the Game Center account with its own CONNECT and a
native "Switch Account" that goes Game Center -> e-mail. The one thing missing
is a way to CHANGE which Game Center account is active, and that cannot be done
from the game: the WGC module lists and chooses nothing (accounts/__init__.py).
So the choice is made in the Game Center app, and this opens it.

WHY THE TWO HALVES DO NOT ARRIVE TOGETHER

Python reloads the moment a file is saved; a changed AS3 class reaches only a
client that restarts (`core/views.py`). So this asks the view whether it can
draw the button at all -- `takesGameCenter()` -- and a view too old to answer
raises, which reads as no.
"""
from __future__ import absolute_import

import logging

from unicum.accounts import wgc
from unicum.core import views

_logger = logging.getLogger('unicum.accounts.game_center')

_TICK_SECONDS = 0.5

#: How often the Game Center account on screen is pulled forward while the
#: card is up. `WGC.prepare()` is what makes a switch the player made in the
#: Game Center app show here, so it has to be asked again and again; twice a
#: second would be prepare() spam, so it runs every few ticks instead. The
#: same rate selector.py uses in the fallback state.
_REFRESH_EVERY = 4

#: Ticks to ignore further "open the Game Center" clicks after acting on one
#: (0.5s each, so ~3s). The app is single-instance, so a second open does
#: nothing useful, and two in a row crashed the client; see `_tick`.
_OPEN_COOLDOWN = 6

#: The button's words. The client has no string of its own for opening the
#: Game Center, so this is ours -- English, like everything the mod shows.
_OPEN = u'Open Game Center'

#: The button's tooltip, in the client's own header/body format (the tags are
#: `net.wg.data.constants.TooltipTags`). Not everyone knows the Game Center
#: account can be switched from the login screen, so the button says so.
_TOOLTIP = (u'{HEADER}Change Game Center account{/HEADER}'
            u'{BODY}Opens the Wargaming Game Center so you can pick a different '
            u'account. The name above updates to the one you choose. Then press '
            u'the login button to sign in as it.{/BODY}')


class GameCenterButton(object):
    """Shows the "Open Game Center" button, and opens the app on a click."""

    def __init__(self, session, settings, screen):
        self._session = session
        self._settings = settings
        self._screen = screen
        self._asked = False
        self._takes = False
        self._found = False
        self._pushed = None
        self._told = None
        self._account = None     # the Game Center account the card shows
        self._refresh_in = 0     # ticks until the next prepare() pulls it forward
        self._open_cooldown = 0  # ticks to ignore further opens after one

    def install(self):
        self._session.repeat(_TICK_SECONDS, self._tick)
        # Push the state at once, not in half a second, so the button is there
        # with the screen rather than appearing a beat later.
        self._tick()
        _logger.info('installed')
        return True

    def _wanted(self):
        return self._screen.up and self._settings['enabled']

    def _tick(self):
        try:
            view = views.lobby_view()
            if view is None:
                return
            if not self._takes_button(view):
                return
            if self._wanted() and not self._found:
                # The ADDED event the view listens on fires before the form's
                # own components are built, so a sweep can walk past a form
                # whose Switch Account button is still null. This half knows
                # the screen is up, so it says "look again". See selector.py.
                view.findGameCenterForm()
            self._report(view)
            self._follow_account()
            self._push(view)
            if self._open_cooldown > 0:
                self._open_cooldown -= 1
            if view.takeGameCenterOpen():
                if self._open_cooldown > 0:
                    # A second open on top of the first crashed the client:
                    # two os.startfile('wgc://') a moment apart, against the
                    # WGC.prepareLogin this same button runs to follow the
                    # account, took down the process (C++ access violation,
                    # 2026-12-07). One open at a time, then; the app is single-
                    # instance anyway, so a second click has nothing to do.
                    _logger.info('ignoring a rapid second open of the Game Center')
                else:
                    _logger.info('the player asked to open the Game Center')
                    self._open_cooldown = _OPEN_COOLDOWN
                    wgc.open_game_center()
        except Exception:
            _logger.exception('the Game Center button failed on a tick')

    def _follow_account(self):
        """Keep the account name on the card current with the Game Center app.

        `getUserId`/`getUserName` are a cache the player leaves behind by
        switching account in the Game Center app; `WGC.prepare()`
        (wgc.refresh) pulls the new one forward. The native form shows the
        account from a VO the client does not refresh while the form is up, so
        the switched-to name never appears without this. Throttled, and only
        while the card is there, so the e-mail form's own refresh (selector.py)
        is not doubled.
        """
        if not (self._wanted() and self._found):
            return
        if self._refresh_in > 0:
            self._refresh_in -= 1
            return
        self._refresh_in = _REFRESH_EVERY
        wgc.refresh()
        self._account = wgc.current_account()

    def _takes_button(self, view):
        """Whether the loaded view is new enough to draw the button."""
        if self._asked:
            return self._takes
        self._asked = True
        try:
            self._takes = bool(view.takesGameCenter())
        except Exception:
            self._takes = False
        if not self._takes:
            _logger.info('the loaded lobby view cannot draw the Game Center button; '
                         'it appears after the next client start')
        return self._takes

    def _push(self, view):
        """Say what the button is, whether to show it, and whose account the
        card names, once per change."""
        enabled = self._wanted()
        name = ''
        if self._account:
            name = self._account.get('name') or self._account.get('dbid') or ''
        # The view is part of the state because a view that reloads is a new,
        # empty one (its SWF changing destroys it and loads another), and the
        # label, tooltip and name went with the old one. See selector.py.
        state = (view, enabled, name)
        if state == self._pushed:
            return
        self._pushed = state
        view.gameCenterLabel = _OPEN
        view.gameCenterTooltip = _TOOLTIP
        view.gameCenterEnabled = enabled
        view.gameCenterAccount = name

    def _report(self, view):
        """What the view made of it, said once per change rather than per tick."""
        try:
            said = view.takeGameCenterReport()
        except Exception:
            return
        self._found = said.startswith('form ')
        if said != self._told:
            self._told = said
            _logger.info('%s', said)
