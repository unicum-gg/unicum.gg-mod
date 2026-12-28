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

Split by surface so no one file runs long:
  - `words`  -- one module decides the three words, each state maps to the
    right one, and the badge each becomes reaches every wrapping.
  - `tab`    -- the players page is told about every row, absent ones too.
  - `marker` -- the markers over the vehicles, every state and setting.
The surfaces watched, the word spellings, the source readers and the fakes
the tab and marker checks share live in `_helpers`.
"""
from __future__ import absolute_import

from checks.absences.marker import (
    check_a_marker_says_a_word_without_losing_the_flags)
from checks.absences.tab import check_the_tab_publishes_every_row
from checks.absences.words import (
    check_a_surface_cannot_quietly_stop_saying_them,
    check_one_place_decides_what_a_row_says,
    check_the_absent_words_answer_every_state)

__all__ = [
    'check_one_place_decides_what_a_row_says',
    'check_the_absent_words_answer_every_state',
    'check_a_surface_cannot_quietly_stop_saying_them',
    'check_the_tab_publishes_every_row',
    'check_a_marker_says_a_word_without_losing_the_flags',
]
