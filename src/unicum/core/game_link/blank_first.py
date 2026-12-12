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

Confirmed in the client the same evening: with this module in place, a link
attempt put `about:blank` in all six lines and left no `signin/token` line
anywhere. `dev/in-game-browser.md` keeps the measurements.

WHY IT WAITS FOR `onReady`

The first version of this navigated as soon as the browser existed, and the
window stayed blank. `WebBrowser.ready()` calls `loadURL(initializationUrl)`
ITSELF, and it runs AFTER the callback that hands us the browser: measured
16ms after, CREATE at 18:28:06.269 and READY at .285. So the navigation was
made and then overwritten by the blank page, every time.

Waiting for `onReady` also means the blank page is what the client loads and
sees, which is the point: by the time anything of ours moves, the six lines
are already written and they are all `about:blank`.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.game_link.blank_first')

#: What the window is opened on, and so the only address the client logs.
#:
#: `about:blank` rather than some harmless page of Wargaming's, for two
#: reasons. It cannot redirect, so it cannot start a chain of its own and
#: race the navigation below; and it is not an http address, so the client's
#: domain whitelist has nothing to refuse. Confirmed: the client makes a
#: browser on it and reports `READY success: True`.
BLANK = 'about:blank'

def send(controller, browser_id, url, failed=None):
    """`go`, for a caller that holds the controller and an id rather than a browser."""
    if controller is None:
        return False
    try:
        browser = controller.getBrowser(browser_id)
    except Exception:
        _logger.exception('linking: the browser would not be handed over')
        return False
    return go(browser, url, failed)

def go(browser, url, failed=None):
    """Send `browser` to `url` without the client writing `url` anywhere.

    True when the browser was sent or is going to be once it is ready, False
    when the caller should fall back to the player's own browser: a window
    left sitting on a blank page is a dead end, and a dead end in the garage
    is worse than a trip outside.

    `failed` is for the waiting case, where the answer is not known yet and
    True has already been returned. It is called with nothing if the deferred
    navigation then cannot be made.
    """
    if browser is None:
        return False
    if getattr(browser, 'isReady', False):
        return _navigate(browser, url)
    return _once_ready(browser, url, failed)

def _once_ready(browser, url, failed):
    """Navigate on `onReady`, because the client loads the blank page there.

    See the module docstring: navigating before that is undone by the client
    itself. `onReady` carries (url, success), and a browser that failed to be
    made is not one to navigate -- that is the caller's way out, not a retry.
    """
    state = {'armed': True}

    def ready(_url=None, success=True, *rest):
        if not state['armed']:
            return
        state['armed'] = False
        try:
            browser.onReady -= ready
        except Exception:
            # Nothing to do about it, and leaving it attached is harmless now
            # that the flag is down.
            _logger.debug('linking: the ready event would not let go')
        if success and _navigate(browser, url):
            return
        _logger.warning('linking: the browser was not ready to be sent on')
        if failed is not None:
            failed()

    try:
        browser.onReady += ready
    except Exception:
        _logger.exception('linking: the browser would not say when it is ready')
        return False
    return True

def _navigate(browser, url):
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
                      "would log it; using the player's own browser instead")
        return False
    _logger.info('linking: the window was sent on, and the journal holds only %s',
                 opened_on)
    return True
