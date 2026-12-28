# -*- coding: utf-8 -*-
"""The battle surfaces: the stats-exchange panels, the team order the client
sends, and the markers drawn beside a vehicle icon."""
from __future__ import absolute_import

from checks.common import SAMPLE_PLAYERS, check
from checks.fakes import (
    Comp7VehicleInfoComponent,
    FakeStatisticsController,
    FakeVInfo,
    FakeVehicleInfoComponent,
    SENTINEL_REGION)


def check_battle_panels():
    """Battle names get flags in the stats exchange, and only there.

    Uses the first sample player, whose language check_contacts_redraw
    already resolved.
    """
    component = FakeVehicleInfoComponent()
    component.addVehicleInfo(FakeVInfo(SAMPLE_PLAYERS[0]), None)
    region = component.get()['region']
    if region == SENTINEL_REGION:
        print('skip no language came back, battle panels not checked')
        return
    check('a battle player gets flags after the region the client set',
          region.startswith(SENTINEL_REGION + ' <IMG SRC="img://gui/maps/icons/unicum/flags/'))

    stats = FakeStatisticsController(SAMPLE_PLAYERS[0], 1)
    stats.invalidateArenaInfo()
    check('the ally team name gains its average WNX as plain text',
          stats.arena_info['allyTeamName'].startswith(u'DOUBT  Ø '))
    # The line over a team reads as the lines under it: the same two
    # figures in the same order. A side's win rate was the one the rows
    # had and the team name did not.
    check('and the average win rate beside it, since the rows show one',
          u'%' in stats.arena_info['allyTeamName'])
    check('a team with no known rating keeps its name as it was',
          stats.arena_info['enemyTeamName'] == 'SMTHG')

    onslaught = Comp7VehicleInfoComponent()
    onslaught.addVehicleInfo(FakeVInfo(SAMPLE_PLAYERS[0]), None)
    check('onslaught players get flags too, through the base builder',
          '<IMG SRC="img://gui/maps/icons/unicum/flags/' in onslaught.get()['region']
          and onslaught.get()['role'] == 'assault')


def check_team_order():
    """The order the client sends each team's screens in is kept, and wins."""
    from unicum.statistics.battle.flags import BattleFlags
    flags = BattleFlags(None, None, None, None, None)
    flags._keep_order({'leftItemsIDs': [3, 1, 2], 'rightItemsIDs': 'not a list'})
    check('a team order the client sends is kept', flags._order['leftItemsIDs'] == [3, 1, 2])
    check('and marked as received, so the default order does not replace it',
          flags._received == set(['leftItemsIDs']))
    flags._keep_order({'leftItemsIDs': []})
    check('an empty team from the client is an order too', flags._order['leftItemsIDs'] == []
          and 'leftItemsIDs' in flags._received)

    from unicum.statistics.battle.drawing import _ORDERED
    check('every exchange the client sorts is read, frags included',
          set(['as_setFragsS', 'as_updateVehiclesStatsS', 'as_updateVehicleStatusS']) <= set(_ORDERED))


def check_icon_markers():
    """The markers drawn beside a vehicle icon, and the width they take."""
    from unicum.statistics.battle.markup import icon_markers, markup_width
    flag = '<IMG SRC="img://f/fr.png" width="16" height="12" vspace="-3"/>'
    badge = '<IMG SRC="img://b/wnx/1234.png" width="38" height="12" vspace="-3"/>'
    check('the badge and the flags come apart, each with its width',
          icon_markers(' ' + flag + flag, ' ' + badge) == [badge, 38, flag + flag, 32])
    check('a bare number is counted by its digits', markup_width('1234') == 28)
    check('no badge leaves an empty badge column', icon_markers(' ' + flag, '') == ['', 0, flag, 16])
