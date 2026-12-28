"""What the link window is made of: its classes, its sizes, its contents.

Kept apart from `entry_window` the way the Twitch window keeps the same
split (`unicum/twitch/window/client.py`): the client moves these classes
between builds, so they are looked up inside a function rather than imported
at module level, and a file that does nothing but look them up says so.

The sizes are here for a different reason. The page asks for them too, and a
measurement taken twice is a measurement that will disagree with itself --
which it did, on 2026-12-09, as a texture of nothing at all.
"""
from __future__ import absolute_import

import json
import logging

from unicum.core import resources

_logger = logging.getLogger('unicum.core.game_link.window_client')


#: The Wargaming portal each region's password is actually typed on, which is
#: the one fact a player can check before clicking. Named rather than derived:
#: `eu` signs in on wargaming.net with no prefix, which no rule would guess.
PORTALS = {
    'eu': 'eu.wargaming.net',
    'na': 'na.wargaming.net',
    'asia': 'asia.wargaming.net',
}


#: The model's properties, in the order they are added.
_STATE = 0
_BROWSER = 1
_DONE = 2


def cover(model):
    """Put the finishing bridge up on the window's model.

    A neutral screen of ours over the browser's trip home (`in_game` calls
    this through the host the instant the browser heads back), so the site's
    own `/connect/done` is not read while the account is asked who it is;
    `finished`/`failed` replaces it with the real ending. Here rather than on
    the window so that file stays under its line limit.
    """
    if model is None:
        return
    try:
        model._setString(_DONE, json.dumps({'pending': True}))
    except Exception:
        _logger.exception('the link window would not cover the finish')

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


def screen():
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

def account_name():
    """The nickname the GAME is logged in with, so the player can see
    which account is about to be linked. Not the site's: it does not know
    them yet, which is the whole point of the screen."""
    try:
        from BigWorld import player
        return getattr(player(), 'name', u'') or u''
    except Exception:
        return u''

def logo():
    """The mark, inline, because the view has no path to the mod's files."""
    try:
        import base64
        data = resources.read('core/web/hangar/panel_icons/unicum.png')
        return u'data:image/png;base64,' + base64.b64encode(data).decode('ascii')
    except Exception:
        _logger.debug('the link window goes without its mark', exc_info=True)
        return u''
