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

from unicum.core.runtime.lobby import in_the_lobby

_logger = logging.getLogger('unicum.presence.activity')

_MAP_PREFIX = re.compile(r'^\d+_')

#: Tier 1..10 as the numeral a player reads; index 0 is unused.
_TIERS = (None, 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X')

#: ARENA_BONUS_TYPE names -> the label Discord shows for the mode. Keyed on the
#: constant's NAME and looked up with hasattr, so a name this client does not
#: define (an older build, a retired mode) is skipped rather than raising. A
#: bonus type with no entry shows no mode token at all, which beats a wrong one.
#: Ordered because nothing here overlaps, but a list keeps the intent plain.
_MODE_LABELS = (
    ('REGULAR', 'Random Battle'),
    ('RANDOM_NP2', 'Random Battle'),
    ('EPIC_RANDOM', 'Grand Battle'),
    ('RANKED', 'Ranked Battle'),
    ('EPIC_BATTLE', 'Frontline'),
    ('COMP7', 'Onslaught'),
    ('COMP7_LIGHT', 'Onslaught'),
    ('BATTLE_ROYALE_SOLO', 'Steel Hunter'),
    ('BATTLE_ROYALE_SQUAD', 'Steel Hunter'),
    ('SORTIE_2', 'Skirmish'),
    ('FORT_BATTLE_2', 'Stronghold'),
    ('CLAN', 'Clan Wars'),
    ('GLOBAL_MAP', 'Clan Wars'),
    ('MAPBOX', 'Mapbox'),
    ('WEEKEND_BRAWL', 'Brawl'),
    ('STORY_MODE_REGULAR', 'Story Mode'),
    ('STORY_MODE_ONBOARDING', 'Story Mode'),
    ('EVENT_BATTLES', 'Event Battle'),
    ('EVENT_BATTLES_2', 'Event Battle'),
    ('EVENT_RANDOM', 'Event Battle'),
    ('BOB', 'Event Battle'),
    ('TRAINING', 'Training Room'),
    ('EPIC_RANDOM_TRAINING', 'Training Room'),
    ('EPIC_BATTLE_TRAINING', 'Training Room'),
    ('TRAINING_COMP7', 'Training Room'),
    ('BATTLE_ROYALE_TRN_SOLO', 'Training Room'),
    ('BATTLE_ROYALE_TRN_SQUAD', 'Training Room'),
    ('MAPS_TRAINING', 'Training Room'),
    ('TOURNAMENT', 'Tournament'),
    ('TOURNAMENT_REGULAR', 'Tournament'),
    ('TOURNAMENT_CLAN', 'Tournament'),
    ('TOURNAMENT_EVENT', 'Tournament'),
    ('TOURNAMENT_COMP7', 'Tournament'),
)


def _join(*parts):
    """The non-empty parts joined by a middle dot, or None if there are none."""
    kept = [p for p in parts if p]
    return u' · '.join(kept) if kept else None


def _garage_line():
    """`<tank> · Tier <n>` for the garage vehicle, the tank alone, or None."""
    try:
        from CurrentVehicle import g_currentVehicle
        if not g_currentVehicle.isPresent():
            return None
        item = g_currentVehicle.item
        name = item.userName
        tier = getattr(item, 'level', None)
        if tier and 0 < tier < len(_TIERS):
            return _join(name, u'Tier %s' % _TIERS[tier])
        return name
    except Exception:
        _logger.exception('could not read the garage vehicle')
    return None


def _battle_map():
    """A readable name for the current battle's map, or None.

    `geometryName` is the client's own id, `04_himmelsdorf`; the leading index
    and the underscores are stripped so Discord shows `Himmelsdorf`. The real
    localized title is a later refinement -- this is true and readable.
    """
    try:
        import BigWorld
        player = BigWorld.player()
        arena = getattr(player, 'arena', None)
        arena_type = getattr(arena, 'arenaType', None)
        geometry = getattr(arena_type, 'geometryName', None)
        if not geometry:
            return None
        clean = _MAP_PREFIX.sub('', geometry).replace('_', ' ').strip()
        return clean.title() if clean else None
    except Exception:
        _logger.exception('could not read the battle arena')
    return None


def _mode_label():
    """A readable name for the battle's mode, or None outside a battle."""
    try:
        import BigWorld
        bonus_type = getattr(BigWorld.player(), 'arenaBonusType', None)
        if bonus_type is None:
            return None
        from constants import ARENA_BONUS_TYPE
        for name, label in _MODE_LABELS:
            if hasattr(ARENA_BONUS_TYPE, name) and bonus_type == getattr(ARENA_BONUS_TYPE, name):
                return label
    except Exception:
        _logger.exception('could not read the battle mode')
    return None


def _battle_numbers():
    """(allies_frags, enemy_frags, own_damage, alive) in a battle, or None.

    The frags are the top-bar score: how many vehicles on each side are down,
    counted the way the battle itself counts them -- a vehicle the enemy lost
    is a point for the allies. `own_damage` is the running total the efficiency
    panel shows the player, and `alive` is whether the player's own tank still
    stands, which turns the live score into a quiet `Destroyed` when it falls.
    """
    try:
        from helpers import dependency
        from skeletons.gui.battle_session import IBattleSessionProvider
        from gui.battle_control.battle_constants import PERSONAL_EFFICIENCY_TYPE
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
        damage = eff.getTotalEfficiency(PERSONAL_EFFICIENCY_TYPE.DAMAGE) if eff is not None else 0
        return (allies, enemies, int(damage or 0), bool(avatar_getter.isVehicleAlive()))
    except Exception:
        _logger.exception('could not read the battle score')
    return None


def _battle_state(numbers):
    """The state line for a battle: the live score and own damage, or Destroyed."""
    if numbers is None:
        return None
    allies, enemies, damage, alive = numbers
    dmg = u'{:,} dmg'.format(damage)
    if not alive:
        return _join(u'Destroyed', dmg)
    return _join(u'Score %d:%d' % (allies, enemies), dmg)


class Activity(object):
    """Turns the live game state into an activity dict, with a stable clock."""

    def __init__(self):
        self._key = None
        self._since = 0

    def current(self):
        """The activity dict for right now, or None when nothing is known."""
        try:
            if in_the_lobby():
                line = _garage_line()
                key = ('garage', line)
                details, state = 'In the Garage', line
            else:
                map_name = _battle_map()
                mode = _mode_label()
                # The clock's key leaves out the score on purpose: the numbers
                # move every few seconds, the battle does not, and the elapsed
                # clock should measure the battle, not the last damage tick.
                key = ('battle', map_name, mode)
                details = _join(map_name, mode) or 'In battle'
                state = _battle_state(_battle_numbers())
        except Exception:
            _logger.exception('could not read the game state')
            return None

        # The clock only restarts when the context really changed.
        if key != self._key:
            self._key = key
            self._since = int(time.time())

        activity = {'details': details, 'timestamps': {'start': self._since}}
        if state:
            activity['state'] = state
        # The brand, beside the game's name rather than in its place: a button
        # a reader can click through to the site.
        activity['buttons'] = [{'label': 'View on unicum.gg', 'url': 'https://unicum.gg'}]
        return activity
