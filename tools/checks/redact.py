# -*- coding: utf-8 -*-
"""No credential of a player's reaches game.log, from any logger of ours.

Wargaming's review held the link because the sign-in token can be written to
game.log: the client's browser logs the navigated URL on a load error
(WARNING, always written) and on `navigate` (DEBUG). `logsafe` is the pure
scrubbing, `game_link/redact` files it onto the client's browser logger and
onto the root handlers every record of ours passes through, and
`runtime/session.fetch` runs the one URL of ours it logs through it too.

Three things pinned here: the scrubbing itself, on text and on a URL (where
the link secret's hash goes as well); the filter rewriting a real record
rather than dropping it; and the wiring putting the filter on the browser
logger and the root handlers, and taking it off again.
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


def check_logsafe_scrubs_every_credential():
    from unicum.core.runtime import logsafe

    token = 'abcDEF0123456789sixthsense'
    url = ('https://eu.wargaming.net/id/signin/token/'
           '?account_id=1&token=%s&next=x' % token)
    # The sign-in token, in free text and in a URL.
    check('a token in text is redacted',
          logsafe.scrub_text('navigate ' + url)
          == 'navigate https://eu.wargaming.net/id/signin/token/'
             '?account_id=1&token=<redacted>&next=x')
    check('an access_token is redacted too',
          'secret' not in logsafe.scrub_text('access_token=secret&x=1')
          and logsafe.scrub_text('access_token=secret&x=1') == 'access_token=<redacted>&x=1')
    # The forms a bare `token=value` match would miss: quoted, and serialised
    # as JSON (a secret that rode in a body rather than a query).
    check('a quoted token value is redacted, quotes kept',
          logsafe.scrub_text('token="%s"' % token) == 'token="<redacted>"'
          and logsafe.scrub_text("token='%s'" % token) == "token='<redacted>'")
    check('a token serialised as JSON is redacted',
          token not in logsafe.scrub_text('{"access_token": "%s", "x": 1}' % token)
          and token not in logsafe.scrub_text('{"token":"%s"}' % token))
    check('a line with no token is left exactly as it was',
          logsafe.scrub_text('CTRL: Creating a browser: 4 - about:blank')
          == 'CTRL: Creating a browser: 4 - about:blank')
    # The hash of the link secret, which only a URL we log carries.
    ourl = 'https://unicum.gg/api/game/sign-in?region=eu&hash=deadbeefcafe&account=1'
    check('the link secret hash is redacted from a URL',
          logsafe.scrub_url(ourl)
          == 'https://unicum.gg/api/game/sign-in?region=eu&hash=<redacted>&account=1')
    check('but a plain "hash" in free text is left alone (it is as often a file digest)',
          logsafe.scrub_text('map hash=deadbeefcafe loaded') == 'map hash=deadbeefcafe loaded')


def check_the_filter_rewrites_a_record():
    from unicum.core.game_link import redact

    token = 'PROBETOKEN0123456789deadbeef'
    scrub = redact._Scrub()
    # A record shaped like `onResourceLoadError`: the url rides in the args.
    record = logging.LogRecord('WebBrowser', logging.WARNING, 'f.py', 1,
                               'failed %s %s (status %d)', ('GET',
                               'https://eu.wargaming.net/id/signin/token/?token=%s' % token, 500),
                               None)
    kept = scrub.filter(record)
    check('the filter keeps the line', kept is True)
    check('and the token is gone from what it would write',
          token not in record.getMessage() and 'token=<redacted>' in record.getMessage())
    # A line with no credential is untouched, args and all.
    plain = logging.LogRecord('WebBrowser', logging.INFO, 'f.py', 1,
                              'CTRL: Creating a browser: %d - %s', (4, 'about:blank'), None)
    scrub.filter(plain)
    check('a line with no token keeps its message',
          plain.getMessage() == 'CTRL: Creating a browser: 4 - about:blank')


def check_the_filter_is_wired_and_removed():
    from unicum.core.game_link import redact

    browser = logging.getLogger('WebBrowser')
    root = logging.getLogger()
    # A handler of our own on the root, so there is one to wire even if the
    # suite configured none, and so this check leaves the real ones alone.
    handler = logging.NullHandler()
    root.addHandler(handler)
    session = _Session()
    try:
        scrub = redact.install(session)
        check('the scrubber is on the browser logger', scrub in browser.filters)
        check('and on the root handlers, ours included', scrub in handler.filters)
        for close in session.closers:
            close()
        check('both come off when the mod stops',
              scrub not in browser.filters and scrub not in handler.filters)
    finally:
        root.removeHandler(handler)
