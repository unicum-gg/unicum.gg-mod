# -*- coding: utf-8 -*-
"""The Gameface classes a web view window is built out of.

Looked up rather than imported, for the reason the Twitch window's client.py
gives: the client moves these between builds, and a module-level import of one
that has moved takes the whole mod down. Kept in a file of its own so the
orchestration above it names no client class directly.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.webview.client')

#: The resource the client publishes for this view, read off R at runtime
#: (unicum/layouts.py). Declared in res/gui/gen_resources/unicum.json, which
#: the client reads in C++ as it starts, so a new entry needs a client restart.
LAYOUT = 'R.mods.unicum.WebView.views.UnicumWebView'

#: The model's properties, by the index they are added in: `_setString` and
#: `_setNumber` take the index, not the name (the name is a TypeError the
#: client raises at runtime, not before). Named here, beside the order they
#: describe, so a property inserted in the middle moves the rest down.
WIDTH = 0
HEIGHT = 1
SCREEN_W = 2
SCREEN_H = 3
BROWSER = 4

#: The model's one command, carrying {item, text} the way every other view of
#: ours does: the page's only way back to Python. `item` is 'focus' when the
#: pointer is over the view, 'close' when the player asked to leave, 'log' for
#: anything the page needs to say (Gameface swallows its own console).


def model_class():
    from frameworks.wulf import ViewModel

    class WebViewModel(ViewModel):
        __slots__ = ('onEvent', '_first')

        def __init__(self, first):
            # (width, height, screenW, screenH, browser): the viewport's size
            # and the screen's, both in pixels, and the id of the browser to
            # paint once there is one. The screen is here because the page
            # cannot read it for itself and sizes its own coordinate space
            # from it (one CSS pixel to one screen pixel). Given before the
            # page loads rather than pushed after, so it has its size from
            # its first frame.
            self._first = first
            super(WebViewModel, self).__init__(properties=5, commands=1)

        def _initialize(self):
            super(WebViewModel, self)._initialize()
            width, height, screen_w, screen_h, browser = self._first
            self._addNumberProperty('width', width)
            self._addNumberProperty('height', height)
            self._addNumberProperty('screenW', screen_w)
            self._addNumberProperty('screenH', screen_h)
            self._addStringProperty('browser', browser)
            self.onEvent = self._addCommand('onItemClick')

    return WebViewModel


def window_class():
    from frameworks.wulf import WindowFlags
    from gui.impl.pub import WindowImpl

    class WebViewWindow(WindowImpl):
        """The whole screen, no frame, for the reason the link window is.

        A sized window wears the client's own caption bar and close cross,
        which is chrome we draw ourselves (later) rather than inherit. The
        fullscreen flag hands the page the whole area with nothing around it,
        and the page draws the viewport and its backdrop. It opens shown
        without the keyboard: the player's keys stay the game's until the
        pointer is over the view and it takes the focus.
        """
        __slots__ = ()

        def __init__(self, content, parent, layer):
            super(WebViewWindow, self).__init__(
                WindowFlags.WINDOW | WindowFlags.WINDOW_FULLSCREEN,
                content=content, layer=layer, parent=parent,
                name='unicumWebView')

        def _onReady(self):
            self.show(False)

    return WebViewWindow


def main_window():
    """The client's main window once loaded, or None.

    Through the windows manager, the path the Twitch and link windows both
    use: the app loader's own main window read None on a garage plainly up
    (measured on the link, 2026-12-09).
    """
    try:
        from frameworks.wulf import WindowStatus
        from helpers import dependency
        from skeletons.gui.impl import IGuiLoader
        main = dependency.instance(IGuiLoader).windowsManager.getMainWindow()
    except Exception:
        _logger.debug('no windows manager; a web view cannot open', exc_info=True)
        return None
    if main is None or main.proxy is None or main.windowStatus != WindowStatus.LOADED:
        return None
    return main
