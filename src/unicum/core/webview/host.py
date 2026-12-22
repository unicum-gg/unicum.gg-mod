# -*- coding: utf-8 -*-
"""The client calls a web view is built out of: make a browser, focus it, take it away.

The one place this subsystem names a client class, kept apart for the reason
`twitch/window/client.py` is: an import that fails at module level takes the
whole mod down, so every client lookup is done inside a function and answers
None rather than raising when there is no client.

What a web view actually IS lives here, in two measured facts the account
link proved first (core/game_link):

  - The client can make a browser with no window of its own
    (`useBrowserWindow=False`). It hands back an id and draws nothing; what
    the player sees is whatever a Gameface page puts that id into, through a
    `<div data-browser-id>`. So the real browser -- the client's Chromium --
    is painted inside a window of OURS.
  - The browser ignores the mouse unless it holds the focus, and it does not
    take the focus by itself. The page says when the pointer is over it and
    this calls `focus()`; without that a click reaches the page but never
    the browser (measured on the link, 2026-12-09).

This does not touch `game_link`: its `_HOST`/`_DRAWN` bookkeeping is how IT
routes the id to its own window, and a web view gets the id in its own
callback instead. The two share the mechanism, not the code.

The whitelist still rules what the browser may load: this re-hosts the
client's own browser, it does not make a different one. Reaching a domain the
client refuses is a question for the whitelist, not for this file.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.webview.host')


def controller():
    """The client's browser controller, or None when there is no client."""
    try:
        from helpers import dependency
        from skeletons.gui.game_control import IBrowserController
        return dependency.instance(IBrowserController)
    except Exception:
        _logger.debug('no browser controller; a web view cannot be drawn',
                      exc_info=True)
        return None


def open_browser(url, box, on_id):
    """Ask the client for a windowless browser on `url`; `on_id(id)` once it exists.

    `box` is the browser's (width, height) in SCREEN pixels, which has to be
    the size the hosting page draws its `<div data-browser-id>` at: the client
    renders the browser to a texture of exactly this size, and a texture whose
    size disagrees with the box it is painted in comes out as nothing at all
    (measured on the link). `box` of None lets the client pick its default.

    Returns True once the call is made. The id does not come back here, it
    comes to `on_id`, because `load` is asynchronous: a browser is not ready
    the instant it is asked for.
    """
    ctrl = controller()
    if ctrl is None:
        return False
    try:
        from unicum.core.game_link import blank_first
    except Exception:
        blank_first = None
    try:
        # `load` is @adisp_async: calling it runs nothing and returns a caller
        # that has to be invoked with its callback. Called plainly it fails
        # silently, which is the one mistake this signature invites.
        #
        # No window, no caption, no close cross of the client's: the window is
        # ours (`client.py`). `isModal` would make a client window, so it is
        # off; the two buttons are the client's window's and mean nothing with
        # none. Opened blank when we can, so an address with anything private
        # in it never reaches `load`, which the client logs; the page is
        # reached with `navigate`, which it does not (core/game_link).
        opened = ctrl.load(url=(blank_first.BLANK if blank_first else url),
                           showActionBtn=False,
                           showCloseBtn=False,
                           showWaiting=False,
                           isModal=False,
                           useBrowserWindow=False,
                           browserSize=box)
        opened(callback=on_id)
        return True
    except Exception:
        _logger.exception('the client would not open a web view browser')
        return False


def send_to(browser_id, url):
    """Navigate an open browser, the hop `load` was kept blank to avoid.

    Returns True when the navigation was handed over. The browser has to be
    ready first, which `blank_first.send` waits for; without it the blank page
    overwrites the navigation and the view stays empty (measured on the link).
    """
    ctrl = controller()
    if ctrl is None or not browser_id:
        return False
    try:
        from unicum.core.game_link import blank_first
        return bool(blank_first.send(ctrl, browser_id, url, lambda: None))
    except Exception:
        # No blank_first (it lives in game_link, optional to this subsystem):
        # navigate directly. Fine for an address with nothing private in it.
        try:
            browser = ctrl.getBrowser(browser_id)
            if browser is None:
                return False
            browser.navigate(url)
            return True
        except Exception:
            _logger.exception('the web view could not be sent to %s', url)
            return False


def focus(browser_id):
    """Give the browser the keyboard and the mouse, which its own window did.

    Called whenever the page says the pointer is over the view. Without it the
    view ignores every click, and nothing reports that it did.
    """
    ctrl = controller()
    if ctrl is None or not browser_id:
        return
    try:
        browser = ctrl.getBrowser(browser_id)
        if browser is not None:
            browser.focus()
    except Exception:
        _logger.debug('the web view would not take the focus', exc_info=True)


def close_browser(browser_id):
    """Destroy the browser. Safe on an id the player's own close already took."""
    ctrl = controller()
    if ctrl is None or not browser_id:
        return
    try:
        ctrl.delBrowser(browser_id)
    except Exception:
        _logger.debug('the web view browser was already gone', exc_info=True)


def screen():
    """The screen in pixels, which a Gameface page cannot read for itself."""
    try:
        import GUI
        width, height = GUI.screenResolution()
        return [int(width), int(height)]
    except Exception:
        _logger.debug('the web view goes without a screen size', exc_info=True)
        return [1920, 1080]
