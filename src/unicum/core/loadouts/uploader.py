"""When to read the garage, and how much of it to read at once.

At the garage and nowhere else: never in battle, never while the client is
starting. A moment after the garage appears, and again whenever the player
changes something, which is the half that was missing at first. Hanging it on
the garage alone meant somebody who spent an hour rebuilding tanks sent
nothing until they next came back from a battle.

The sweep is in steps on purpose. Two hundred vehicles is 0.15 seconds of
client time, and the garage is already the busiest moment there is, so the
carousel is read a handful of vehicles at a time between frames.
"""
from __future__ import absolute_import

import logging
import time

from unicum.core.loadouts.reading import inventory, loadout
from unicum.core.loadouts.sending import Sending
from unicum.core.loadouts.withdrawal import Withdrawing
from unicum.core.loadouts.rules import demounted, fingerprint, restored, uncrewed
from unicum.core.loadouts.store import load_sent

_logger = logging.getLogger('unicum.core.loadouts.uploader')

# Vehicles per pass, so a sweep never holds the frame the garage is drawn on.
_CHUNK = 25
_CHUNK_PAUSE = 0.1

# The least time between two sweeps.
#
# Four minutes rather than the quarter of an hour this was, because that
# quarter of an hour was the whole bug: a player who sat in the garage
# rebuilding tanks saw nothing reach their page until they next left it. A
# sweep with nothing to send costs no request at all (the fingerprints settle
# it locally), so what this really bounds is how often a CHANGE is uploaded,
# and fifteen an hour sits comfortably under the twenty the endpoint allows.
_MIN_INTERVAL = 240.0

# How long after the garage appears the sweep starts. Long enough for the
# sign-in, the carousel and the rest of this mod to have drawn: none of this
# is urgent.
_START_DELAY = 8.0

# How long after the player last changed something the sweep runs.
#
# A trailing delay rather than an immediate sweep, because mounting a piece of
# equipment is three or four syncs in a row and remounting a whole tank is a
# dozen. Waiting for the flurry to stop turns all of it into one upload, and
# twenty seconds is still fast enough that a player who tabs out to their own
# page finds it changed.
_CHANGE_DELAY = 20.0


class Uploader(Sending, Withdrawing):
    """Reads the garage at the garage, and sends what moved."""

    def __init__(self, session, settings, link):
        self._session = session
        self._settings = settings
        self._link = link
        # One account's, and re-read when another signs in: `load_sent` says
        # why the file is keyed by account at all.
        self._sent_for = self._account()
        self._sent = load_sent(self._sent_for) if self._sent_for else {}
        # What the server says it holds, read once a session before the first
        # upload. None until then, which `changed` reads as "do not second
        # guess the fingerprints".
        self._held = None
        self._last_sweep = 0.0
        self._busy = False
        # When the player last touched a vehicle, for the trailing delay.
        self._changed_at = 0.0
        # What the setting said last time we looked, so that turning it OFF is
        # a moment we can act on rather than a state we merely obey.
        # What the box said for each account, so a falling edge is that
        # account's own. One memory for the install turned "A had it on, B has
        # it off" into "B just turned it off", which wrote a withdrawal for B
        # and deleted the loadouts B had published without B touching a thing.
        self._sharing = {}
        self._watch_box()
        self._adopt_legacy_withdrawal()
        # Here rather than in `install`, which returns early when the client
        # has no player events: a mod that cannot upload anything must still
        # honour a player asking to be forgotten for what an earlier session
        # uploaded.
        self._settings.on_change(self._on_setting)


    def install(self):
        try:
            from PlayerEvents import g_playerEvents
            self._session.subscribe(g_playerEvents.onAccountShowGUI, self._on_garage)
            # Joining the queue, which is the last moment the lobby still has
            # the vehicle and the first at which it is certainly equipped.
            self._session.subscribe(g_playerEvents.onEnqueued, self._on_battle)
        except ImportError:
            _logger.exception('no player events; loadouts are never swept')
            return
        self._follow_changes()
        # The garage may already be up: the event fires when it appears, and
        # a mod installed after that would otherwise say nothing until the
        # player next came back from a battle. `sweep` refuses anywhere else,
        # so this costs nothing while the client is still starting, which is
        # when it normally runs.
        self._session.callback(_START_DELAY, self.sweep)
        # A withdrawal asked for in a previous session, which the game was
        # closed before we could deliver. `_on_garage` catches the later ones.
        self._owe_withdrawal()
        _logger.info('installed')



    def _follow_changes(self):
        """Sweep when the player rebuilds a tank, not only when they leave.

        The garage event alone was the bug this fixes: it fires when the
        garage APPEARS, so a player who spends an hour there remounting
        vehicles sent nothing until they next came back from a battle. Their
        own page kept showing a build they had already replaced, which is
        exactly the thing a page like that must not do.

        `onSyncCompleted` is the client telling us its inventory changed, and
        it is what the game's own screens listen to for the same reason. It
        fires for far more than a loadout (a purchase, a battle result), which
        costs nothing here: a sweep that finds nothing changed sends nothing.
        """
        try:
            from helpers import dependency
            from skeletons.gui.shared import IItemsCache
            self._session.subscribe(dependency.instance(IItemsCache).onSyncCompleted,
                                    self._on_change)
        except Exception:
            _logger.exception('no items cache; loadouts only sweep on the garage')

    def _on_change(self, *args):
        # Trailing: remounting a tank is a flurry of syncs, and each one
        # pushes the moment back rather than starting its own sweep.
        self._changed_at = time.time()
        self._session.callback(_CHANGE_DELAY, self._sweep_if_settled)

    def _sweep_if_settled(self):
        """Sweep once the flurry has stopped, else let the later one do it."""
        if time.time() + 0.5 < self._changed_at + _CHANGE_DELAY:
            return
        self.sweep()

    def _on_battle(self, *args):
        """Record the vehicle going to battle, whatever the garage says.

        A vehicle cannot enter a battle half built in the way the garage can
        sit half built, so this is the moment a loadout is worth sending on
        its own: one vehicle, briefly, and the player is about to leave.

        It is no longer an override. It used to bypass the demount rule, on
        the reasoning that a vehicle going to war is equipped the way its
        owner means to play it -- which is true of what it HAS and says
        nothing about what it had: a player who moves a stabiliser onto the
        tank they are about to play, and then takes the stripped one out
        anyway, published it bare and lost the build the site was keeping.
        So the same repair runs here as in a sweep, and a vehicle shows the
        last equipment it was built with until its owner builds it again.
        """
        if self._busy or not self._wanted():
            return
        vehicle = self._selected()
        if vehicle is None:
            return
        try:
            record = loadout(vehicle)
        except Exception:
            _logger.exception('could not read the loadout of the vehicle going to battle')
            return
        previous = self._sent.get(record['tankId'])
        record = restored(record, previous)
        if previous and previous.get('f') == fingerprint(record):
            return
        # Where there was nothing to put back, this is the only sender that
        # could still publish a stripped vehicle: the repair is a no-op for a
        # store that does not say what was on it, and what the sweep does
        # then is refuse. Without this the bare state became the new
        # baseline -- `answered` writes `d` and `a` from what went out -- and
        # the build was unrecoverable, on the one path `_learn` cannot help:
        # a vehicle stripped before its first upload of the session has a
        # fingerprint that no longer agrees, so nothing is ever learned for
        # it.
        if demounted(record, previous) or uncrewed(record, previous):
            _logger.info('the vehicle going to battle is stripped and we hold no '
                         'build for it; sending nothing rather than nothing on it')
            return
        _logger.info('sending the loadout of the vehicle going to battle')
        self._busy = True
        self._post([record], [])

    @staticmethod
    def _selected():
        """The vehicle the player is about to take out, or None."""
        try:
            from CurrentVehicle import g_currentVehicle
            return g_currentVehicle.item if g_currentVehicle.isPresent() else None
        except Exception:
            _logger.exception('could not read the selected vehicle')
            return None




    def _reload_sent(self):
        """Re-read the store if the account holding this client has changed.

        Read once in `__init__` it was whoever was signed in when the mod
        started, and a switch left the previous account's fingerprints in
        memory under the new one's name. The sweep below is the moment to
        notice: an account change goes through a garage.
        """
        account = self._account()
        if account == self._sent_for:
            return
        _logger.info('loadouts: the client is now account %s, reading its own store',
                     account)
        self._sent_for = account
        self._sent = load_sent(account) if account else {}

    def _on_garage(self, *args):
        # Whose client this is, before anything is read or owed.
        self._reload_sent()
        # A withdrawal the player asked for in a previous session, or one the
        # network refused. It comes first: it is the only thing here that is
        # owed to somebody. Only the signed-in account's, which is the whole
        # point of `_owe_withdrawal`.
        self._owe_withdrawal()
        # Not on the spot: the garage has a sign-in, a carousel and every
        # other feature of this mod to draw first, and none of this is urgent.
        self._session.callback(_START_DELAY, self.sweep)

    def sweep(self):
        """Read every owned vehicle, then send what the server does not have."""
        if self._busy or not self._wanted():
            return
        now = time.time()
        if now - self._last_sweep < _MIN_INTERVAL:
            return
        vehicles = self._vehicles()
        if not vehicles:
            return
        self._busy = True
        self._last_sweep = now
        # Whose fleet this is. A sweep goes out a batch at a time over as many
        # round trips as it has batches, and the account can change in the
        # middle of that; `sending._post` stops rather than sending the rest
        # under the new account's link.
        self._sweeping_for = self._account()
        _Sweep(self, vehicles).step()

    def _wanted(self):
        """Whether the player is at the garage and has not turned this off."""
        try:
            from helpers import isPlayerAccount
            if not isPlayerAccount():
                return False
        except ImportError:
            return False
        try:
            return self._settings.sends_loadouts()
        except Exception:
            _logger.exception('could not read the loadout setting')
            return False

    @staticmethod
    def _vehicles():
        try:
            from gui.shared.utils.requesters import REQ_CRITERIA
            from helpers import dependency
            from skeletons.gui.shared import IItemsCache
            items = dependency.instance(IItemsCache).items
            return list(items.getVehicles(REQ_CRITERIA.INVENTORY).values())
        except Exception:
            _logger.exception('could not list the vehicles')
            return []

    def later(self, delay, func):
        """Schedule the sweep's next chunk on this session's own clock."""
        self._session.callback(delay, func)

    def swept(self, records):
        """Every vehicle read. Reconcile with the server, then send."""
        if self._held is None:
            self._read_held(lambda: self._send(records))
        else:
            self._send(records)



class _Sweep(object):
    """One pass over the carousel, a chunk at a time.

    Chunked because the client draws the garage on the thread this runs on.
    A few hundred vehicles is 0.15 seconds of work measured end to end, which
    is not much and is still a dropped frame if it lands in one go.
    """

    def __init__(self, uploader, vehicles):
        self._uploader = uploader
        self._left = vehicles
        self._records = []
        self._items = inventory()

    def step(self):
        chunk, self._left = self._left[:_CHUNK], self._left[_CHUNK:]
        for vehicle in chunk:
            try:
                self._records.append(loadout(vehicle, self._items))
            except Exception:
                # One unreadable vehicle is not worth losing the carousel
                # over, and a client patch is exactly how one appears.
                _logger.exception('could not read the loadout of %s',
                                  getattr(vehicle, 'name', '?'))
        if self._left:
            self._uploader.later(_CHUNK_PAUSE, self.step)
        else:
            self._uploader.swept(self._records)
