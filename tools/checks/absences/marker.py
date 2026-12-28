# -*- coding: utf-8 -*-
"""The markers over the vehicles: a word where there is no figure, flags
wherever the answer holds any, nothing where nothing was asked, and never a
raise out of the pass that draws them all."""
from __future__ import absolute_import

import os

from checks.absences._helpers import _Lookup
from checks.common import check


class _Scales(object):
    """One colour for every figure, so a badge always draws.

    The real bands come from the site and a badge with no colour is not
    drawn at all, which is a state of its own and not the one under test
    here: this check is about what a marker SAYS, so the drawing has to be
    the part that never fails.
    """

    def color(self, metric, value, unit=None):
        return '#4b8ec4'


class _Textures(object):
    """Flags the client can always resolve, so only the renderer is tested."""

    def image(self, code):
        return 'gui/maps/icons/unicum/flags/%s.png' % code, 16, 11


class _BattleFlags(object):
    """What a marker's renderers ask of the surface they belong to."""

    def __init__(self, settings, badges, entries):
        self._settings = settings
        self._badges = badges
        self._textures = _Textures()
        self._scales = _Scales()
        self._lookup = _Lookup(entries)


def check_a_marker_says_a_word_without_losing_the_flags(workdir):
    """The markers above the vehicles, over every state and every setting.

    The one surface none of this morning's work touched, and the one that
    cannot be read off a screenshot: a marker is drawn over a moving
    vehicle, in a battle, and what it says when the answer has not landed is
    gone by the time anybody looks. Three things were wrong at once and none
    of them were visible: a marker nobody asked to see said ANO, a word
    standing in for a rating took the flags down with it, and asking a
    player the server will not name for their flags RAISED -- out of the
    pass that draws every other marker on the screen, ten times a second,
    for as long as the reader kept the one setting that gets there first.

    So: every state, under every combination of the two things a reader can
    ask a marker for. What is asserted is what a reader can tell from the
    screen -- a word where there is no figure, flags wherever the answer
    holds any, and nothing at all where they asked for nothing.
    """
    from unicum.core.api.entry import Entry
    from unicum.statistics.badges import Badges
    from unicum.statistics.reading import Reader
    from unicum.statistics.settings import SECTION as statistics_section
    from unicum.core.settings.store import Settings
    from unicum.statistics import marker_text
    from unicum.statistics.battle.markup import ANON, UNKNOWN, WAITING

    class _NoSession(object):
        def repeat(self, seconds, call):
            raise AssertionError('this check installs nothing')

    rated = Entry(known=True, name='rated', countries=['FR', 'PL'],
                  ratings={'total': {'wnx': 1687.0}, 'recent': {'wnx': 1687.0}})
    figureless = Entry(known=True, name='figureless', countries=['FR', 'PL'],
                       ratings={'total': {}, 'recent': {}})
    states = (('an answered player', rated, None),
              ('an answer with no figure in it', figureless, UNKNOWN),
              ('an answer still on its way', None, WAITING),
              ('a player the server will not name', marker_text.ANONYMOUS, ANON))

    store = Settings(_NoSession(),
                     store=os.path.join(workdir, 'marker-settings.json'))
    store.add_section(statistics_section)
    settings = Reader(store)
    badges = Badges(scales=_Scales(),
                    directory=os.path.join(workdir, 'marker-badges'),
                    res_path='gui/maps/icons/unicum/badges',
                    drawable=lambda path: True)
    surface = _BattleFlags(settings, badges, {11: rated})

    for draws_rating in (True, False):
        for draws_flags in (True, False):
            settings.update({'battle': {'rating': draws_rating,
                                        'flags': draws_flags}})
            asked = 'rating %s, flags %s' % (draws_rating and 'on' or 'off',
                                             draws_flags and 'on' or 'off')
            for label, entry, word in states:
                # Raising is the failure this cannot afford: an exception out
                # of either renderer is an exception out of `_sync`, which
                # draws every marker on the screen, so one player's missing
                # answer took the whole screen with it.
                drawn, _, images = marker_text.data(surface, entry, True)
                answered = entry is not None and entry is not marker_text.ANONYMOUS
                figure = [word or '1687'] if draws_rating else []
                codes = ['FR', 'PL'] if draws_flags and answered else []
                check('%s: %s reads %r' % (asked, label, u'  '.join(figure + codes)),
                      drawn == u'  '.join(figure + codes))
                check('%s: %s draws %s' % (asked, label,
                                           'the word it says'
                                           if word and draws_rating else 'no word'),
                      ('absent.' in images) == bool(word and draws_rating))
                check('%s: %s draws every flag it names' % (asked, label),
                      all(('/%s.png' % code) in images for code in codes))

    settings.update({'battle': {'rating': True, 'flags': True}})
    check('a marker nobody asked to see says nothing at all',
          marker_text.data(surface, rated, False) == ('', marker_text.TEXT_COLOR, ''))
    # The sentinel answers every question an entry answers, which is what
    # keeps the next reader of it from being the one that raises.
    check('a player the server will not name is an answer with nothing in it',
          marker_text.ANONYMOUS.flags == []
          and settings.rating(marker_text.ANONYMOUS, 'battle') is None)
