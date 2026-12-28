# -*- coding: utf-8 -*-
"""The linking page in the game's own browser, so the player never leaves.

The client's browser refuses unicum.gg (a native CEF whitelist of nine
Wargaming domains) and journals every address it is asked to OPEN. So the
window opens blank, navigates to the real address (`blank_first`), and
reaches our site only as the destination of Wargaming's own redirect.

`dev/in-game-browser.md` has the measurements behind every sentence here.

Split into `hosting` (the browser controller and the host registry) and
`window` (the browser window and its link filter) once the two together grew
past the four hundred lines a module is kept under. This package re-exports
both, so callers keep reaching `in_game.host`, `in_game.open_window`,
`in_game.Window`, `in_game.available` and the window sizes unchanged.
"""
from __future__ import absolute_import

from unicum.core.game_link.in_game.hosting import (  # noqa: F401
    available, host, _close_drawn, _controller, _DRAWN, _HOST)
from unicum.core.game_link.in_game.window import (  # noqa: F401
    TITLE, Window, open_window)
from unicum.core.game_link.window_size import (  # noqa: F401
    SHORT, TALL, WIDTH, size)
