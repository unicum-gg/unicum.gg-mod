# -*- coding: utf-8 -*-
"""Each side's average, for a screen with no team name to carry one.

The average has always travelled inside the client's own team name field:
Python writes "name Ø <figures>" into it and the battle view takes it back
out. That works for the two screens that have such a field, and leaves the
players panel without one, because it has none. So the panel drew three
columns of figures, named them once `columnsText` existed, and still had no
line saying what the side as a whole was doing.

Computed here instead, from the roster, which is all `_team_figures` ever
needed: a team name is how the figure was DELIVERED, never how it was
worked out. Its own module because the two it would otherwise go in are
both at the size this repo holds a module to, and because a side's average
is a thing worth being able to ask for on its own.

Drawn at the columns the rows were drawn to, like everything else that
stands over them, so the average under a column's name is as wide as the
column and lines up with the figures below it.
"""
from __future__ import absolute_import

import logging

from unicum.statistics.battle.teams import tank_of

_logger = logging.getLogger('unicum.statistics.battle.averages')


def sides(drawing, arena, shows):
    """(allies' figures, enemies' figures) as markup, each '' when there is none.

    `shows` is the mode's team filter, the same one the rows are drawn
    through: a side the player has turned off gets no average either, which
    is the answer it already got everywhere else.
    """
    teams = {True: [], False: []}
    try:
        for vInfo in arena.getVehiclesInfoIterator():
            if vInfo.isObserver() or not shows(vInfo.team):
                continue
            teams[bool(arena.isAllyTeam(vInfo.team))].append(
                (getattr(vInfo.player, 'accountDBID', None), tank_of(vInfo)))
    except Exception:
        _logger.exception('could not read the teams for their averages')
        return u'', u''
    return _figures(drawing, teams[True]), _figures(drawing, teams[False])


def _figures(drawing, pairs):
    """One side's figures, joined as a row joins its own.

    A single space between badges, which is what `badges._GAP` puts there
    and what the view measures the gap as: the average is a row like the
    ones under it, drawn from every player on the side instead of one.
    """
    if not pairs:
        return u''
    try:
        average, winrate, count = drawing._team_figures(pairs)
        parts = drawing._team_parts(average, winrate, count)
    except Exception:
        _logger.exception('could not work out a side average')
        return u''
    return u' '.join(markup for markup, _ in parts) if parts else u''
