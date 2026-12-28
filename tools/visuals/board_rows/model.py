# -*- coding: utf-8 -*-
"""The sample the whole page is drawn over: which surfaces exist, the roster,
the states that are not a figure, and the `Entry` factory they are built with.

Shared by every composer, so it owns nothing a composer owns: just the data
and the one function that shapes a player as the site would have sent it.
"""
from __future__ import absolute_import

import board_env  # noqa: F401  (registers the client stand-ins)

from unicum.core.api.entry import Entry

#: The surfaces a player configures, the module that draws each, and what it
#: hands over. The same tuple as `settings/defaults.py`, paired with its
#: composer. This pairing is the page: one dropdown per surface suggests six
#: of the same thing, and underneath there are five ways of building a row.
SURFACES = (
    ('contacts', 'lobby/flags.py', 'scaleform',
     'flags, then rating, then extras. No columns: each badge its own width, '
     'and a figure the player has not got is left out.'),
    ('profile', 'lobby/flags.py', 'scaleform', 'the contacts marker, on a profile.'),
    ('skirmishRoom', 'lobby/rooms.py', 'scaleform',
     'the rating badge alone, flags lifted into a column of their own, and '
     'the bare number as text when no badge can draw.'),
    ('stronghold', 'lobby/rooms.py', 'scaleform',
     'the same list as a skirmish room.'),
    ('battle', 'battle/drawing.py + tab_screen.py', 'scaleform',
     'rating and extras padded into columns measured over the roster, flags '
     "a second column. Two renderers read this one setting: the Scaleform "
     "surfaces below, and the random battle's Tab, a Gameface page that "
     'draws the same three words from the same files since 2026-12-21.'),
    ('battleResults', 'battle_results/rows.py', 'gameface',
     'handed {value, color} and styling the figure itself, and the only '
     'surface left that drops an unanswered row whole.'),
)

#: The compositions with no dropdown of their own: they follow whatever the
#: surface they sit on says, and compose it their own way regardless.
EXTRA_SURFACES = (
    ('markers above vehicles', 'name_markers.py', 'scaleform',
     'a semicolon-joined list of "path|width|height|space", badge then '
     'flags, built beside a plain-text form by a second method that '
     'nothing checks against it.'),
    ('team averages', 'battle/teams.py', 'scaleform',
     'badge and chip pairs, tab separated, at the columns the rows use.'),
    ('the settings preview', 'statistics/preview.py', 'scaleform',
     'the only badges in the mod that wear their own name.'),
    ('a rating that outgrows its badge', 'statistics/badges.py', 'scaleform',
     'the battle row again, for a rating long enough to change what is '
     'drawn. A badge is 6 px a digit plus 2 px between thousands, so a '
     'fifth digit widens the column for the whole roster; past MAX_VALUE '
     'no badge is drawn at all and the row falls back to bare digits.'),
)

#: Ratings that test the ends of the badge: four digits, five, the last value
#: that still draws one, the first that does not, and six.
LONG = (3323, 12345, 50000, 50001, 123456)


def player(name, metric_value, winrate=None, battles=None, countries=(),
           known=True, metric='wnx'):
    """One `Entry` as the site would have sent it.

    Both windows carry the same figures. `Entry.rating` falls back from the
    30-day window to lifetime, and a sample that filled only one of them
    would exercise that fallback without saying so.
    """
    figures = {}
    if metric_value is not None:
        figures[metric] = metric_value
    if winrate is not None:
        figures['winrate'] = winrate
    if battles is not None:
        figures['battles'] = battles
    return Entry(known=known, name=name, countries=list(countries),
                 languages=[None] * len(countries),
                 ratings={'total': dict(figures), 'recent': dict(figures)})


#: The roster every surface is drawn over: one player per band of the WNx
#: scale, so every colour the mod can paint is on the page. Invented names.
ROSTER = [
    ('very bad', player('Pak_Panzer', 140, 42.1, 1340, ['DE'])),
    ('bad', player('derp_gun', 310, 44.8, 860, ['GB'])),
    ('below average', player('TundraFox', 620, 46.9, 3120, ['SE'])),
    ('average', player('Kretek_PL', 1040, 49.2, 8940, ['PL'])),
    ('good', player('LaBaguette', 1390, 52.6, 16200, ['FR'])),
    ('very good', player('Nordlys', 1720, 55.1, 24800, ['NO'])),
    ('super', player('CzechMate', 2010, 57.8, 41500, ['CZ'])),
    ('excellent', player('Bamboozler', 2440, 61.3, 73000, ['NL'])),
    ('top', player('Winnie', 3323, 64.9, 161000, ['FR', 'BE'])),
]

#: The player every surface draws in the alignment section: the one with
#: every figure filled, so nothing differs between surfaces for want of data.
WHOLE = ROSTER[-1][1]

#: The states that are not a figure. `None` is no answer yet, the string is a
#: player the server will not name, and the Entry is one it answered about
#: without a figure for the chosen metric.
STATES = (
    ('every figure', WHOLE),
    ('answered, no rating', player('Ferdinand88', None, 48.0, 2100, ['DE'])),
    ('answered, nothing at all', player('Hullbreaker', None, None, None, [], known=True)),
    ('no answer yet', None),
    ('will not be named', 'anonymous'),
)
