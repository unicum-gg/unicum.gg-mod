# -*- coding: utf-8 -*-
"""The battle players panel, both teams, as the mod actually places it.

    python2.7 tools/visuals/panel.py --game "C:/Games/World_of_Tanks_EU"

The board (board.py) shows one row at a time. This shows fifteen a side,
which is the only way the thing that matters shows up: a column of badges is
either a column or it is not, and one row never says which.

The geometry is not invented. It is the one VehicleMarkers.as uses, read off
that file and named here, including the part that is easy to miss: the two
columns are MIRRORED. Allies carry them to the right of the vehicle icon,
enemies to the left, each hugging the side nearest the icon, because the icon
is the edge nearest the middle of the screen.

    badgeX = ally ? local + GAP : local - GAP - badgeWidth
    flagsX = ally ? local + GAP + badges + SPACE
                  : local - GAP - badges - SPACE - flagsWidth

`badges` there is the team's badge COLUMN, the widest of them; `badgeWidth`
is this row's own. On the ally side a narrow badge therefore sits flush left
in its column, and on the enemy side flush right. Python has usually padded
them all to one width before they arrive, so the two agree and nothing
moves; where it has not -- a rating past MAX_VALUE falls back to bare digits
that are never padded -- this is where the row slips, and on which side.

The vehicle icon is a stand-in of a stated width, not the client's art: the
real one is measured at runtime and whatever is on that side of the row
(health bars, pings, spotted marks) pushes the columns further out. What is
exact here is everything of ours.
"""
from __future__ import absolute_import

import optparse
import os
import random
import shutil
import sys
import tempfile

import board_env  # noqa: F401  (registers the client stand-ins)
import board
import board_page
import board_rows

from unicum.core import badges as badge_names
from unicum.statistics.battle.markup import (ANON, UNKNOWN, WAITING, markup_width,
                                             padded, row_width)

#: VehicleMarkers.as, named there and named here. Between the icon's edge and
#: the badge column; between the badge column and the flags column; a
#: TextField's gutter before its first image; and a row.
GAP = 6
SPACE = 4
GUTTER = 2
HEIGHT = 20

#: What the client puts on the team name's line in front of its average.
AVERAGE_SIGN = u'\u00d8'

#: A stand-in for the vehicle icon, which the real view measures at runtime.
ICON_WIDTH = 78

#: Fifteen a side, which is what makes a column a column.
TEAM = 15

#: Invented, and chosen to cover what a roster does: every band, somebody the
#: server will not name, somebody whose answer has not landed, and somebody
#: answered with no figure for the chosen metric.
NAMES = (
    'Kretek_PL', 'LaBaguette', 'Panzerfrosch', 'ShellShock_', 'vbd_Tomas',
    'Nordlys', 'xX_Hetzer_Xx', 'ArmoredOtter', 'RicochetRita', 'Ferdinand88',
    'CzechMate', 'Ivanhoe_UK', 'Mad_Merkava', 'PiouPiou', 'Smok',
    'Bamboozler', 'TigerLily', 'Rammstein_EU', 'derp_gun', 'Kaiserschmarrn',
    'Vlaam', 'TundraFox', 'HEATseeker', 'Bruno_BE', 'pixelpanzer',
    'Klapka', 'SilentTrack', 'Hullbreaker', 'NoobTube', 'Zwiebel',
)

TANKS = (
    'Obj. 140', 'E 100', 'T110E4', 'Bat.-Chatillon 25 t', 'FV4202',
    'TVP T 50/51', 'Strv 103B', 'Maus', 'Obj. 268/4', '113',
    'Leopard 1', 'IS-7', 'AMX 50 B', '60TP', 'Progetto 65',
)

COUNTRIES = (['PL'], ['FR'], ['DE'], ['GB'], ['CZ'], ['SE'], ['DE', 'PL'],
             ['NL'], ['ES'], [], ['CZ'], ['GB'], ['FR', 'BE'], ['UA'], ['IT'])


def roster(seed):
    """Thirty players, with the states a real roster carries mixed in."""
    random.seed(seed)
    out = []
    for index in range(TEAM * 2):
        name = NAMES[index % len(NAMES)]
        tank = TANKS[index % len(TANKS)]
        flags = COUNTRIES[index % len(COUNTRIES)]
        if index == 4:
            out.append((name, tank, 'anonymous'))          # never named
        elif index == 9:
            out.append((name, tank, None))                 # no answer yet
        elif index == 17:
            out.append((name, tank, board_rows.player(     # answered, no rating
                name, None, 48.0, 2100, flags)))
        else:
            out.append((name, tank, board_rows.player(
                name, random.randint(300, 3100),
                random.uniform(43.0, 64.0),
                random.randint(600, 90000), flags)))
    return out


def marker(model, entry):
    """(flags markup, badge markup), as `Drawing._marker` returns them.

    The two columns the view is given per vehicle. The badge column is the
    rating and the extras together, which is why a 'badge' here is wider
    than one badge.

    Note the one row that does not go through `_row`: a player the server
    will not name returns its ANO slot and nothing else, so it is the only
    row on the side that is not made up to the full width of the columns.
    Every other row is, the one still waiting for an answer included, whose
    two empty slots are drawn at their columns' widths.
    """
    drawer, found, widths = model['drawer'], model['found'], model['widths']
    width = widths.get('rating', 0)
    if entry == 'anonymous':
        return u'', drawer.absent_markup(ANON, width)
    flags = u''
    if entry is not None and found.shows_flags('battle') and model.get('cache'):
        flags = model['cache'].markup(entry, found['maxFlags'])
    word = (WAITING if entry is None else
            UNKNOWN if found.rating(entry, 'battle') is None else None)
    rating = (drawer.absent_markup(word, width) if word
              else drawer.rating(entry, found, 'battle', width))
    badge = rating + drawer.extras(entry, found, 'battle', compact=True,
                                   widths=widths)
    return flags, padded(badge, row_width(widths), drawer.spacer)


def team_line(model, entries):
    """The team name's line: its name, the average sign, then its averages.

    `TeamNamesHtml.AVERAGE` reads exactly this shape back off the field, so
    the sign is not decoration: it is the boundary the view splits on.
    """
    drawer, found = model['drawer'], model['found']
    known = [e for e in entries if e not in ('anonymous', None)
             and found.rating(e, 'battle') is not None]
    if not known:
        return u'', []
    ratings = [found.rating(e, 'battle') for e in known]
    winrates = [e.stat('winrate', found.extra('winrate', 'battle')) for e in known]
    winrates = [w for w in winrates if w is not None]
    battles = [e.stat('battles', found.extra('battles', 'battle')) for e in known]
    battles = [b for b in battles if b is not None]
    return AVERAGE_SIGN, board_rows.team_average(
        drawer, found,
        sum(ratings) / float(len(ratings)),
        sum(winrates) / float(len(winrates)) if winrates else None,
        sum(battles) / float(len(battles)) if battles else None)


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


def main(argv=None):
    import panel_page
    parser = optparse.OptionParser(usage='%prog --game DIR [--out FILE]')
    parser.add_option('--game', default='C:/Games/World_of_Tanks_EU')
    parser.add_option('--out', default=os.path.join(board_env.ROOT, 'build',
                                                    'visuals', 'panel.html'))
    options, _ = parser.parse_args(argv)
    scratch = tempfile.mkdtemp(prefix='unicum-panel-')
    try:
        model = board.model(options.game, scratch)
        players = roster(11)
        allies, ally_column, ally_flags = rows(model, players[:TEAM], True)
        enemies, enemy_column, enemy_flags = rows(model, players[TEAM:], False)
        sides = (
            {'title': 'Allies', 'ally': True, 'rows': allies,
             'column': ally_column, 'flags': ally_flags,
             'average': team_line(model, [e for _, _, e in players[:TEAM]])},
            {'title': 'Enemies', 'ally': False, 'rows': enemies,
             'column': enemy_column, 'flags': enemy_flags,
             'average': team_line(model, [e for _, _, e in players[TEAM:]])},
        )
        html = panel_page.page(model, sides)
        directory = os.path.dirname(options.out)
        if directory and not os.path.isdir(directory):
            os.makedirs(directory)
        with open(options.out, 'wb') as handle:
            handle.write(html.encode('utf-8'))
        print('%s: ally column %d px, enemy column %d px'
              % (options.out, ally_column, enemy_column))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
