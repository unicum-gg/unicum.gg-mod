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


def _model_class():
    from frameworks.wulf import ViewModel

    class LinkWindowModel(ViewModel):
        __slots__ = ('onItemClick', '_first')

        def __init__(self, first):
            self._first = first
            super(LinkWindowModel, self).__init__(properties=1, commands=1)

        def _initialize(self):
            super(LinkWindowModel, self)._initialize()
            self._addStringProperty('state', self._first)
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
            self._window = _window_class()(view, main, WindowLayer.WINDOW)
            self._window.load()
        except Exception:
            _logger.exception('the link window would not open')
            self.close()
            return NEVER
        _logger.info('the link window is open')
        return ASKED

    def _state(self):
        return json.dumps({
            'name': self._account_name(),
            'portal': PORTALS.get(self._region, PORTALS['eu']),
            'logo': self._logo(),
            'screen': self._screen(),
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

    def _on_item(self, args):
        if args.get('item') != 'continue':
            return
        _logger.info('the player read the link window and went on')
        self.close()
        self._go()

    def close(self):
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
        del _OPEN[:]
        link.connect(done, twitch=twitch)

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


def forget():
    """Take the screen away, whoever is tearing things down."""
    for window in _OPEN:
        window.close()
    del _OPEN[:]

