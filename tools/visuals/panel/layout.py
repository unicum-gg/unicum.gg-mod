# -*- coding: utf-8 -*-
"""Placing one side's rows, and composing both sides of a whole screen."""
from __future__ import absolute_import

from unicum.statistics.battle.markup import markup_width

from panel.columns import marker, team_line
from panel.constants import GAP, SPACE, TEAM
from panel.headers import column_names, names_drift


def rows(model, players, ally):
    """Every row of one side, each with its two columns placed.

    The badge column is the widest badge on the side, which is what the view
    reserves; each row is then placed inside it by the mirrored rule above.
    """
    built = []
    for name, tank, entry in players:
        flags, badge = marker(model, entry)
        built.append({'name': name, 'tank': tank, 'flags': flags, 'badge': badge,
                      'badge_width': markup_width(badge),
                      'flags_width': markup_width(flags)})
    column = max([row['badge_width'] for row in built] or [0])
    flag_column = max([row['flags_width'] for row in built] or [0])
    for row in built:
        if ally:
            row['badge_x'] = GAP
            row['flags_x'] = GAP + column + SPACE
        else:
            row['badge_x'] = -GAP - row['badge_width']
            row['flags_x'] = -GAP - column - SPACE - row['flags_width']
    return built, column, flag_column


#: The three Scaleform screens VehicleMarkers draws into, and which way each
#: sends a team's two columns. `ally` is the flag that file passes to
#: `placeTeam`, and it decides the side: True puts the columns right of the
#: vehicle icon, False left of it.
#:
#: Read straight off `drawList`, `drawIcons` and `drawTable`. The players
#: panel and the loading screen hand the ally team True, so their columns
#: point at the middle of the screen, where the icon is. The Tab hands the
#: LEFT half False and the RIGHT half True, because a Tab row packs edge to
#: edge and the columns have to go outside the table instead.
#:
#: Which is how the same ally ends up with their badge right of the icon on
#: one screen and left of it on the next.
#: `header` is what that screen's team line carries, and only one of the
#: three carries a header at all: `placeAverages` is called from `drawTable`
#: and from nowhere else. A players panel has no team name field to hang one
#: on; a loading screen has one, and the average stays written in the name
#: the client set rather than being moved into a column, so there is nothing
#: for a chip to stand over.
SURFACES = (
    ('The players panel', 'drawList', (True, False), 'column',
     'Two lists, each row set at the row height times its place in the '
     'team order. The columns sit beside the vehicle icon, which is the '
     'edge nearest the middle of the screen. It has no team name field, so '
     "its average is worked out from the roster instead and drawn in the "
     'band over the rows, with the names of the columns above it.'),
    ('The Tab screen', 'drawTable', (False, True), 'column',
     'One collection of icons for both teams, split by which side of the '
     "screen's middle each sits on. A row packs edge to edge, so the "
     "columns go outside the table. The only screen that calls "
     "`placeAverages`: each team's average is moved out of its name into "
     'its badge column, the sign goes where the flags go, and the chips '
     'that name the columns stand over it.'),
    ('The loading screen', 'drawIcons', (True, False), 'in-name',
     'Two collections of icons, allies and enemies, placed the same way as '
     'the players panel. Its team names carry the average inside the name '
     'the client set, written there by Python, and the view only takes it '
     'back out while the screen waits for Alt. Nothing is moved into a '
     'column, so the average reads as a sentence while the columns beside '
     'it are named like columns.'),
)


def surface(model, players, allies_ally, enemies_ally, header='none'):
    """Both sides of one screen, each placed by the flag that screen uses.

    `header` is what the team line carries: 'column' for the Tab, which is
    the only screen that moves the average into the badge column and names
    it; 'in-name' for the loading screen, which leaves it written in the
    team name; 'none' for the players panel, which has no team line.
    """
    allies, ally_column, ally_flags = rows(model, players[:TEAM], allies_ally)
    enemies, enemy_column, enemy_flags = rows(model, players[TEAM:], enemies_ally)
    out = []
    for title, team, built, column, flags, ally in (
            ('Allies', players[:TEAM], allies, ally_column, ally_flags, allies_ally),
            ('Enemies', players[TEAM:], enemies, enemy_column, enemy_flags, enemies_ally)):
        sign, parts = team_line(model, [e for _, _, e in team])
        names = column_names(model)
        out.append({'title': title, 'ally': ally, 'rows': built,
                    'column': column, 'flags': flags, 'header': header,
                    'average': (sign, parts), 'names': names,
                    'drift': names_drift(model, names)})
    return tuple(out)
