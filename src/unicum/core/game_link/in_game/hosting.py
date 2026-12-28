# -*- coding: utf-8 -*-
"""The client's browser controller, and who draws the browser from here.

Split out of `in_game` so neither half runs past the line limit; the package's
`__init__` re-exports what callers reach for (`in_game.host`, `in_game.available`,
`in_game._controller`). The host registry sits with the controller because
`host` and `open_window` (in `window`) share it, and `Window.close` reaches
back for `_DRAWN`; nothing here depends on `window`, so the split has no cycle.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.game_link.in_game')


def _controller():
    """The client's browser controller, or None when there is no client."""
    try:
        from helpers import dependency
        from skeletons.gui.game_control import IBrowserController
    except ImportError:
        # Not in a client: the tests, and the tools.
        return None
    try:
        return dependency.instance(IBrowserController)
    except Exception:
        _logger.exception('the browser controller would not answer')
        return None


def available():
    """Whether the game can show a browser window right now."""
    return _controller() is not None


#: Who draws the browser, when it is not the client.
#:
#: A list, holding at most one callable, for the reason every other shared
#: handle in this package is one: the hot reload empties a dead module's
#: globals, so a name bound at import time points at the old load for good.
#:
#: It is module state rather than an argument because the caller that knows
#: about the host (the entry window) and the caller that opens the browser
#: (`attempt`) are three calls apart, and threading a drawing surface through
#: `link.connect` and `Attempt.start` would put it in the signature of every
#: one of them for the sake of the one that uses it.
_HOST = []


#: The hosted window that is open, if any: at most one, there being one entry
#: window and one attempt at a time. A list for the reason `_HOST` is one.
#:
#: The safety net under `attempt._finish`, not a second way of doing its job.
#: A browser nobody draws is invisible, and an invisible browser still holds
#: the navigation filter and still has the mouse, so it answers clicks meant
#: for the garage (`outside` tells what that cost). This closes it whenever
#: the page drawing it stops: a logout, a hot reload, Back to the garage.
_DRAWN = []


def _close_drawn():
    """Take away a browser our own window was drawing and is not any more."""
    while _DRAWN:
        window = _DRAWN.pop()
        _logger.info('linking: the window that drew the browser is gone, '
                     'so the browser goes too')
        try:
            window.close()
        except Exception:
            _logger.exception('linking: the drawn browser would not close')


def host(draw, box=None, failed=None, returning=None):
    """Say who draws the browser from here, or None for the client's window.

    `draw` is called with the browser's id once the client has made it. The
    client then draws NOTHING: no window, no caption, no close cross. What
    the player sees is whatever the host puts that id into, which is the
    whole point -- the screen they read before this one and the page they
    read on it are then the same surface rather than two.

    `box` is the host's own (width, height) in SCREEN pixels, and it has to
    be: the page is laid out at the size the client renders it, the host asks
    for a texture of exactly that size, and a measurement taken twice is a
    measurement that will disagree with itself.

    `returning` is called once, when the browser first heads BACK to the
    host's own domain (after CONFIRM, on the way to `/connect/done`), so the
    host can cover the site's raw ending page before it is ever read.
    """
    del _HOST[:]
    if draw is not None:
        _HOST.append((draw, box, failed, returning))
    _close_drawn()
