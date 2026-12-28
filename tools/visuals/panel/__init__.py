# -*- coding: utf-8 -*-
"""The battle players panel, both teams, as the mod actually places it.

    python tools/visuals/panel/__init__.py --game "C:/Games/World_of_Tanks_EU"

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

Once a single module; split so no one file runs long. The public surface the
pages read off `panel` -- the named geometry, the invented roster, the two
columns, the header and its drift, and `main` -- is re-exported here, so
`import panel` still answers every `panel.<name>` it ever did.
"""
from __future__ import absolute_import

import os
import sys

# This module used to be tools/visuals/panel.py; it is now a package one
# directory deeper, so the modules it reaches by bare name (board_env, board,
# board_page, relaunch, panel_page) and the tools a level above (install_dev,
# checks) no longer sit on sys.path just because a script ran from
# tools/visuals. Anchor both levels off this file so every bare import below
# -- and relaunch's own `from install_dev import ...` -- resolves however the
# package is reached.
_VISUALS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TOOLS = os.path.dirname(_VISUALS)
for _path in (_VISUALS, _TOOLS):
    if _path not in sys.path:
        sys.path.insert(0, _path)

if sys.version_info[0] >= 3:
    # Drawn by the mod's own code, which is the client's Python 2.7. See
    # relaunch.py: this hands the whole command over and never returns.
    from relaunch import under_python27

    under_python27(__file__)

import board_env  # noqa: F401  (registers the client stand-ins)
import board_page  # noqa: F401
from unicum.statistics import badges as badge_names  # noqa: F401

from panel.columns import marker, team_line
from panel.constants import (AVERAGE_SIGN, BADGE_GAP, CAPTION_GAP, GAP, GUTTER,
                             HEIGHT, ICON_WIDTH, SPACE, TEAM)
from panel.headers import column_names, header_drift, names_drift
from panel.layout import rows, SURFACES, surface
from panel.roster import COUNTRIES, NAMES, TANKS, roster
from panel.cli import main

__all__ = [
    'GAP', 'SPACE', 'GUTTER', 'HEIGHT', 'BADGE_GAP', 'CAPTION_GAP',
    'AVERAGE_SIGN', 'ICON_WIDTH', 'TEAM', 'NAMES', 'TANKS', 'COUNTRIES',
    'SURFACES', 'roster', 'marker', 'team_line', 'column_names',
    'names_drift', 'header_drift', 'rows', 'surface', 'main',
]


if __name__ == '__main__':
    sys.exit(main())
