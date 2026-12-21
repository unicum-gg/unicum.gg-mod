# -*- coding: utf-8 -*-
"""Every surface says the same thing when there is no figure to draw.

There are three reasons a row has no rating and the mod has a word for each:
ANO for a player the server will not name, `...` while the answer is on its
way, UNK for an answer that came and held no figure. A row that simply draws
nothing says none of them, and a reader cannot tell a mod that is working
from a mod that is broken.

Written on 2026-12-21, after the owner found three of these by eye, one
battle at a time: the markers above the vehicles said all three, the players
panel put ANO in the wrong column, and the Tab's own page said none of them
and dropped the row instead. Nothing compared them, so nothing complained.

Two checks, because there are two ways this breaks.

`check_one_place_decides_what_a_row_says` is the one that matters for the
next surface. The cascade used to be spelled out wherever a row was built,
four times over, and four spellings is four chances to be the one that
forgets. It lives in `markup.absent_word` now, and this reads the sources to
make sure nobody has started a fifth.

`check_the_absent_words_answer_every_state` is the behaviour itself: each
state in, the right word out, through the function every surface calls.
"""
from __future__ import absolute_import

import os
import re

from checks.common import check

#: Where a row is built. Each of these drew its own answer at some point.
SURFACES = (
    'statistics/battle/drawing.py',
    'statistics/tab_screen.py',
    'statistics/name_markers.py',
    'statistics/battle_results/rows.py',
    'statistics/lobby/flags.py',
    'statistics/lobby/rooms.py',
)

#: The words themselves, which only their own module may name. A surface
#: that spells one out is a surface deciding for itself again.
SPELLINGS = re.compile(r"\b(ANON|UNKNOWN|WAITING)\b|(?<![\w.])'(ANO|UNK)'")


def _source(name):
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(here, 'src', 'unicum', *name.split('/'))
    if not os.path.isfile(path):
        return None
    with open(path) as handle:
        return handle.read()


def check_one_place_decides_what_a_row_says():
    """No surface works out the word for itself.

    A source check, like the one `boundaries.py` keeps over the imports, and
    for the same reason: what it guards cannot be observed by running one
    surface, only by comparing them, and comparing them is what nobody does
    until a player says a screen looks wrong.
    """
    from unicum.statistics.battle import markup

    check('the three words live in one module',
          (markup.ANON, markup.UNKNOWN, markup.WAITING) == ('ANO', 'UNK', '...'))
    check('and one function decides which of them a row says',
          callable(getattr(markup, 'absent_word', None)))

    missing = [name for name in SURFACES if _source(name) is None]
    check('every surface this watches is still where it was: %s'
          % (', '.join(missing) or 'all of them'), not missing)

    spelling = []
    for name in SURFACES:
        source = _source(name) or ''
        if SPELLINGS.search(source):
            spelling.append(name)
    check('no surface spells a word out for itself: %s'
          % (', '.join(spelling) or 'none does'), not spelling)


def check_the_absent_words_answer_every_state():
    """Each reason in, its own word out, and a figure says nothing at all."""
    from unicum.statistics.battle.markup import (ANON, UNKNOWN, WAITING,
                                                 absent_word)

    entry = object()
    check('a player the server will not name is ANO',
          absent_word(True, None, None) == ANON)
    check('and stays ANO even once something is known about them',
          absent_word(True, entry, 1687.0) == ANON)
    check('an answer still on its way is the waiting dots',
          absent_word(False, None, None) == WAITING)
    check('an answer that came with no figure in it is UNK',
          absent_word(False, entry, None) == UNKNOWN)
    check('and a figure is no word at all, so the badge draws',
          absent_word(False, entry, 1687.0) is None)
    # The order of certainty, which is what makes the three readable: one is
    # final, one is a moment, one is an answer. Getting it the other way
    # round would call a player nobody will ever name "not answered yet".
    check('nothing ever coming outranks nothing having come',
          absent_word(True, None, None) != absent_word(False, None, None))


def check_a_surface_cannot_quietly_stop_saying_them(workdir):
    """The words reach a drawn badge, which is what a surface hands over.

    `absent_word` picking the right word is worth nothing if what the
    surfaces do with it never becomes a file. This draws all three the way
    `Badges` draws them and the way the Gameface pages ask for them, so the
    two wrappings cannot drift into one working and one not.
    """
    from unicum.core import figures
    from unicum.core.badges import Badges
    from unicum.statistics.battle.markup import ANON, UNKNOWN, WAITING

    badges = Badges(scales=None, directory=os.path.join(workdir, 'badges'),
                    res_path='gui/maps/icons/unicum/badges',
                    drawable=lambda path: True)
    for word in (ANON, UNKNOWN, WAITING):
        drawn = badges.absent(word, 32)
        check('%r draws a badge of its column width' % word,
              drawn is not None and drawn[1] == 32)
        check('%r reaches a Gameface page as an image, not a shape' % word,
              (figures.absent_pill(badges, word, 32) or {}).get('image'))
        check('%r reaches a Scaleform field as markup' % word,
              '<IMG' in (badges.absent_markup(word, 32) or ''))


class _Lookup(object):
    """What `_publish` asks about a player, answered from a plain dict."""

    def __init__(self, answers):
        self._answers = answers
        self.asked = []

    def needs_fetch(self, kind, account_id):
        return account_id not in self._answers

    def get(self, kind, account_id):
        return self._answers.get(account_id)

    def needs_vehicle(self, account_id, tank_id, mode):
        return False

    def vehicle(self, account_id, tank_id, mode):
        return None

    def prefetch(self, **kwargs):
        self.asked.append(kwargs)


class _Model(object):
    """A Tab model that keeps what it was handed."""

    def __init__(self):
        self.text = None

    def _setString(self, key, text):
        self.text = text


def check_the_tab_publishes_every_row(workdir):
    """The Tab's page is told about a player it has no figure for.

    The question a battle could not answer. Its own log line is written once,
    a second after the screen opens and before the answers are in, so it
    reports what had arrived by then and never corrects itself: a reader
    cannot tell a row that was dropped from a row that was still coming.

    So the publisher is run here instead, over a roster holding all four
    states, and what the page would have been handed is read back out of the
    string it was given. Before 2026-12-21 this screen skipped a player it
    was waiting on and one with no account id, and drew nothing where a
    figure was missing: three of these five rows would simply not be there.
    """
    import json

    from unicum.core.api.entry import Entry
    from unicum.core.badges import Badges
    from unicum.core.settings.store import Settings
    from unicum.statistics.tab_screen import TabScreen

    class _NoSession(object):
        def repeat(self, seconds, call):
            raise AssertionError('this check installs nothing')

    rated = Entry(known=True, name='rated',
                  ratings={'total': {'wnx': 1687.0}, 'recent': {'wnx': 1687.0}})
    figureless = Entry(known=True, name='figureless',
                       ratings={'total': {}, 'recent': {}})
    roster = [(['Rated'], 11, None, True),
              (['Figureless'], 22, None, True),
              (['Waiting'], 33, None, False),
              (['Nameless'], 0, None, False)]

    screen = TabScreen.__new__(TabScreen)
    screen._settings = Settings(_NoSession(),
                                store=os.path.join(workdir, 'tab-settings.json'))
    screen._badges = Badges(scales=None, directory=os.path.join(workdir, 'tab-badges'),
                            res_path='gui/maps/icons/unicum/badges',
                            drawable=lambda path: True)
    screen._scales = None
    screen._lookup = _Lookup({11: rated, 22: figureless})
    screen._textures = type('_Flags', (object,), {'source': lambda s, code: None})()
    screen._alt = None
    screen._published = {}
    screen._roster = lambda: roster

    model = _Model()
    screen._publish(model)
    check('the Tab publishes something at all', model.text)
    players = json.loads(model.text or '{}').get('players') or {}
    check('every row of the roster reaches the page, not just the rated ones: '
          '%d of %d' % (len(players), len(roster)), len(players) == len(roster))
    # The three absent ones must carry the DRAWN word. The rated one is
    # given no scales here, so it legitimately falls back to {value, color},
    # which is the path a client whose scales have not landed yet takes.
    for name in ('Figureless', 'Waiting', 'Nameless'):
        check('%s is on the page, with its word drawn' % name,
              bool((players.get(name) or {}).get('image')))
    check('and the rated one carries a figure either way',
          bool((players.get('Rated') or {}).get('image')
               or (players.get('Rated') or {}).get('value') is not None))
    check('the one it is still waiting on was asked for',
          any(33 in (call.get('players') or []) for call in screen._lookup.asked))

    # And the step above it, which is where this went wrong. `_publish`
    # handling a row with no account id proves nothing if the roster never
    # hands one over, and for weeks it did not: ANO could not reach this
    # screen however carefully the rest of it asked. The roster reads the
    # arena through the client, so what is checked is the one line that
    # decided it -- the same source check `boundaries.py` keeps, for the
    # same reason: nothing observable from running one piece.
    source = _source('statistics/tab_screen.py') or ''
    check('the Tab roster hands over a row with no account id',
          not re.search(r'if not account_id:\s+continue', source))
