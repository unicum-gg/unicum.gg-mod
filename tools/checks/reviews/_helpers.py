# -*- coding: utf-8 -*-
"""Shared by the rating checks: the client the mod has no business trusting.

The surface needs a session, the settings box, the account link and an item
cache that names a tank and counts its battles; `_Session`, `_Settings`,
`_Link` and `_Items` stand in for the four. `_reviews` builds the garage half
on top of them with a clock the checks move by hand, `_select` puts a tank in
the hangar with a battle count, and `_answer` answers the request the surface
last made the way the client would.

`_tanks`, `_clock` and `_caches` are module state on purpose: `_select` has to
reach the vehicle cache of whatever surface a check built, and the checks read
the clock to let a backoff expire without sleeping."""
from __future__ import absolute_import

import sys


class _Item(object):
    def __init__(self, **fields):
        self.__dict__.update(fields)


class _Session(object):
    """Enough of the session for the rating client, remembering every ask."""

    def __init__(self):
        self.fetched = []
        self.scheduled = []
        self.subscribed = []

    def subscribe(self, event, handler):
        self.subscribed.append((event, handler))
        return handler

    def callback(self, delay, func):
        self.scheduled.append((delay, func))

    def repeat(self, period, func):
        self.scheduled.append((period, func))

    def fetch(self, url, callback, **kwargs):
        self.fetched.append((url, callback, kwargs))


class _Link(object):
    def __init__(self, secret='a-secret'):
        self.secret = secret
        self.listeners = []

    def on_change(self, callback):
        self.listeners.append(callback)


class _Settings(object):
    def __init__(self, prompt=True):
        self.prompt = prompt
        self.changes = []

    def shows_review_prompt(self):
        return self.prompt

    def update(self, changes):
        self.changes.append(changes)


class _Response(object):
    def __init__(self, code, body=''):
        self.responseCode = code
        self.body = body


#: int_cd -> (name, random battles), as the client would hold them.
_tanks = {}

#: Where the clock is for a surface built here, so a check can let a retry
#: come due without waiting fifteen real seconds for it.
_clock = [0.0]

#: Every vehicle cache built here, so `_select` can tell them all that the
#: client's numbers moved -- which is the only thing that makes one re-read.
_caches = []


_tanks = {}

#: Where the clock is for a surface built here, so a check can let a retry
#: come due without waiting fifteen real seconds for it.
_clock = [0.0]

#: Every vehicle cache built here, so `_select` can tell them all that the
#: client's numbers moved -- which is the only thing that makes one re-read.
_caches = []


class _Items(object):
    """Enough of the client's item cache to name a tank and count its battles."""

    def getItemByCD(self, int_cd):
        name, _battles = _tanks.get(int_cd, (None, None))
        return _Item(userName=name) if name else None

    def getVehicleDossier(self, int_cd):
        _name, battles = _tanks.get(int_cd, (None, None))
        if battles is None:
            return None
        return _Item(getRandomStats=lambda: _Item(getBattlesCount=lambda: battles))


def _reviews(prompt=True, secret='a-secret'):
    """A rating surface with nothing of the client behind it but a fake."""
    from unicum.core.reviews.api import Ratings
    from unicum.core.reviews.garage import Reviews
    from unicum.core.reviews.mine import Judged
    from unicum.core.reviews.tanks import Vehicles
    session = _Session()
    settings = _Settings(prompt)
    link = _Link(secret)
    ratings = Ratings(session, link)
    _clock[0] = 0.0
    vehicles = Vehicles(session)
    _caches.append(vehicles)
    reviews = Reviews(session, settings, link, ratings, vehicles,
                      Judged(ratings, now=lambda: _clock[0]))
    return reviews, session, settings, link


def _select(int_cd=7169, name=u'IS-7', battles=168):
    """Put a tank in the hangar, with a battle count the client reports."""
    from unicum.core.reviews import tanks
    sys.modules['CurrentVehicle'].g_currentVehicle = _Item(
        isPresent=lambda: True, item=_Item(intCD=int_cd, userName=name))
    _tanks[int_cd] = (name, battles)
    tanks._items = _Items
    for cache in _caches:
        cache._forget()


def _answer(session, code, body):
    """Answer the request the surface last made, as the client would."""
    url, callback, kwargs = session.fetched.pop()
    callback(_Response(code, body))
    return url, kwargs
