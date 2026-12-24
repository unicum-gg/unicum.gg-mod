# -*- coding: utf-8 -*-
"""The battle players panel, both teams, as the mod actually places it.

    python tools/visuals/panel.py --game "C:/Games/World_of_Tanks_EU"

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

import sys

if sys.version_info[0] >= 3:
    # Drawn by the mod's own code, which is the client's Python 2.7. See
    # relaunch.py: this hands the whole command over and never returns.
    from relaunch import under_python27

    under_python27(__file__)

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

from unicum.statistics import badges as badge_names
from unicum.statistics.battle.markup import (absent_word, ANON, markup_width,
                                             padded, row_width)

#: VehicleMarkers.as, named there and named here. Between the icon's edge and
#: the badge column; between the badge column and the flags column; a
#: TextField's gutter before its first image; and a row.
GAP = 6
SPACE = 4
GUTTER = 2
HEIGHT = 20

#: Between two badges of the average, and between a chip and the badge it
#: names. VehicleMarkers.as again.
BADGE_GAP = 4
CAPTION_GAP = 1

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

    The row for a player the server will not name has its own branch and,
    since 2026-12-21, the same shape as the rest: a lone slot anchors by
    its own edge, and landed under the battle count on one of the sides.
    """
    drawer, found, widths = model['drawer'], model['found'], model['widths']
    width = widths.get('rating', 0)
    if entry == 'anonymous':
        return u'', (drawer.absent_markup(ANON, width)
                     + drawer.extras(None, found, 'battle', compact=True,
                                     widths=widths))
    flags = u''
    if entry is not None and found.shows_flags('battle') and model.get('cache'):
        flags = model['cache'].markup(entry, found['maxFlags'])
    word = absent_word(False, entry,
                       found.rating(entry, 'battle') if entry is not None else None,
                       found.metric('battle') is not None)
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
    # Each figure over whoever has one, which is what `averages.figures`
    # does: the three can cover different players, and a player with no
    # rating still has a win rate and a battle count. Filtered on the rating
    # alone, this page left the one answered row with no rating out of all
    # three averages and showed a line nobody's rows added up to.
    known = [e for e in entries if e not in ('anonymous', None)]
    if not known:
        return u'', []
    ratings = [found.rating(e, 'battle') for e in known]
    ratings = [r for r in ratings if r is not None]
    winrates = [e.stat('winrate', found.extra('winrate', 'battle')) for e in known]
    winrates = [w for w in winrates if w is not None]
    battles = [e.stat('battles', found.extra('battles', 'battle')) for e in known]
    battles = [b for b in battles if b is not None]
    if not (ratings or winrates or battles):
        return u'', []
    parts = board_rows.team_average(
        drawer, found,
        sum(ratings) / float(len(ratings)) if ratings else None,
        sum(winrates) / float(len(winrates)) if winrates else None,
        sum(battles) / float(len(battles)) if battles else None,
        widths=model['widths'])
    return AVERAGE_SIGN, _placed(drawer, parts)


def _placed(drawer, parts):
    """Each average figure with its chip, placed as `placeColumnNames` does.

    The chip is CENTRED on the badge it names, and the badges' widths are
    read back out of the markup rather than assumed: a rating is four digits
    wide, a win rate four or five, a battle count one to four, and a header
    laid out on anything but the real widths slides off its columns.

    All of them or none, which is what `teams._chips` decides: pairing a
    chip with its figure by position is the whole of what a header means
    here, and one column out does not look wrong, it looks like an answer.
    """
    chips = [drawer.chip_markup(chip) if chip else u'' for _, chip in parts]
    if not all(chips):
        chips = [u''] * len(parts)
    placed, at = [], 0
    for (markup, _), chip in zip(parts, chips):
        width = markup_width(markup)
        chip_width = markup_width(chip)
        placed.append({'markup': markup, 'width': width, 'chip': chip,
                       'chip_width': chip_width, 'x': at,
                       'chip_x': at + (width - chip_width) / 2.0})
        at += width + BADGE_GAP
    return placed


def column_names(model):
    """The header the battle view is handed, parsed the way the view parses it.

    Asked of the mod rather than rebuilt here: `_column_header` is what
    Python sends on `columnsText`, and reading the real string back is the
    only way this page can be wrong in the same direction as the client.
    """
    from unicum.statistics.battle.teams import TeamNames

    class _Named(TeamNames):
        def __init__(self, drawer, found, widths):
            self._badges, self._settings, self._widths = drawer, found, widths

        def _on_tank(self):
            return False

    header = _Named(model['drawer'], model['found'], model['widths'])._column_header()
    placed, at = [], 0
    for piece in header.split(u'	') if header else ():
        markup, width = piece.rsplit(u'|', 1)
        width, chip = int(width), markup_width(markup)
        placed.append({'chip': markup, 'chip_width': chip, 'width': width,
                       'x': at, 'chip_x': at + (width - chip) / 2.0})
        at += width + BADGE_GAP
    return placed


def names_drift(model, names):
    """How far each chip sits from the middle of the column it names.

    Zero is the answer now, and it is worth still counting: the header is
    built from the widths the rows were drawn to, so the only way it can
    drift again is if the two stop being the same measurement.
    """
    widths = model['widths']
    order = [widths.get(name, 0) for name in ('rating', 'winrate', 'battles')]
    at, row_mid = 0, []
    for width in order:
        at += 4                           # markup._SPACE_WIDTH
        row_mid.append(at + width / 2.0)
        at += width
    first = row_mid[0] - (names[0]['x'] + names[0]['width'] / 2.0) if names else 0
    return [round((part['x'] + part['width'] / 2.0) + first - mid, 1)
            for part, mid in zip(names, row_mid)]


def header_drift(model, parts, ally):
    """How far each chip sits from the middle of the column it names.

    The chips are centred on the AVERAGE badges, which `teams.py` draws at
    their own width, while the rows underneath are padded to the columns
    `_column_widths` measured over the roster. Two different widths, one
    header, so the names drift off the columns they are meant to name.

    Counted from the markup's own geometry rather than off a screen: a row
    is `markup.row_width`, one space then one slot per column, and the
    average is its badges with BADGE_GAP between them.

    The sign of the drift follows the side, because the two groups are
    anchored at opposite ends: left of the icon for one team, right for the
    other, so the same mismatch pushes the names the other way.
    """
    widths = model['widths']
    order = [widths.get(name, 0) for name in ('rating', 'winrate', 'battles')]
    row_at, row_mid = 0, []
    for width in order:
        row_at += 4                       # markup._SPACE_WIDTH
        row_mid.append(row_at + width / 2.0)
        row_at += width
    avg_mid = [part['x'] + part['width'] / 2.0 for part in parts]
    if not ally:
        # Both groups hang off the same right edge, so measure from it.
        avg_total = (sum(part['width'] for part in parts)
                     + BADGE_GAP * (len(parts) - 1))
        row_mid = [row_at - mid for mid in row_mid]
        avg_mid = [avg_total - mid for mid in avg_mid]
    return [round(avg - row, 1)
            for avg, row in zip(avg_mid, row_mid[:len(avg_mid)])]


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
        screens = [(title, where, what, header,
                    surface(model, players, sides[0], sides[1], header))
                   for title, where, sides, header, what in SURFACES]
        html = panel_page.page(model, screens)
        directory = os.path.dirname(options.out)
        if directory and not os.path.isdir(directory):
            os.makedirs(directory)
        with open(options.out, 'wb') as handle:
            handle.write(html.encode('utf-8'))
        for title, _, _, _, sides in screens:
            print('%-22s allies %s, enemies %s, columns %d and %d px'
                  % (title,
                     'right of the icon' if sides[0]['ally'] else 'left of it',
                     'right of the icon' if sides[1]['ally'] else 'left of it',
                     sides[0]['column'], sides[1]['column']))
        print(options.out)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
