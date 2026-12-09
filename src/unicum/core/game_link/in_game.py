# -*- coding: utf-8 -*-
"""The linking page in the game's own browser, so the player never leaves.

Until now linking opened the player's SYSTEM browser
(`BigWorld.wg_openWebBrowser`). It works, but it throws the player out of the
game to another window, which is the single thing that stops people doing it,
and the mod's whole exchange rests on them doing it.

The client has its own browser and it will not open unicum.gg. It enforces a
domain whitelist in its native CEF layer, set once per process before any view
exists, so there is nothing to copy around and nothing in Python to extend.
Measured on a live client on 2026-12-08, from `[WL] Set CEF whitelist:` in
game.log: nine entries, every one Wargaming's own (*.wargaming.net,
*.worldoftanks.eu/com/asia, *.wgcdn.co, *.wotgame.cn, *.worldoftank.cn,
*.wggames.cn, *.360.cn). The list Wargaming serves at
wgcg-<region>.wargaming.net/whitelist, which the client re-reads every five
minutes, is served EMPTY, so those nine are the `defaultWhitelist` out of
server settings.

What makes this work anyway, also measured the same day: the whitelist is
applied to the URL handed to `load()`, and NOT to where that page then
redirects. So the mod hands it a Wargaming URL and lets Wargaming send the
browser on to unicum.gg.

  load()  https://<region>.wargaming.net/id/signin/token/?account_id=..&token=..
          &continue_on_failure=1&next=<our linking page>

That is Wargaming's own pattern, not a trick found here: it is exactly what
the client's gui_settings.xml does to open the premium shop already signed in
(`paymentURL`, with its $DB_ID and $WGNI_TOKEN macros). The web token goes
from the game to wargaming.net and to nobody else, `continue_on_failure=1`
means a refused token just shows the normal sign-in page rather than a dead
end, and the player lands on our page already signed in, with at most one
confirmation screen to click.

Nothing here touches the whitelist, and nothing here needs it to change.
"""
from __future__ import absolute_import

import logging

from unicum.core.game_link import no_exit

_logger = logging.getLogger('unicum.core.game_link.in_game')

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

#: What the window is called before the page names itself. The client replaces
#: it with the page's own <title> as soon as there is one.
TITLE = 'unicum.gg'

#: Every link on the page the player lands on points here, and nowhere else.
#: The destinations are the site's business: this only has to recognise that
#: the player clicked something, and send the same address to a browser that
#: can open it.
OUT_PATH = '/connect/out'

#: Where the link ends up when it did not work. Wargaming sends the browser
#: to the site's game callback (`proof.game_link_url`); refused, that callback
#: redirects here with a state saying which way it failed.
DONE_PATH = '/connect/done'

#: The one of those states the mod has a screen for: Wargaming did not finish
#: the sign-in, so nothing was sent and nothing changed. The others
#: (`wrong-account`, `taken`) are left to the site, which explains each one
#: properly and which the mod would only be able to answer vaguely.


#: The endings the mod has a screen for. `linked` is deliberately NOT one of
#: them: a success is not taken from an address, it is taken from the site
#: answering that the account is really linked, which the polling does within
#: a tick of landing here.
#:
#: `twitch` is not one either, and cannot be: a link that chains to Twitch
#: never opens the game's browser at all (`attempt.start`), because twitch.tv
#: is not an address this browser will load.
REFUSALS = ('error', 'wrong-account', 'taken')


def _refusal(url):
    """Which refusal this address carries, or None.

    Written as "which refusal is it" rather than "did it succeed", and that
    is the whole of it. The first attempt asked for a token and a status
    that said ok, and treated everything else as a refusal -- which caught a
    REAL sign-in on its way through and left the player pressing CONFIRM to
    no effect. The one thing this must never do is stand in front of a link
    that worked, so anything it does not recognise goes to the site.
    """
    for state in REFUSALS:
        if 'state=' + state in url:
            return state
    return None


def _named(url):
    """The nickname the site put in the address, bounded, or ''.

    Only `wrong-account` carries one, and it is Wargaming's answer for
    somebody else: shown so the player can see WHICH account answered.
    """
    import re
    found = re.search(r'[?&]name=([^&#]{1,32})(?:&|$)', url)
    if not found:
        return ''
    try:
        from urllib import unquote
        name = unquote(found.group(1))
    except Exception:
        name = found.group(1)
    return name if re.match(r'^[\w\-. ]{1,32}$', name) else ''


def _without_token(url):
    """The address with the token taken out, for the log.

    `access_token` is a credential. It belongs in the client's browser and in
    nothing we write to a file that players post in support threads.
    """
    out = []
    for part in url.split('&'):
        if part.split('=', 1)[0].endswith('access_token'):
            out.append(part.split('=', 1)[0] + '=<token>')
        else:
            out.append(part)
    return '&'.join(out)


#: The one of them that is not a link out but a door. The page ends on
#: "Back to the garage", and a page cannot close a window the client owns,
#: so it asks for an address instead and this takes the window away. Handing
#: this one to a browser would open unicum.gg's home page on the player's
#: second screen for no reason at all.
CLOSE = OUT_PATH + '?to=close'


def _controller():
    """The client's browser controller, or None when there is no client."""
    try:
        from helpers import dependency
        from skeletons.gui.game_control import IBrowserController
    except ImportError:
        # Not in a client: the tests, and the tools.
        return None
    try:
        return dependency.instance(IBrowserController)
    except Exception:
        _logger.exception('the browser controller would not answer')
        return None


def available():
    """Whether the game can show a browser window right now."""
    return _controller() is not None


#: Who draws the browser, when it is not the client.
#:
#: A list, holding at most one callable, for the reason every other shared
#: handle in this package is one: the hot reload empties a dead module's
#: globals, so a name bound at import time points at the old load for good.
#:
#: It is module state rather than an argument because the caller that knows
#: about the host (the entry window) and the caller that opens the browser
#: (`attempt`) are three calls apart, and threading a drawing surface through
#: `link.connect` and `Attempt.start` would put it in the signature of every
#: one of them for the sake of the one that uses it.
_HOST = []


def host(draw, box=None, failed=None):
    """Say who draws the browser from here, or None for the client's window.

    `draw` is called with the browser's id once the client has made it. The
    client then draws NOTHING: no window, no caption, no close cross. What
    the player sees is whatever the host puts that id into, which is the
    whole point -- the screen they read before this one and the page they
    read on it are then the same surface rather than two.

    `box` is the host's own (width, height) in SCREEN pixels, and it has to
    be: the page is laid out at the size the client renders it, the host asks
    for a texture of exactly that size, and a measurement taken twice is a
    measurement that will disagree with itself.
    """
    del _HOST[:]
    if draw is not None:
        _HOST.append((draw, box, failed))


class Window(object):
    """One in-game browser window, and the only thing worth doing to it.

    `close` is safe to call at any point, including before the window has
    finished opening and more than once: linking ends in several ways (linked,
    gave up, the player clicked again) and every one of them closes.
    """

    def __init__(self, arrived=None, home=None, drawn_by=None, failed=None):
        self._id = None
        self._closed = False
        self._arrived = arrived
        self._home = home
        self._watched = None
        self._filter = None
        self._drawn_by = drawn_by
        self._failed = failed

    def _opened(self, browser_id):
        self._id = browser_id
        if self._closed:
            # Closed while it was still opening: honour that now.
            self.close()
            return
        if self._drawn_by is None:
            no_exit.opening(False)
            _logger.info('linking: the window is open (browser %r)', browser_id)
        else:
            _logger.info('linking: browser %r, drawn in our own window', browser_id)
            try:
                self._drawn_by(browser_id)
            except Exception:
                _logger.exception('linking: the browser could not be handed to its host')
        self._watch()
        self._catch_links()

    def _watch(self):
        """Tell the caller when the browser comes back to our own domain.

        The trip runs entirely on Wargaming's domains and ends with them
        redirecting here, so landing on ours is the signal that the player is
        through. `onLoadEnd` carries the whole URL, measured on 2026-12-08,
        including the query, and it fires for a page the whitelist refuses as
        readily as for one it allows.

        It says the browser came BACK, not that the link worked, and those
        are different: our page redirects on failure too. So this only brings
        the next check forward; what closes the window is the site agreeing
        that the account is linked.
        """
        if self._arrived is None or self._home is None:
            return
        controller = _controller()
        if controller is None:
            return
        try:
            browser = controller.getBrowser(self._id)
        except Exception:
            _logger.exception('linking: the browser would not be handed over')
            return
        if browser is None:
            return

        def ended(url, is_loaded=None, http_code=None):
            try:
                if isinstance(url, basestring) and url.startswith(self._home):
                    _logger.info('linking: the browser is back on unicum.gg')
                    # From here the page has a door of its own, so the window
                    # may stop answering to anything else.
                    no_exit.seal(self._id)
                    self._arrived()
            except Exception:
                _logger.exception('linking: the arrival could not be read')

        try:
            browser.onLoadEnd += ended
        except Exception:
            _logger.exception('linking: the browser would not be watched')
            return
        self._watched = (browser, ended)

    def close(self):
        self._closed = True
        no_exit.unseal()
        self._unwatch()
        self._release_links()
        if self._drawn_by is not None:
            # Tell the host its texture is about to be nothing. Without this
            # the page goes on painting a browser the client has destroyed.
            try:
                self._drawn_by(0)
            except Exception:
                _logger.exception('linking: the host would not let the browser go')
        if self._id is None:
            return
        browser_id, self._id = self._id, None
        controller = _controller()
        if controller is None:
            return
        try:
            controller.delBrowser(browser_id)
        except Exception:
            # A window the player closed themselves is already gone, and that
            # is the common case rather than a fault.
            _logger.debug('linking: the window was already gone')

    def _unwatch(self):
        """Let go of the browser's event before the browser goes.

        Not tidiness: the handler holds this window, the window holds the
        attempt, and an attempt that outlives its linking would answer for a
        later one.
        """
        watched, self._watched = self._watched, None
        if watched is None:
            return
        browser, ended = watched
        try:
            browser.onLoadEnd -= ended
        except Exception:
            _logger.debug('linking: the browser had already let go')

    def _catch_links(self):
        """Answer the page's links: open them outside, or close the window.

        The player has just been told where to find the Discord and how to
        support the project, and neither will open here: the game's browser
        takes Wargaming's domains, and of ours only the path Cloudflare was
        asked to let through. Clicking would land them on a refusal inside
        their own garage, which is a worse ending than no link at all.

        So the click opens their own browser, where they are signed in to
        Discord already, and the window they are reading stays put.

        This handler is in a set the client SHARES with its own browsers,
        the shop and the clan portal among them, and it is handed no browser
        id, so it cannot tell whose navigation it is looking at. That is why
        it answers to one address of ours and nothing else, and why it
        always returns a result rather than None.
        """
        if not self._home:
            return
        controller = _controller()
        if controller is None:
            return
        try:
            from gui.game_control.browser_filters import BrowserFilterResult
        except ImportError:
            return
        ours = self._home + OUT_PATH
        door = self._home + CLOSE
        ending = self._home + DONE_PATH

        def filter_link(url, tags):
            try:
                if not isinstance(url, basestring):
                    return BrowserFilterResult()
                # Ours only: the filter is offered every image and every
                # stylesheet of Wargaming's pages too, and a log of all of
                # them buries the four lines that say where the link went.
                if url.startswith(self._home) and '/_next/' not in url:
                    _logger.info('linking: the browser reached %s',
                                 _without_token(url))
                refusal = _refusal(url) if url.startswith(ending) else None
                if self._failed is not None and refusal is not None:
                    # Wargaming was cancelled, or would not finish. The site
                    # has a page that says so, and it is a good one, but it
                    # arrives wearing its own header under ours and the mod
                    # is the one that should be answering here: it asked the
                    # question. So the navigation is stopped and the window
                    # draws the ending itself, as it does for a success.
                    import BigWorld
                    _logger.info('linking: the link ended as %r', refusal)
                    name = _named(url)
                    BigWorld.callback(
                        0.0, lambda: self._failed(refusal, name))
                    return BrowserFilterResult(stopNavigation=True)
                if url.startswith(ours):
                    import BigWorld
                    if url.startswith(door):
                        _logger.info('linking: the page closed the window')
                        # Next tick, not here: this is the client asking
                        # whether a navigation may go ahead, and taking
                        # the window away inside its own answer is how a
                        # view gets destroyed mid-callback.
                        BigWorld.callback(0.0, self.close)
                    else:
                        _logger.info('linking: opening a link outside the game')
                        BigWorld.wg_openWebBrowser(url)
                    return BrowserFilterResult(stopNavigation=True)
            except Exception:
                _logger.exception('linking: the link could not be handed over')
            return BrowserFilterResult()

        try:
            controller.addFilterHandler(filter_link)
        except Exception:
            _logger.exception('linking: the links could not be caught')
            return
        self._filter = filter_link

    def _release_links(self):
        """Out of the shared set the moment this window is done with it."""
        handler, self._filter = self._filter, None
        if handler is None:
            return
        controller = _controller()
        if controller is None:
            return
        try:
            controller.removeFilterHandler(handler)
        except Exception:
            _logger.exception('linking: the link handler would not come out')


def open_window(url, title=TITLE, arrived=None, home=None):
    """Show `url` in the game. A `Window`, or None if it cannot.

    None means the caller should fall back to the player's own browser: there
    is no client, or it would not make a browser. It never means the page
    failed to load, which happens later and is the page's business.

    `arrived` is called, with nothing, the first time the browser lands on a
    URL under `home`. Both or neither.

    Where it is drawn is `host`'s to say. With a host the client makes the
    browser and no window (`useBrowserWindow=False`), and the host draws its
    texture; without one the client opens its own modal window, which is the
    fallback for a client whose Gameface side never came up.
    """
    controller = _controller()
    if controller is None:
        return None
    drawn_by, box, failed = _HOST[0] if _HOST else (None, None, None)
    window = Window(arrived=arrived, home=home, drawn_by=drawn_by, failed=failed)
    if drawn_by is None:
        no_exit.opening(True)
    try:
        # load() is @adisp_async: calling it runs nothing and returns a caller
        # that has to be invoked with its callback. Called plainly it fails
        # silently, which is the one mistake this signature invites.
        controller.load(url=url,
                        title=title,
                        showActionBtn=False,
                        # No Close button of its own. The link is not
                        # optional, and a window that offers a way out of it
                        # is the mod saying otherwise. What is left is the
                        # cross the client draws on every browser window,
                        # which this cannot reach, and the gate behind: a
                        # player who presses it is back in front of the same
                        # question with nothing else to do.
                        showCloseBtn=False,
                        isModal=True,
                        # With a host there is no window to put a frame on,
                        # and the two settings above stop meaning anything.
                        useBrowserWindow=drawn_by is None,
                        browserSize=box or size())(callback=window._opened)
    except Exception:
        no_exit.opening(False)
        _logger.exception('linking: the game would not open its browser')
        return None
    return window
