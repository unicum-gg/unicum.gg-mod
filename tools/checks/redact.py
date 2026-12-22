# -*- coding: utf-8 -*-
"""The sign-in token never reaches a browser log line, on any path.

Wargaming's review held the link because the token can be written to
game.log: the client's browser logs the navigated URL on a load error
(WARNING, always written) and on `navigate` (DEBUG, if the player turned it
on). `core/game_link/redact` filters the client's `WebBrowser` logger so the
token is gone before any handler writes it.

Driven here against that very logger: a token URL is logged both ways, and
what a handler downstream of the filter would write is read back. The line
still appears -- a scrubbed log is still a log -- with the token replaced,
and a line that never held a token is untouched. Then the mod stops and the
guarantee goes with it, because the logger is the client's and outlives ours.
"""
from __future__ import absolute_import

import logging

from checks.common import check


class _Session(object):
    """Only the one call `redact.install` makes of a session."""

    def __init__(self):
        self.closers = []

    def on_close(self, func):
        self.closers.append(func)


class _Capture(logging.Handler):
    """What a handler downstream of the filter would be handed to write."""

    def __init__(self):
        logging.Handler.__init__(self)
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


def check_link_token_never_logged():
    from unicum.core.game_link import redact

    token = 'abcDEF0123456789sixthsense'
    url = ('https://eu.wargaming.net/id/signin/token/'
           '?account_id=1&token=%s&next=x' % token)

    logger = logging.getLogger('WebBrowser')
    # Isolated from any filter already standing: the suite starts the whole
    # mod before this runs, so the core's own `redact.install` has put a
    # filter here that stays for the run (as it stays for a client session).
    # Set aside so the negative at the end -- the token DOES appear with no
    # filter -- is tested against an empty logger, not that one.
    held = logger.filters[:]
    del logger.filters[:]
    handler = _Capture()
    logger.addHandler(handler)
    level = logger.level
    logger.setLevel(logging.DEBUG)
    session = _Session()
    try:
        scrub = redact.install(session)
        check('the filter is on the browser logger', scrub in logger.filters)

        # The two lines the client writes, verbatim in shape (the error one
        # is `onResourceLoadError`, the DEBUG one is `navigate`).
        logger.warning('failed %s %s (status %d (%s)\terror %d)',
                       'GET', url, 500, 'err', -3)
        logger.debug('navigate %s', url)
        logger.info('CTRL: Creating a browser: 4 - about:blank')

        check('the token is in none of the browser log lines',
              all(token not in line for line in handler.lines))
        # Each line on its own: a filter that DROPPED the always-written
        # WARNING would still pass an `any(...)` over both, since the DEBUG
        # line carries the same redaction. The point is that neither line is
        # lost -- a scrubbed log is still a log -- so both are required.
        check('the WARNING error line is still written, with the token redacted',
              any(line.startswith('failed GET ') and 'token=<redacted>' in line
                  and token not in line for line in handler.lines))
        check('the DEBUG navigate line is still written, with the token redacted',
              any(line.startswith('navigate ') and 'token=<redacted>' in line
                  and token not in line for line in handler.lines))
        check('a line that never held a token is left word for word',
              'CTRL: Creating a browser: 4 - about:blank' in handler.lines)

        for close in session.closers:
            close()
        check('the filter comes off when the mod stops', scrub not in logger.filters)
        handler.lines = []
        logger.warning('failed GET %s', url)
        check('and without it the client would write the token, which is why '
              'the filter has to be there', any(token in line for line in handler.lines))
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
        del logger.filters[:]
        logger.filters.extend(held)
