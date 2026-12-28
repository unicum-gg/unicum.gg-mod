# -*- coding: utf-8 -*-
"""Per battle mode, whose ratings it shows: allies, enemies, both or neither."""
from __future__ import absolute_import

from checks.common import check


def check_battle_modes(workdir):
    """Per mode, allies and enemies are switched apart, and survive a partial change."""
    import os
    from unicum.core.modes import mode_of, wg_mode_of
    from unicum.core.runtime.session import Session
    from unicum.core.settings import MODES, Settings, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.labels import TEAM_CHOICES
    # `modes` is a Statistics key now (whose ratings a battle of each kind
    # shows), so the section is registered and threaded as a client with the
    # archive has it, and the store is read through the Reader the surfaces get.
    from unicum.statistics.settings import SECTION as statistics_section
    from unicum.statistics.reading import Reader
    S = (statistics_section,)

    class Bonus(object):
        REGULAR = 1
        RANKED = 22
        COMP7 = 43
        COMP7_LIGHT = 49
        SORTIE_2 = 20
        EPIC_BATTLE = 27
        TRAINING = 2
        EPIC_RANDOM = 24
        FORT_BATTLE_2 = 21

    check('a bonus type tells its mode apart',
          [mode_of(t, Bonus) for t in (1, 22, 43, 49, 20, 27, 2, 999)] ==
          ['random', 'ranked', 'onslaught', 'onslaught', 'stronghold', 'frontline', 'training', 'other'])

    # Which Wargaming block a per-vehicle figure is read from. Grand
    # Battles is the case worth a check of its own: this mod counts it as
    # random, because it is the random queue's own 30v30, while Wargaming
    # keeps a separate `epic` block for it -- and Frontline, which the game
    # also calls epic something, has no block at all.
    check('a bonus type names the block its figures come from',
          [wg_mode_of(t, Bonus) for t in (1, 24, 20, 21, 27, 22, 43, 2, 999)] ==
          ['random', 'epic', 'stronghold_skirmish', 'stronghold_defense',
           None, None, None, None, None])

    values = validate({}, S)
    check('every mode shows both teams by default',
          all(values['modes'][mode] == {'allies': True, 'enemies': True} for mode in MODES))

    store = os.path.join(workdir, 'modes-check', 'settings.json')
    store_obj = Settings(Session(generation=0), store=store)
    store_obj.add_section(statistics_section)
    settings = Reader(store_obj)
    settings.update({'modes': {'ranked': {'enemies': False}}})
    check('hiding the enemies of one mode keeps its allies and the other modes',
          not settings.shows_team('ranked', False) and settings.shows_team('ranked', True)
          and settings.shows_team('random', False))
    check('a mode it does not know follows "other"', settings.shows_team('seasonal', False))

    window = to_window(settings.values(), sections=S)
    check('a mode is one choice of teams in the window',
          TEAM_CHOICES[window['modeRanked']][0] == 'Allies only'
          and TEAM_CHOICES[window['modeOnslaught']][0] == 'Both teams')
    check('every choice of teams reads back to its two switches',
          [from_window({'modeRandom': index}, sections=S)['modes']['random'] for index in range(len(TEAM_CHOICES))]
          == [{'allies': a, 'enemies': e} for _, a, e in TEAM_CHOICES]
          and 'modes' not in from_window({'modeRandom': 7}, sections=S)
          and 'modes' not in from_window({'modeRandom': True}, sections=S))
    check('and read back to the same settings',
          validate(dict(settings.values(), **from_window(window, sections=S)), S) == settings.values())
