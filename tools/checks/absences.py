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

import ast
import os
import re

from checks.common import check

#: Where a row is built. Each of these drew its own answer at some point.
SURFACES = (
    'statistics/battle/drawing.py',
    'statistics/tab_screen.py',
    'statistics/marker_text.py',
    'statistics/battle_results/rows.py',
    'statistics/lobby/flags.py',
    'statistics/lobby/rooms.py',
)

#: The ones that say a word today, which must say it by asking.
#:
#: Not spelling a word out is only half of it: a surface can work the whole
#: cascade out for itself and never name a word, by asking its own questions
#: in its own order and handing the answer to `Badges.absent`. So the ones
#: that draw a word are named here, and have to be seen CALLING the one
#: function that decides which word it is.
#:
#: The other two draw none at all. A hangar marker and a room's list hold a
#: rating or nothing, and whether they should say more than that is the
#: owner's question, not a check's. They stay in `SURFACES` so that the day
#: one of them does answer, this fails until the answer comes from the same
#: place as everybody else's.
DECIDES = frozenset((
    'statistics/battle/drawing.py',
    'statistics/tab_screen.py',
    'statistics/marker_text.py',
    'statistics/battle_results/rows.py',
))

#: The words themselves, which only their own module may name. A surface
#: that spells one out is a surface deciding for itself again.
#:
#: Both quote styles and all three words. The first spelling of this caught
#: `'UNK'` and let `"UNK"` and `'...'` straight through, which is the same
#: hole it was written to close: a guard that only looks like it holds is
#: worse than none at all, because nobody looks twice at a green check.
SPELLINGS = re.compile(r'\b(?:ANON|UNKNOWN|WAITING)\b'
                       r'|(?<![\w.])(["\'])(?:ANO|UNK|\.\.\.)\1')


def _source(name):
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(here, 'src', 'unicum', *name.split('/'))
    if not os.path.isfile(path):
        return None
    with open(path) as handle:
        return handle.read()


def _asks(source):
    """How many times this source CALLS the one function that decides.

    Read off the syntax, not off the text. Every surface that says a word
    imports `absent_word`, and the first spelling of this looked for the
    name: a surface could keep the import, write the cascade out again
    underneath it, and pass. The import is what a dead name looks like, and
    a call is what asking looks like.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return 0
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == 'absent_word':
                    names.add(alias.asname or alias.name)
    calls = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in names:
            calls += 1
        elif isinstance(func, ast.Attribute) and func.attr == 'absent_word':
            calls += 1
    return calls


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

    spelling, deciding = [], []
    for name in SURFACES:
        source = _source(name) or ''
        if SPELLINGS.search(source):
            spelling.append(name)
        if (name in DECIDES) != bool(_asks(source)):
            deciding.append(name)
    check('no surface spells a word out for itself: %s'
          % (', '.join(spelling) or 'none does'), not spelling)
    check('every surface that says a word asks which, and only those: %s'
          % (', '.join(deciding) or 'all of them'), not deciding)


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
    from unicum.statistics import figures
    from unicum.statistics.badges import Badges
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

    # And the session where the badge folder was not in the client's resource
    # index when the client read it, which is the state every client patch
    # starts in and lasts until the next restart. A page that showed nothing
    # there would be showing nothing for a whole evening, for the readers who
    # most need to be told that the mod is working.
    undrawable = Badges(scales=None, directory=os.path.join(workdir, 'unindexed'),
                        res_path='gui/maps/icons/unicum/badges',
                        drawable=lambda path: False)
    for word in (ANON, UNKNOWN, WAITING):
        check('%r is still said where no badge can be drawn' % word,
              (figures.absent_pill(undrawable, word, 32) or {}).get('value') == word
              and (figures.absent_text(word) or {}).get('value') == word)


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
    from unicum.statistics.badges import Badges
    from unicum.statistics.reading import Reader
    from unicum.statistics.settings import SECTION as statistics_section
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
    # The ratings readers (shows, metric, figures) are the mod's now, over the
    # store: register the section so the store carries the ratings keys, then
    # wrap it in the Reader every ratings surface is handed in place of the
    # store itself (`products._start_statistics`).
    _store = Settings(_NoSession(), store=os.path.join(workdir, 'tab-settings.json'))
    _store.add_section(statistics_section)
    screen._settings = Reader(_store)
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
