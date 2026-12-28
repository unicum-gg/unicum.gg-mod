# -*- coding: utf-8 -*-
"""What happens to the in-game browser when the linking is over.

Both checks here exist because of one player's game.log. Uriel-panik-id
linked their account on 2026-12-17 and every click in their garage afterwards
opened the Discord in their Windows browser: 190 tabs over the next twenty
minutes, until they uninstalled the mod.

Nothing had gone wrong with the link. The browser that had carried it was
still alive behind the last screen, invisible, still holding the mouse and
still holding its navigation filter in the set the client shares between all
of its browsers. So the garage's clicks reached it, landed on the
`/connect/done` page's own "Join the Discord" link, and the filter did what it
is for and handed each one to the player's browser.

Two things had to be true for that, and there is a check for each: a finished
link has to take its browser with it, and an address has to refuse to open
twice over.
"""
from __future__ import absolute_import

from checks.common import check


class _Link(object):
    """A `GameLink` as far as `Attempt` touches one when it finishes."""

    def __init__(self):
        self._session = None
        self.account = 1
        self.ended = 0

    def _ended(self):
        self.ended += 1


def check_a_finished_link_leaves_no_browser_behind():
    """The browser goes when the page that was drawing it stops.

    Which is two separate endings, because the bug needed only one of them to
    be missing: the link finishing (`attempt._finish`) and the window that
    drew it going away (`in_game.host`, which is what `entry_window.close`,
    a logout and a hot reload all come through).
    """
    from unicum.core.game_link import attempt as attempt_module
    from unicum.core.game_link import blank_first, in_game

    controller = in_game._controller()
    check('the checks have a browser controller to open a window with',
          controller is not None)
    filters, deleted = len(controller.filters), len(controller.deleted)
    drawn, order = [], []

    def draw(browser_id):
        drawn.append(browser_id)
        if not browser_id:
            order.append('browser let go')

    held = blank_first.send
    try:
        # The navigation itself is `blank_first`'s own check. Here it only
        # has to succeed, so the window is not torn down for failing to go
        # anywhere before the endings under test are reached.
        blank_first.send = lambda controller, browser_id, url, failed=None: True

        in_game.host(draw, (800, 600))
        window = in_game.open_window('https://unicum.gg/connect/go',
                                     home='https://unicum.gg',
                                     arrived=lambda: None)
        check('the window opens and hands the browser to our own page',
              window is not None and drawn == [1])
        check('and its navigation filter goes into the shared set',
              len(controller.filters) == filters + 1)
        check('the window knows our own page is drawing it', window.hosted())

        # ENDING ONE: the page that was drawing it stops. The entry window
        # only ever said `host(None)` here, and that left everything below
        # exactly as it is two lines above.
        in_game.host(None)
        check('a page that stops drawing the browser takes it with it',
              controller.deleted[deleted:] == [1])
        check('and its filter comes out of the shared set',
              len(controller.filters) == filters)

        # ENDING TWO: the link finishes while our own page is drawing it.
        del drawn[:]
        in_game.host(draw, (800, 600))
        window = in_game.open_window('https://unicum.gg/connect/go',
                                     home='https://unicum.gg',
                                     arrived=lambda: None)
        check('a second linking opens a second browser', drawn == [2])
        link = _Link()
        trip = attempt_module.Attempt(
            link, 'secret', lambda name, twitch: order.append('ending drawn'))
        trip._window = window
        trip._finish('Uriel', None)
        check('a finished link draws its ending BEFORE the browser goes',
              order == ['browser let go', 'ending drawn', 'browser let go'])
        check('the browser the client made for it is deleted',
              controller.deleted[deleted:] == [1, 2])
        check('its filter is out of the shared set too',
              len(controller.filters) == filters)
        check('and the attempt is left holding no window at all',
              trip._window is None and link.ended == 1)

        # AND THE ONE HOSTED LINKING THAT KEEPS ITS BROWSER: the one whose
        # ending our own page could not draw. The page underneath is still
        # the site's own `/connect/done`, still visible -- nothing cleared
        # the browser out of the model -- and the only thing a player whose
        # account IS linked has left to read. Taking it away would put them
        # back on the screen that offers to link it. Only an explicit False
        # counts: `insist._done` and the account card answer None.
        del drawn[:]
        in_game.host(draw, (800, 600))
        window = in_game.open_window('https://unicum.gg/connect/go',
                                     home='https://unicum.gg',
                                     arrived=lambda: None)
        trip = attempt_module.Attempt(_Link(), 'secret',
                                      lambda name, twitch: False)
        trip._window = window
        trip._finish('Uriel', None)
        check('a window that could not draw its ending keeps the browser',
              trip._window is window
              and controller.deleted[deleted:] == [1, 2])

        # AND THE ONE PATH THAT KEEPS ITS BROWSER. With no page of ours to
        # draw it, the client opens its own window on `/connect/done`, and
        # that page IS the ending: taking it away would leave the player
        # looking at the garage having read nothing.
        in_game.host(None)
        kept = in_game.Window(drawn_by=None, home='https://unicum.gg')
        trip = attempt_module.Attempt(_Link(), 'secret', None)
        trip._window = kept
        check("the client's own window is not ours to draw", not kept.hosted())
        trip._finish('Uriel', None)
        check('and a finished link leaves it standing, for the page on it',
              trip._window is kept)
    finally:
        blank_first.send = held
        in_game.host(None)


def check_the_finish_is_covered_before_the_site_s_own_page_shows():
    """The browser's trip home is covered, so /connect/done never shows raw.

    After CONFIRM the browser comes back through the site's own
    `/connect/done`, and the last screen cannot be drawn until the account has
    answered its name (`attempt._answered`). Left uncovered, that page -- its
    own header under ours, for the second the answer takes -- is what the
    player reads. So the window covers the web the first time the browser heads
    to OUR domain (`onLoadStart`), and for none of Wargaming's own pages before
    it: the whole trip out is on their domains, and only the way back is on
    ours (`in_game.Window._watch`).
    """
    from unicum.core.game_link import blank_first, in_game

    controller = in_game._controller()
    covers = []
    held = blank_first.send
    try:
        blank_first.send = lambda controller, browser_id, url, failed=None: True
        in_game.host(lambda browser_id: None, (800, 600),
                     returning=lambda: covers.append(1))
        window = in_game.open_window('https://unicum.gg/connect/go',
                                     home='https://unicum.gg',
                                     arrived=lambda: None)
        browser = controller.getBrowser(window._id)
        browser.onLoadStart('https://logout.wargaming.net/id/confirm/')
        check('a Wargaming page on the way in is not a finish to cover',
              covers == [])
        browser.onLoadStart('https://unicum.gg/connect/done?region=eu')
        check('the first load back to our own domain covers the finish',
              covers == [1])
        browser.onLoadStart('https://unicum.gg/eu/players/Someone')
        check('and the cover is laid once, not again on every load that follows',
              covers == [1])
    finally:
        blank_first.send = held
        in_game.host(None)


def check_a_link_out_cannot_be_opened_twice_over(bigworld):
    """One destination, one tab, however many times it is asked for.

    The floor under the lifecycle fix above. What it has to survive is not a
    player pressing a button twice: it is something that is not a player
    asking hundreds of times, which is what a browser nobody can see does
    with the clicks meant for the garage.
    """
    from unicum.core.game_link import outside

    discord = 'https://unicum.gg/connect/out?to=discord'
    support = 'https://unicum.gg/connect/out?to=support'

    outside.forget()
    del bigworld.opened[:]
    check('the first ask for a destination opens it',
          outside.open_link(discord, now=100.0) is True)
    check('and the same one in the same second does not',
          outside.open_link(discord, now=100.0) is False)
    check('so what used to be two tabs is one',
          bigworld.opened == [discord])
    check('another destination is not held back by it',
          outside.open_link(support, now=100.2) is True)
    check('and the first opens again once nobody has asked for a while',
          outside.open_link(discord, now=100.2 + outside.QUIET) is True)

    # The first click of the incident opened TWO tabs in the same
    # millisecond: one from the page's own button and one from the filter in
    # front of the browser underneath it. They only count as one event if
    # they ask for the very same address, so that is what this reads.
    outside.forget()
    del bigworld.opened[:]
    check("the page's own button opens its destination",
          outside.open_destination('discord') is True)
    check('and the filter under it asks for an address already counted',
          len(bigworld.opened) == 1
          and outside.open_link(bigworld.opened[0]) is False)

    # Not the wall clock. Windows steps `time.time` when it syncs, and a step
    # backwards makes the quiet interval read as negative, which lets the ask
    # through -- one more tab for the loop this guard is here to stop.
    import time as wall
    check('the quiet interval is not measured on the wall clock',
          outside._CLOCK is not wall.time)

    # A launch the client refuses opened nothing, so the next click is not a
    # duplicate of anything and must not be made to wait for it. The wait is
    # there to coalesce tabs; with no tab there is nothing to coalesce.
    outside.forget()
    del bigworld.opened[:]

    def refuse(url):
        raise RuntimeError('no browser on this machine')

    opener = bigworld.wg_openWebBrowser
    try:
        bigworld.wg_openWebBrowser = refuse
        check('an opening the client refuses answers no',
              outside.open_link(discord, now=200.0) is False)
    finally:
        bigworld.wg_openWebBrowser = opener
    check('and does not cost the player their next click',
          outside.open_link(discord, now=200.1) is True
          and bigworld.opened == [discord])

    # The incident itself. 190 asks over twenty minutes, which a plain
    # one-per-ten-seconds limit would have answered with 120 tabs: every
    # tenth second earns one when the asking never stops. The wait restarts
    # on the ASK, so the asking never stops earning one either.
    outside.forget()
    del bigworld.opened[:]
    at = 0.0
    for _ in range(190):
        outside.open_link(discord, now=at)
        at += 6.3
    check('190 clicks into a browser nobody can see are one tab, not 190',
          bigworld.opened == [discord])
    outside.forget()
