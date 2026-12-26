"""The screen a player reads before anything opens, as a window of our own.

It is drawn by the game's own UI engine rather than served by the site, and
that is forced rather than chosen. Measured in the client on 2026-12-09, in
this order: the browser the mod opens answers `Http code: 418` to
unicum.gg, 418 again to unicum.gg on a window it has ALREADY opened, and 418
once more to a `data:` page carrying no domain at all. The whitelist filters
every navigation and takes nothing but Wargaming's own addresses, so nothing
of ours can be the first thing that window shows.

A full-screen drawing over the garage was tried first and failed: the hangar's
HTML sits UNDER the client's Scaleform top bar, so BATTLE stayed clickable.

What is left is this: a window, on the window layer, above both. The same
machinery as the Twitch window (`unicum/twitch/window/`), which is where the
shape of this file comes from.
"""
from __future__ import absolute_import

import json
import logging

from unicum.core.game_link.window_client import (  # noqa: F401
    _BROWSER, _DONE, _STATE, PORTALS, _main_window, _model_class,
    _window_class, account_name, logo, screen, web_box)
from unicum.core.layouts import layout_id

_logger = logging.getLogger('unicum.core.game_link.entry_window')

FEATURE = 'UnicumLinkWindow'
LAYOUT = 'R.mods.unicum.LinkWindow.views.UnicumLinkWindow'
ASKED = 'asked'
NOT_YET = 'not-yet'
NEVER = 'never'


class EntryWindow(object):
    """One screen, shown once, answered once."""

    def __init__(self, link, region, go):
        self._link = link
        self._region = region
        self._go = go
        self._window = None
        self._model = None
        self._showing = 0

    def open(self):
        """Draw it, and say whether it could be drawn: ASKED, NOT_YET or NEVER."""
        layout = layout_id(LAYOUT)
        if layout is None:
            _logger.info('%s has no layout id in this client yet; there is a '
                         'link window after the next client start', FEATURE)
            return NEVER
        main = _main_window()
        if main is None:
            _logger.debug('the garage has no main window yet; the link window waits')
            return NOT_YET
        try:
            from frameworks.wulf import ViewFlags, ViewSettings, WindowLayer
            from gui.impl.pub import ViewImpl
            model = _model_class()(self._state())
            model.onItemClick += self._on_item
            view = ViewImpl(ViewSettings(layoutID=layout, flags=ViewFlags.VIEW,
                                         model=model))
            self._model = model
            self._window = _window_class()(view, main, WindowLayer.TOP_WINDOW)
            self._window.load()
        except Exception:
            _logger.exception('the link window would not open')
            self.close()
            return NEVER
        _logger.info('the link window is open')
        return ASKED

    def alive(self):
        """Whether this window is still on screen."""
        if self._window is None:
            return False
        try:
            from frameworks.wulf import WindowStatus
            return self._window.windowStatus not in (WindowStatus.DESTROYING,
                                                     WindowStatus.DESTROYED)
        except Exception:
            return False

    def _state(self):
        return json.dumps({
            'name': account_name(),
            'portal': PORTALS.get(self._region, PORTALS['eu']),
            'logo': logo(),
            'screen': screen(),
            # Not 'web': a bare "web" reads as an asset path to the
            # check that keeps `resources.read` honest.
            'webBox': web_box(screen()),
        })

    # --- the browser, drawn here rather than in a window of the client's ----

    def draw_browser(self, browser_id):
        """Put the client's browser on this page.

        The whole reason the window exists in this shape. The client can make
        a browser without making a window for it, so the page the player
        reads next is drawn inside the screen they are already looking at,
        with our own backdrop still behind it, instead of a second container
        arriving with the client's olive caption and a close cross on it.
        """
        model = self._model
        if model is None:
            return
        browser_id = int(browser_id or 0)
        was_showing = self._showing
        if not browser_id:
            self._showing = 0
        try:
            model._setString(_BROWSER, str(browser_id) if browser_id else '')
        except Exception:
            _logger.exception('the browser id would not reach the link window')
            return
        if not browser_id:
            # The browser is gone and the account is not linked, or the link
            # would have closed this window. So the player is back in front of
            # the screen they started on, the one place in this flow that
            # always has a way forward -- unless an ending is already drawn,
            # and then the browser is going BECAUSE of it.
            if was_showing:
                _logger.info('the link window is back to its first screen')
            return
        _logger.info('the link window is drawing browser %r', browser_id)
        self._showing = browser_id
        self._focus(browser_id)

    @staticmethod
    def _focus(browser_id):
        """Give the browser the keyboard, which its own window used to do."""
        try:
            from unicum.core.game_link.in_game import _controller
            controller = _controller()
            browser = controller.getBrowser(browser_id) if controller else None
            if browser is not None:
                browser.focus()
        except Exception:
            _logger.debug('the browser would not take the focus', exc_info=True)

    def finished(self, name):
        """The account is linked: show the last screen, here, like the first. True if drawn.

        The site has a page for this (`/connect/done`) and it is what every
        browser but this one sees. Inside the window it would arrive wearing
        its own header, under ours, saying the same two words -- so the
        ending is drawn where the beginning was instead, from the same page,
        in the same face.
        """
        model = self._model
        if model is None:
            return False
        # Nothing of the browser is on screen from here, so the pointer item
        # must stop handing it the focus (`_on_item`): the first click on this
        # screen used to reach the page underneath as well and open two tabs.
        self._showing = 0
        try:
            model._setString(_DONE, json.dumps({'ok': True, 'name': name or ''}))
            model._setString(_BROWSER, '')
        except Exception:
            _logger.exception('the link window would not show the last screen')
            return False
        _logger.info('the link window is showing the last screen')
        return True

    def failed(self, state='error', name=''):
        """An ending that is not a link, said here rather than on a page.

        The site has a page for every one of these and it is a good one, but
        in this window it arrives wearing its own header under ours, and the
        mod is the one that should be answering: it asked the question.

        `state` is the site's own word for what happened -- `error`,
        `wrong-account`, `taken` -- and the page says it in the site's own
        sentence. A success is NOT one of these: it is never taken from an
        address, only from the site answering that the account really linked.
        """
        model = self._model
        if model is None:
            return
        self._showing = 0
        attempt = getattr(self._link, '_attempt', None)
        if attempt is not None:
            # Ends the attempt rather than leaving it polling for ten minutes
            # for a link that was refused. Closing its window is what hands
            # the browser back, so this must come before the state below.
            attempt.cancel()
        try:
            model._setString(_DONE, json.dumps(
                {'ok': False, 'state': state, 'name': name or ''}))
            model._setString(_BROWSER, '')
        except Exception:
            _logger.exception('the link window would not show the refusal')
            return
        _logger.info('the link window is showing %r', state)

    def _out(self, where):
        """Open one of the last screen's two links in the player's browser.

        Through `/connect/out` rather than at the destination: the site owns
        where those go, this only has to say which one was pressed. The
        address is built in `outside`, which is also where the in-game
        browser's filter sends the very same one, so the two agree and a
        click that reaches both of them counts once.
        """
        from unicum.core.game_link import outside
        if outside.open_destination(where):
            _logger.info('the last screen opened %s outside the game', where)

    def _on_item(self, args):
        item = args.get('item')
        if item == 'focus':
            # The page says the pointer is over the web view. Without this
            # the view never takes the focus and ignores every click.
            if self._showing:
                self._focus(self._showing)
            return
        if item == 'log':
            # The page's only way to say anything. Gameface swallows its own
            # console, so without this a page that cannot draw says nothing
            # at all and looks like a page that drew nothing.
            _logger.info('link window: %s', args.get('text'))
            return
        if item == 'continue':
            _logger.info('the player read the link window and went on')
            # The window STAYS. It is the container for what comes next.
            self._go()
        elif item in ('discord', 'support'):
            self._out(item)
        elif item == 'close':
            _logger.info('the player is done and back in the garage')
            self.close()
        elif item == 'retry':
            # Back to the first screen, with the attempt already ended by
            # `failed`. Pressing Continue there starts a clean one.
            _logger.info('the player is trying the link again')
            model = self._model
            if model is not None:
                try:
                    model._setString(_DONE, '')
                except Exception:
                    _logger.exception('the link window would not go back')
        elif item == 'cancel':
            # Out of the page and back to the first screen, which is the
            # only exit this flow has while the browser is on Wargaming's
            # pages. Sealing it with no way back trapped the one person who
            # had the log open, twice, within ten minutes of being written.
            attempt = getattr(self._link, '_attempt', None)
            if attempt is not None:
                _logger.info('the player left the page and is back at the start')
                attempt.cancel()
            else:
                _logger.info('the player backed out of the link window')
                self.close()

    def close(self):
        try:
            from unicum.core.game_link import in_game
            in_game.host(None)
        except Exception:
            _logger.debug('the browser host would not be let go', exc_info=True)
        window, model = self._window, self._model
        self._window = self._model = None
        if model is not None:
            try:
                model.onItemClick -= self._on_item
            except Exception:
                _logger.debug('could not unbind the link window', exc_info=True)
        if window is not None:
            try:
                window.destroy()
            except Exception:
                _logger.debug('the link window was already gone', exc_info=True)


#: The one window on screen, if any. Held so a second ask replaces the first
#: rather than stacking a window the player cannot tell from the one below.
_OPEN = []


def ask(link, done=None, twitch=False):
    """Show the screen, and link once the player has read it.

    Answers ASKED, NOT_YET or NEVER. NEVER is a client that cannot draw the
    window at all: the layout id only exists after a client start that saw
    `gui/gen_resources/unicum.json`, so the first run after an install has
    none. It used to open Wargaming's page anyway, on the grounds that such a
    player should still be able to link; what that actually did was send
    somebody to a sign-in page having read nothing about why, which is the
    first thing Wargaming's review stopped on. So NEVER now does nothing at
    all, and the way to link on that client is the Connect button in the
    settings, until its next start gives it a window.

    NOT_YET is not that case and must not be read as it: the caller is meant
    to come back a moment later.
    """
    from unicum.core import config

    def ended(name, twitch_state=None):
        """The ending, drawn HERE first, then handed to whoever asked.

        The window is the container for the whole trip, so the last screen
        is its job and not the caller's. It was the caller's: the automatic
        offer drew it (`insist._done`) and the account card's Connect did
        not, so a player who linked from the card was left looking at the
        site's own `/connect/done` inside our window, under our header, with
        its own header and Back to the garage (client shot, 2026-12-09).
        """
        if name and not twitch:  # record the opt-in only on a landed link
            from unicum.core.game_link import consent
            consent.record(link)
        drawn = True
        try:
            if name:
                drawn = window.finished(name)
        except Exception:
            _logger.exception('the last screen would not be drawn')
            drawn = False
        if done is not None:
            done(name, twitch_state)
        # False, and the browser underneath stays: it is showing the site's
        # own ending, it is visible, and it is the only one left.
        return drawn

    def go():
        from unicum.core.game_link import in_game
        # "Create session" opens the browser here; uploads wait for `ended`.
        in_game.host(window.draw_browser, tuple(web_box(screen())),
                     failed=window.failed)
        link.connect(ended, twitch=twitch)

    for open_window in _OPEN:
        if open_window.alive():
            # Already on screen. Asking again would tear it down and build
            # it back a frame later, which is what the player sees: the
            # screen they were reading blinking out every couple of minutes
            # because the clock that offers the link went round again.
            return ASKED

    window = EntryWindow(link, config.REGION, go)
    outcome = window.open()
    if outcome == NOT_YET:
        window.close()
        return NOT_YET
    for open_window in _OPEN:
        open_window.close()
    del _OPEN[:]
    if outcome != ASKED:
        _logger.info('no link window on this client; nothing is opened, and the '
                     'settings window keeps the button that links')
        return NEVER
    _OPEN.append(window)
    return ASKED


def refused(state='error', name=''):
    """Say on the open window that the link ended without linking."""
    for window in _OPEN:
        if window.alive():
            window.failed(state, name)
            return
    _logger.info('the sign-in was refused with no window of ours to say so on')


def finished(name, link=None):
    """Say that the account is linked, on a window of ours.

    Usually there is one: the window hosts the browser, so it is still up
    when the link lands. `link` covers the case where it is not -- a client
    that could not host it opened the client's own window instead, and this
    one was taken away so as not to cover it. The player pressed a button
    and is owed the answer in the place they were asked.
    """
    for window in _OPEN:
        if window.alive():
            window.finished(name)
            return
    if link is None:
        _logger.info('the link landed with no window of ours to say so on')
        return
    from unicum.core import config
    window = EntryWindow(link, config.REGION, lambda: None)
    if window.open() != ASKED:
        _logger.info('the link landed and the ending could not be drawn')
        return
    _OPEN.append(window)
    window.finished(name)


def forget():
    """Take the screen away, whoever is tearing things down."""
    for window in _OPEN:
        window.close()
    del _OPEN[:]

