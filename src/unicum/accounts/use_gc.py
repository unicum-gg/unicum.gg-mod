"""The "use the Game Center account" button on the login screen's e-mail form.

The button itself is AS3 (`as3/src/unicum/LoginGcReturn.as`), a native button
added under CONNECT on the client's own e-mail form. What stays here is what
AS3 cannot do: decide when to show it, name it, and act on the click.

WHY A BUTTON BACK TO THE CARD

The client has a native "Switch Account" that goes Game Center -> e-mail, and
nothing that goes back: once the player has left the Game Center card there is
no way to it again without restarting the game. This is that way back, the
mirror of Switch Account. It only DISPLAYS the card (switcher.card.show) and
arms the card's CONNECT to sign in one-click; it never signs in itself, so
nothing connects until the player presses CONNECT.

HOW LEAVING THE CARD IS NOTICED

The card is drawn once, not held up each tick, because `LoginView.update` does
not run on its own while the screen idles (gc_card.GcCard.show). So the card's
own native Switch Account can take it back down to the e-mail form, and this
sees that the moment its button -- which lives on the e-mail form -- is found
again, and disarms.

WHY THE TWO HALVES DO NOT ARRIVE TOGETHER

Python reloads the moment a file is saved; a changed AS3 class reaches only a
client that restarts (`core/views.py`). So this asks the view whether it can
draw the button at all -- `takesGcReturn()` -- and a view too old to answer
raises, which reads as no.
"""
from __future__ import absolute_import

import logging

from unicum.accounts import wgc
from unicum.core import views

_logger = logging.getLogger('unicum.accounts.use_gc')

_TICK_SECONDS = 0.5

#: The button's words. "WGC" rather than "Game Center" because the full name
#: overran the button width. English, like everything the mod shows.
_USE = u'Use WGC account'

#: The button's tooltip, in the client's own header/body format (the tags are
#: `net.wg.data.constants.TooltipTags`). The card is the one-click sign-in, and
#: the way back off it is the card's own Switch Account.
_TOOLTIP = (u'{HEADER}Game Center account{/HEADER}'
            u'{BODY}Shows the Game Center account, where you can sign in with '
            u'one click and no password. To come back to this form, use Switch '
            u'Account on the card.{/BODY}')

#: "dx,dy,width" for the button, read by LoginGcReturn.place, as a nudge from
#: the default spot (under CONNECT, a gap below it). Measured 2026-12-07:
#: CONNECT is at -77,78 size 256x128 and the fields at -80 width 160. Two things
#: fall out of that. Its WIDTH (256) dwarfs the fields and sits off to their
#: right, so the button takes the fields' left edge (-80, i.e. -77 - 3) and
#: width (160) instead. Its HEIGHT (128) is mostly the orange glow, below a
#: visible button ~56 tall sitting at the TOP of that box, so the default spot
#: lands ~80px below CONNECT's visible bottom; -82 pulls it back to a small,
#: even gap. Here rather than in the movie so a correction costs a save and not
#: a client restart.
_PLACEMENT = u'-3,-82,160'


class UseGameCenterButton(object):
    """Shows the "use the Game Center account" button, and on a click shows
    the Game Center card with its one-click CONNECT armed."""

    def __init__(self, session, settings, screen, switcher):
        self._session = session
        self._settings = settings
        self._screen = screen
        self._switcher = switcher
        self._asked = False
        self._takes = False
        self._found = False
        self._showing_card = False  # the card is up because this put it there
        self._pushed = None
        self._told = None

    def install(self):
        self._session.repeat(_TICK_SECONDS, self._tick)
        self._settings.on_change(self._redraw)
        # Push the state at once, not in half a second, so the button is there
        # with the form rather than appearing a beat later.
        self._tick()
        _logger.info('installed')
        return True

    def _redraw(self):
        self._pushed = None

    def _wanted(self):
        # Only where there is a Game Center to go to: a client launched by hand
        # has no card and no one-click, so the button would lead nowhere.
        return (self._screen.up and self._settings['enabled']
                and wgc.available())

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
                # whose submit button is still null. This half knows the screen
                # is up, so it says "look again". See game_center.py.
                #
                # This runs even while the card is up (_showing_card): the card
                # can be taken down from the OTHER side -- switching's patched
                # Switch Account redraws the e-mail form directly, without this
                # surface knowing -- and only an active look finds the button
                # again. The look is harmless while the card is up, because the
                # e-mail form is not in the tree to be found.
                view.findGcReturnForm()
            self._report(view)
            if self._showing_card and self._found:
                # The button lives on the e-mail form, so finding it again
                # means the card is gone -- the player took the native Switch
                # Account off it -- and CONNECT is the client's login again.
                _logger.info('the Game Center card was left; the e-mail form is back')
                self._showing_card = False
                self._switcher.card.disarm()
            self._push(view)
            if view.takeGcReturnClick():
                self._on_click()
        except Exception:
            _logger.exception('the Game Center return button failed on a tick')

    def _on_click(self):
        _logger.info('the player asked for the Game Center card')
        # The account the Game Center holds now, pulled forward first so the
        # card names the one the player last chose in the Game Center app.
        name = ''
        wgc.refresh()
        account = wgc.current_account()
        if account:
            name = account.get('name') or account.get('dbid') or ''
        if self._switcher.card.show(name):
            self._showing_card = True
            self._pushed = None

    def _takes_button(self, view):
        """Whether the loaded view is new enough to draw the button."""
        if self._asked:
            return self._takes
        self._asked = True
        try:
            self._takes = bool(view.takesGcReturn())
        except Exception:
            self._takes = False
        if not self._takes:
            _logger.info('the loaded lobby view cannot draw the Game Center return '
                         'button; it appears after the next client start')
        return self._takes

    def _push(self, view):
        """Say what the button is and whether to show it, once per change."""
        enabled = self._wanted() and not self._showing_card
        # The view is part of the state because a view that reloads is a new,
        # empty one (its SWF changing destroys it and loads another), and the
        # label and tooltip went with the old one. See selector.py.
        state = (view, enabled)
        if state == self._pushed:
            return
        self._pushed = state
        view.gcReturnLabel = _USE
        view.gcReturnTooltip = _TOOLTIP
        view.gcReturnEnabled = enabled
        view.gcReturnPlacement = _PLACEMENT

    def _report(self, view):
        """What the view made of it, said once per change rather than per tick."""
        try:
            said = view.takeGcReturnReport()
        except Exception:
            return
        self._found = said.startswith('form ')
        if said != self._told:
            self._told = said
            _logger.info('%s', said)
