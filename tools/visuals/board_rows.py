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
"""
from __future__ import absolute_import

import board_env  # noqa: F401  (registers the client stand-ins)

from unicum.statistics import badges as badge_names
from unicum.core.api.entry import Entry
from unicum.statistics.battle.markup import (absent_word, ANON, UNKNOWN, WAITING, padded,
                                             row_width)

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
                rows.append((state + u' \u2014 images',
                             u''.join(u'<IMG SRC="img://%s" width="%d" height="%d"/>'
                                      % image for image in images), False))
                rows.append((state + u' \u2014 the text beside them',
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
                rows.append((label + u' \u2014 chips',
                             u''.join(u'\t' + drawer.chip_markup(chip)
                                      for _, chip in parts if chip), False))
                rows.append((label + u' \u2014 figures',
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
