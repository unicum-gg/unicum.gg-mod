"""Rating badge and flags right of each player's name above their vehicle.

The client's vehicle markers set the player's name as plain text, so they
cannot carry our markup, and the engine's markers canvas only makes markers
from classes defined in the client's markers movie, battleVehicleMarkersApp.swf.
So:

- tools/build_as3.py installs a copy of that SWF with our code added
  (as3/src/unicum/markers). Its root, UnicumMarkersApp, loads
  unicum.markers.classes.swf right after the client's libraries, and only
  then registers with Python: UnicumVehicleMarker and UnicumComp7VehicleMarker
  subclass the client's marker symbol classes from those libraries, and add a
  view by the player's name.
- MarkersManager.createMarker is patched here to make ours in place of the
  client's symbol. Everything else about the marker stays the client's. If
  the movie does not know our classes -- the client's own SWF, another copy
  of it, or ours failed to load -- the client's marker is made instead, and
  the rest of that battle's markers too.

The view comes from unicum.markers.swf, loaded again whenever it changes on
disk, while the battle runs. The code added to the markers SWF needs a
client restart.

Markers are made when a battle starts: a reload of this module mid-battle
draws on the markers already made from our classes (their ids are kept on
the manager), and none on the others.
"""
import gc
import logging
import weakref

from unicum.statistics.battle.markup import absent_word

#: A player the server will not name: their account id arrives as 0 and no
#: answer is ever coming, which is not the same as one that has not landed.
ANONYMOUS = object()

from gui.Scaleform.daapi.view.battle.shared.markers2d.manager import MarkersManager

from unicum.core import config

_logger = logging.getLogger('unicum.statistics.name_markers')

# The client's symbol -> ours, both in the markers movie.
SYMBOLS = {
    'VehicleMarker': 'unicum.markers::UnicumVehicleMarker',
    'Comp7VehicleMarkerUI': 'unicum.markers::UnicumComp7VehicleMarker',
}

VIEW_RES_PATH = 'gui/flash/unicum.markers.swf'

# What the markers movie calls with how loading our SWFs went.
READY_CALLBACK = 'unicum.markers.ready'

_SYNC_SECONDS = 0.1

# The text shown until the images are in, or instead of them.
_TEXT_COLOR = 0xFFFFFF

# Pixels after the badge, and after each flag: as in the players panel.
_BADGE_SPACE = 4
_FLAG_SPACE = 2

# Kept on the manager, so they survive a reload and end with the battle:
# the ids of the markers made from our classes, what each was last sent,
# and whether the movie refused our classes.
_IDS = '_unicumNameMarkerIds'
_SENT = '_unicumNameMarkerSent'
_REFUSED = '_unicumNameMarkerRefused'


class NameMarkers(object):

    def __init__(self, session, battle_flags):
        self._session = session
        self._flags = battle_flags
        self._view_stamp = _view_mtime()
        self._managers = weakref.WeakSet()
        # vehicle id -> (team, account id), see _about.
        self._vehicles = {}
        # Set when a setting moves, cleared by the pass that acts on it.
        self._stale = False
        # The arena `_vehicles` was filled from, weakly: vehicle ids belong to
        # one battle and nothing says a later one will not hand out the same
        # ones. See `_draw`.
        self._arena_seen = None

    def install(self):
        self._session.patch(MarkersManager, 'createExternalComponent', self._wrap_component)
        self._session.patch(MarkersManager, 'createMarker', self._wrap_create)
        self._session.patch(MarkersManager, 'destroyMarker', self._wrap_destroy)
        self._session.repeat(_SYNC_SECONDS, self._sync)
        if self._flags.alt is not None:
            self._flags.alt.on_change(self._sync)
        self._flags._settings.on_change(self._settings_moved)
        # Given back when this mod stops: the badges belong to the core and
        # outlive it, so the listener would be a torn-down object called on
        # the next answer. AGENTS.md: every subscription goes through the
        # Session given to install().
        forget = self._flags._badges.on_scales_change(self._settings_moved)
        if forget is not None:
            self._session.on_close(forget)
        try:
            for manager in _running_managers():
                self._managers.add(manager)
        except Exception:
            _logger.exception('could not find the running battle markers')
        _logger.info('installed')

    def _settings_moved(self):
        """Draw every marker again on the next pass.

        What a marker shows is read from the settings -- whether flags are
        drawn at all, how many, which rating -- and none of that is visible
        to the comparison in `_sync`, which asks whether the site's answer
        and the marker's visibility have changed. Turning flags off mid
        battle left them on screen until something else moved.
        """
        self._stale = True

    def _wrap_component(self, original):

        def createExternalComponent(manager, *args, **kwargs):
            result = original(manager, *args, **kwargs)
            try:
                manager.addExternalCallback(READY_CALLBACK, _ready_handler())
            except Exception:
                _logger.exception('could not follow the markers movie')
            return result

        return createExternalComponent

    def _wrap_create(self, original):

        def createMarker(manager, symbol, *args, **kwargs):
            ours = SYMBOLS.get(symbol)
            if ours is not None and not getattr(manager, _REFUSED, False):
                try:
                    marker_id = original(manager, ours, *args, **kwargs)
                except SystemError:
                    setattr(manager, _REFUSED, True)
                    _logger.warning('the markers movie does not know %s: the client\'s own markers this battle '
                                    '(install the patched battleVehicleMarkersApp.swf with '
                                    'tools/build_as3.py, then restart the client)', ours)
                else:
                    try:
                        _ids(manager).add(marker_id)
                        self._managers.add(manager)
                    except Exception:
                        _logger.exception('could not keep track of a marker')
                    return marker_id
            return original(manager, symbol, *args, **kwargs)

        return createMarker

    def _wrap_destroy(self, original):

        def destroyMarker(manager, marker_id, *args, **kwargs):
            # The client's marker goes whatever happens to our bookkeeping.
            try:
                _ids(manager).discard(marker_id)
                _sent(manager).pop(marker_id, None)
            except Exception:
                _logger.exception('could not forget a marker')
            return original(manager, marker_id, *args, **kwargs)

        return destroyMarker

    def _sync(self):
        try:
            drawn = [self._draw(manager) for manager in list(self._managers)
                     if manager.canvas is not None]
        except Exception:
            _logger.exception('could not draw by the names above vehicles')
            return
        # Only once every manager has actually redrawn. Cleared inside `_draw`
        # it would be spent by the first of them, and cleared for a manager
        # that returned early it would be spent on markers nobody redrew.
        if drawn and all(drawn):
            self._stale = False

    def _draw(self, manager):
        """What each marker should say, sent only where that changed.

        This runs ten times a second for the whole battle, over every vehicle
        in it, and what it is looking for happens a handful of times: an
        answer arrives from the site, Alt goes down, a setting changes. So
        the loop's job is to notice nothing happened as cheaply as it can.

        What a marker is drawn from is the player's entry and whether it is
        shown at all. Both are compared before the text and the image list
        are built, rather than after: building them was the cost, and the
        comparison that followed only ever found them equal. Measured in a
        battle on 2026-12-17, with the markers shown rather than waiting for
        Alt: 12.5 ms of the game thread a second, where the same ten ticks
        now take what the comparison costs.
        """
        ours = _ids(manager)
        plugin = manager.getPlugin('vehicles')
        if not ours or plugin is None:
            return False
        self._reload_view_if_changed(manager, ours)
        from unicum.statistics.battle.drawing import _arena
        arena = _arena()
        # A vehicle id means nothing outside the battle that issued it, and
        # this object lives for the whole client session: the cache has to go
        # when the battle does, or a later battle finds an id it has seen
        # before and draws the earlier battle's player on it -- their rating,
        # and their team deciding whether to draw them at all. Weakly held so
        # that keeping the comparison does not keep the arena.
        seen = self._arena_seen() if self._arena_seen is not None else None
        if seen is not arena:
            self._vehicles = {}
            self._arena_seen = weakref.ref(arena) if arena is not None else None
        sent = _sent(manager)
        from unicum.core import modes
        shows = modes.team_filter(self._flags._settings)
        alt = self._flags.alt
        waits_for_nothing = not self._flags._settings.alt_only('markers') or (alt is not None and alt.down)
        for vehicle_id, marker in (getattr(plugin, '_markers', None) or {}).items():
            marker_id = marker.getMarkerID()
            if marker_id not in ours:
                continue
            about = self._about(arena, vehicle_id)
            shown = about is not None and shows(about[0]) and waits_for_nothing
            entry = self._entry(about[1] if shown else None)
            drawn = sent.get(marker_id)
            # `is` and not `==`: the lookup hands back the cached answer
            # itself, so the same object means the same answer, and a fresh
            # one that replaces it is a different object. An entry has no
            # equality of its own, so `==` would be this same comparison
            # written less plainly.
            if (not self._stale and drawn is not None
                    and drawn[0] is entry and drawn[1] == shown):
                continue
            data = (self._text(entry), _TEXT_COLOR, self._images(entry))
            if drawn is None or drawn[2] != data:
                manager.invokeMarker(marker_id, 'setUnicumData', *data)
            sent[marker_id] = (entry, shown, data)
        return True

    def _about(self, arena, vehicle_id):
        """(team, account id) for a vehicle, asked of the arena once.

        Neither can change while the battle runs, and this was read again for
        every vehicle on every tick. The pair is only kept once the account
        id is in: the arena answers for a vehicle before it knows who is in
        it, and caching that would leave the marker blank for the battle.
        """
        known = self._vehicles.get(vehicle_id)
        if known is not None:
            return known
        vInfo = arena.getVehicleInfo(vehicle_id) if arena is not None else None
        if vInfo is None:
            return None
        about = (vInfo.team, getattr(vInfo.player, 'accountDBID', None))
        if about[1]:
            self._vehicles[vehicle_id] = about
        return about

    def _reload_view_if_changed(self, manager, ours):
        stamp = _view_mtime()
        if stamp == self._view_stamp:
            return
        self._view_stamp = stamp
        _logger.info('%s changed on disk, reloading the markers view', VIEW_RES_PATH)
        # Any of our markers reloads the view for all of them.
        manager.invokeMarker(next(iter(ours)), 'reloadUnicumView')

    def _entry(self, account_id):
        """The player's answer, ANONYMOUS when there can never be one, else None.

        A marker shows the same three states the players panel does, and for
        the same reason: a row with nothing on it says nothing about why.
        """
        from unicum.core.api.entry import PLAYERS
        if not self._flags._settings.shows('battle'):
            return None
        if not account_id:
            return ANONYMOUS
        return self._flags._lookup.get(PLAYERS, account_id)

    def _absent(self, entry):
        """The word standing in for this marker's rating, or None to draw it.

        `ANONYMOUS` is this module's own sentinel: `_entry` folds "will not
        be named" into the entry rather than carrying the account id down
        here. Unfolded for `absent_word`, which asks the question every
        surface asks and is the only place that answers it.
        """
        anonymous = entry is ANONYMOUS
        if anonymous:
            entry = None
        value = (None if entry is None
                 else self._flags._settings.rating(entry, 'battle'))
        return absent_word(anonymous, entry, value,
                           self._flags._settings.metric('battle') is not None)

    def _images(self, entry):
        """The badge then the flags, as "path|width|height|space after" joined by ";".

        The view draws them in place of the text once they are all loaded.
        A flag the client cannot resolve is left out; a rating without a
        badge keeps the text alone.
        """
        settings = self._flags._settings
        word = self._absent(entry)
        if word is not None:
            found = self._flags._badges.absent(word)
            return '%s|%d|%d|%d' % (found + (_BADGE_SPACE,)) if found else ''
        images = []
        rating = settings.rating(entry, 'battle')
        if rating is not None:
            badge = self._flags._badges.image(settings.metric('battle'), rating)
            if badge is None:
                return ''
            images.append(badge + (_BADGE_SPACE,))
        if settings.shows_flags('battle'):
            for code in entry.flags[:settings['maxFlags']]:
                flag = self._flags._textures.image(code)
                if flag is not None:
                    images.append(flag + (_FLAG_SPACE,))
        return ';'.join('%s|%d|%d|%d' % image for image in images)

    def _text(self, entry):
        """The rating then the flags' codes, as plain text, or ''."""
        settings = self._flags._settings
        word = self._absent(entry)
        if word is not None:
            return word
        parts = []
        rating = settings.rating(entry, 'battle')
        if rating is not None:
            parts.append('%d' % round(rating))
        if settings.shows_flags('battle'):
            parts.extend(entry.flags[:settings['maxFlags']])
        return u'  '.join(parts)


def _ready_handler(logger=_logger):
    """What the markers movie calls to say how loading our SWFs went.

    Held by the movie, so it may outlive a reload of this module: it uses
    nothing but its arguments.
    """

    def on_ready(state, *args):
        logger.info('markers movie: %s', state)

    return on_ready


def _on_manager(manager, name, factory):
    value = getattr(manager, name, None)
    if value is None:
        value = factory()
        setattr(manager, name, value)
    return value


def _ids(manager):
    return _on_manager(manager, _IDS, set)


def _sent(manager):
    return _on_manager(manager, _SENT, dict)


def _running_managers():
    """When this module loads mid-battle: the managers with markers of ours."""
    from helpers import isPlayerAvatar
    if not isPlayerAvatar():
        return []
    managers = []
    for obj in gc.get_objects():
        # Weak proxies pass isinstance too, and cannot be referenced.
        if isinstance(obj, weakref.ProxyTypes) or not isinstance(obj, MarkersManager):
            continue
        if obj.canvas is not None and getattr(obj, _IDS, None):
            managers.append(obj)
    return managers


def _view_mtime():
    import os
    path = config.res_mods_file(VIEW_RES_PATH)
    try:
        return os.path.getmtime(path) if path else None
    except OSError:
        return None


def install(session, battle_flags):
    NameMarkers(session, battle_flags).install()
