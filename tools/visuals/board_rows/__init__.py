# -*- coding: utf-8 -*-
"""One function per surface, composing a row exactly as that surface does.

Each mirrors the real composer named in its docstring: same methods, same
order, same widths or lack of them. Mirrored rather than imported because
every real one asks the client for something the page has not got -- an
arena, a view, a lookup -- and reaching for all that to draw a picture would
be a second client. What that costs is the one thing on this page that can
drift from the mod, so each function names the lines it stands for and keeps
to their shape even where a shorter spelling existed.

Reading them side by side is the point. The differences between these
functions are the differences a player sees and cannot explain.

Split so no one file runs long:
  - `model`    -- the surfaces, the roster, the states, and the `Entry`
    factory the whole page is drawn over.
  - `rows`     -- one composer per surface, each mirroring its real one.
  - `surfaces` -- which composer draws which state, and the sections the
    page is built from.
"""
from __future__ import absolute_import

from board_rows.model import ROSTER, SURFACES, player
from board_rows.rows import team_average
from board_rows.surfaces import absences, alignment, sections

__all__ = [
    'SURFACES',
    'ROSTER',
    'player',
    'team_average',
    'absences',
    'sections',
    'alignment',
]
