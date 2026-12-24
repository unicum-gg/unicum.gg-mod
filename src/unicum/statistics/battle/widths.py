# -*- coding: utf-8 -*-
"""How wide each column of a battle row has to be, measured over the roster.

A column is one width for every row in it, so the widest figure anybody on
either side holds is the width they all get drawn to. Which makes this a
pass over the whole arena before a single row is built, and the one thing
every screen's layout depends on: `markup.row_width` adds the slots up,
averages.py draws a side's line to the same ones, and `teams._column_header`
names them.

Split out of drawing.py, which had grown past the line this repo holds a
module to with every fix of 2026-12-21 landing in it. drawing.py publishes;
this measures; averages.py averages; markup.py counts pixels.
"""
from __future__ import absolute_import

import logging

from unicum.statistics import badges
from unicum.core.api.entry import PLAYERS
from unicum.statistics.battle.markup import absent_word
from unicum.statistics.battle.teams import tank_of

_logger = logging.getLogger('unicum.statistics.battle.widths')


def _widen(widest, column, value):
    """Keep the widest a column has had to hold, measuring nothing for None.

    None is what `absent_word` answers where no rating is drawn at all: no
    column, so no word, so nothing to make room for. Measured anyway it
    raised, out of the one call that runs before a single marker is built
    and with the signature already stamped -- so the next tick saw no change
    and returned. Flags and no rating, and the panel stayed empty all battle.
    """
    if value is None:
        return
    from unicum.core import badge_png
    widest[column] = max(widest.get(column, 0), badge_png.width_of(value))


def measure(drawing, arena, shows):
    """(widths, each side's figures): what every column has to hold.

    The two together because they come off one walk of the roster, and
    because the first needs the second: an average is drawn into the same
    columns as the rows and can be wider than any of them. Battle counts of
    900 and 10 000 are 24 and 23 pixels, and their average, 5 450, is 32 --
    so a column measured from the rows alone was eight pixels too narrow for
    the line standing over them, and the badge, which is drawn to its own
    figure when the column is smaller, pushed the next column along.

    The width each figure's column needs is its widest value on screen.

    A column is one width for every badge in it, and that width is not
    knowable from one row -- 2 442 and 896 are eight pixels apart, and a
    list of badges each drawn to its own figure lines up nowhere.

    The widest ON SCREEN, not the widest a figure can ever be. "9 999"
    is twenty pixels wider than "8", so padding every count to the
    largest a count can be would carry that on every row of a battle
    whose counts are all two digits -- in the narrowest column this mod
    draws.

    This walks the roster the same way `_marker` does, and has to keep
    doing so: a figure measured here and a figure drawn there that
    disagree give a column sized for something it does not hold. The
    check in tools/checks compares the two over a roster.
    """
    from unicum.statistics.battle import averages

    widest, rates = {}, drawing._settings.metric('battle') is not None
    # Each side's roster, kept while walking rather than walked again: the
    # figures below are read off the same answers, and asking for them twice
    # would queue the same fetch twice.
    teams = {True: [], False: []}
    on_tank = drawing._on_tank()
    metric = drawing._settings.vehicle_metric('battle')
    decimal = drawing._settings.winrate_decimal()
    winrate_window = drawing._settings.extra('winrate', 'battle')
    battles_window = drawing._settings.extra('battles', 'battle')
    for vInfo in arena.getVehiclesInfoIterator():
        if vInfo.isObserver() or not shows(vInfo.team):
            continue
        account_id = getattr(vInfo.player, 'accountDBID', None)
        tank_id = tank_of(vInfo)
        try:
            teams[bool(arena.isAllyTeam(vInfo.team))].append((account_id, tank_id))
        except Exception:
            _logger.exception('could not tell which side a vehicle is on')
        if not account_id:
            _widen(widest, 'rating', absent_word(True, None, None, rates))
            continue
        entry = drawing._lookup.get(PLAYERS, account_id)
        mode = (drawing._tank_mode()
                if tank_id and drawing._settings.wants_vehicle('battle') else None)
        record = (drawing._lookup.vehicle(account_id, tank_id, mode)
                  if on_tank and mode is not None else None)
        if record is not None and record.known:
            value = record.rating(metric) if metric else None
            if value is not None:
                _widen(widest, 'rating', int(round(value)))
            elif record.winrate is not None:
                _widen(widest, 'rating', badges.winrate(record.winrate, decimal))
            if record.battles:
                _widen(widest, 'battles', badges.count(record.battles))
            continue
        value = drawing._settings.rating(entry, 'battle')
        if value is not None:
            _widen(widest, 'rating', int(round(value)))
        else:
            _widen(widest, 'rating', absent_word(False, entry, None, rates))
        if entry is None or not entry.known:
            continue
        if winrate_window is not None:
            found = entry.stat('winrate', winrate_window)
            if found is not None:
                _widen(widest, 'winrate', badges.winrate(found, decimal))
        if battles_window is not None:
            found = entry.stat('battles', battles_window)
            if found is not None:
                _widen(widest, 'battles', badges.count(found))

    means = {}
    for ally, pairs in teams.items():
        means[ally] = averages.figures(drawing, pairs) if pairs else (None, None, None)
    if drawing._settings.shows_average('battle'):
        # Only when one is drawn. Widened for an average the reader has
        # turned off, every column would carry room for a figure nobody is
        # shown.
        for ally, (rating, winrate, count) in means.items():
            _widen(widest, 'rating', None if rating is None else int(round(rating)))
            _widen(widest, 'winrate', None if winrate is None
                   else badges.winrate(winrate, decimal))
            _widen(widest, 'battles', None if count is None
                   else badges.count(int(round(count))))
    return widest, means
