# -*- coding: utf-8 -*-
"""Stand-ins for the rally, stronghold and sortie rooms and their members."""
from __future__ import absolute_import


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
