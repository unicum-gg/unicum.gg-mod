"""Registers the fake client modules the mod imports."""

import collections
import sys
import types

from checks.fakes import (
    FakeAppLoader,
    FakeBrowserController,
    FakeConnectionManager,
    FakeContactConverter,
    FakeContactsDataProvider,
    FakeEntitiesFactories,
    FakeGuiLoader,
    FakeLobbyContext,
    FakeLoginManager,
    FakeLoginView,
    FakeMarkersManager,
    FakeProfileWindow,
    FakeResMgr,
    FakeSortieCandidatesLegionariesDP,
    FakeStrongholdBattleRoom,
    FakeStatisticsController,
    FakeVehicleInfoComponent,
    FakeWaiting)
from checks.engine import FakeEvent, FakeEventBus
from checks.surfaces import check_profile_title


def _package(name):
    module = types.ModuleType(name)
    module.__path__ = []
    sys.modules[name] = module
    return module


def _attach(parent, name, module):
    sys.modules[name] = module
    setattr(sys.modules[parent], name.rsplit('.', 1)[1], module)


def install_fake_client(bigworld):
    """Register the client modules the mod imports.

    Only the surface the mod actually touches, and each stand-in keeps the
    real signature: a fake that accepts anything would hide exactly the kind
    of mismatch this test exists to catch -- the decorator collision on
    getRegionCode was one.
    """
    sys.modules['BigWorld'] = bigworld

    for name in ('gui', 'gui.Scaleform', 'gui.Scaleform.daapi',
                 'gui.Scaleform.daapi.view', 'gui.Scaleform.daapi.view.lobby',
                 'gui.Scaleform.daapi.view.battle',
                 'gui.Scaleform.daapi.view.battle.shared',
                 'gui.Scaleform.daapi.view.battle.shared.stats_exchange',
                 'gui.game_control',
                 'helpers', 'skeletons', 'skeletons.gui'):
        _package(name)

    # The client's version string, shaped the way `helpers` reads it out of
    # version.xml: a `v.` prefix, a `#build` suffix and non-breaking spaces.
    # Both the User-Agent and a battle upload parse it, and a fake returning
    # a bare `2.4.0.0` would hide that they have to.
    sys.modules['helpers'].getFullClientVersion = (
        lambda: u'World\xa0of\xa0Tanks v.2.4.0.0 #1')

    exchange = types.ModuleType(
        'gui.Scaleform.daapi.view.battle.shared.stats_exchange.vehicle')
    exchange.VehicleInfoComponent = FakeVehicleInfoComponent
    _attach('gui.Scaleform.daapi.view.battle.shared.stats_exchange',
            'gui.Scaleform.daapi.view.battle.shared.stats_exchange.vehicle', exchange)
    stats_ctrl = types.ModuleType(
        'gui.Scaleform.daapi.view.battle.shared.stats_exchange.stats_ctrl')
    stats_ctrl.BattleStatisticsDataController = FakeStatisticsController
    _attach('gui.Scaleform.daapi.view.battle.shared.stats_exchange',
            'gui.Scaleform.daapi.view.battle.shared.stats_exchange.stats_ctrl', stats_ctrl)

    # The markers above the vehicles. Its own package, like the client's:
    # name_markers.py patches the manager's own methods, so the module has to
    # be the one the mod imports.
    _package('gui.Scaleform.daapi.view.battle.shared.markers2d')
    markers = types.ModuleType(
        'gui.Scaleform.daapi.view.battle.shared.markers2d.manager')
    markers.MarkersManager = FakeMarkersManager
    _attach('gui.Scaleform.daapi.view.battle.shared.markers2d',
            'gui.Scaleform.daapi.view.battle.shared.markers2d.manager', markers)

    for name in ('gui.Scaleform.daapi.view.lobby.profile',
                 'gui.Scaleform.daapi.view.lobby.fortifications',
                 'gui.Scaleform.daapi.view.lobby.rally', 'messenger',
                 'messenger.gui', 'messenger.gui.Scaleform',
                 'messenger.gui.Scaleform.data'):
        _package(name)

    # views.py. The SWFs start out missing, so install() stands down and
    # profile titles keep their language code; check_profile_title adds it.
    sys.modules['ResMgr'] = FakeResMgr

    # The client's player-state events. `__init__.py` reaches for these while
    # it starts, to hold the first-run restart until the garage is up, and
    # twitch_window subscribes to the queue ones.
    player_events = types.ModuleType('PlayerEvents')
    player_events.g_playerEvents = type('PlayerEvents', (object,), {})()
    for name in ('onAccountShowGUI', 'onAccountBecomePlayer', 'onAvatarBecomePlayer',
                 'onAvatarBecomeNonPlayer', 'onArenaCreated', 'onEnqueued', 'onDequeued',
                 'onEnqueueFailure', 'onKickedFromQueue'):
        setattr(player_events.g_playerEvents, name, FakeEvent())
    sys.modules['PlayerEvents'] = player_events
    _package('frameworks')
    wulf = types.ModuleType('frameworks.wulf')
    wulf.WindowLayer = type('WindowLayer', (object,), {'SERVICE_LAYOUT': 'service'})
    wulf.WindowStatus = type('WindowStatus', (object,),
                             {'LOADED': 3, 'DESTROYING': 4, 'DESTROYED': 5})
    wulf.ViewModel = type('ViewModel', (object,), {})
    _attach('frameworks', 'frameworks.wulf', wulf)
    for name in ('gui.app_loader', 'gui.Scaleform.framework',
                 'gui.Scaleform.framework.entities',
                 'gui.Scaleform.framework.managers', 'gui.shared'):
        _package(name)
    app_settings = types.ModuleType('gui.app_loader.settings')
    app_settings.APP_NAME_SPACE = type('APP_NAME_SPACE', (object,), {'SF_LOBBY': 'lobby', 'SF_BATTLE': 'battle'})
    _attach('gui.app_loader', 'gui.app_loader.settings', app_settings)
    framework = sys.modules['gui.Scaleform.framework']
    framework.ScopeTemplates = type('ScopeTemplates', (object,), {'GLOBAL_SCOPE': 'global'})
    framework.ViewSettings = lambda *args: args
    # One registry, reachable both ways: through the GUI loader, as 2.4.1.0
    # and later do, and as the old module global, so the mod's fallback stays
    # exercisable by deleting the attribute instead of rebuilding this.
    factories = FakeEntitiesFactories()
    framework.g_entitiesFactories = factories
    view_module = types.ModuleType('gui.Scaleform.framework.entities.View')
    view_module.View = type('View', (object,), {})
    view_module.ViewKey = lambda alias, name=None: (alias, name or alias)
    _attach('gui.Scaleform.framework.entities',
            'gui.Scaleform.framework.entities.View', view_module)
    sf_window = types.ModuleType('gui.Scaleform.framework.entities.sf_window')
    sf_window.SFWindow = type('SFWindow', (object,), {})
    _attach('gui.Scaleform.framework.entities',
            'gui.Scaleform.framework.entities.sf_window', sf_window)
    loaders = types.ModuleType('gui.Scaleform.framework.managers.loaders')
    loaders.SFViewLoadParams = lambda alias, parent=None: alias
    _attach('gui.Scaleform.framework.managers',
            'gui.Scaleform.framework.managers.loaders', loaders)
    shared = sys.modules['gui.shared']
    # The criteria the mod asks the item cache with. Only their identity
    # matters here: a fake cache is handed the criterion and answers with the
    # inventory it was built with, so what is tested is what the mod does with
    # the answer rather than the client's own filtering.
    utils = _package('gui.shared.utils')
    setattr(shared, 'utils', utils)
    requesters = types.ModuleType('gui.shared.utils.requesters')
    requesters.REQ_CRITERIA = type('REQ_CRITERIA', (object,),
                                   {'INVENTORY': 'inventory'})
    _attach('gui.shared.utils', 'gui.shared.utils.requesters', requesters)
    shared.EVENT_BUS_SCOPE = type('EVENT_BUS_SCOPE', (object,), {'GLOBAL': 'global', 'BATTLE': 'battle'})
    shared.events = types.ModuleType('gui.shared.events')
    shared.events.GameEvent = type('GameEvent', (object,), {'BATTLE_LOADING': 'battleLoading'})
    shared.g_eventBus = FakeEventBus()

    room = types.ModuleType(
        'gui.Scaleform.daapi.view.lobby.fortifications.stronghold_battle_room')
    room.StrongholdBattleRoom = FakeStrongholdBattleRoom
    _attach('gui.Scaleform.daapi.view.lobby.fortifications',
            'gui.Scaleform.daapi.view.lobby.fortifications.stronghold_battle_room',
            room)

    dps = types.ModuleType('gui.Scaleform.daapi.view.lobby.rally.rally_dps')
    dps.SortieCandidatesLegionariesDP = FakeSortieCandidatesLegionariesDP
    _attach('gui.Scaleform.daapi.view.lobby.rally',
            'gui.Scaleform.daapi.view.lobby.rally.rally_dps', dps)

    profile = types.ModuleType(
        'gui.Scaleform.daapi.view.lobby.profile.ProfileWindow')
    profile.ProfileWindow = FakeProfileWindow
    _attach('gui.Scaleform.daapi.view.lobby.profile',
            'gui.Scaleform.daapi.view.lobby.profile.ProfileWindow', profile)

    # skirmish/sorting.py: the client's translations of its sort orders.
    _package('gui.impl')
    # tank_button.py, which stands down without openwg_gameface.
    current_vehicle = types.ModuleType('CurrentVehicle')
    current_vehicle.g_currentVehicle = None
    sys.modules['CurrentVehicle'] = current_vehicle
    gen_utils = types.ModuleType('gui.impl.gen_utils')
    gen_utils.INVALID_RES_ID = -1
    _attach('gui.impl', 'gui.impl.gen_utils', gen_utils)
    for name in ('gui.impl.lobby', 'gui.impl.lobby.hangar', 'gui.impl.lobby.hangar.presenters', 'gui.impl.pub'):
        _attach(name.rsplit('.', 1)[0], name, _package(name))
    menu = types.ModuleType('gui.impl.lobby.hangar.presenters.vehicle_menu_presenter')
    menu.VehicleMenuPresenter = type('VehicleMenuPresenter', (object,), {})
    _attach('gui.impl.lobby.hangar.presenters', menu.__name__, menu)
    view_component = types.ModuleType('gui.impl.pub.view_component')
    view_component.ViewComponent = type('ViewComponent', (object,), {})
    _attach('gui.impl.pub', view_component.__name__, view_component)
    backport = types.ModuleType('gui.impl.backport')
    backport.text = lambda resource: 'client %s' % resource
    _attach('gui.impl', 'gui.impl.backport', backport)
    gen = types.ModuleType('gui.impl.gen')
    sort = type('Sort', (object,), dict(
        (name, staticmethod(lambda name=name: name))
        for name in ('byOrder', 'byVehicles', 'byStatus', 'byName')))
    gen.R = type('R', (object,), {'strings': type('Strings', (object,), {
        'prebattle': type('Prebattle', (object,), {
            'labels': type('Labels', (object,), {'sort': sort})})})})
    _attach('gui.impl', 'gui.impl.gen', gen)

    contacts = types.ModuleType(
        'messenger.gui.Scaleform.data.contacts_vo_converter')
    contacts.ContactConverter = FakeContactConverter
    _attach('messenger.gui.Scaleform.data',
            'messenger.gui.Scaleform.data.contacts_vo_converter', contacts)

    provider = types.ModuleType(
        'messenger.gui.Scaleform.data.contacts_data_provider')
    provider.ContactsDataProvider = FakeContactsDataProvider
    _attach('messenger.gui.Scaleform.data',
            'messenger.gui.Scaleform.data.contacts_data_provider', provider)

    # accounts/: the sign-in screen, the two services behind it, and the
    # realm a relogin token is scoped to.
    constants = types.ModuleType('constants')
    constants.AUTH_REALM = 'EU'
    constants.CURRENT_REALM = 'EU'
    sys.modules['constants'] = constants
    connection = types.ModuleType('connection_mgr')
    connection.CONNECTION_METHOD = type('CONNECTION_METHOD', (object,), {
        'BASIC': 'basic', 'TOKEN': 'token', 'TOKEN2': 'token2'})
    connection.LOGIN_STATUS = type('LOGIN_STATUS', (object,), {
        'LOGGED_ON': 'LOGGED_ON',
        'SESSION_END': 'SESSION_END',
        'LOGIN_REJECTED_INVALID_PASSWORD': 'LOGIN_REJECTED_INVALID_PASSWORD',
        'LOGIN_REJECTED_BAN': 'LOGIN_REJECTED_BAN',
        'LOGIN_REJECTED_RATE_LIMITED': 'LOGIN_REJECTED_RATE_LIMITED'})
    sys.modules['connection_mgr'] = connection
    hosts = types.ModuleType('predefined_hosts')
    hosts.AUTO_LOGIN_QUERY_URL = 'auto_login'
    sys.modules['predefined_hosts'] = hosts
    waiting = types.ModuleType('gui.Scaleform.Waiting')
    waiting.Waiting = FakeWaiting
    _attach('gui.Scaleform', 'gui.Scaleform.Waiting', waiting)
    _package('gui.Scaleform.daapi.view.login')
    login_view = types.ModuleType('gui.Scaleform.daapi.view.login.LoginView')
    login_view.LoginView = FakeLoginView
    _attach('gui.Scaleform.daapi.view.login',
            'gui.Scaleform.daapi.view.login.LoginView', login_view)
    # The alias the windows manager keys the login window by. Here so the
    # mod takes the path it takes in the client and not its fallback.
    _package('gui.Scaleform.daapi.settings')
    views = types.ModuleType('gui.Scaleform.daapi.settings.views')
    views.VIEW_ALIAS = type('VIEW_ALIAS', (object,), {'LOGIN': 'login'})
    _attach('gui.Scaleform.daapi.settings',
            'gui.Scaleform.daapi.settings.views', views)

    # restyle/blur.py: the settings window it softens and the ESC menu entry
    # that opens it. Without these the archive does not import at all, which
    # `check_one_product` reads as "that mod is not installed".
    for name in ('gui.Scaleform.daapi.view.common',
                 'gui.Scaleform.daapi.view.common.settings'):
        _package(name)
    window_module = types.ModuleType(
        'gui.Scaleform.daapi.view.common.settings.SettingsWindow')
    window_module.SettingsWindow = type('SettingsWindow', (object,), {
        '__init__': lambda self, *args, **kwargs: None,
        '_populate': lambda self: None,
        '_dispose': lambda self: None})
    _attach('gui.Scaleform.daapi.view.common.settings',
            window_module.__name__, window_module)
    menu_module = types.ModuleType('gui.Scaleform.daapi.view.lobby.LobbyMenu')
    menu_module.LobbyMenu = type('LobbyMenu', (object,), {
        'settingsClick': lambda self, *args, **kwargs: None})
    _attach('gui.Scaleform.daapi.view.lobby', menu_module.__name__, menu_module)
    # The client's own set of "call me when the window is resized" callbacks.
    sys.modules['gui'].g_guiResetters = set()

    # What a navigation filter answers with. The real one is a namedtuple
    # with both fields defaulting to False, and the shape matters: the mod
    # returns `BrowserFilterResult()` to let a navigation through and
    # `BrowserFilterResult(stopNavigation=True)` to stand in front of it, and
    # a double taking anything would hide the difference.
    filters_module = types.ModuleType('gui.game_control.browser_filters')
    filters_module.BrowserFilterResult = collections.namedtuple(
        'BrowserFilterResult', 'stopNavigation closeBrowser')
    filters_module.BrowserFilterResult.__new__.__defaults__ = (False, False)
    _attach('gui.game_control', 'gui.game_control.browser_filters', filters_module)

    skeleton = types.ModuleType('skeletons.gui.lobby_context')
    skeleton.ILobbyContext = type('ILobbyContext', (object,), {})
    _attach('skeletons.gui', 'skeletons.gui.lobby_context', skeleton)

    control = types.ModuleType('skeletons.gui.game_control')
    control.IBrowserController = type('IBrowserController', (object,), {})
    _attach('skeletons.gui', 'skeletons.gui.game_control', control)
    for interface in ('app_loader:IAppLoader', 'impl:IGuiLoader',
                      'login_manager:ILoginManager'):
        module_name, class_name = interface.split(':')
        module = types.ModuleType('skeletons.gui.' + module_name)
        setattr(module, class_name, type(class_name, (object,), {}))
        _attach('skeletons.gui', 'skeletons.gui.' + module_name, module)
    connection_skeleton = types.ModuleType('skeletons.connection_mgr')
    connection_skeleton.IConnectionManager = type('IConnectionManager', (object,), {})
    _attach('skeletons', 'skeletons.connection_mgr', connection_skeleton)

    # Keyed by interface, because handing every caller the same object hides
    # a whole class of mistake: asking for the wrong service still "works".
    services = {
        skeleton.ILobbyContext: FakeLobbyContext(),
        control.IBrowserController: FakeBrowserController(),
        sys.modules['skeletons.gui.impl'].IGuiLoader: FakeGuiLoader(factories),
        sys.modules['skeletons.gui.login_manager'].ILoginManager: FakeLoginManager(),
        connection_skeleton.IConnectionManager: FakeConnectionManager(),
        sys.modules['skeletons.gui.app_loader'].IAppLoader: FakeAppLoader(),
    }
    dependency = types.ModuleType('helpers.dependency')
    dependency.instance = lambda interface: services[interface]
    _attach('helpers', 'helpers.dependency', dependency)

    return FakeVehicleInfoComponent


def service(interface_module, interface_name):
    """The stand-in registered for one client service, for a check to drive.

    Reached through `helpers.dependency` rather than kept here, so a check
    always sees the same object the mod sees.
    """
    from helpers import dependency
    return dependency.instance(getattr(sys.modules[interface_module], interface_name))
