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
that logger rewrites every record before any handler writes it.

TWO FILTERS, BECAUSE A TOKEN COULD COME FROM A LOGGER WE DO NOT FORESEE

The browser logger is where Wargaming's review saw it. But a token could
reach the journal from another logger of ours -- a stray exception carrying a
URL, a line added later -- so the same scrubber is also put on the root
logger's HANDLERS, which every record passes through on its way out whatever
logger made it. The browser-logger filter stays as the named, tested
guarantee for the exact line the review flagged; the handler filter is the
net under everything else. Both redact and neither drops a line: a scrubbed
log is still a log.

This is a guarantee on top of `blank_first`, not a replacement: the window
still opens blank so the controller's own lines carry about:blank.
"""
from __future__ import absolute_import

import logging

from unicum.core.runtime import logsafe

_logger = logging.getLogger('unicum.core.game_link.redact')

#: The client's browser logger -- the one that writes the navigated URL. Its
#: name is the module's `__name__`, which is `WebBrowser`.
_BROWSER_LOGGER = 'WebBrowser'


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
        scrubbed = logsafe.scrub_text(message)
        if scrubbed != message:
            # The whole message, already formatted, with the token gone and
            # the arguments spent so nothing re-expands them.
            record.msg = scrubbed
            record.args = ()
        return True


def install(session):
    """Scrub the token from the browser logger and from every root handler.

    Taken off on close so a reload does not stack a second filter on loggers
    and handlers that outlive the mod (they are the client's, global, and
    kept across a reload of ours).
    """
    scrub = _Scrub()
    targets = [logging.getLogger(_BROWSER_LOGGER)]
    # Every handler the root logger writes through: a record from any logger
    # of ours reaches one of these on its way to game.log.
    targets.extend(logging.getLogger().handlers)
    for target in targets:
        target.addFilter(scrub)
    _logger.info('the sign-in token is kept out of the browser logger and '
                 '%d root handler(s)', len(targets) - 1)

    def forget():
        for target in targets:
            try:
                target.removeFilter(scrub)
            except Exception:
                pass

    try:
        session.on_close(forget)
    except Exception:
        _logger.debug('the token filter will not be taken off on stop', exc_info=True)
    return scrub
