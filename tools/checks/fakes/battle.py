# -*- coding: utf-8 -*-
"""Stand-ins for the battle screen: its markers manager and its statistics
controller."""
from __future__ import absolute_import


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
