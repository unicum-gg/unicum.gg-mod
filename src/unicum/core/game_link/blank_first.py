# -*- coding: utf-8 -*-
"""Open the window blank, then navigate: the client logs only what it opens.

THE RULE THIS MODULE IS. An address that carries a credential is never handed
to `BrowserController.load()`. The window is opened on a blank page, which is
what the client writes into game.log, and the real address is reached with
`WebBrowser.navigate()`, which the client does not log at all.

Measured on a real client, 2026-12-12, reading one player's game.log:

- `load()` puts its address in the journal SIX times: `WebBrowser` INIT,
  CREATE, READY and DESTROYED, and `BrowserController` "Creating a browser"
  and "Showing a browser". All at INFO.
- `navigate()` logs at DEBUG, and DEBUG from `WebBrowser` is not in the file:
  424 INFO lines, 122 WARNING, 2 ERROR, 0 DEBUG, and not one `navigate` line.
- Nothing logs where the browser GOES. Across a whole linking trip, neither
  Wargaming's OpenID nor our own callback appears anywhere in the journal,
  and both were visited. "CTRL: Ready to show" carries an empty URL.

That is why this works, and `dev/in-game-browser.md` keeps the measurements.

Wargaming's review refused the release on 2026-12-11 for exactly the line
this removes: "the in-game account link puts a Wargaming sign-in token into a
URL that the game logs in full." The token still goes to wargaming.net and to
nowhere else, as it always did -- no server of ours ever sees it -- and now no
file of the player's does either.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.game_link.blank_first')

#: What the window is opened on, and so the only address the client logs.
#:
#: `about:blank` rather than some harmless page of Wargaming's, for two
#: reasons. It cannot redirect, so it cannot start a chain of its own and
#: race the navigation below; and it is not an http address, so the client's
#: domain whitelist has nothing to refuse. A real page would also flash in
#: front of the player for the 60-odd milliseconds the client takes between
#: CREATE and READY.
BLANK = 'about:blank'

def send(controller, browser_id, url):
    """`go`, for a caller that holds the controller and an id rather than a browser."""
    if controller is None:
        return False
    try:
        browser = controller.getBrowser(browser_id)
    except Exception:
        _logger.exception('linking: the browser would not be handed over')
        return False
    return go(browser, url)

def go(browser, url):
    """Send `browser` to `url` without the client writing `url` anywhere.

    True when the browser was sent, False when the caller should fall back to
    the player's own browser: a window left sitting on a blank page is a dead
    end, and a dead end in the garage is worse than a trip outside.
    """
    if browser is None:
        return False
    opened_on = getattr(browser, 'initializationUrl', BLANK)
    try:
        browser.navigate(url)
    except Exception:
        _logger.exception('linking: the browser would not take the address')
        return False
    return _keep_the_journal_clean(browser, opened_on)

def _keep_the_journal_clean(browser, opened_on):
    """Put the opened-on address back, because `navigate` overwrote it.

    `navigate` assigns its argument to the attribute behind
    `initializationUrl`, and that attribute is what the client reads for its
    DESTROYED line -- so the address would reach the journal when the window
    closes, having stayed out of it everywhere else. Writing it back is both
    what keeps the credential out and what makes the name honest again: the
    window really was initialised on the blank page.

    A client that renames the attribute makes this fail, and failing here has
    to mean falling back rather than carrying on: the alternative is a
    credential in the journal that nothing would tell us about. So the write
    is read back, and a mismatch is a False.
    """
    try:
        browser._WebBrowser__baseUrl = opened_on
    except Exception:
        _logger.exception('linking: could not keep the address out of the journal')
        return False
    if getattr(browser, 'initializationUrl', None) != opened_on:
        _logger.error('linking: the address stayed on the browser, so the client '
                      'would log it; using the player\'s own browser instead')
        return False
    return True
