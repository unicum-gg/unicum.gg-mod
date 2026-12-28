# -*- coding: utf-8 -*-
"""Stand-ins for the client's web browser controller and its browsers."""
from __future__ import absolute_import

from checks.engine import FakeEvent


class FakeWebBrowser(object):
    """One of the controller's browsers, as the linking flow touches it."""

    def __init__(self):
        # Both the client's own: the flow covers the finish on the first load
        # back to our domain (onLoadStart) and asks the site who the account is
        # once it is there (onLoadEnd).
        self.onLoadStart = FakeEvent()
        self.onLoadEnd = FakeEvent()
        self.focused = 0

    def focus(self):
        self.focused += 1


class FakeBrowserController(object):
    """The client's browser controller, as far as the linking flow needs it.

    `load` keeps the real shape. It is `@adisp_async` on the client, so
    calling it runs nothing and returns a caller that has to be invoked with
    a callback; a double that did the work on the first call would pass code
    the real client fails on in silence, which is the one mistake that
    signature invites.
    """

    def __init__(self):
        self.onBrowserAdded = FakeEvent()
        # What `load` was asked for, what is still alive, what was deleted,
        # and who is listening to navigations. The last one is the set the
        # client SHARES between its own browsers and ours, which is why a
        # handler left in it answers for a window that is long gone.
        self.loaded = []
        self.deleted = []
        self.filters = []
        self.browsers = {}
        self._next = 1

    def getAllBrowsers(self):
        return dict(self.browsers)

    def getBrowser(self, browserID):
        return self.browsers.get(browserID)

    def load(self, **kwargs):
        self.loaded.append(kwargs)

        def caller(callback=None):
            browser_id = self._next
            self._next += 1
            self.browsers[browser_id] = FakeWebBrowser()
            if callback is not None:
                callback(browser_id)
            return browser_id

        return caller

    def delBrowser(self, browserID):
        self.deleted.append(browserID)
        self.browsers.pop(browserID, None)

    def addFilterHandler(self, handler):
        self.filters.append(handler)

    def removeFilterHandler(self, handler):
        if handler in self.filters:
            self.filters.remove(handler)
