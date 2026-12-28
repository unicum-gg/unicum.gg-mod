# -*- coding: utf-8 -*-
"""Shared by the absence checks: the surfaces watched, the word spellings, the
source readers, and the fakes the Tab and marker checks both drive.

Paths are taken off `checks.common.REPO` rather than this file's `__file__`, so
they stay right wherever in the package a reader of them lives.
"""
from __future__ import absolute_import

import ast
import os
import re

from checks.common import REPO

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
    path = os.path.join(REPO, 'src', 'unicum', *name.split('/'))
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
