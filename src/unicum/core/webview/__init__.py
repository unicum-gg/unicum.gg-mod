# -*- coding: utf-8 -*-
"""An in-game web view: the client's own browser, drawn in a window of ours.

What this subsystem is, and where it is going
----------------------------------------------
The client has a real browser -- Chromium, in native CEF -- and it can make
one with no window of its own. A Gameface page of ours paints that browser's
texture through a `<div data-browser-id>`, so the browser lives INSIDE a
window we draw and frame. This is the whole of a web view.

It belongs to the core, not to a mod, on purpose. The account link draws a
page this way today, and a profile viewer will tomorrow; both are core
features, and a core feature cannot depend on an optional mod being
installed. So the browser, and the frame around it, live here. A later
`browser` mod does not reimplement any of it: it gives ACCESS to this view
from anywhere in the game -- a button in the garage, a key in battle -- and
the settings for that access. The view stays here; the mod is the door to it.

What it is tonight
------------------
The bare viewport: the client's browser painted in our window, taking the
mouse and the keyboard, and closing cleanly. No address bar, no buttons yet;
those are chrome the core will grow next, still here and not in the mod.

What it does not change
-----------------------
The browser is the client's, so the client's domain whitelist still rules
what it may load: `webview.open('https://unicum.gg')` is refused by the
client (418), exactly as it is everywhere else. Reaching our own pages is a
separate question (the redirect seam the link uses, or a whitelist entry),
not this subsystem's to answer.

The mechanism is the account link's, measured first in core/game_link and
generalised here without reaching back into it.
"""
from __future__ import absolute_import

import logging

from unicum.core.webview import client, host

_logger = logging.getLogger('unicum.core.webview')


def open(session, url, box=None):
    """Open a web view on `url`. Returns a `View`, whose `close()` ends it.

    `session` is the opener's, so the view is torn down when the opener stops
    even if nothing closed it by hand. `box` is the viewport's (width, height)
    in screen pixels; None fills a sensible middle of the screen.
    """
    view = View(session, url, box)
    view.open()
    return view


class View(object):
    """One in-game web view: a window of ours, a browser of the client's in it.

    `close` is safe before the window has finished opening and more than
    once: a view ends in several ways and every one of them closes.
    """

    def __init__(self, session, url, box=None):
        self._session = session
        self._url = url
        self._screen = host.screen()
        self._box = box or _default_box(self._screen)
        self._window = None
        self._model = None
        self._browser_id = None
        self._closed = False
        self._forget = None

    def open(self):
        main = client.main_window()
        if main is None:
            _logger.info('no main window yet; the web view does not open')
            return
        from unicum.core.layouts import layout_id
        layout = layout_id(client.LAYOUT)
        if layout is None:
            # The client has no entry for this view: declared in gen_resources
            # but read in C++ at startup, so an install under a running client
            # has none until the next start (unicum/core/layouts.py).
            _logger.info('no %s layout in this client; the web view waits for a '
                         'restart', client.LAYOUT)
            return
        from frameworks.wulf import ViewFlags, ViewSettings, WindowLayer
        from gui.impl.pub import ViewImpl
        width, height = self._box
        screen_w, screen_h = self._screen
        model = client.model_class()((width, height, screen_w, screen_h, u''))
        model.onEvent += self._on_event
        self._model = model
        view = ViewImpl(ViewSettings(layoutID=layout, flags=ViewFlags.VIEW,
                                     model=model))
        self._window = client.window_class()(view, main, WindowLayer.WINDOW)
        self._window.load()
        # Torn down with the opener's session whatever else happens to it: a
        # browser the mod forgot is a browser the client keeps painting.
        if self._session is not None:
            try:
                self._forget = self._session.on_close(self.close)
            except Exception:
                _logger.debug('the web view will not be closed by its session',
                              exc_info=True)
        if not host.open_browser(self._url, self._box, self._opened):
            _logger.warning('the client would not make the web view browser')
            self.close()

    def _opened(self, browser_id):
        browser_id = int(browser_id or 0)
        if self._closed or not browser_id:
            # Closed while it was still opening, or no browser came: honour
            # that now rather than paint a browser that is going or gone.
            if browser_id:
                host.close_browser(browser_id)
            return
        self._browser_id = browser_id
        _logger.info('web view drawing browser %r at %dx%d',
                     browser_id, self._box[0], self._box[1])
        try:
            self._model._setString(client.BROWSER, str(browser_id))
        except Exception:
            _logger.exception('the browser id would not reach the web view page')
        host.focus(browser_id)
        host.send_to(browser_id, self._url)

    def _on_event(self, args):
        item = args.get('item')
        if item == 'focus':
            # The pointer is over the view. Without this it never takes the
            # focus and ignores every click (measured on the link).
            host.focus(self._browser_id)
        elif item == 'close':
            _logger.info('the player closed the web view')
            self.close()
        elif item == 'log':
            # The page's only way to speak: Gameface swallows its own console.
            _logger.info('web view: %s', args.get('text'))

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._forget is not None:
            try:
                self._forget()
            except Exception:
                _logger.debug('the web view session hook would not let go',
                              exc_info=True)
            self._forget = None
        browser_id, self._browser_id = self._browser_id, None
        host.close_browser(browser_id)
        window, self._window = self._window, None
        self._model = None
        if window is not None:
            try:
                window.destroy()
            except Exception:
                _logger.debug('the web view window was already gone', exc_info=True)


#: A viewport that leaves a margin of the screen around it, so a bare view
#: with no frame still reads as a thing ON the screen rather than AS it. The
#: later chrome will size this itself; this is only the default.
_MARGIN = 0.82


def _default_box(screen):
    width, height = screen
    return [int(round(width * _MARGIN)), int(round(height * _MARGIN))]
