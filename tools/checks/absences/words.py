# -*- coding: utf-8 -*-
"""The three absent words themselves: that one module decides which a row
says, that each state maps to the right one, and that the badge each becomes
reaches every wrapping a surface hands over."""
from __future__ import absolute_import

import os

from checks.absences._helpers import (DECIDES, SPELLINGS, SURFACES, _asks,
                                       _source)
from checks.common import check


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
