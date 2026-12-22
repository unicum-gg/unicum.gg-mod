# -*- coding: utf-8 -*-
"""Keep the Wargaming sign-in token out of game.log, on every path.

The in-game link signs the browser in with Wargaming's own `signin/token`
endpoint, which reads the token from the URL query -- their API, GET, not
ours to change. So the token is in a URL, and the client's browser writes
URLs to game.log. `blank_first` keeps it off the happy path (the window opens
on about:blank and is navigated, and `navigate` logs at DEBUG, normally off).
Wargaming's review found the paths it does not cover:

  - `WebBrowser.onResourceLoadError` logs the failed URL at WARNING, which is
    always written: a sign-in navigation that fails -- network, HTTP, the
    whitelist -- puts the token in the journal.
  - `WebBrowser.navigate` logs at DEBUG, so a player who turned debug logging
    on has it there too.

Both are Python `logging`, on `getLogger('WebBrowser')`, not native: the
whitelist is C++ and cannot be touched from a mod, but this can. A filter on
that logger rewrites every record before any handler writes it, so the token
cannot reach game.log on any path -- the error WARNING, the DEBUG, or one a
later client adds -- for as long as the record passes through this logger.

This is a GUARANTEE on top of `blank_first`, not a replacement: the window
still opens blank so the controller's own lines carry about:blank, and this
catches the two the browser logs itself.
"""
from __future__ import absolute_import

import logging
import re

_logger = logging.getLogger('unicum.core.game_link.redact')

#: The client's browser logger -- the one that writes the navigated URL. Its
#: name is the module's `__name__`, which is `WebBrowser`.
_BROWSER_LOGGER = 'WebBrowser'

#: `token=<value>`, the value up to the next separator, in any message. It
#: catches `access_token=` as well, since `token=` is its tail. The value is
#: the secret; the account id and the rest of the URL are not, and are left
#: readable so a failure is still diagnosable.
_TOKEN = re.compile(r'(token=)[^&\s"\']+', re.IGNORECASE)
_REDACTED = r'\1<redacted>'


class _Scrub(logging.Filter):
    """Rewrites a record in place, never drops it: a log line still appears,
    with the token gone. Returning True always keeps the line."""

    def filter(self, record):
        try:
            message = record.getMessage()
        except Exception:
            # A record whose own formatting raises is not ours to judge, and
            # raising here would lose the line and report nothing useful.
            return True
        if 'token=' in message.lower() and _TOKEN.search(message):
            # The whole message, already formatted, with the token gone and
            # the arguments spent so nothing re-expands them.
            record.msg = _TOKEN.sub(_REDACTED, message)
            record.args = ()
        return True


def install(session):
    """Put the scrubber on the browser logger; take it off when the mod stops.

    Removed on close so a reload does not stack a second filter on a logger
    that outlives the mod (it is the client's, global, and kept across a
    reload of ours).
    """
    logger = logging.getLogger(_BROWSER_LOGGER)
    scrub = _Scrub()
    logger.addFilter(scrub)
    _logger.info('the sign-in token is kept out of %s log records', _BROWSER_LOGGER)
    try:
        session.on_close(lambda: logger.removeFilter(scrub))
    except Exception:
        _logger.debug('the token filter will not be taken off on stop', exc_info=True)
    return scrub
