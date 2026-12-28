# -*- coding: utf-8 -*-
"""One function per surface, composing a row exactly as that surface does.

Each mirrors the real composer named in its docstring: same methods, same
order, same widths or lack of them. Mirrored rather than imported because
every real one asks the client for something the page has not got -- an
arena, a view, a lookup -- and reaching for all that to draw a picture would
be a second client.

Reading them side by side is the point. The differences between these
functions are the differences a player sees and cannot explain.
"""
from __future__ import absolute_import

import board_env  # noqa: F401  (registers the client stand-ins)

from unicum.statistics import badges as badge_names
from unicum.statistics.battle.markup import (absent_word, ANON, UNKNOWN, WAITING, padded,
                                             row_width)


def battle_row(drawer, found, entry, widths):
    """The players panel's row, as `Drawing._row_for` composes it.

    Rating padded into its column, then the win rate and the battle count
    through `extras(compact=True)`, each a badge or an empty slot of its
    column's width. Flags are NOT here: the battle surfaces carry them as a
    column of their own, which is one of the differences this page is for.
    """
    width = widths.get('rating', 0)
    if entry == 'anonymous':
        # Its own branch in `_marker`, the same shape as the rest since
        # 2026-12-21: a lone slot anchored by its own edge landed wrong.
        return (drawer.absent_markup(ANON, width)
                + drawer.extras(None, found, 'battle', compact=True, widths=widths))
    word = absent_word(False, entry,
                       found.rating(entry, 'battle') if entry is not None else None,
                       found.metric('battle') is not None)
    rating = (drawer.absent_markup(word, width) if word
              else drawer.rating(entry, found, 'battle', width))
    return padded(rating + drawer.extras(entry, found, 'battle', compact=True,
                                         widths=widths),
                  row_width(widths), drawer.spacer)


def hangar_marker(drawer, found, entry, surface='contacts', textures=u''):
    """A hangar name marker, as `lobby/flags.py` composes it.

    Flags FIRST, then the rating, then the win rate and the count written out
    in full. No widths anywhere: a contacts line and a profile have a
    sentence's room rather than a column's, so each badge takes its own size
    and a figure the player has not got is left out instead of held open.

    Note what is missing against a battle row: an entry with no answer yet,
    and one the server will not name, get NOTHING here. The three words the
    battle screens learned to say do not reach this surface at all.
    """
    if entry in ('anonymous', None):
        return u''
    return (textures + drawer.rating(entry, found, surface)
            + drawer.extras(entry, found, surface))


def room_row(drawer, found, entry, surface='skirmishRoom'):
    """A room or detachment row, as `lobby/rooms.py` composes it.

    The bare rating badge at its own width and nothing else: no column, no
    win rate, no count. Its fallback is the bare number as plain text, a
    third answer again -- the battle screens draw a grey word, a hangar
    marker draws nothing, and this draws digits with no band at all.
    """
    if entry in ('anonymous', None):
        return u''
    value = found.rating(entry, surface)
    if value is None:
        return u''
    return drawer.markup(found.metric(surface), value) or u'%d' % round(value)


def marker_images(drawer, found, entry, cache=None):
    """What a marker above a vehicle is sent, as `name_markers` builds it.

    Returns the image list `_images` joins and the text `_text` would have
    sent beside it. Both, because one entry is built into two forms by two
    methods and nothing checks that they agree: the images carry a badge on
    its band, and the text carries bare digits on no band at all.

    Note which of the two gets the flags drawn and which gets their letters.
    """
    for word, test in ((ANON, entry == 'anonymous'), (WAITING, entry is None)):
        if test:
            drawn = drawer.absent(word)
            return ([drawn] if drawn else []), word
    value = found.rating(entry, 'battle')
    if value is None:
        drawn = drawer.absent(UNKNOWN)
        return ([drawn] if drawn else []), UNKNOWN
    images, text = [], [u'%d' % round(value)]
    badge = drawer.image(found.metric('battle'), value)
    if badge is not None:
        images.append(badge)
    if found.shows_flags('battle'):
        for code in entry.flags[:found['maxFlags']]:
            drawn = cache.image(code) if cache is not None else None
            if drawn is not None:
                images.append(drawn)
            text.append(code)
    return images, u'  '.join(text)


class _Side(object):
    """What `averages.parts` asks of the surface whose average it composes."""

    def __init__(self, drawer, found, widths, on_tank):
        self._badges, self._settings, self._widths = drawer, found, widths
        self._tank = on_tank

    def _on_tank(self):
        return self._tank

    def _draws_on_tank(self):
        return self._tank

    def _tank_mode(self):
        return 'regular' if self._tank else None


def team_average(drawer, found, rating, winrate, battles, on_tank=False,
                 widths=None):
    """A team's average line: pairs of (figure, the chip that names it).

    ASKED for, like every other row on these pages. This composed its own
    for a while and the two then disagreed about the thing the page exists
    to show: a column this side has no figure for holds its place now, and
    a tank's win rate goes in the rating column because that is where the
    rows put it, and a page saying otherwise would have been the reason
    somebody believed otherwise.
    """
    from unicum.statistics.battle.averages import parts
    return parts(_Side(drawer, found, widths or {}, on_tank),
                 rating, winrate, battles)


def preview_badge(drawer, found, value, metric='wnx'):
    """One captioned badge, as `settings_window/preview.py` draws them.

    The only place in the mod where a badge says what it is. Everywhere else
    the reader is expected to already know, which is the question this whole
    page is really asking.
    """
    return drawer.tagged_markup(int(round(value)),
                                drawer.band(metric, int(round(value))),
                                badge_names.caption(metric, found['window']))
