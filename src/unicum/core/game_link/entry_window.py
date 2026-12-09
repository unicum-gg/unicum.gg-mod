"""The screen a player reads before anything opens, as a window of our own.

It is drawn by the game's own UI engine rather than served by the site, and
that is forced rather than chosen. Measured in the client on 2026-12-09, in
this order: the browser the mod opens answers `Http code: 418` to
unicum.gg, 418 again to unicum.gg on a window it has ALREADY opened, and 418
once more to a `data:` page carrying no domain at all. The whitelist filters
every navigation and takes nothing but Wargaming's own addresses, so nothing
of ours can be the first thing that window shows.

A full-screen drawing over the garage was tried first and could not do the
job either: the hangar's HTML sits UNDER the client's Scaleform top bar, so
the BATTLE button stayed clickable through it.

What is left is this: a window, on the window layer, above both. The same
machinery as the Twitch window (`unicum/twitch/window/`), which is where the
shape of this file comes from.
"""
from __future__ import absolute_import

import json
import logging

from unicum.core import resources
from unicum.core.layouts import layout_id

_logger = logging.getLogger('unicum.core.game_link.entry_window')

FEATURE = 'UnicumLinkWindow'
LAYOUT = 'R.mods.unicum.LinkWindow.views.UnicumLinkWindow'

#: The Wargaming portal each region's password is actually typed on, which is
#: the one fact a player can check before clicking. Named rather than derived:
#: `eu` signs in on wargaming.net with no prefix, which no rule would guess.
PORTALS = {
    'eu': 'eu.wargaming.net',
    'na': 'na.wargaming.net',
    'asia': 'asia.wargaming.net',
}

#: What an ask came to. The middle one is the whole reason these are not a
#: boolean: a garage that has not finished drawing itself is not a client that
#: cannot draw our window, and spending the attempt on it sent the player
#: straight to Wargaming without ever reading the screen.
ASKED = 'asked'
NOT_YET = 'not-yet'
NEVER = 'never'

#: The model's properties, in the order they are added.
_STATE = 0
_BROWSER = 1
_DONE = 2

#: The panel's own units: what the page is written in, before the screen.
PANEL_WIDE = 1006

#: What the web page is given of it, and what the chrome above and below
#: takes. The ceiling is the height Wargaming's confirmation page needs to
#: keep its CONFIRM button above the fold, measured 2026-12-08.
WEB_TALL = 760
CHROME = 56 + 32 + 56

#: The screen the panel is drawn at 1:1 for, and the most it may be enlarged.
DESIGNED_FOR = 1440.0
BIGGEST = 1.6


def _scale(screen_height):
    """How much larger the panel is drawn than it is written.

    1440p and below, not at all. The first try measured against 1080 so the
    panel would hold its own beside the client's interface, which does grow
    with the resolution -- but the panel is the SITE's, down to its face and
    its icons, and enlarged by a third beside the site it reads as zoomed in
    rather than as the same product. Above 1440p it does grow, because 1006
    plain pixels on a 4K screen is a postage stamp.
    """
    return min(BIGGEST, max(1.0, screen_height / DESIGNED_FOR))


def web_box(screen):
    """The web page's size in SCREEN pixels, which is the one that matters.

    Asked here and nowhere else. The client lays the page out at the size it
    renders it and the page asks for a texture of exactly that size, so the
    two have to come from one sum. The first attempt had the page compute its
    own and they disagreed by a pixel and a scale factor, which Gameface
    answered with a texture of nothing at all.
    """
    width, height = screen
    scale = _scale(float(height))
    tall = max(420, min(WEB_TALL, int(height / scale) - CHROME))
    return [int(round(PANEL_WIDE * scale)), int(round(tall * scale))]


def _model_class():
    from frameworks.wulf import ViewModel

    class LinkWindowModel(ViewModel):
        __slots__ = ('onItemClick', '_first')

        def __init__(self, first):
            self._first = first
            super(LinkWindowModel, self).__init__(properties=3, commands=1)

        def _initialize(self):
            super(LinkWindowModel, self)._initialize()
            self._addStringProperty('state', self._first)
            # The id of the browser the page is to draw, once there is one,
            # as a string because that is what the page reads everything as.
            self._addStringProperty('browser', '')
            # What the link ended as, once it has: the page's third screen.
            self._addStringProperty('done', '')
            self.onItemClick = self._addCommand('onItemClick')

    return LinkWindowModel


def _window_class():
    from frameworks.wulf import WindowFlags
    from gui.impl.pub import WindowImpl

    class LinkWindow(WindowImpl):
        """The whole screen, and on purpose.

        A sized window gets the client's own frame around it: an olive
        caption bar with a close cross in the corner, which is the one
        control this screen must not have. WINDOW_FULLSCREEN is the client's
        own answer for a view that owns the screen (its achievements catalog
        and prebattle screens are built this way), and it hands the page the
        whole area with no frame at all. The panel the player reads is 1006
        wide and drawn by the page itself, over a backdrop that is ours too,
        so the dimming and the centring stop being the engine's to get right.

        And it is opened on TOP_WINDOW rather than WINDOW. WINDOW is the
        layer every other mod's window sits on too, so one of them opening
        afterwards covers this one and the player reads somebody else's
        screen through ours.

        It stops there rather than going higher, and that is the whole
        decision. OVERLAY was tried and measured: it covers the client's
        own Escape menu as well, which is the last way out a player has
        from this screen -- no settings, no quit, nothing but the task
        manager. A screen that cannot be left is worth less than one that
        a rare third-party window covers for a moment.
        """
        __slots__ = ()

        def __init__(self, content, parent, layer):
            super(LinkWindow, self).__init__(
                WindowFlags.WINDOW | WindowFlags.WINDOW_FULLSCREEN,
                content=content, layer=layer, parent=parent,
                name='unicumLinkWindow')

        def _onReady(self):
            self.show(False)

    return LinkWindow


def _main_window():
    """The client's main window once loaded, or None.

    Through the windows manager, which is the path the Twitch window has been
    using in the shipped mod for months. The app loader's `mainWindow` was
    tried first and read None on a garage that was plainly up (measured
    2026-12-09, 01:58:29), so it is not the same thing.
    """
    from frameworks.wulf import WindowStatus
    from helpers import dependency
    from skeletons.gui.impl import IGuiLoader
    main = dependency.instance(IGuiLoader).windowsManager.getMainWindow()
    if main is None or main.proxy is None or main.windowStatus != WindowStatus.LOADED:
        return None
    return main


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
            'name': self._account_name(),
            'portal': PORTALS.get(self._region, PORTALS['eu']),
            'logo': self._logo(),
            'screen': self._screen(),
            'web': web_box(self._screen()),
        })

    @staticmethod
    def _screen():
        """The screen in pixels, which the page cannot read for itself.

        It sizes its own canvas from this, and scales the panel with it: the
        client's interface grows with the resolution and a page of ours that
        did not would read as small print on a 1440p screen.
        """
        try:
            import GUI
            width, height = GUI.screenResolution()
            return [int(width), int(height)]
        except Exception:
            _logger.debug('the link window goes without a screen size', exc_info=True)
            return [1920, 1080]

    def _account_name(self):
        """The nickname the GAME is logged in with, so the player can see
        which account is about to be linked. Not the site's: it does not know
        them yet, which is the whole point of the screen."""
        try:
            from BigWorld import player
            return getattr(player(), 'name', u'') or u''
        except Exception:
            return u''

    def _logo(self):
        """The mark, inline, because the view has no path to the mod's files."""
        try:
            import base64
            data = resources.read('core/web/hangar/panel_icons/unicum.png')
            return u'data:image/png;base64,' + base64.b64encode(data).decode('ascii')
        except Exception:
            _logger.debug('the link window goes without its mark', exc_info=True)
            return u''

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
        if not browser_id:
            self._showing = 0
        try:
            model._setString(_BROWSER, str(browser_id) if browser_id else '')
        except Exception:
            _logger.exception('the browser id would not reach the link window')
            return
        if not browser_id:
            # The browser is gone and the account is not linked, or the link
            # would have closed this window. So the player is back in front
            # of the screen they started on, which is the one place in this
            # flow that always has a way forward.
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
        """The account is linked: show the last screen, here, like the first.

        The site has a page for this (`/connect/done`) and it is what every
        browser but this one sees. Inside the window it would arrive wearing
        its own header, under ours, saying the same two words -- so the
        ending is drawn where the beginning was instead, from the same page,
        in the same face.
        """
        model = self._model
        if model is None:
            return
        try:
            model._setString(_DONE, json.dumps({'ok': True, 'name': name or ''}))
            model._setString(_BROWSER, '')
        except Exception:
            _logger.exception('the link window would not show the last screen')
            return
        _logger.info('the link window is showing the last screen')

    def failed(self, state='error', name=''):
        """An ending that is not a link, said here rather than on a page.

        The site has a page for every one of these and it is a good one, but
        in this window it arrives wearing its own header under ours, and the
        mod is the one that should be answering: it asked the question.

        `state` is the site's own word for what happened -- `error`,
        `wrong-account`, `taken` -- and the page says it in the site's own
        sentence. A success is NOT one of these: it is never taken from an
        address, only from the site answering that the account is really
        linked.
        """
        model = self._model
        if model is None:
            return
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
        where those go, this only has to say which one was pressed. Same
        prefix the in-game browser's filter watches for, so the two agree.
        """
        try:
            import BigWorld
            from unicum.core import config
            from unicum.core.game_link.in_game import OUT_PATH
            BigWorld.wg_openWebBrowser('%s%s?to=%s' % (
                config.API_BASE.rstrip('/'), OUT_PATH, where))
            _logger.info('the last screen opened %s outside the game', where)
        except Exception:
            _logger.exception('the last screen could not open %s', where)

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

    Answers ASKED, NOT_YET or NEVER. A client that can never draw the window
    links anyway: the layout id only exists after a client start that saw
    `gui/gen_resources/unicum.json`, so the first run after an install has
    none, and a player who installed the mod an hour ago should not be the one
    who cannot link. NOT_YET is not that case and must not be read as it: the
    caller is meant to come back a moment later.
    """
    from unicum.core import config

    def go():
        from unicum.core.game_link import in_game
        # Drawn here from now on. Set at the moment the player says yes
        # rather than at import, so nothing else in the client that opens a
        # browser is caught by it.
        in_game.host(window.draw_browser, tuple(web_box(window._screen())),
                     failed=window.failed)
        link.connect(done, twitch=twitch)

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
        _logger.info('no link window on this client, opening the browser straight away')
        link.connect(done, twitch=twitch)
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

