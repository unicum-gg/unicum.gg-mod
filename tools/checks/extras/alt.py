# -*- coding: utf-8 -*-
"""The extended-info (Alt) key that puts a battle row on the tank its player
brought, and the pairs asked for as the battle loads rather than on the press."""
from __future__ import absolute_import

from checks.common import check


def check_alt_swaps_to_the_tank():
    """Alt puts a battle row on the tank its player brought, where it can.

    The swap is a swap, not an addition: the players panel column is the
    narrowest place these numbers fit, and the career figure and the figure
    on one tank cannot both be in it.
    """
    from unicum.core import modes
    from unicum.statistics.battle.flags import BattleFlags

    class Alt(object):
        def __init__(self, down):
            self.down = down

    class Settings(object):
        def __init__(self, waiting=(), figures='both'):
            self._waiting, self._figures = waiting, figures

        def alt_only(self, surface):
            return surface in self._waiting

        def rests_on_tank(self, surface):
            return self._figures == 'tank'

        def swaps_figures(self, surface):
            return self._figures != 'career'

    drawing = BattleFlags(None, None, None, None, Settings())

    check('with no Alt key at all the row stays on the career figures',
          not drawing._on_tank())
    drawing.alt = Alt(False)
    check('and with Alt up too', not drawing._on_tank())
    drawing.alt = Alt(True)
    check('held, the row goes on the tank', drawing._on_tank())

    # Alt is asked to do two things: show a surface that waits for it, and
    # change what an already visible one says. The three battle surfaces are
    # drawn from one string of markers, so the question is asked once for all
    # three: if any of them shows without Alt, Alt is free to change it.
    drawing._settings = Settings(waiting=['panel'])
    check('a surface waiting for Alt does not stop the one beside it swapping',
          drawing._on_tank())
    drawing._settings = Settings(waiting=['panel', 'tab', 'loading'])
    check('with every surface waiting for Alt, the key is spent and nothing swaps',
          not drawing._on_tank())

    # The name this guard used to read was not a surface at all, so it
    # answered False for everyone and never guarded anything.
    from unicum.statistics.battle.drawing import _ALT_SURFACES
    check('and the surfaces it asks about are the ones that exist',
          set(_ALT_SURFACES) == set(['panel', 'tab', 'loading']))

    # ------------------------- a side's average, measured where its rows are
    #
    # The rows went on the tank and the average stayed on careers, so one
    # column held two answers to two different questions and read as one
    # answer that did not add up. `_on_tank` decides both now.
    from unicum.statistics.battle.teams import TeamNames

    class _Record(object):
        def __init__(self, battles, wnx=None, winrate=None):
            self.known, self.battles = True, battles
            self.winrate, self._wnx = winrate, wnx

        def rating(self, metric):
            return self._wnx if metric == 'wnx' else None

    class _Lookup(object):
        def __init__(self, records=None, entries=None):
            self._records, self._entries = records or {}, entries or {}

        def vehicle(self, account_id, tank_id, mode):
            return self._records.get((account_id, tank_id))

        def needs_fetch(self, kind, account_id):
            return False

        def get(self, kind, account_id):
            return self._entries.get(account_id)

    class _Entry(object):
        def __init__(self, wnx, winrate, battles):
            self._stats = {'winrate': winrate, 'battles': battles}
            self.wnx = wnx

        def stat(self, name, window):
            return self._stats.get(name)

    class _Side(TeamNames):
        def __init__(self, on_tank, lookup, settings):
            self._on, self._lookup, self._settings = on_tank, lookup, settings

        def _on_tank(self):
            return self._on

        def _tank_mode(self):
            return 'random'

        def _request(self, account_id):
            pass

    class _Reading(object):
        """Only what the averages ask of the settings."""

        def metric(self, surface):
            return 'wnx'

        def vehicle_metric(self, surface):
            return 'wnx'

        def rating(self, entry, surface):
            return entry.wnx if entry is not None else None

        def extra(self, name, surface):
            return 'total'

    from unicum.statistics.battle import averages

    pairs = [(1, 100), (2, 200), (3, 300)]
    records = {(1, 100): _Record(80, wnx=2000, winrate=60.0),
               (2, 200): _Record(20, wnx=1000, winrate=40.0)}
    entries = {1: _Entry(4000, 70.0, 9000), 2: _Entry(2000, 50.0, 1000)}
    lookup = _Lookup(records, entries)

    on_tank = averages.figures(_Side(True, lookup, _Reading()), pairs)
    check('on the tank, the average is of the tanks the side brought',
          on_tank == (1500.0, None, 50.0))
    career = averages.figures(_Side(False, lookup, _Reading()), pairs)
    check('and on the career it is of careers, as it always was',
          career == (3000.0, 60.0, 5000.0))
    check('so the two are not the same number, which is the whole point',
          on_tank[0] != career[0])

    # A player the site holds nothing about is in no mean rather than in one
    # as a zero: the third pair has no record and no entry, and neither
    # average counts it.
    check('a player with nothing known is in neither average',
          len(pairs) == 3 and on_tank[0] == 1500.0 and career[0] == 3000.0)

    # A skirmish has no WN rating per vehicle. The line used to vanish whole
    # when the rating came back empty, taking the win rate and the count with
    # it; now the figures it does have are drawn.
    bare = {(1, 100): _Record(80, winrate=60.0), (2, 200): _Record(20, winrate=40.0)}
    rating, winrate, count = averages.figures(_Side(True, _Lookup(bare), _Reading()), pairs)
    check('with no rating for the mode, the win rate and the count still stand',
          rating is None and winrate == 50.0 and count == 50.0)

    # A mode the WN scales do not cover has no per-vehicle question to ask,
    # so nothing is ever fetched and the rows fall through to the career
    # group. The average used to stay empty there: one column answering two
    # questions, which is the thing this was meant to stop.
    empty = _Side(True, _Lookup({}, entries), _Reading())
    check('with nothing known on the tank, the average falls back to careers',
          averages.figures(empty, pairs) == (3000.0, 60.0, 5000.0))

    # Read from the other end: a row set to rest on the tank shows the tank
    # with nothing held, and Alt is the glance at the career instead. Holding
    # a key is fine for a second opinion and no way to read the figure you
    # came for.
    drawing._settings = Settings(figures='tank')
    drawing.alt = Alt(False)
    check('a row set to rest on the tank needs no key at all', drawing._on_tank())
    drawing.alt = Alt(True)
    check('and Alt shows the career it rests away from', not drawing._on_tank())
    drawing._settings = Settings(figures='tank', waiting=['panel', 'tab', 'loading'])
    check('with every surface waiting for Alt, a revealed row arrives as it rests',
          drawing._on_tank())

    # The third value: the career alone, where Alt has nothing to swap to and
    # must not pretend it has.
    drawing._settings = Settings(figures='career')
    drawing.alt = Alt(True)
    check('under the career alone, holding Alt swaps nothing', not drawing._on_tank())
    drawing.alt = Alt(False)
    check('and it rests on the career too', not drawing._on_tank())

    # FIGURE_CHOICES and FIGURED stay the core's shared vocabulary, but the
    # per-surface DEFAULTS that carry `figures` are the Statistics section's.
    from unicum.core.settings.defaults import FIGURE_CHOICES, FIGURED
    from unicum.statistics.settings import SECTION as statistics_section
    DEFAULTS = statistics_section.defaults()
    check('the choice lives on the surfaces that know which tank a row is about',
          FIGURED == ('battle', 'battleResults'))
    # The battle keeps what it shipped with. A surface that gains the choice
    # later starts on the career, so nothing a reader already had changes
    # under them and nothing new is asked of the site unheard.
    check('the battle starts where it is today, a new surface on the career',
          DEFAULTS['battle']['figures'] == 'both'
          and DEFAULTS['battleResults']['figures'] == 'career')
    check('its values are the three a row can be about, career first',
          FIGURE_CHOICES == ('career', 'tank', 'both')),
    check('and no surface that has no tank to speak of carries it',
          not [s for s in ('contacts', 'profile', 'stronghold') if 'figures' in DEFAULTS[s]])

    # Read once for the battle. It cannot change inside one, and this is
    # asked for every player on every pass.
    held, asked = modes.current_wg_mode, []
    try:
        modes.current_wg_mode = lambda: asked.append(1) or 'random'
        check('the mode is the one being played', drawing._tank_mode() == 'random')
        drawing._tank_mode()
        drawing._tank_mode()
        check('and the client answers for it once a battle, not once a row', len(asked) == 1)

        drawing = BattleFlags(None, None, None, None, Settings())
        del asked[:]
        modes.current_wg_mode = lambda: asked.append(1) or None
        check('a mode Wargaming publishes no per-vehicle record for has no mode at all',
              drawing._tank_mode() is None)
        drawing._tank_mode()
        check('and that answer is held too, rather than asked again every pass',
              len(asked) == 1)
    finally:
        modes.current_wg_mode = held

    # One request for the screen, not one per row: Alt going down redraws
    # every row in the same pass.
    asked = []

    class Session(object):
        def callback(self, delay, func):
            asked.append(delay)

    from unicum.statistics.battle.flags import _BATCH_DELAY, _PAIR_DELAY
    # The rows of a loading battle arrive over seconds, and nobody is waiting
    # on a tank the instant it lands: Alt comes later. Gathering them for
    # longer than the roster is what makes it one request instead of ten.
    check('the tanks are gathered for longer than the roster is',
          _PAIR_DELAY > _BATCH_DELAY)

    drawing = BattleFlags(Session(), None, None, None, Settings())
    drawing._request_vehicle(1, 100, 'random')
    drawing._request_vehicle(2, 200, 'random')
    drawing._request_vehicle(3, 300, 'random')
    check('three rows asking at once queue one flush',
          len(asked) == 1 and drawing._pending_pairs == set([(1, 100), (2, 200), (3, 300)]))
    check('and it is the slower of the two delays', asked == [_PAIR_DELAY])
    check('and the mode they are read over travels with them',
          drawing._pair_mode == 'random')


def check_a_tank_is_asked_for_before_alt():
    """The pairs are asked for as the battle loads, not on the first press.

    Waiting for the press was the cheaper of the two and it put the whole wait
    where it hurts: the site answers these in twenty to thirty seconds under
    load, which turns a key held for a moment into a key held for nothing.
    """
    from unicum.core import modes
    from unicum.statistics.battle.flags import BattleFlags

    class Alt(object):
        def __init__(self, down):
            self.down = down

    #: Stands for a player the site has already answered for.
    _ANSWERED = object()

    class Lookup(object):
        def needs_fetch(self, kind, entity_id):
            return False

        def get(self, kind, entity_id):
            # A player already answered for. This check is about the
            # PER-VEHICLE record arriving late, not about the player's own
            # answer being missing, which now draws its own stand-in.
            return _ANSWERED

        def needs_vehicle(self, account_id, tank_id, mode=None):
            return True

        def vehicle(self, account_id, tank_id, mode=None):
            return None

    class Settings(object):
        def shows(self, surface):
            return True

        def rating(self, entry, surface):
            # A figure of their own, so this check stays about the vehicle
            # record arriving late rather than about a missing player.
            return 1234

        def metric(self, surface):
            # A surface that draws a rating at all, which is what decides
            # whether a row with no figure says a word or stays bare.
            return 'wnx'

        def shows_flags(self, surface):
            return False

        def alt_only(self, surface):
            return False

        def rests_on_tank(self, surface):
            return False

        def swaps_figures(self, surface):
            return True

        def wants_vehicle(self, surface):
            return True

    class Badges(object):
        def rating(self, entry, settings, surface, width=0):
            return ' career'

        def absent_markup(self, text, width=0):
            return ' ' + text

        def extras(self, entry, settings, surface, compact=False, widths=None):
            return ''

        def vehicle(self, record, settings, surface, widths=None):
            return ''

        def plain(self, entry, settings, surface):
            return ' grey'

        def spacer(self, width):
            # No columns in this check, so nothing holds a place in one.
            return ''

    class Session(object):
        def callback(self, delay, func):
            pass

    drawing = BattleFlags(Session(), Lookup(), None, Badges(), Settings())
    held = modes.current_wg_mode
    try:
        modes.current_wg_mode = lambda: 'random'
        badge = drawing._marker(1, 100)[1]
        check('a tank is asked for with Alt up, so the answer is in hand when Alt goes down',
              drawing._pending_pairs == set([(1, 100)]))
        check('and until it is, the row shows the career figures as always', badge == ' career')

        drawing.alt = Alt(True)
        check('held with nothing in hand, the row shows the career rating in grey, not nothing',
              drawing._marker(1, 100)[1] == ' grey')

        modes.current_wg_mode = lambda: None
        drawing = BattleFlags(Session(), Lookup(), None, Badges(), Settings())
        drawing.alt = Alt(True)
        check('and in a mode with no per-vehicle record, no pair is asked for and nothing changes',
              drawing._marker(1, 100)[1] == ' career' and not drawing._pending_pairs)
    finally:
        modes.current_wg_mode = held

    check('a row with no tank asks for nothing',
          BattleFlags(Session(), Lookup(), None, Badges(), Settings())._marker(1)[1] == ' career')
