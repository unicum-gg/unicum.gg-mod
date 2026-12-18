# -*- coding: utf-8 -*-
"""Opening a link in the player's own browser, and not again straight away.

Every link on the last screen leaves the game: the game's browser takes
Wargaming's domains and of ours only the one path Cloudflare was asked to let
through, so Discord and the support page can only open outside. Two callers
do it -- the page's own buttons (`entry_window._out`) and the navigation
filter standing in front of the same addresses inside the browser
(`in_game.Window._catch_links`) -- and until 2026-12-17 neither counted.

What that cost: a linked player whose in-game browser was left alive and
invisible behind the last screen had every garage click reach it, land on the
`/connect/done` page's own Discord link, and open a tab. 190 of them in 20
minutes, until the player uninstalled the mod (Uriel-panik-id's game.log,
17/12). The lifecycle bug behind it is fixed in `attempt._finish` and
`in_game.host`; this is the floor under it, because the cost of that class of
bug has to be one tab, not a browser the player has to kill.

AN ANSWERED ASK RESTARTS THE CLOCK, NOT JUST AN OPENING, and that is the
whole of it rather than an implementation detail. A plain one-per-ten-seconds
limit would have turned those 190 tabs into 120, which is not a floor: the
clicks arrived several a second for twenty minutes and every tenth second
would have earned one. Counting the refusals too means a destination opens
only after ten seconds of nobody asking for it -- so something asking in a
loop opens exactly one tab, ever, and a player who really did mean to press
Discord again gets it as soon as they have stopped pressing. The first click
is never the one refused.

An ask that could not reach the browser AT ALL is the exception, and has to
be: nothing opened, so there is nothing for the next click to be a duplicate
of, and making the player wait ten seconds for a tab that never existed would
be the guard charging them for its own failure.

The two callers share the count, keyed on the address with its credentials
stripped. That is what makes them one event: the very first click of the
incident opened TWO tabs, one from each of them, within the same millisecond.

Nothing here is permanent. A hot reload empties `_LAST`, which buys one extra
open per destination and no more, and that is the right way round: a mod that
has just been reloaded should answer the next click.
"""
from __future__ import absolute_import

import logging
import time

from unicum.core.game_link.addresses import _without_token

_logger = logging.getLogger('unicum.core.game_link.outside')

#: How long a destination must go unasked-for before it opens again. Long
#: enough that a loop cannot fill the player's browser, short enough that
#: somebody who waited and pressed again is not told no.
QUIET = 10.0

#: And measured on a clock that only goes FORWARD, which `time.time` is not:
#: Windows steps it when it syncs, and a step backwards would hand the loop
#: this guard exists to stop another tab. `time.monotonic` does not exist on
#: the client's Python 2.7, so what is left is `time.clock`, which on Windows
#: is the performance counter -- wall seconds since its first call -- and the
#: client is Windows only. Elsewhere it is CPU time, monotonic as well, and
#: only ever read here as a difference.
_CLOCK = getattr(time, 'monotonic', None) or time.clock

#: When each destination was last ASKED for: {address: when}.
_LAST = {}

#: Past this many destinations the stale ones are dropped. The site offers
#: three (`discord`, `support`, `close`) so this is never reached by the
#: addresses we know about; it is here so a page that varies its query cannot
#: grow this dictionary for the life of the client.
_CROWDED = 32


def open_link(url, now=None):
    """Open `url` outside the game, unless it was just asked for. True if it opened.

    `now` is for the checks. Left out, it is the clock.
    """
    if not url:
        return False
    when = _CLOCK() if now is None else now
    key = _without_token(url)
    last = _LAST.get(key)
    if len(_LAST) >= _CROWDED:
        _prune(when)
    if last is not None and 0.0 <= when - last < QUIET:
        # Written down even though nothing opened: a caller in a loop has to
        # keep talking itself out of its turn, or every tenth second earns a
        # tab for as long as the loop runs.
        _LAST[key] = when
        _logger.warning('linking: %s was asked for %.1fs ago, so it is not '
                        'opened again yet', key, when - last)
        return False
    try:
        import BigWorld
        BigWorld.wg_openWebBrowser(url)
    except Exception:
        # Deliberately NOT written down. No tab exists, so the next click is
        # not a duplicate of anything and must not be made to wait.
        _logger.exception('linking: %s could not be opened outside the game', key)
        return False
    _LAST[key] = when
    _logger.info('linking: opening a link outside the game')
    return True


def open_destination(where):
    """Open one of the site's own destinations: `discord`, `support`.

    The address is built here rather than by the caller so that the page's
    buttons and the filter standing in front of the browser's own links ask
    for the very same one, which is what makes them one event to count.
    """
    try:
        from unicum.core import config
        from unicum.core.game_link.addresses import OUT_PATH
        return open_link('%s%s?to=%s' % (config.API_BASE.rstrip('/'),
                                         OUT_PATH, where))
    except Exception:
        _logger.exception('linking: %s could not be made into an address', where)
        return False


def _prune(when):
    """Drop the destinations that have gone quiet anyway."""
    for key in [key for key, last in _LAST.items() if when - last >= QUIET]:
        del _LAST[key]


def forget():
    """Let every destination open again. For the checks, and a teardown."""
    _LAST.clear()
