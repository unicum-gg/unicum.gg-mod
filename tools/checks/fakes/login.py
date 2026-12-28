# -*- coding: utf-8 -*-
"""Stand-ins for the login flow: the spinner, the preferences, the servers,
the login and connection managers, the Game Center mode and the login view."""
from __future__ import absolute_import

from checks.engine import FakeEvent


class FakeWaiting(object):
    """The client's login spinner, as a class with class methods."""

    shown = []

    @classmethod
    def show(cls, name, *args, **kwargs):
        cls.shown.append(name)

    @classmethod
    def hide(cls, name=None):
        if name is None:
            del cls.shown[:]
        elif name in cls.shown:
            cls.shown.remove(name)

    @classmethod
    def isVisible(cls):
        return bool(cls.shown)

    @classmethod
    def isOpened(cls, name):
        return name in cls.shown


class FakePreferences(dict):
    """`gui/login/Preferences.py`'s one behaviour the mod relies on.

    Its `__getitem__` answers '' for a key that was never written, which is
    why `Manager.initiateLogin` can read `_preferences['session']` on a first
    run without raising. A plain dict here would pass a mod that happens to
    write every key and fail the one that does not.
    """

    def __getitem__(self, key):
        try:
            return dict.__getitem__(self, key)
        except KeyError:
            if key == 'remember_user':
                return False
            if key == 'password_length':
                return 0
            return ''


class FakeServers(object):

    def __init__(self, selected='login.p1.worldoftanks.eu:20016'):
        self.selectedServer = {'data': selected} if selected else None

    def updateServerList(self):
        pass


class FakeLoginManager(object):
    """`gui/login/Manager.py`, down to the two params that decide the method.

    `initiateLogin` is reproduced rather than stubbed, because what the mod
    has to get right is which auth method the client ends up sending: the
    real one reads `_preferences['token2']` and lets that alone decide, and a
    fake that just recorded the call would pass a mod that never seeded it.
    """

    def __init__(self, wgc=False):
        self._preferences = FakePreferences()
        self.servers = FakeServers()
        self.wgcAvailable = wgc
        self.params = None  # the login params the last call would have sent
        self.refuse = False

    def getPreference(self, key):
        return self._preferences[key]

    def initiateLogin(self, email, password, serverName, isSocialToken2Login, rememberUser):
        if self.refuse:
            raise RuntimeError('the client refused this login')
        token2 = self._preferences['token2']
        is_token2 = bool(isSocialToken2Login or token2)
        self._preferences['login'] = email
        self._preferences['server_name'] = serverName
        self._preferences['remember_user'] = rememberUser
        self._preferences['password_length'] = len(password)
        self.params = {'login': email,
                       'temporary': str(int(not rememberUser)),
                       'auth_method': 'token2' if is_token2 else 'basic',
                       'server_name': serverName}
        if is_token2:
            self.params['token2'] = token2
        # `connection_mgr.__setConnectionData`: a token2 login never carries
        # a password, whatever was passed in.
        self.params['password'] = '' if is_token2 else password


class FakeConnectionManager(object):

    def __init__(self):
        self.onLoggedOn = FakeEvent()
        self.onRejected = FakeEvent()
        self.onDisconnected = FakeEvent()


class _CredentialsMode(object):
    """The ordinary login mode under the Game Center's, for its `login`."""

    def __init__(self):
        self.login = ''

    def doLogin(self, userName, password, serverName, isSocialToken2Login):
        # The ordinary mode signs in with what the form holds; the client's
        # own initiateLogin is what the tests drive, so this is only here to
        # be delegated to (and patched over by `gc_card.GcCard.patch_mode`).
        return None


class WgcMode(object):
    """The Game Center's login mode, down to what decides whether it answers.

    NOT `FakeWgcMode`: `switching.wgc_mode` matches `type(mode).__name__`,
    because the real class lives under a package a client without the Game
    Center does not have at all. A fake under another name would therefore
    pass a mod that never recognises the real one.
    """

    def __init__(self):
        self._WgcMode__wgcStoredUserSelected = True
        self.handed_back = 0
        self._fallbackMode = _CredentialsMode()

    @property
    def login(self):
        # The client's own answer, read from `wgc_mode.pyc`: everything else
        # on this class delegates to the fallback once the flag is False,
        # and this one property answers '' instead.
        if self._WgcMode__wgcStoredUserSelected:
            return 'gamecenter@example.com'
        return ''

    def changeAccount(self):
        # `WgcMode.changeAccount` -> `__stop()`: the Game Center lets go, and
        # from then on the mode delegates to the credentials mode beneath it.
        self._WgcMode__wgcStoredUserSelected = False
        self.handed_back += 1

    def doLogin(self, userName, password, serverName, isSocialToken2Login):
        # Flag True: the real one ends at `tryWgcLogin`, which asks the Game
        # Center for its own token and never reads the form. Flag False: it
        # delegates to the credentials mode beneath. Here so `patch_mode` has
        # a method to wrap, as it does on the live client; no check drives it.
        if self._WgcMode__wgcStoredUserSelected:
            return None
        return self._fallbackMode.doLogin(userName, password, serverName,
                                          isSocialToken2Login)


class FakeLoginView(object):
    """`LoginView`, with the ends the mod reaches for and its redraw."""

    def __init__(self, mode=None):
        self.redrawn = 0
        self.filled = None
        self._loginMode = mode

    def _populate(self):
        return 'populated'

    def _dispose(self):
        return 'disposed'

    def changeAccount(self):
        self.redrawn += 1
        if self._loginMode is not None:
            self._loginMode.changeAccount()

    def as_showFilledLoginFormS(self, data):
        self.filled = data

    def update(self):
        self.redrawn += 1
