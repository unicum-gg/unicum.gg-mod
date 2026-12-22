# -*- coding: utf-8 -*-
"""The web view's host: a windowless browser, made, focused and taken away.

`core/webview` draws the client's own browser in a window of ours. The
drawing is Gameface and needs a client to be seen, but the HOST -- the part
that asks the client for a browser with no window, hands its id on, gives it
the focus and destroys it -- is plain calls against the browser controller,
and those can be driven against the fake client with no game at all.

What this pins is the contract the account link proved and the view depends
on: the browser is made with NO window of the client's (`useBrowserWindow`
False), at the exact box it is asked for, its id is delivered to the
caller's own callback rather than kept by the controller, and it is
destroyed by id. A browser made with a window, or at the wrong size, is the
difference between a page drawn in our frame and one drawn in the client's,
or a texture of nothing at all.
"""
from __future__ import absolute_import

from checks.common import check


def check_webview_host():
    from unicum.core.webview import host

    controller = host.controller()
    check('the host finds the client browser controller', controller is not None)

    # The browser is asked for at a box of our choosing, with no window of
    # the client's: the window is ours, and a client window would wear the
    # olive caption and close cross this view exists not to have.
    got = []
    box = [800, 600]
    made = host.open_browser('https://worldoftanks.eu/', box, got.append)
    check('the host opens a browser', made)
    check('and its id reaches the caller, not the controller', len(got) == 1 and got[0] > 0)

    asked = controller.loaded[-1]
    check('the browser is made with no window of the client own',
          asked.get('useBrowserWindow') is False)
    check('and at exactly the box it was given',
          asked.get('browserSize') == box)

    browser_id = got[0]
    before = controller.getBrowser(browser_id).focused
    host.focus(browser_id)
    check('the host can hand the browser the focus',
          controller.getBrowser(browser_id).focused == before + 1)

    host.close_browser(browser_id)
    check('and destroy it by id', browser_id in controller.deleted)

    # None is not an id: every call is a no-op rather than a crash, which is
    # the state between asking for a browser and the id coming back.
    host.focus(None)
    host.close_browser(None)
    check('a web view with no browser yet is handled, not raised on', True)
