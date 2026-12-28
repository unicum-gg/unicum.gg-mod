# -*- coding: utf-8 -*-
"""The invented roster: thirty players with the states a real one carries."""
from __future__ import absolute_import

import random

import board_rows

from panel.constants import TEAM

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
