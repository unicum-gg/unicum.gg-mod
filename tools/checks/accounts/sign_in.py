# -*- coding: utf-8 -*-
"""The client never writes a Wargaming sign-in token into game.log."""
from __future__ import absolute_import

import os

from checks.common import REPO, check


def check_no_sign_in_token_is_ever_opened():
    """The client never writes a Wargaming sign-in token into game.log.

    Wargaming refused the release on 2026-12-11: "the in-game account link
    puts a Wargaming sign-in token into a URL that the game logs in full."
    Measured on a real client: 308 such lines in one player's journal.

    The defect was the logging, and what fixes it is WHICH client call the
    address is given to. `BrowserController.load()` writes its address into
    the journal six times (INIT, CREATE, READY, DESTROYED, and the
    controller's "Creating"/"Showing"); `WebBrowser.navigate()` writes
    nothing, and nothing anywhere records where the browser then goes.
    Measured 2026-12-12: 424 INFO lines from `WebBrowser`, no DEBUG at all,
    not one navigation, and neither Wargaming's OpenID nor our own callback
    in the file although both were visited.

    So the window is opened blank and navigated. This walks that rule with a
    browser that behaves as the client's does, including the part that bites:
    `navigate` assigns its argument over the attribute the DESTROYED line
    reads, so it has to be put back or the token arrives in the journal at
    the end having stayed out of it all the way through.

    And a failure here must not strand the player. Every way this can fail
    returns False, which is the caller's signal to use the player's own
    browser instead of leaving a window sitting on a blank page.
    """
    from unicum.core.game_link import blank_first, in_game

    TOKEN = 'WGTOKEN'
    address = ('https://eu.wargaming.net/id/signin/token/?account_id=1&token=%s'
               '&continue_on_failure=1&next=https%%3A%%2F%%2Fexample.invalid'
               % TOKEN)

    class Event(object):
        """The client's `Event`, which is what `onReady` is."""

        def __init__(self):
            self._handlers = []

        def __iadd__(self, handler):
            self._handlers.append(handler)
            return self

        def __isub__(self, handler):
            if handler in self._handlers:
                self._handlers.remove(handler)
            return self

        def __call__(self, *args):
            for handler in list(self._handlers):
                handler(*args)

    class Browser(object):
        """A `WebBrowser` as far as this rule is concerned.

        It reproduces the two behaviours that decide whether the rule works,
        both read off the client's own source:

        `navigate` overwrites the attribute behind `initializationUrl`, which
        is what the DESTROYED line reads, so something has to put it back;
        and `ready` calls `loadURL(initializationUrl)` ITSELF, after the
        callback that hands the browser over, so a navigation made before
        that is simply undone. The first version of `blank_first` navigated
        straight away and the window stayed blank in a real client. This
        fake is what would have caught it.
        """

        def __init__(self):
            self._WebBrowser__baseUrl = blank_first.BLANK
            self.showing = blank_first.BLANK
            self.isReady = False
            self.onReady = Event()

        initializationUrl = property(lambda self: self._WebBrowser__baseUrl)

        def navigate(self, url):
            self._WebBrowser__baseUrl = url
            self.showing = url

        def ready(self, success=True):
            """What the client does once the browser exists."""
            self.isReady = True
            self.showing = self._WebBrowser__baseUrl
            self.onReady(self.showing, success)

    # The real order: the browser is handed over, THEN the client readies it.
    browser = Browser()
    check('a browser that is not ready yet is taken on, not refused',
          blank_first.go(browser, address) is True)
    check('and nothing is navigated before the client has readied it',
          browser.showing == blank_first.BLANK)
    browser.ready()
    check('once ready, the browser is showing the address with the token',
          browser.showing == address)
    check('and the address the DESTROYED line reads holds no token',
          browser.initializationUrl == blank_first.BLANK
          and TOKEN not in browser.initializationUrl)

    # A browser already ready when we get it is navigated on the spot.
    browser = Browser()
    browser.isReady = True
    check('a browser already ready is sent straight away',
          blank_first.go(browser, address) and browser.showing == address)
    check('with the same address left behind for the journal',
          browser.initializationUrl == blank_first.BLANK)

    # A browser that failed to be made is the way out, not a retry.
    browser, went_out = Browser(), []
    check('a browser that is not ready is taken on',
          blank_first.go(browser, address, lambda: went_out.append(True)) is True)
    browser.ready(success=False)
    check('and a failed creation falls back instead of navigating',
          went_out == [True] and browser.showing == blank_first.BLANK)

    check('the page the window is opened on is blank, so there is nothing to log',
          'wargaming' not in blank_first.BLANK and '?' not in blank_first.BLANK)

    class Renamed(object):
        """A client that renamed the attribute, so the write cannot take."""

        initializationUrl = blank_first.BLANK

        def __init__(self):
            self.went_to = None

        def navigate(self, url):
            self.went_to = url

        @property
        def _WebBrowser__baseUrl(self):
            return blank_first.BLANK

    stubborn = Renamed()
    check('a client that will not let the address be put back is a refusal',
          blank_first.go(stubborn, address) is False)
    check('and a browser the client would not hand over is a refusal too',
          blank_first.go(None, address) is False
          and blank_first.send(None, 1, address) is False)

    # The window itself: `load()` is handed the blank page and never the
    # address, and a refusal from above sends the player out rather than
    # leaving them in front of a blank window.
    # `in_game` is a package now (hosting + window); read all of it, so the
    # one place that calls `load` is covered wherever in the package it sits.
    in_game_dir = os.path.join(REPO, 'src/unicum/core/game_link/in_game')
    source = ''.join(open(os.path.join(in_game_dir, name)).read()
                     for name in sorted(os.listdir(in_game_dir)) if name.endswith('.py'))
    check('the window is opened on the blank page, not on the real address',
          'controller.load(url=blank_first.BLANK,' in source
          and 'controller.load(url=url' not in source)

    went_out = []
    window = in_game.Window(go_to=address, instead=lambda: went_out.append(True))
    window._go()
    check('with no client to navigate with, the player is sent to their browser',
          went_out == [True])

    held = blank_first.send
    try:
        blank_first.send = lambda controller, browser_id, url, failed=None: True
        went_out = []
        window = in_game.Window(go_to=address, instead=lambda: went_out.append(True))
        window._go()
        check('and when the navigation takes, they are left in the game',
              went_out == [])
    finally:
        blank_first.send = held

    # AND NOTHING OF OURS WRITES ONE EITHER. The client's journal is not the
    # only one: the mod logs into the same file, and a logger of ours put six
    # lines of this token into a real game.log on 2026-12-09. That logger has
    # gone, and what guards the next one is `_without_token`, which matched
    # `access_token` alone and let the plain `token` of Wargaming's sign-in
    # straight through.
    from unicum.core.game_link.addresses import _without_token

    shapes = {'as the first parameter': 'https://x/?token=%s' % TOKEN,
              'as a later one': 'https://x/?a=1&token=%s' % TOKEN,
              'spelled access_token': 'https://x/?a=1&access_token=%s' % TOKEN,
              'spelled with a prefix': 'https://x/?a=1&wgni_token=%s' % TOKEN,
              'in the real chain': address}
    for where, shape in sorted(shapes.items()):
        check('a log line of ours drops the token, %s' % where,
              TOKEN not in _without_token(shape))
    kept = _without_token(address)
    check('and keeps everything in it that is not a credential',
          'account_id=1' in kept and 'continue_on_failure=1' in kept)
