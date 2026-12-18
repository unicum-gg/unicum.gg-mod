# -*- coding: utf-8 -*-
"""How large the client's own browser window is opened.

Split out of `in_game` when that file reached the line limit. It is a
self-contained question -- how big a window this screen can hold -- and it
only applies to the fallback path, where the client draws the window itself.
Hosted in our own window the size comes from the page (`web_box`), and
nothing here is consulted.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.game_link.window_size')

#: Wide enough for Wargaming's sign-in and confirmation pages, and a real size
#: the client already uses for a web window of its own
#: (StrongholdsPopupWebWindowSize). The window is not resizable by the player:
#: whatever is passed here is what they get, so it cannot be tight.
WIDTH = 1006

#: And tall enough that the button is inside it. Measured in the client on
#: 2026-12-08: at 650 Wargaming's confirmation page opens on their banner
#: and leaves CONFIRM just below the fold, with nothing saying so, so a
#: player who does not think to scroll is stranded on the one page they
#: were told to confirm. 820 clears it.
#:
#: The ceiling is not a preference. The window is not resizable and the
#: client does not shrink it to fit, so a height a small screen cannot hold
#: puts the button out of reach again, under the bottom of the screen this
#: time, where no scrolling brings it back. The game supports 1024 by 768,
#: which is why this asks the screen rather than assuming.
SHORT = 650
TALL = 820

#: Of the screen's height, what the window may take.
ROOM = 0.78


def size():
    """The window, as large as this screen can hold, within reason."""
    try:
        import GUI
        screen = int(GUI.screenResolution()[1])
    except Exception:
        _logger.debug('linking: the screen would not say how tall it is')
        return (WIDTH, SHORT)
    return (WIDTH, max(SHORT, min(TALL, int(screen * ROOM))))
