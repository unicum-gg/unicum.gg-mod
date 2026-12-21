"""Stand-ins for the client classes the mod patches."""

from checks.engine import FakeEvent


SENTINEL_REGION = 'XX'


class FakeVInfo(object):

    def __init__(self, account_id):
        self.player = type('Player', (object,), {'accountDBID': account_id})()


class FakeVehicleInfoComponent(object):
    """Stands in for the stats exchange's builder, and says it was reached.

    Writes a real-looking region code so a hook that forgets to delegate --
    or drops what the original decided -- shows up as a missing 'XX'.
    """

    def __init__(self):
        self._data = {}

    def get(self, forced=False):
        return self._data

    def addVehicleInfo(self, vInfoVO, overrides):
        self._data = {'accountDBID': vInfoVO.player.accountDBID,
                      'region': SENTINEL_REGION}


class Comp7VehicleInfoComponent(FakeVehicleInfoComponent):
    """Onslaught's builder: extends the base one through super()."""

    def addVehicleInfo(self, vInfoVO, overrides):
        super(Comp7VehicleInfoComponent, self).addVehicleInfo(vInfoVO, overrides)
        self._data.update({'role': 'assault'})


ORIGINAL_ADD_VEHICLE_INFO = FakeVehicleInfoComponent.__dict__['addVehicleInfo']


class FakeMarkersManager(object):
    """The client's markers manager, with the signatures the mod wraps.

    Only the two methods it patches and the three it calls. The real one
    builds a marker from a symbol defined in the markers movie, which no
    test has, so `createMarker` hands back an id and nothing else: what the
    mod does around it is the part worth standing in for.
    """

    def __init__(self):
        self.canvas = None
        self.invoked = []
        self._next = 1
        self._markers = {}

    def createMarker(self, symbol, matrixProvider=None, active=True, markerType=None):
        marker_id = self._next
        self._next += 1
        return marker_id

    def destroyMarker(self, markerID):
        self._markers.pop(markerID, None)

    def invokeMarker(self, markerID, *signature):
        self.invoked.append((markerID,) + signature)

    def getPlugin(self, name):
        return None


class FakeStatisticsController(object):
    """The battle's statistics controller, with one player on each side."""

    def __init__(self, ally, enemy):
        def vehicle(account_id, team):
            return type('VInfo', (object,), {
                'team': team, 'isObserver': lambda self: False,
                'player': type('Player', (object,), {'accountDBID': account_id})()})()
        vehicles = [vehicle(ally, 1), vehicle(enemy, 2)]
        arena = type('ArenaDP', (object,), {
            'getVehiclesInfoIterator': lambda self: iter(vehicles),
            'isAllyTeam': lambda self, team: team == 1})()
        self._battleCtx = type('BattleCtx', (object,), {'getArenaDP': lambda self: arena})()
        self.arena_info = None

    def as_setArenaInfoS(self, data):
        self.arena_info = data

    def as_setVehiclesDataS(self, data):
        pass

    def as_addVehiclesInfoS(self, data):
        pass

    def as_updateVehiclesInfoS(self, data):
        pass

    def as_updateVehicleStatusS(self, data):
        pass

    def as_setFragsS(self, data):
        pass

    def as_updateVehiclesStatsS(self, data):
        pass

    def invalidateArenaInfo(self):
        self.as_setArenaInfoS({'allyTeamName': 'DOUBT', 'enemyTeamName': 'SMTHG'})


class FakeLobbyContext(object):

    def getRegionCode(self, dbID):
        return None


class FakeContact(object):

    def __init__(self, account_id):
        self._id = account_id

    def getID(self):
        return self._id

    def getName(self):
        return 'contact%s' % self._id

    def getTags(self):
        return []

    def getClanAbbrev(self):
        return None


class FakeContactConverter(object):
    """Carries makeBaseUserProps as a classmethod, as the client's does."""

    @classmethod
    def makeBaseUserProps(cls, contact):
        return {'userName': contact.getName(), 'region': None}


class FakeContactsDataProvider(object):
    """Counts the rebuild sequence the client runs when a list goes stale."""

    def __init__(self):
        self.builds = 0
        self.refreshes = 0
        self.status_changes = 0

    def buildList(self):
        self.builds += 1

    def refresh(self):
        self.refreshes += 1

    def onTotalStatusChanged(self):
        self.status_changes += 1


ORIGINAL_BUILD_LIST = FakeContactsDataProvider.__dict__['buildList']


class FakeBaseRallyRoomViewMeta(object):
    """as_setMembersS lives on the meta, as in the client."""

    def as_setMembersS(self, hasRestrictions, slots):
        self.sent = slots

    def as_updateRallyS(self, data):
        self.sent = data['slots']


class FakeStrongholdBattleRoom(FakeBaseRallyRoomViewMeta):
    """A skirmish room with one occupied slot and one empty one."""

    def __init__(self, account_id):
        self.account_id = account_id
        self.sent = None
        self.candidate_rebuilds = 0

    def isDisposed(self):
        return False

    def _updateMembersData(self):
        self.as_setMembersS(False, [
            {'player': {'dbID': self.account_id, 'region': None}},
            {'player': None},
        ])

    def _updateRallyData(self):
        # What the client sends when the detachment goes into battle.
        self.as_updateRallyS({'slots': [
            {'player': {'dbID': self.account_id, 'region': None}},
        ]})

    def _rebuildCandidatesDP(self):
        self.candidate_rebuilds += 1

    def _dispose(self):
        self.disposed = True

    def member_region(self):
        return self.sent[0]['player']['region']


class FakeSortieCandidatesDP(object):

    def _makePlayerVO(self, pInfo, user, colorGetter, isPlayerSpeaking):
        return {'dbID': pInfo.dbID, 'region': None}


class FakeSortieCandidatesLegionariesDP(FakeSortieCandidatesDP):
    """Inherits _makePlayerVO, so patching it is an override to undo."""


class FakePlayerInfo(object):

    def __init__(self, account_id):
        self.dbID = account_id


class FakeProfileWindowMeta(object):
    """as_setInitDataS lives on the base, so the patch is an override.

    That is the shape that has to be undone by deleting the attribute rather
    than assigning to it: assigning would leave a permanent shadow over the
    inherited method.
    """

    def as_setInitDataS(self, data):
        return data


class FakeProfileWindow(FakeProfileWindowMeta):
    pass


class FakeOpenProfile(FakeProfileWindow):
    """Another player's profile window, as the client builds it."""

    def __init__(self, account_id):
        self._ProfileWindow__databaseID = account_id

    def title(self):
        return self.as_setInitDataS({'fullName': 'Player [TAG]'})['fullName']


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


class FakeWebBrowser(object):
    """One of the controller's browsers, as the linking flow touches it."""

    def __init__(self):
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
