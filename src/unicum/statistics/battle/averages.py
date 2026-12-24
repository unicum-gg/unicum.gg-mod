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

from unicum.core import views
from unicum.statistics import badges
from unicum.core.api.entry import PLAYERS

_logger = logging.getLogger('unicum.statistics.battle.averages')


def sides(drawing, means):
    """(allies' figures, enemies' figures) as markup, each '' when there is none.

    `means` is what `widths.measure` worked out on its one walk of the
    roster, by side, through the same team filter the rows are drawn
    through: a side the player has turned off gets no average either, which
    is the answer it already got everywhere else. Handed over rather than
    worked out again here, because the columns these are drawn into were
    measured from them.

    The Average switch is read here too. The other two screens never had to
    ask: their average rides inside the client's team name and `_mark_teams`
    stands down before writing one, so turning it off emptied them by not
    filling them. This screen has no name field to not write to, so it drew
    one regardless of the switch -- the only surface in the mod that
    answered a question the reader had turned off.
    """
    if not drawing._settings.shows_average('battle'):
        return u'', u''
    return (_figures(drawing, (means or {}).get(True)),
            _figures(drawing, (means or {}).get(False)))


def _figures(drawing, mean):
    """One side's figures, joined as a row joins its own.

    A single space between badges, which is what `badges._GAP` puts there
    and what the view measures the gap as: the average is a row like the
    ones under it, drawn from every player on the side instead of one.
    """
    if not mean or all(value is None for value in mean):
        return u''
    try:
        side = parts(drawing, *mean)
    except Exception:
        _logger.exception('could not draw a side average')
        return u''
    return u' '.join(markup for markup, _ in side) if side else u''


def _mean(values):
    return sum(values) / float(len(values)) if values else None


def parts(drawing, average, winrate, count):
    """[(markup, column name)] for the side, in the order a row carries.

    The same three a row carries, drawn by the same builders, so the
    line over a team reads as the lines under it. A missing one is left
    out rather than drawn as a zero, and all three missing is no line at
    all: on the tank, in a mode the site holds nothing about, that is
    the honest answer.

    Each figure carries the name of its own column, named short: a
    header over a row names what each figure IS, and all of them share
    one scope there, so writing that scope over each of them says
    nothing further and does not fit besides. They are built
    together because they have to stay in step: the header is drawn by
    pairing them off by position, and anything that drops one without
    the other puts every name over the wrong figure.
    """
    if average is None and winrate is None and count is None:
        return []
    html = views.html_team_names()
    # What the rows will draw, the same question the header asks: in a mode
    # the site holds no per-vehicle record for, these figures came off the
    # careers and a chip saying TANK over them names the wrong thing.
    on_tank = drawing._draws_on_tank()
    # On the tank, which battles a figure counts is the mode being
    # played rather than anything chosen, so the chips say so instead of
    # naming a period the reader never picked.
    when = badges.ON_TANK if on_tank else None
    settings = drawing._settings
    # Drawn to the columns the rows below were drawn to, not to their own
    # size. The battle view stands each column's name over the average,
    # centred on the badge it names, so an average at its own width puts
    # every name beside the column it is meant to be over: the group
    # measured 88 px where a row measured 101. The widths are the ones
    # `_column_widths` took over the roster, and they are not in hand on
    # the first pass, where 0 is what every badge already means by "your
    # own size".
    widths = getattr(drawing, '_widths', None) or {}
    metric = (settings.vehicle_metric('battle') if on_tank
              else settings.metric('battle'))

    def rating_badge():
        badge = (drawing._badges.markup(metric, average, widths.get('rating', 0))
                 if html else None)
        return badge or u'%d' % round(average)

    def winrate_badge(column):
        return (drawing._badges.winrate_markup(winrate, settings.winrate_decimal(),
                                               widths.get(column, 0))
                if html else badges.winrate(winrate))

    winrate_name = badges.caption(badges.WIN_RATE,
                                  when or settings.extra('winrate', 'battle'),
                                  short=True)
    # On the tank a row draws the rating, or the win rate in its place where
    # that mode has no rating to draw at all: `_marker`'s own rule, and
    # either way it is the RATING column. So the average goes to the same
    # slot at the same width. Sent to the career win rate's column instead,
    # it was handed a width of zero -- the rows never put anything there --
    # and drew a 50% badge under a column sized for 100%, with the battle
    # count starting in front of its own.
    if on_tank and average is None and winrate is not None:
        # The win rate goes in the rating column, where the rows put it, and
        # the career win rate's own column is left EMPTY rather than left
        # out: a row that is still waiting for its tank record draws a career
        # win rate, which gives that column a width, and the rows that are on
        # the tank hold its place open. An average that skipped it started
        # its battle count one column early.
        slots = [('rating', winrate_badge('rating'), winrate_name),
                 ('winrate', None, winrate_name)]
    else:
        slots = [('rating', None if average is None else rating_badge(),
                  badges.caption(metric, when or settings['window'], short=True)),
                 ('winrate', None if winrate is None else winrate_badge('winrate'),
                  winrate_name)]
    slots.append(('battles', None if count is None
                  else (drawing._badges.count_markup(int(round(count)),
                                                     widths.get('battles', 0))
                        if html else badges.count(int(round(count)))),
                  badges.caption(badges.BATTLES,
                                 when or settings.extra('battles', 'battle'),
                                 short=True)))

    out = []
    for column, markup, caption in slots:
        if markup is not None:
            out.append((markup, caption))
        elif html and widths.get(column):
            # A column the ROWS have and this side has nothing to put in: a
            # 30-day win rate exists only for somebody who played in those
            # 30 days, and one side can be all newcomers. The place is held
            # open rather than closed up, because the figures after it
            # belong under their own names. Closed up, an ally side with no
            # win rate drew its battle count under WIN RATE while the enemy
            # side, which had one, drew the same figure a column further
            # along: one row, read two ways, on the same screen.
            #
            # Only where there are columns to hold. Before the battle view
            # is there to re-set the field as HTML the figures are plain
            # text in the client's own name field, where an image tag would
            # be shown as the tag it is.
            out.append((drawing._badges.spacer(widths[column]), caption))
    return out


def figures(drawing, pairs):
    """(mean rating, mean win rate, mean battles) over the side.

    Each None when nothing of it is known. Measured on the same basis
    as the rows under it, which is the whole point: with the rows on
    the tank each player brought, an average of careers answers a
    different question from the one on screen, and two answers to two
    questions in one column read as one answer that does not add up.
    `_on_tank` decides, so the key that swaps the rows swaps this too.

    One pass for the three: they are read off the same records, and
    asking three times would mean three passes over the roster and
    three chances to queue the same fetch.

    A player the site does not know is in no mean rather than in one as
    a zero, and the three can cover different players: a 30-day win
    rate exists only for somebody who played in those 30 days, and a
    tank record only for somebody whose tank the site has seen.
    """
    if drawing._on_tank():
        figures = _tank_figures(drawing, pairs)
        if any(value is not None for value in figures):
            return figures
        # Nothing came back, so there is nothing to average on the tank
        # and the careers are what the rows are showing too. A mode the
        # WN scales do not cover has no per-vehicle question to ask at
        # all -- `_marker` falls through to the career group there, and
        # an average that stayed empty while every row under it showed a
        # career figure was the same column answering two questions that
        # this was supposed to stop.
    ratings, winrates, counts = [], [], []
    winrate_window = drawing._settings.extra('winrate', 'battle')
    battles_window = drawing._settings.extra('battles', 'battle')
    for account_id, _ in pairs:
        if not account_id:
            continue
        if drawing._lookup.needs_fetch(PLAYERS, account_id):
            drawing._request(account_id)
        entry = drawing._lookup.get(PLAYERS, account_id)
        value = drawing._settings.rating(entry, 'battle')
        if value is not None:
            ratings.append(value)
        if entry is None:
            continue
        if winrate_window is not None:
            found = entry.stat('winrate', winrate_window)
            if found is not None:
                winrates.append(found)
        if battles_window is not None:
            found = entry.stat('battles', battles_window)
            if found is not None:
                counts.append(found)
    return _mean(ratings), _mean(winrates), _mean(counts)


def _tank_figures(drawing, pairs):
    """The same three, over the tanks the side brought.

    Nothing is fetched from here. The rows ask for every one of these
    records as they draw, and asking again would double a read that is
    the heaviest the site serves; the average fills in as those answers
    land, exactly as the rows do.

    The battle count is always counted, never gated on the Battles
    dropdown, because on a tank it is not an extra: four battles and
    four hundred on the same tank are not the same claim, and that is
    true of a side's average as much as of one row.
    """
    mode = drawing._tank_mode()
    metric = drawing._settings.vehicle_metric('battle')
    ratings, winrates, counts = [], [], []
    for account_id, tank_id in pairs:
        if not account_id or not tank_id:
            continue
        record = drawing._lookup.vehicle(account_id, tank_id, mode)
        if record is None or not record.known or not record.battles:
            continue
        value = record.rating(metric) if metric else None
        if value is not None:
            ratings.append(value)
        elif record.winrate is not None:
            # No WN rating for this mode and there never will be: those
            # scales are built on random battles alone.
            winrates.append(record.winrate)
        counts.append(record.battles)
    return _mean(ratings), _mean(winrates), _mean(counts)
