# -*- coding: utf-8 -*-
"""Which composer draws which state, and the sections the page is built from.

Beside the composers rather than beside the model, because every choice here
is a statement about a surface: the absent words each surface draws, the
Gameface results row written out, the flags a surface puts before a name, and
the three sections the page lays end to end -- every surface over every state,
the compositions with no dropdown, and one answer composed by each in turn.
"""
from __future__ import absolute_import

import board_env  # noqa: F401  (registers the client stand-ins)

from board_rows.model import (SURFACES, EXTRA_SURFACES, LONG, STATES, WHOLE,
                              player)
from board_rows.rows import (battle_row, hangar_marker, room_row, marker_images,
                             team_average, preview_badge)

from unicum.statistics.battle.markup import ANON, UNKNOWN, WAITING


# ---------------------------------------------------------------------------
# Which composer draws which state. Beside the composers rather than beside
# the model, because every choice below is a statement about a surface.


def absences(drawer, widths):
    """The three words, each as the battle screens draw it, and as it falls back."""
    rows = []
    for word, why in ((WAITING, 'no answer has arrived yet'),
                      (UNKNOWN, 'answered, but no figure for the chosen metric'),
                      (ANON, 'the server will not name this player')):
        rows.append((word, why, drawer.absent_markup(word, widths.get('rating', 0))))
    return rows


class _NoFlags(object):
    """A flag cache for a checkout with no client to read flags out of."""

    def source(self, code):
        return None


def _gameface_row(model, entry, scale_set):
    """What `battle_results/rows.py` hands its page, written out.

    Not markup: a dict the page styles itself, so what this shows is the
    dict. ASKED for, by calling `decorations` over one made-up player in
    each state, rather than written out here a second time -- the second
    writing said this surface skipped a player it was waiting on and a
    player the server will not name, and showed no score for an answer with
    no figure in it. All three were true when it was written and none of
    them had been true since the morning: a page describing a surface from
    memory is a page that states, with authority, whatever the mod used to
    do.
    """
    from unicum.statistics.battle_results.rows import decorations
    known = None if entry in ('anonymous', None) else entry
    # Account id 0 is how the server says it will not name somebody, which
    # is the state ANO stands for; any other id with no entry behind it is a
    # player whose answer has not landed.
    account_id = 0 if entry == 'anonymous' else 518080300
    shown = decorations([(account_id, ['Shown'], None, None)],
                        lambda _: known, model['found'],
                        model.get('cache') or _NoFlags(), scale_set)
    row = shown.get('Shown')
    if row is None:
        return u'the row is not published at all'
    score = row.get('score')
    text = (u'score=None' if score is None
            else u'score={%s}' % u', '.join(u'%s: %r' % pair
                                            for pair in sorted(score.items())))
    return u'%s, flags=%d' % (text, len(row.get('flags') or ()))


def _flags(model, entry, surface):
    """The flag markup this surface puts in front of a name, or ''.

    Through the real `FlagCache`, so the page carries the sizes the client
    carries: 16x12 beside a 12-tall badge, nudged by the same vspace.
    """
    cache, found = model.get('cache'), model['found']
    if cache is None or entry in ('anonymous', None):
        return u''
    if not found.shows_flags(surface):
        return u''
    return cache.markup(entry, found['maxFlags'])


def sections(model):
    """Every surface, each drawn over the same five states."""
    drawer, found, widths = model['drawer'], model['found'], model['widths']
    scale_set, out = model['scale_set'], []
    for name, module, kind, what in SURFACES:
        rows = []
        for state, entry in STATES:
            if kind == 'gameface':
                markup, right = _gameface_row(model, entry, scale_set), False
            elif name in ('contacts', 'profile'):
                markup, right = hangar_marker(
                    drawer, found, entry, name, _flags(model, entry, name)), False
            elif name in ('skirmishRoom', 'stronghold'):
                markup, right = room_row(drawer, found, entry, name), False
            else:
                markup, right = battle_row(drawer, found, entry, widths), True
            rows.append((state, markup, right))
        out.append((name, module, kind, what, rows))
    out.extend(_extra_sections(model))
    return out


def _extra_sections(model):
    """The compositions with no dropdown: markers, averages, the preview."""
    drawer, found = model['drawer'], model['found']
    out = []
    for title, module, kind, what in EXTRA_SURFACES:
        rows = []
        if 'markers' in title:
            for state, entry in STATES:
                images, text = marker_images(drawer, found, entry,
                                                        model['cache'])
                rows.append((state + u' — images',
                             u''.join(u'<IMG SRC="img://%s" width="%d" height="%d"/>'
                                      % image for image in images), False))
                rows.append((state + u' — the text beside them',
                             text or u'', False))
        elif 'averages' in title:
            for label, parts in ((u'a side with every figure',
                                  team_average(drawer, found, 1680, 53.4, 42000,
                                               widths=model['widths'])),
                                 (u'on the tank they brought',
                                  team_average(drawer, found, 1680, 53.4, 310,
                                                          on_tank=True)),
                                 (u'a side with no rating',
                                  team_average(drawer, found, None, 53.4, 42000,
                                               widths=model['widths']))):
                rows.append((label + u' — chips',
                             u''.join(u'\t' + drawer.chip_markup(chip)
                                      for _, chip in parts if chip), False))
                rows.append((label + u' — figures',
                             u''.join(u'\t' + figure for figure, _ in parts), False))
        elif 'outgrows' in title:
            from unicum.core import badge_png
            from unicum.statistics.badges import MAX_VALUE
            for value in LONG:
                entry = player('x', value)
                drawn = drawer.image('wnx', value)
                rows.append((
                    u'%s — %d digits, badge %s'
                    % (u''.join(badge_png.layout(value)), len(u'%d' % value),
                       u'%d px' % badge_png.width_of(value) if drawn
                       else u'refused, over MAX_VALUE %d' % MAX_VALUE),
                    battle_row(drawer, found, entry, model['widths']), True))
        else:
            for value in (140, 1040, 2440, 3323):
                rows.append((u'%d, captioned' % value,
                             preview_badge(drawer, found, value), False))
        out.append((title, module, kind, what, rows))
    return out


def alignment(model):
    """One answer, composed by every surface in turn."""
    from unicum.statistics.battle.markup import markup_width
    drawer, found, widths = model['drawer'], model['found'], model['widths']
    whole, out = WHOLE, []
    for title, markup in (
            (u'battle, padded into columns',
             battle_row(drawer, found, whole, widths)),
            (u'contacts, each at its own width',
             hangar_marker(drawer, found, whole, 'contacts',
                                      _flags(model, whole, 'contacts'))),
            (u'profile',
             hangar_marker(drawer, found, whole, 'profile',
                                      _flags(model, whole, 'profile'))),
            (u'skirmish room, the rating alone',
             room_row(drawer, found, whole, 'skirmishRoom')),
            (u'stronghold', room_row(drawer, found, whole, 'stronghold')),
            (u'the settings preview, captioned',
             preview_badge(drawer, found, 3323))):
        out.append((title, markup, markup_width(markup)))
    images, _ = marker_images(drawer, found, whole, model['cache'])
    marker = u''.join(u'<IMG SRC="img://%s" width="%d" height="%d"/>' % image
                      for image in images)
    out.append((u'the marker above their tank', marker, markup_width(marker)))
    out.append((u'the results screen, styled by the page',
                _gameface_row(model, whole, model['scale_set']), 0))
    return out
