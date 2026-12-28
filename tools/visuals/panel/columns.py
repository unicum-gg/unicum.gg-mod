# -*- coding: utf-8 -*-
"""The two columns a vehicle is given, and the team name's average line."""
from __future__ import absolute_import

import board_rows

from unicum.statistics.battle.markup import (absent_word, ANON, markup_width,
                                             padded, row_width)

from panel.constants import AVERAGE_SIGN, BADGE_GAP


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
