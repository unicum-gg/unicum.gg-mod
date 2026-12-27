# -*- coding: utf-8 -*-
"""What the player is doing, as a Discord activity dict.

Two contexts: the garage, with the tank the player is sitting in and its tier,
and a battle, with its map, its mode, the live frag score and the player's own
damage. `rpc.py` sends whatever this returns and resends only when it changes,
so three things matter here. One, every read is wrapped: a client that cannot
answer (no vehicle yet, an arena still loading) gives a smaller activity, never
an exception that would stop the thread. Two, the `start` timestamp -- the
elapsed time Discord shows -- is held STABLE for as long as the CONTEXT is the
same (garage/tank, or battle/map/mode), so the live score changing does not
reset the clock to zero each poll. Three, the clock's context key deliberately
leaves out the volatile numbers for exactly that reason.

Fair play: this reads only the player's own garage, the battle's own map and
mode, the frag score every player already sees on the battle's top bar, and the
player's OWN damage. Nothing about who did what to whom, nothing about any
other player.
"""
from __future__ import absolute_import

import logging
import re
import time

from unicum.core.runtime.lobby import in_a_battle, in_the_lobby

_logger = logging.getLogger('unicum.discord.activity')

_MAP_PREFIX = re.compile(r'^\d+_')


def _join(*parts):
    """The non-empty parts joined by a middle dot, or None if there are none."""
    kept = [p for p in parts if p]
    return u' · '.join(kept) if kept else None


def _garage_line():
    """`<tank> · Tier <n>` for the garage vehicle, the tank alone, or None.

    The numeral is the client's own `int2roman`, so XI and anything past it
    read right with no tier table here to fall out of date.
    """
    try:
        from CurrentVehicle import g_currentVehicle
        if not g_currentVehicle.isPresent():
            return None
        item = g_currentVehicle.item
        name = item.userName
        tier = getattr(item, 'level', None)
        if tier and tier > 0:
            from helpers import int2roman
            return _join(name, u'Tier %s' % int2roman(tier))
        return name
    except Exception:
        _logger.exception('could not read the garage vehicle')
    return None


def _battle_map():
    """The battle map's name as the player reads it, or None.

    The real localised title -- `Klondike` -- not the geometry codename behind
    it -- `er_alaska` -- which the two often differ from. `arenaType.name` is
    the client's own title (a key it resolves, or an already-resolved string;
    `makeString` handles both). The geometry codename, cleaned, is only the
    fallback for when the client cannot resolve the title.
    """
    try:
        import BigWorld
        from helpers import i18n
        arena = getattr(BigWorld.player(), 'arena', None)
        arena_type = getattr(arena, 'arenaType', None)
        if arena_type is None:
            return None
        title = i18n.makeString(getattr(arena_type, 'name', '') or '')
        if title and not title.startswith('#'):
            return title
        geometry = getattr(arena_type, 'geometryName', None)
        if geometry:
            clean = _MAP_PREFIX.sub('', geometry).replace('_', ' ').strip()
            return clean.title() if clean else None
    except Exception:
        _logger.exception('could not read the battle arena')
    return None


def _mode_label():
    """The battle's mode, in the client's own words, or None outside a battle.

    Taken the way the battle results take it: a random battle reads as its
    gameplay (Standard Battle, Encounter, Assault), everything else as the
    name the loading screen gives its GUI type. Both are the client's own
    localised strings, so there is no mode table here to drift from the game
    or to miss a mode the client gained after it was written. The name follows
    the client's language, which is the one the player already reads in game.
    """
    try:
        import BigWorld
        from helpers import i18n
        from constants import ARENA_GUI_TYPE
        arena = getattr(BigWorld.player(), 'arena', None)
        gui_type = getattr(arena, 'guiType', None)
        if gui_type is None:
            return None
        arena_type = getattr(arena, 'arenaType', None)
        if gui_type in ARENA_GUI_TYPE.RANDOM_RANGE and arena_type is not None:
            key = '#arenas:type/%s/name' % arena_type.gameplayName
        else:
            key = '#menu:loading/battleTypes/%d' % gui_type
        name = i18n.makeString(key)
        # A key the client cannot resolve comes back unchanged (a leading '#'):
        # show no mode rather than a raw resource path.
        if name and not name.startswith('#'):
            return name
    except Exception:
        _logger.exception('could not read the battle mode')
    return None


def _battle_numbers():
    """A dict of the live battle figures, or None outside a battle.

    Keys: `allies`/`enemies` (the top-bar frag score, counted the way the
    battle counts it -- a downed enemy is a point for us), `kills` (the
    player's own frags), `combined` (damage dealt plus assisted, the number
    players actually chase), `hp` (health left, or None until it is known) and
    `alive`. Only the player's own figures and the frags everyone can see.
    """
    try:
        from helpers import dependency
        from skeletons.gui.battle_session import IBattleSessionProvider
        from gui.battle_control.battle_constants import PERSONAL_EFFICIENCY_TYPE, VEHICLE_VIEW_STATE
        from gui.battle_control.arena_info import vos_collections
        from gui.battle_control import avatar_getter
        session = dependency.instance(IBattleSessionProvider)
        arena_dp = session.getArenaDP()
        if arena_dp is None:
            return None
        allies = enemies = 0
        for is_enemy, team in arena_dp.getTeamIDsIterator():
            down = sum(1 for vo in vos_collections.TeamVehiclesInfoCollection(team).iterator(arena_dp)
                       if not vo.isAlive())
            if is_enemy:
                allies += down     # an enemy that is down is a point for us
            else:
                enemies += down
        eff = session.shared.personalEfficiencyCtrl
        combined = 0
        if eff is not None:
            combined = (int(eff.getTotalEfficiency(PERSONAL_EFFICIENCY_TYPE.DAMAGE) or 0)
                        + int(eff.getTotalEfficiency(PERSONAL_EFFICIENCY_TYPE.ASSIST_DAMAGE) or 0))
        kills = int(getattr(arena_dp.getVehicleStats(), 'frags', 0) or 0)
        hp = None
        vstate = session.shared.vehicleState
        if vstate is not None:
            value = vstate.getStateValue(VEHICLE_VIEW_STATE.HEALTH)
            if value is not None and value > 0:
                hp = int(value)
        return {'allies': allies, 'enemies': enemies, 'combined': combined,
                'kills': kills, 'hp': hp, 'alive': bool(avatar_getter.isVehicleAlive())}
    except Exception:
        _logger.exception('could not read the battle figures')
    return None


def _battle_tank():
    """The short name of the tank the player is in this battle, or None."""
    try:
        from helpers import dependency
        from skeletons.gui.battle_session import IBattleSessionProvider
        arena_dp = dependency.instance(IBattleSessionProvider).getArenaDP()
        if arena_dp is None:
            return None
        vtype = getattr(arena_dp.getVehicleInfo(), 'vehicleType', None)
        name = getattr(vtype, 'shortName', None) or getattr(vtype, 'name', None)
        return name or None
    except Exception:
        _logger.exception('could not read the battle vehicle')
    return None


def _arena_period():
    """`(in_countdown, countdown_end)`: whether the arena is in its pre-battle
    countdown, and the Unix time the battle begins (for a Discord countdown) or
    None. `(False, None)` outside a countdown or when there is no arena.
    """
    try:
        import BigWorld
        from constants import ARENA_PERIOD
        arena = getattr(BigWorld.player(), 'arena', None)
        if getattr(arena, 'period', None) != ARENA_PERIOD.PREBATTLE:
            return (False, None)
        end = None
        period_end = getattr(arena, 'periodEndTime', 0)
        if period_end:
            remaining = period_end - BigWorld.serverTime()
            if remaining > 0:
                # periodEndTime is in the server's time base; turn it into the
                # Unix time Discord counts down to.
                end = int(time.time() + remaining)
        return (True, end)
    except Exception:
        _logger.exception('could not read the arena period')
    return (False, None)


def _battle_state(numbers, show):
    """The state line for a battle: the live figures, or Destroyed once down.

    `show` is the player's Discord switches; each figure is drawn only while
    its own switch is on, so one can be kept off the card without the rest.
    """
    if numbers is None:
        return None
    k = numbers['kills']
    kills = (u'%d kill%s' % (k, '' if k == 1 else 's')) if (k and show.get('kills', True)) else None
    combined = u'{:,} dmg'.format(numbers['combined']) if show.get('damage', True) else None
    if not numbers['alive']:
        return _join(u'Destroyed', kills, combined)
    score = (u'Score %d:%d' % (numbers['allies'], numbers['enemies'])) if show.get('score', True) else None
    hp = (u'{:,} HP'.format(numbers['hp']) if (numbers['hp'] and show.get('health', True)) else None)
    return _join(score, kills, combined, hp)


def _searching():
    """True when the player has pressed Battle and waits in the matchmaker.

    The lobby is still the lobby while the queue spins, so this is what tells a
    search apart from sitting in the garage. It asks the client's own prebattle
    dispatcher -- the object the Battle button itself drives -- rather than
    reading any one queue's own flag.
    """
    try:
        from gui.prb_control.dispatcher import g_prbLoader
        dispatcher = g_prbLoader.getDispatcher()
        if dispatcher is None:
            return False
        entity = dispatcher.getEntity()
        return bool(entity is not None and entity.isInQueue())
    except Exception:
        _logger.exception('could not read the matchmaker state')
    return False


def _unit_state():
    """`(label, filled, slots)` when the player is in a lobby group -- a
    platoon, a training room, a detachment -- or None when flying solo.

    The count is the client's own: the players in the unit over its roster's
    slots. The label leans on the prebattle type, of which there is only a
    short, fixed list; an unlisted one still reads as a platoon rather than
    breaking, and the count -- the part that matters -- is always exact.
    """
    try:
        from gui.prb_control.dispatcher import g_prbLoader
        from constants import PREBATTLE_TYPE
        dispatcher = g_prbLoader.getDispatcher()
        if dispatcher is None:
            return None
        state = dispatcher.getFunctionalState()
        if not state.isInUnit():
            return None
        entity = dispatcher.getEntity()
        filled = len(entity.getPlayers())
        slots = entity.getRosterSettings().getMaxSlots()
        if filled <= 0 or slots <= 0:
            return None
        training = (PREBATTLE_TYPE.TRAINING, PREBATTLE_TYPE.EPIC_TRAINING,
                    PREBATTLE_TYPE.MAPS_TRAINING, PREBATTLE_TYPE.RTS_TRAINING)
        if state.entityTypeID in training:
            label = 'In a Training Room'
        elif state.entityTypeID == PREBATTLE_TYPE.STRONGHOLD:
            label = 'In a Stronghold detachment'
        else:
            label = 'In a Platoon'
        return (label, filled, slots)
    except Exception:
        _logger.exception('could not read the lobby group')
    return None


class Activity(object):
    """Turns the live game state into an activity dict, with a stable clock."""

    def __init__(self, settings):
        self._settings = settings
        self._key = None
        self._since = 0

    def _show(self):
        """The player's Discord switches, every piece on when they cannot be read."""
        try:
            return self._settings['discord']
        except Exception:
            return {}

    def _master(self):
        """The pack-wide master switch -- the header toggle every unicum.gg page
        shows, which Twitch, the minimap, reload and the rest all honour -- on
        when it cannot be read."""
        try:
            return bool(self._settings['enabled'])
        except Exception:
            return True

    def current(self):
        """The activity dict for right now, or None when nothing is known."""
        try:
            show = self._show()
            if not self._master() or not show.get('enabled', True):
                # Two switches gate the card: the pack-wide master (the header
                # toggle every unicum.gg page shows, honoured by Twitch, the
                # minimap, reload and the rest) and Discord's own "Discord
                # presence". Off either, push nothing -- a player who silenced
                # the whole suite does not expect the one off-client surface to
                # keep broadcasting their battle.
                self._key = None
                return None
            party = None
            countdown = None
            if in_the_lobby():
                # The key is the game's context; the displayed line is that
                # context filtered by the switches. Keying off the raw line
                # keeps hiding the tank from restarting the clock.
                raw_line = _garage_line()
                line = raw_line if show.get('tank', True) else None
                unit = _unit_state() if show.get('platoon', True) else None
                if _searching():
                    # Still the lobby, but the matchmaker is spinning: say so,
                    # and keep the tank so it reads as queuing in this one.
                    key = ('searching', raw_line)
                    details, state = 'Finding a battle', line
                elif unit is not None:
                    # In a platoon, training room or detachment: name it, and
                    # show the group as Discord's own party pill.
                    label, filled, slots = unit
                    key = ('group', label, raw_line, filled, slots)
                    details, state = label, line
                    party = [filled, slots]
                else:
                    key = ('garage', raw_line)
                    details, state = 'In the Garage', line
            elif in_a_battle():
                raw_map = _battle_map()
                in_countdown, countdown = _arena_period()
                if raw_map is None and not in_countdown:
                    # The arena is not described yet: still loading in, told
                    # apart from a player who merely hid the map (which leaves
                    # the arena perfectly readable).
                    key, details, state = ('loading',), 'Loading into battle', None
                else:
                    # The raw context keys the clock; the displayed fields are
                    # that context filtered by the switches. Keying off the raw
                    # values keeps hiding the tank, map or mode from restarting
                    # the clock on a battle that has not changed.
                    raw_tank = _battle_tank()
                    raw_mode = _mode_label()
                    tank = raw_tank if show.get('tank', True) else None
                    map_name = raw_map if show.get('map', True) else None
                    mode = raw_mode if show.get('mode', True) else None
                    context = _join(tank, map_name, mode)
                    if in_countdown:
                        # The pre-battle countdown: Discord counts down to the start.
                        key = ('countdown', raw_tank, raw_map, raw_mode)
                        details, state = context or 'Entering battle', 'Battle starts soon'
                    else:
                        # The key also leaves out the figures on purpose: they
                        # move every few seconds, the battle does not, and the
                        # clock should measure the battle, not the last tick.
                        key = ('battle', raw_tank, raw_map, raw_mode)
                        details = context or 'In battle'
                        state = _battle_state(_battle_numbers(), show)
            else:
                # Neither the garage nor an avatar in an arena: the login screen.
                key, details, state = ('signing-in',), 'Signing in', None
        except Exception:
            _logger.exception('could not read the game state')
            return None

        # The clock only restarts when the context really changed.
        if key != self._key:
            self._key = key
            self._since = int(time.time())

        activity = {'details': details}
        # A countdown shows Discord's own "starts in M:SS"; everything else
        # shows the time elapsed in the current context.
        activity['timestamps'] = {'end': countdown} if countdown is not None else {'start': self._since}
        if state:
            activity['state'] = state
        if party:
            # Discord's group pill, "<filled> of <slots>". The id only has to be
            # stable within the activity; we are not wiring up join invites.
            activity['party'] = {'id': 'unicum-unit', 'size': party}
        # The brand, beside the game's name rather than in its place: a button
        # a reader can click through to the site.
        activity['buttons'] = [{'label': 'View on unicum.gg', 'url': 'https://unicum.gg'}]
        return activity
