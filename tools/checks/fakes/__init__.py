# -*- coding: utf-8 -*-
"""Stand-ins for the client classes the mod patches.

Split by the part of the client each stands in for so no one file runs long:
  - `vehicles` -- the stats exchange's vehicle info builders.
  - `battle`   -- the battle screen's markers manager and statistics controller.
  - `contacts` -- the contacts list and the lobby's region lookup.
  - `rooms`    -- the rally, stronghold and sortie rooms and their members.
  - `profile`  -- the player profile windows.
  - `views`    -- the GUI loader, its view registry, the windows manager, the
    resource index and the app loader.
  - `browser`  -- the web browser controller and its browsers.
  - `login`    -- the login flow: spinner, preferences, servers, login and
    connection managers, the Game Center mode and the login view.
"""
from __future__ import absolute_import

from checks.fakes.battle import FakeMarkersManager, FakeStatisticsController
from checks.fakes.browser import FakeBrowserController
from checks.fakes.contacts import (FakeContact, FakeContactConverter,
                                    FakeContactsDataProvider, FakeLobbyContext,
                                    ORIGINAL_BUILD_LIST)
from checks.fakes.login import (FakeConnectionManager, FakeLoginManager,
                                FakeLoginView, FakeWaiting, WgcMode)
from checks.fakes.profile import FakeOpenProfile, FakeProfileWindow
from checks.fakes.rooms import (FakePlayerInfo,
                                FakeSortieCandidatesLegionariesDP,
                                FakeStrongholdBattleRoom)
from checks.fakes.vehicles import (Comp7VehicleInfoComponent, FakeVInfo,
                                   FakeVehicleInfoComponent,
                                   ORIGINAL_ADD_VEHICLE_INFO, SENTINEL_REGION)
from checks.fakes.views import (FakeAppLoader, FakeEntitiesFactories,
                                FakeGuiLoader, FakeResMgr, FakeWindow)

__all__ = [
    'SENTINEL_REGION',
    'FakeVInfo',
    'FakeVehicleInfoComponent',
    'Comp7VehicleInfoComponent',
    'ORIGINAL_ADD_VEHICLE_INFO',
    'FakeMarkersManager',
    'FakeStatisticsController',
    'FakeLobbyContext',
    'FakeContact',
    'FakeContactConverter',
    'FakeContactsDataProvider',
    'ORIGINAL_BUILD_LIST',
    'FakeStrongholdBattleRoom',
    'FakeSortieCandidatesLegionariesDP',
    'FakePlayerInfo',
    'FakeProfileWindow',
    'FakeOpenProfile',
    'FakeResMgr',
    'FakeEntitiesFactories',
    'FakeGuiLoader',
    'FakeWindow',
    'FakeBrowserController',
    'FakeWaiting',
    'FakeLoginManager',
    'FakeConnectionManager',
    'WgcMode',
    'FakeLoginView',
    'FakeAppLoader',
]
