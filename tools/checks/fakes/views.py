# -*- coding: utf-8 -*-
"""Stand-ins for the GUI loader, its view registry, the windows manager, the
resource index and the app loader."""
from __future__ import absolute_import


class FakeResMgr(object):
    """Which files the client indexed at startup; views.py asks for its SWFs."""

    files = set()

    @classmethod
    def isFile(cls, path):
        return path in cls.files


class FakeEntitiesFactories(object):

    def __init__(self):
        self.settings = {}

    def getSettings(self, alias):
        return self.settings.get(alias)

    def addSettings(self, settings):
        self.settings[settings[0]] = settings


class FakeGuiLoader(object):
    """The GUI loader, which is where 2.4.1.0 keeps the view registry.

    `entitiesFactory`, singular, replaced the `g_entitiesFactories` global the
    Scaleform framework used to carry. The mod reads it through the loader now
    (src/unicum/views.py), so the fake has to offer it or the check exercises
    only the fallback -- which is the path production never takes.
    """

    def __init__(self, factories):
        self.entitiesFactory = factories
        # A manager with nothing open, which is the client every other check
        # wants: `getMainWindow` answers None and `findWindows` finds nothing,
        # so a surface that needs a window still stands down. A check that
        # needs one opens it (FakeWindowsManager.windows).
        self.windowsManager = FakeWindowsManager()


class FakeWindow(object):
    """A window as the manager hands it over: a view key, a status, a view."""

    def __init__(self, alias, content, status):
        key = type('ViewKey', (object,), {'alias': alias})()
        self.loadParams = type('LoadParams', (object,), {'viewKey': key})()
        self.content = content
        self.windowStatus = status


class FakeWindowsManager(object):
    """`findWindows(predicate)` over whatever a check has opened."""

    def __init__(self):
        self.windows = []

    def getMainWindow(self):
        return None

    def findWindows(self, predicate):
        return [window for window in self.windows if predicate(window)]


class FakeAppLoader(object):
    """The app loader, with no app up.

    None is the answer production really gives outside the lobby, and the
    one every caller here has to cope with: `restyle/blur.py` asks for the
    lobby app while installing, long before a client has one.
    """

    def getApp(self, namespace):
        return None

    def getDefBattleApp(self):
        return None
