# -*- coding: utf-8 -*-
"""The players page is told about every row, including the ones with no
figure, no name, or no answer yet."""
from __future__ import absolute_import

import os
import re

from checks.absences._helpers import _Lookup, _source
from checks.common import check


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
    # store itself (the statistics mod's `setup`).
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
