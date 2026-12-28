# -*- coding: utf-8 -*-
"""Shared by the battle checks: the sample results and arena, and the fake
client the reporter and routing checks drive.

The sample data and the doubles live here rather than in any one check module
because more than one of them reads the data (`extract`, `squads`, `reporter`)
and drives the fakes (`reporter`, `routing`).
"""
from __future__ import absolute_import


# A real battle's results, trimmed to what the extractor reads, out of
# 20260926_2141_ussr-R97_Object_140_59_asia_great_wall.wotreplay. Real rather
# than invented because the two values this file most needs to be right about
# are counter-intuitive and both appear here: a survivor's `deathReason` is -1
# and NOT 0 (0 is a real reason, and the commonest one), and a casualty's
# `health` is NEGATIVE on the shot that overkills them.
#
# The map name, the gameplay and the client version are not in the results.
# They are in a replay's meta block, which is why `payload` takes them: this
# battle's were '59_asia_great_wall', 'ctf' and v.2.4.0.1.
RESULTS = {
    'arenaUniqueID': 19011738950705142,
    'common': {'arenaCreateTime': 1790451702,
               'arenaTypeID': 54,
               'bonusType': 1,
               'duration': 245,
               'finishReason': 1,
               'winnerTeam': 1},
    'personal': {'avatar': {'replayURL': 'recordings/eu_2.4.0_3-EU-202-20260926/'
                                         '1790451702.EU.202.19011738950705142.'
                                         '59_asia_great_wall.wotsrvreplay'}},
    'vehicles': {
        '13089208': [{'accountDBID': 531280131, 'team': 1, 'typeCompDescr': 6209,
                      'damageDealt': 4374, 'damageAssistedRadio': 0,
                      'damageAssistedTrack': 59, 'damageAssistedStun': 0,
                      'damageBlockedByArmor': 0, 'damageReceived': 0,
                      'shots': 18, 'directHits': 14, 'piercings': 11, 'spotted': 0,
                      'kills': 1, 'lifeTime': 244, 'deathReason': -1,
                      'capturePoints': 0, 'xp': 892, 'credits': 38307,
                      'health': 2200, 'maxHealth': 2200}],
        '13089212': [{'accountDBID': 595280968, 'team': 2, 'typeCompDescr': 8545,
                      'damageDealt': 872, 'damageAssistedRadio': 0,
                      'damageAssistedTrack': 0, 'damageAssistedStun': 0,
                      'damageBlockedByArmor': 0, 'damageReceived': 2500,
                      'shots': 4, 'directHits': 2, 'piercings': 2, 'spotted': 0,
                      'kills': 0, 'lifeTime': 110, 'deathReason': 0,
                      'capturePoints': 0, 'xp': 36, 'credits': 10487,
                      'health': -3, 'maxHealth': 2500}],
    },
}

ARENA = ('59_asia_great_wall', 'ctf')


class _FakeSession(object):
    """Enough of the session for the reporter, remembering what it was asked."""

    def __init__(self):
        self.patched = []
        self.subscribed = []
        self.scheduled = []
        self.fetched = []

    def patch(self, holder, name, build):
        original = getattr(holder, name)
        replacement = build(original)
        setattr(holder, name, replacement)
        self.patched.append((holder, name, original))
        return replacement

    def subscribe(self, event, handler):
        self.subscribed.append(handler)
        return handler

    def callback(self, delay, func):
        self.scheduled.append((delay, func))

    def fetch(self, url, callback, **kwargs):
        self.fetched.append((url, callback, kwargs))


class _Settings(object):
    """The store as the reporter reads it: one answer and one subscription.

    `on_change` is how unticking the box drops the queue, so the double has
    to carry it; `tell` is how a check moves the box and says so, which is
    what the real store does when settings.json changes.
    """

    def __init__(self, sends=True):
        self.sends = sends
        self._listeners = []

    def sends_battles(self):
        return self.sends

    def on_change(self, listener):
        self._listeners.append(listener)

    def tell(self, sends):
        self.sends = sends
        for listener in self._listeners:
            listener()


class _Arena(object):
    """What ArenaType.g_cache hands back, as far as this module reads it."""

    geometryName = '59_asia_great_wall'
    gameplayName = 'ctf'


def _with_arena_cache():
    """Stub ArenaType so the extractor can name the sample battle's map.

    The map's name is not in the results, it is in the client's arena cache,
    which the fake client has no reason to carry. Without it `payload` is
    right to refuse the battle, and the reporter check would be testing that
    refusal rather than the patch.
    """
    import sys
    import types
    module = sys.modules.get('ArenaType')
    if module is None:
        module = types.ModuleType('ArenaType')
        sys.modules['ArenaType'] = module
    module.g_cache = {RESULTS['common']['arenaTypeID']: _Arena()}
    return module


def _with_message_types(types):
    """Stub the client's map of battle result message types.

    `_is_battle_results` reads it per message, for the reason written there:
    the modes register their own types while the client starts, so the random
    battle's 2 is the only one a constant would catch.
    """
    import sys
    import types as modules
    module = sys.modules.get('battle_results')
    if module is None:
        module = modules.ModuleType('battle_results')
        sys.modules['battle_results'] = module
    module.ARENA_BONUS_TYPE_TO_SM_TYPE_BATTLE_RESULT = types
    return module


def _with_player_account(is_player):
    """Stub `helpers.isPlayerAccount`, which decides whether the cache exists.

    The results cache hangs off the Account, so a battle announced before the
    garage has nowhere to be asked about.
    """
    import sys
    import types as modules
    module = sys.modules.get('helpers')
    if module is None:
        module = modules.ModuleType('helpers')
        sys.modules['helpers'] = module
    module.isPlayerAccount = lambda: is_player
    return module


class _Announcement(object):
    """A service channel message, as the messenger hands one over."""

    def __init__(self, type_, arena_id):
        self.type = type_
        self.data = {'arenaUniqueID': arena_id}


class _Link(object):
    """The account signed in and the secret that belongs to it, as GameLink gives them.

    One object for both, because that is the point: a double that could answer
    a different account from the secret it hands over would let the check pass
    on a mod that signs one account's work with another's link.
    """

    def __init__(self, account='7', secrets=None):
        self.signed_in = account
        self._secrets = secrets if secrets is not None else {'7': 'secret-7', '9': 'secret-9'}

    @property
    def secret(self):
        return self._secrets.get(self.signed_in)

    def credential(self):
        return self.signed_in, self._secrets.get(self.signed_in)

    def sign_in(self, account):
        self.signed_in = account
