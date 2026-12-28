# -*- coding: utf-8 -*-
"""Stand-ins for the stats exchange's vehicle info builders."""
from __future__ import absolute_import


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
