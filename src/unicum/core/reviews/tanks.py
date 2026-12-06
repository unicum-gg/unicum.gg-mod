"""Which tank, and how much of it this account has seen, until that changes.

Both halves of the offer ask the same two questions about a vehicle -- what it
is called, and how many battles this account has in it -- and they ask them
twice a second. The name comes from the inventory and the count from the
dossier, so the pair is read once and kept.

WHAT KEEPING IT GOT WRONG ONCE. The first version held the selected vehicle's
count for as long as it stayed selected, reasoning that a battle count cannot
change while the player is looking at the tank in the garage. It can: they
take that tank out and come back, and the count the offer is measured against
is the one from before the battle. A tank that has just crossed the site's
threshold is then not offered until the player selects something else and
comes back -- and the battle results screen, the whole reason this feature
exists, asks exactly at that moment.

So the cache is dropped on `onSyncCompleted`, the client's own announcement
that the numbers it holds have moved. It is the event the loadout sweep
listens to, for the same reason, and it fires for far more than a battle (a
purchase, a repair), which costs nothing here: the next read is one dossier
lookup.
"""
from __future__ import absolute_import

import logging

from unicum.core.reviews.played import battles as battles_played

_logger = logging.getLogger('unicum.core.reviews.tanks')


class Vehicles(object):
    """{id, name, battles} per vehicle, as this client holds them."""

    def __init__(self, session):
        self._session = session
        self._known = {}

    def install(self):
        event = _sync_event()
        if event is None:
            # Worth saying out loud: the offer still works, it is the count
            # going stale after a battle that comes back.
            _logger.warning('no items cache to follow; battle counts stay as first read')
            return
        self._session.subscribe(event, self._forget)

    def _forget(self, *args):
        self._known = {}

    def selected(self):
        """The tank in the hangar, or None (a battle, the login screen)."""
        try:
            from CurrentVehicle import g_currentVehicle
            if not g_currentVehicle.isPresent():
                return None
            int_cd = g_currentVehicle.item.intCD
        except Exception:
            _logger.debug('no vehicle selected to read', exc_info=True)
            return None
        return self.of(int_cd)

    def of(self, int_cd):
        """{id, name, battles} of one vehicle, by its compact descriptor.

        Any vehicle, not only the selected one: the battle results screen asks
        about the tank it is showing, which the player may have swapped out of
        the carousel since.
        """
        if int_cd not in self._known:
            self._known[int_cd] = _read(int_cd)
        return self._known[int_cd]


def _sync_event():
    """The client's own announcement that the numbers it holds have moved."""
    try:
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        return dependency.instance(IItemsCache).onSyncCompleted
    except Exception:
        _logger.debug('no items cache to follow', exc_info=True)
        return None


def _read(int_cd):
    items = _items()
    return {'id': int_cd,
            'name': _name(_item(items, int_cd), int_cd),
            'battles': battles_played(int_cd, items)}


def _items():
    try:
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        return dependency.instance(IItemsCache).items
    except Exception:
        _logger.debug('no items cache to read a vehicle from', exc_info=True)
        return None


def _item(items, int_cd):
    if items is None:
        return None
    try:
        return items.getItemByCD(int_cd)
    except Exception:
        _logger.debug('the inventory does not hold %s', int_cd, exc_info=True)
        return None


def _name(item, int_cd):
    """The vehicle's name as the garage writes it, or its id as a last resort."""
    for attribute in ('userName', 'shortUserName', 'name'):
        found = getattr(item, attribute, None)
        if isinstance(found, basestring) and found:
            return found
    return str(int_cd)
