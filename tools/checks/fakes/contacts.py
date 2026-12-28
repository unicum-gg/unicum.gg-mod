# -*- coding: utf-8 -*-
"""Stand-ins for the contacts list and the lobby's region lookup."""
from __future__ import absolute_import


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
