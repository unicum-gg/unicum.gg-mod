# -*- coding: utf-8 -*-
"""A side's average, drawn under the same column names and widths as the
rows it stands over."""
from __future__ import absolute_import

from checks.common import check


def check_a_side_average_keeps_its_columns(workdir):
    """A side's average stands under the names of the columns it is drawn to.

    The line over a team is drawn to the widths the ROWS were measured to,
    and both sides share one set of widths. So a side with nothing for a
    column -- a 30-day win rate belongs to whoever played in those 30 days,
    and one side can be all newcomers -- cannot simply leave it out: the
    figures after it move up a column, and the reader is shown a battle
    count under WIN RATE while the other side, which had one, shows the
    same figure one column along. One row, read two ways, on one screen,
    and nothing on either side of it looks wrong on its own.

    Also what the rows do on the tank: a mode with no per-vehicle rating
    puts the tank's win rate in the RATING column, so the average goes to
    the same slot and the same width. Sent to the career win rate's own
    column it was handed a width of zero -- the rows never put anything
    there -- and drew a narrow badge under a column measured for a wide
    one, with the battle count starting in front of its own.
    """
    import os

    from unicum.core import views
    from unicum.statistics.badges import Badges
    from unicum.statistics.reading import Reader
    from unicum.statistics.settings import SECTION as statistics_section
    from unicum.core.settings.store import Settings
    from unicum.statistics.battle import averages
    from unicum.statistics.battle.markup import markup_width
    from unicum.statistics.battle.teams import TeamNames

    class _NoSession(object):
        def repeat(self, seconds, call):
            raise AssertionError('this check installs nothing')

    class _Scales(object):
        def color(self, metric, value, unit=None):
            return '#4b8ec4'

    class _Side(TeamNames):
        """A surface resting where it was told, in the mode it was given.

        The two are not the same question and reading one for the other is
        what put TANK over a column of career figures: `_on_tank` is what
        the reader chose, `_tank_mode` is whether this battle has anything
        per vehicle to choose.
        """

        def __init__(self, badges, settings, widths, on_tank, mode='random'):
            self._badges, self._settings, self._widths = badges, settings, widths
            self._tank, self._mode = on_tank, mode

        def _on_tank(self):
            return self._tank

        def _tank_mode(self):
            return self._mode

    widths = {'rating': 32, 'winrate': 25, 'battles': 32}
    store = Settings(_NoSession(),
                     store=os.path.join(workdir, 'average-settings.json'))
    store.add_section(statistics_section)
    settings = Reader(store)
    badges = Badges(scales=_Scales(),
                    directory=os.path.join(workdir, 'average-badges'),
                    res_path='gui/maps/icons/unicum/badges',
                    drawable=lambda path: True)
    # The battle view is what re-sets these fields as HTML; without it the
    # mod writes plain digits and there are no columns to line up with.
    was = views.html_team_names
    views.html_team_names = lambda: True
    try:
        career = _Side(badges, settings, widths, False)
        whole = averages.parts(career, 1687.0, 54.0, 3300.0)
        check('a side with all three figures draws all three columns',
              len(whole) == 3)
        short = averages.parts(career, 1687.0, None, 3300.0)
        check('and a side missing one still draws three, so the names hold',
              len(short) == 3)
        check('with the missing one as wide as the column it holds open',
              markup_width(short[1][0]) == widths['winrate'])
        check('and the ones it does have unchanged beside it',
              [piece for piece, _ in short][::2] == [piece for piece, _ in whole][::2])
        check('every column keeps the name it had',
              [name for _, name in short] == [name for _, name in whole])
        check('and a side with nothing at all draws no line',
              averages.parts(career, None, None, None) == [])

        # On the tank, in a mode the site holds no per-vehicle rating for:
        # the rows put the tank's win rate in the rating column, so this
        # has to be there too.
        tank = averages.parts(_Side(badges, settings, widths, True),
                              None, 54.0, 3300.0)
        check('on the tank a win rate standing in for a rating takes three slots',
              len(tank) == 3)
        check('and is drawn to the rating column, where the rows draw it',
              markup_width(tank[0][0]) == widths['rating'])
        # The career win rate's own column belongs to the rows that are still
        # waiting for a tank record, and they hold its place open. An average
        # that skipped it started its battle count one column early.
        check('with the career column it does not fill held open behind it',
              markup_width(tank[1][0]) == widths['winrate']
              and markup_width(tank[2][0]) == widths['battles'])

        # And the mode where Wargaming publishes nothing per vehicle at all.
        # The rows cannot rest on a tank there however the reader set them:
        # `_marker` falls through to the career group, so these figures are
        # careers and the names over them have to say so.
        onslaught = _Side(badges, settings, widths, True, mode=None)
        check('a mode with no per-vehicle record names its columns as careers',
              [name for _, name in averages.parts(onslaught, 1687.0, 54.0, 3300.0)]
              == [name for _, name in whole])
    finally:
        views.html_team_names = was


def check_the_columns_hold_the_average_too():
    """A column is measured for the line over the rows as well as the rows.

    An average is drawn into the same columns as the rows and can be wider
    than any of them: battle counts of 900 and 10 000 measure 24 and 23
    pixels, and the average of the two, 5 450, measures 32. Measured from
    the rows alone, that column was eight pixels too narrow for the line
    standing over it, and the badge -- which is drawn to its own figure when
    the column it is given is smaller -- pushed the next column along.
    """
    from unicum.statistics import badges as badge_names
    from unicum.core.badge_png import width_of
    from unicum.statistics.battle import widths as widths_of

    class _Entry(object):
        def __init__(self, battles):
            self.known = True
            self._battles = battles

        def stat(self, name, window):
            return self._battles if name == 'battles' else None

    class _Lookup(object):
        def __init__(self, entries):
            self._entries = entries

        def get(self, kind, account_id):
            return self._entries.get(account_id)

        def vehicle(self, account_id, tank_id, mode):
            return None

        def needs_fetch(self, kind, account_id):
            return False

    class _Reading(object):
        """Only what the measurement and the average ask of the settings."""

        def metric(self, surface):
            return None

        def vehicle_metric(self, surface):
            return None

        def rating(self, entry, surface):
            return None

        def extra(self, name, surface):
            return 'total'

        def winrate_decimal(self):
            return False

        def wants_vehicle(self, surface):
            return False

        def shows_average(self, surface):
            return True

    class _Side(object):
        def __init__(self, lookup, settings):
            self._lookup, self._settings = lookup, settings

        def _on_tank(self):
            return False

        def _tank_mode(self):
            return None

        def _request(self, account_id):
            pass

    def vehicle(account_id):
        return type('VInfo', (object,), {
            'team': 1, 'isObserver': lambda self: False,
            'vehicleType': type('T', (object,), {'compactDescr': 100})(),
            'player': type('P', (object,), {'accountDBID': account_id})()})()

    vehicles = [vehicle(1), vehicle(2)]
    arena = type('ArenaDP', (object,), {
        'getVehiclesInfoIterator': lambda self: iter(vehicles),
        'isAllyTeam': lambda self, team: True})()
    side = _Side(_Lookup({1: _Entry(900), 2: _Entry(10000)}), _Reading())

    widest, means = widths_of.measure(side, arena, lambda team: True)
    check('the rows alone would measure the narrower of the two counts',
          max(width_of(badge_names.count(900)),
              width_of(badge_names.count(10000))) == 24)
    check('and the average of them is wider than that',
          width_of(badge_names.count(5450)) == 32)
    check('so the column is measured for the average as well',
          widest.get('battles') == 32)
    check('and the figures come back with the widths, off the one walk',
          means[True][2] == 5450.0)

