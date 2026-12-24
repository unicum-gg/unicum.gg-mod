# -*- coding: utf-8 -*-
"""Checks for the win rate and battle count badges drawn beside a rating."""

from checks.common import check


def check_battle_count():
    """The label a battle count badge carries, and why it is rounded."""
    from unicum.statistics.badges import count

    check('a small count is written out', count(844) == '844')
    check('and grouped below ten thousand', count(9999) == '9 999')
    check('rounded to whole thousands above it', count(22565) == '22k')
    check('a big one too', count(161762) == '161k')
    check('the boundary rounds', count(10000) == '10k')
    check('and just below it does not', count(9500) == '9 500')
    check('zero is a real answer and is shown', count(0) == '0')

    # The rounding is not about width. A badge is one PNG per distinct label,
    # written into the player's game folder, and a battle count differs for
    # every player met. Rounded, the whole set is about a thousand files and
    # stays there; exact, it would grow without end.
    labels = set(count(n) for n in range(0, 1000000, 137))
    check('the whole range of counts needs only so many badges', len(labels) < 1200)
    check('and none of them carries a decimal', not any('.' in label for label in labels))

    # The client font has no thin space, and a missing glyph draws a box.
    check('nothing the client font cannot draw', all(ord(c) < 128 for c in count(9999)))


def check_winrate_label():
    from unicum.statistics.badges import winrate

    check('a win rate is a whole percent by default', winrate(58.7) == '59%')
    check('rounded, not truncated', winrate(58.4) == '58%' and winrate(58.5) == '59%')
    check('to a tenth when asked', winrate(58.7, decimal=True) == '58.7%')
    check('and a round number keeps its tenth', winrate(59.0, decimal=True) == '59.0%')
    # Four characters against six: the pill is drawn into a players panel
    # column, and the rating badge beside it is a whole number too.
    check('the default is the shorter label', len(winrate(58.7)) < len(winrate(58.7, True)))


class _Entry(object):
    def __init__(self, ratings, known=True):
        self.known = known
        self.ratings = ratings

    def stat(self, name, window):
        value = (self.ratings.get(window) or {}).get(name)
        return value if isinstance(value, (int, float)) else None


class _Settings(object):
    """Only what `extras` asks of the settings."""

    def __init__(self, winrate=None, battles=None, rated=True, decimal=False):
        self._winrate, self._battles = winrate, battles
        self._rated, self._decimal = rated, decimal

    def metric(self, surface):
        return 'wnx' if self._rated else None

    def vehicle_metric(self, surface):
        return self.metric(surface)

    def shows(self, surface):
        return self._rated

    def winrate_decimal(self):
        return self._decimal

    def extra(self, name, surface):
        if not self._rated:
            return None
        return self._winrate if name == 'winrate' else self._battles


class _Scales(object):
    def color(self, scale, value, unit=None):
        if scale != 'winrate' or unit != 'percent':
            return None
        return '#4A92B7' if value >= 56 else None


def _badges(tmp, scales=None):
    """A Badges that really draws, into a throwaway folder."""
    from unicum.statistics.badges import Badges
    return Badges(scales=scales, directory=tmp, res_path='gui/maps/icons/unicum/badges',
                  drawable=lambda path: True)


def check_extras_badges():
    import os
    import tempfile

    tmp = tempfile.mkdtemp()
    badges = _badges(tmp, _Scales())
    entry = _Entry({'total': {'battles': 161762, 'winrate': 58.7},
                    'recent': {'battles': 72, 'winrate': 52.7}})

    out = badges.extras(entry, _Settings(winrate='total', battles='total'), 'battle')
    check('both figures are drawn as badges, not as text',
          out.count('<IMG') == 2 and '<font' not in out)
    check('the win rate badge is painted on its own band', '59pct.4a92b7.' in out)
    # The one pill with no scale behind it. A colour invented for it would
    # claim a meaning the site does not publish.
    check('the battle count badge takes the one neutral band', '161k.4a4a4a.' in out)
    check('they are separated, since two touching images show a seam', '/> <IMG' in out)
    check('with a leading space, since they follow the rating badge', out.startswith(' '))

    # Named with the width they were drawn at, like every other size in a
    # badge's name: a badge already on disk is never drawn again, so the
    # same figure in a wider column has to be a file nobody has.
    written = sorted(os.listdir(tmp))
    wide = [name for name in written if name.startswith('161k.4a4a4a.')]
    check('each badge is a real file on disk',
          any(name.startswith('59pct.4a92b7.') for name in written) and len(wide) == 1)
    check('and a PNG at that',
          open(os.path.join(tmp, wide[0]), 'rb').read(8) == '\x89PNG\r\n\x1a\n')

    # Drawn once and reused: the whole reason the label is rounded.
    before = len(os.listdir(tmp))
    badges.extras(_Entry({'total': {'battles': 161999, 'winrate': 58.9}}),
                  _Settings(winrate='total', battles='total'), 'battle')
    check('a nearby count reuses the badge already drawn', len(os.listdir(tmp)) == before)

    out = badges.extras(entry, _Settings(winrate='total', battles='total', decimal=True), 'battle')
    check('the decimal setting reaches the badge', '58-7pct.4a92b7.' in out)


class _Record(object):
    """Only what `vehicle` asks of a per-vehicle record."""

    def __init__(self, scope='mode', battles=70, wnx=1933.6, known=True, winrate=58.7):
        self.known, self.scope, self.battles = known, scope, battles
        self.winrate = winrate
        self._wnx = wnx

    def rating(self, metric):
        return self._wnx if metric == 'wnx' else None


def check_vehicle_badges():
    """The pills a battle row shows for the tank its player brought."""
    import tempfile

    badges = _badges(tempfile.mkdtemp(), _VehicleScales())
    settings = _Settings(battles='total')

    out = badges.vehicle(_Record(), settings, 'battle')
    check('the rating on this tank is drawn as a badge',
          'wnx.1934.4a92b7.' in out and out.count('<IMG') == 2)
    check('the count of battles on it comes with it, on the neutral band',
          '70.4a4a4a.' in out)
    check('it leads with a space, like every group that follows a name',
          out.startswith(' '))

    # The same drawing as the career rating: same metric, same value, same
    # file. A second set of files for the same number would drift from the
    # first the day one scale changes.
    check('and the career rating draws the very same file',
          badges.markup('wnx', 1933.6) in out)

    # The tank's whole record, which is what the site sends for a mode it
    # publishes no per-vehicle block about. Still about this tank, so still
    # worth drawing -- in grey, which already means "true, but not the figure
    # you asked for" on the row beside it.
    out = badges.vehicle(_Record(scope='overall'), settings, 'battle')
    check('the tank\'s whole record is drawn, as text rather than pills',
          '<IMG' not in out and '1934' in out and '70' in out)
    check('and it carries its battle count, which a career fallback never does',
          out.count('#8a8a8a') == 2)
    check('a pair the site has never stored draws nothing',
          badges.vehicle(_Record(known=False), settings, 'battle') == '')
    check('and no record at all draws nothing', badges.vehicle(None, settings, 'battle') == '')
    # The one place a surface's choice about battle counts is overridden,
     # and the figure beside it is the reason: a career count is twenty
     # thousand and says nothing a reader did not assume, while a count on one
     # tank is four or four hundred and is the whole difference between a
     # rating worth reading and noise.
    check('the count on this tank is drawn even where career counts are off',
          badges.vehicle(_Record(), _Settings(), 'battle').count('<IMG') == 2)
    check('a tank with no battles on it has only its rating to show',
          badges.vehicle(_Record(battles=0), _Settings(), 'battle').count('<IMG') == 1)
    # A skirmish, a stronghold, the global map: Wargaming's expected values
    # are computed on random battles alone, so those modes have no WN rating
    # per vehicle and never will. The win rate is what survives.
    out = badges.vehicle(_Record(wnx=None), settings, 'battle')
    check('a mode the WN scales do not measure shows the win rate on the tank',
          '59pct.4a92b7.' in out and out.count('<IMG') == 2)
    check('and the rating takes precedence wherever there is one',
          '59pct' not in badges.vehicle(_Record(), settings, 'battle'))
    check('with neither, the count speaks alone',
          badges.vehicle(_Record(wnx=None, winrate=None), settings, 'battle').count('<IMG') == 1)
    check('and a surface showing nothing draws nothing here either',
          badges.vehicle(_Record(), _Settings(rated=False), 'battle') == '')


class _VehicleScales(object):
    def color(self, scale, value, unit=None):
        if scale == 'winrate':
            return '#4A92B7' if value >= 56 else None
        return '#4A92B7'


def check_page_figures():
    """The same figures, wrapped for a page instead of for Scaleform markup.

    The Tab screen and the results screen draw the badge as three fields they
    put in a style rather than as `<IMG>` markup. One drawing, two wrappings:
    this is the second one.
    """
    import tempfile
    from unicum.statistics import figures

    badges = _badges(tempfile.mkdtemp(), _VehicleScales())

    shown = figures.vehicle_figures(badges, _VehicleScales(), _Record(), 'wnx')
    check('a record drawn for a page carries its scope, its rating and its count',
          shown['scope'] == 'mode' and 'rating' in shown and 'battles' in shown)
    check('and the rating is the badge image, not a shape built in CSS',
          shown['rating']['image'].startswith('img://') and shown['rating']['width'] > 0)

    # Outside random battles there is no rating to draw; the win rate is.
    shown = figures.vehicle_figures(badges, _VehicleScales(), _Record(wnx=None), 'wnx')
    check('a mode with no WN rating draws the win rate in its place',
          'rating' not in shown and 'winrate' in shown and 'battles' in shown)
    check('with neither, the count stands alone',
          'winrate' not in figures.vehicle_figures(
              badges, _VehicleScales(), _Record(wnx=None, winrate=None), 'wnx'))

    check('a pair with no record at all is nothing, never a zero',
          figures.vehicle_figures(badges, None, None, 'wnx') is None
          and figures.vehicle_figures(badges, None, _Record(known=False), 'wnx') is None
          and figures.vehicle_figures(badges, None, _Record(battles=0), 'wnx') is None)

    check("the tank's whole record says so, for the page to draw it quieter",
          figures.vehicle_figures(badges, _VehicleScales(),
                                  _Record(scope='overall'), 'wnx')['scope'] == 'overall')

    # A page draws columns the way the markup surfaces do: the screen is
    # measured first, and every pill of a column is drawn to the widest
    # figure that column has to hold. The page then holds the place open on
    # the rows that have no figure for it (tab_screen.js).
    from unicum.core import badge_png

    rows = [(1687.0, None),
            (787.4, _Record(wnx=303.0, battles=70)),
            (5143.0, _Record(wnx=2836.0, battles=222))]
    widths = figures.columns(rows, 'wnx')
    check('a column is as wide as the widest figure it holds',
          widths['rating'] == badge_png.width_of(5143)
          and widths['vehicle'] == badge_png.width_of(2836)
          and widths['battles'] == badge_png.width_of('222'))
    check('a screen with nothing on its tanks has no vehicle column at all',
          figures.columns([(1687.0, None)], 'wnx') == {'rating': badge_png.width_of(1687)})

    pill = figures.rating_pill(badges, _VehicleScales(), 'wnx', 787.4, widths['rating'])
    check('and every pill in a column is drawn to it, not to its own figure',
          pill['width'] == widths['rating'] > badge_png.width_of(787))
    shown = figures.vehicle_figures(badges, _VehicleScales(),
                                    _Record(wnx=303.0, battles=70), 'wnx', widths)
    check('the pills of the tank take their columns the same way',
          shown['rating']['width'] == widths['vehicle']
          and shown['battles']['width'] == widths['battles'])
    # The two share one slot, so they have to share one width: a record
    # carries a rating or a win rate and never both.
    check('a win rate standing in for a rating stands in its column',
          figures.vehicle_figures(badges, _VehicleScales(), _Record(wnx=None, battles=70),
                                  'wnx', widths)['winrate']['width'] == widths['vehicle'])
    check('a page that measured nothing draws every pill to its own figure',
          figures.rating_pill(badges, _VehicleScales(), 'wnx', 787.4)['width']
          == badge_png.width_of(787))

    # The chips that name those columns, over the heading line.
    heads = figures.headers(badges, widths, 'wnx', 'recent')
    check('every column the screen has is named', sorted(heads) == ['battles', 'rating', 'vehicle'])
    check('and named by the chip the badges wear, drawn as an image',
          all(chip['image'].startswith('img://') and chip['width'] > 0
              for chip in heads.values()))
    # Drawn to the column, like every badge standing under it: a name the
    # width of its own letters sits in the middle of a width it does not
    # claim, and three of those do not read as a header.
    check('and drawn to the width of the column it names',
          heads['rating']['width'] == widths['rating']
          and heads['vehicle']['width'] == widths['vehicle']
          and heads['battles']['width'] == widths['battles'])
    check('while the same chip asked for no column is the very file the '
          'markup surfaces stamp on a badge',
          figures.chip_pill(badges, 'TANK')['image'][len('img://'):]
          in badges.chip_markup('TANK'))
    check('a screen with nothing on its tanks names only the column it has',
          sorted(figures.headers(badges, {'rating': 32}, 'wnx', 'recent')) == ['rating'])
    # All of them or none: a column left unnamed among named ones does not
    # read as unnamed, it reads as meaning something else.
    check('a window this mod has no word for leaves the whole header off',
          figures.headers(badges, widths, 'wnx', 'whenever') == {})

    # Why the names are one word. A chip stands over ONE column, and the
    # two-word captions this mod writes elsewhere are wider than the column
    # they would name, so they would lie over their neighbours.
    check('a one-word name fits inside a column of figures',
          badge_png.chip_size('WNX')[0] <= badge_png.width_of(5143)
          and badge_png.chip_size('TANK')[0] <= badge_png.width_of(5143))
    check('and a two-word one would be wider than the column it names',
          badge_png.chip_size('WNX TANK')[0] > badge_png.width_of(5143))


def check_plain_rating():
    """The grey number a row falls back to, and why it is not a pill."""
    import tempfile

    class Settings(object):
        def __init__(self, value=1933.6):
            self._value = value

        def rating(self, entry, surface):
            return self._value

    badges = _badges(tempfile.mkdtemp(), _VehicleScales())
    out = badges.plain(None, Settings(), 'battle')
    check('the stand-in is text, not a badge', '<IMG' not in out and '1934' in out)
    check('and grey, so it does not read as a figure on a scale', '#8a8a8a' in out)
    check('it leads with a space, like every group that follows a name', out.startswith(' '))
    check('no rating to stand in for draws nothing', badges.plain(None, Settings(None), 'battle') == '')


def check_marker_width_ignores_tags():
    """A tag's own text is not text the player reads.

    The colour of the grey stand-in carries three 8s. Measured as rating
    digits they would have widened the column by half a pill.
    """
    from unicum.statistics.battle.markup import markup_width

    check('a grey figure is measured by its digits alone',
          markup_width('<font face="$FieldFont" color="#8a8a8a">1934</font>') == 4 * 7)
    check('an image still counts for the width it declares',
          markup_width('<IMG SRC="img://b.png" width="38" height="12"/>') == 38)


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


def check_extras_fallbacks():
    import tempfile
    from unicum.statistics.badges import Badges

    entry = _Entry({'total': {'battles': 161762, 'winrate': 58.7}})
    plain = _badges(tempfile.mkdtemp(), _Scales())

    low = _Entry({'total': {'battles': 10, 'winrate': 48.0}})
    out = plain.extras(low, _Settings(winrate='total'), 'battle')
    check('a win rate off the painted range still shows, as text',
          '48%' in out and '<font' in out)

    # A client whose resource folder was made after it started cannot load
    # any badge; the figures must still reach the player.
    mute = Badges(scales=_Scales(), directory='', drawable=lambda path: False)
    out = mute.extras(entry, _Settings(winrate='total', battles='total'), 'battle')
    check('a client that cannot draw badges falls back to text',
          '59%' in out and '161k' in out and '<IMG' not in out)
    check('and that text is in the client own font', "face='$FieldFont'" in out)

    check('either figure can be off on its own',
          '%' not in plain.extras(entry, _Settings(battles='total'), 'battle'))
    check('both off draws nothing at all', plain.extras(entry, _Settings(), 'battle') == '')
    check('a surface turned off entirely draws nothing',
          plain.extras(entry, _Settings(winrate='total', battles='total', rated=False), 'battle') == '')
    check('a player the server knows nothing about draws nothing',
          plain.extras(_Entry({}, known=False), _Settings(battles='total'), 'battle') == '')
    check('nor does one whose window the server has not filled',
          plain.extras(_Entry({'total': {}}), _Settings(winrate='total', battles='total'), 'battle') == '')


def check_columns_hold_their_place():
    """A figure a player has not got leaves its column open rather than closing it.

    The battle screens lay a row out from its far end, so a row that simply
    leaves a column out does not come up one badge short: every column after
    the gap slides into its neighbour's place, and a screen of rows each
    missing a different figure reads as a staircase rather than as columns.
    That is what was reported, and this is the invariant that answers it:
    every row measures the same, whatever any one player is known for.
    """
    import os
    import struct
    import tempfile
    import zlib
    from unicum.core import badge_png
    from unicum.statistics.battle.markup import markup_width, padded, row_width

    def unpacked(png):
        """The pixels of a PNG this mod wrote, filter bytes and all."""
        at = 8
        while at < len(png):
            length = struct.unpack('>I', png[at:at + 4])[0]
            if png[at + 4:at + 8] == b'IDAT':
                return zlib.decompress(png[at + 8:at + 8 + length])
            at += 12 + length
        return None

    tmp = tempfile.mkdtemp()
    badges = _badges(tmp, _Scales())
    # A column is never narrower than the widest figure in it, which is what
    # `Drawing._column_widths` measures it as; a badge drawn in one wider
    # than that is what makes the column. Written here the same way, because
    # a hole is drawn to the COLUMN and a badge to the wider of the two: a
    # column measured too narrow would put the two at different widths and
    # the rows would not line up after all.
    widths = {'rating': 32, 'winrate': 34, 'battles': badge_png.width_of('161k')}
    shows = _Settings(winrate='total', battles='total')

    both = badges.extras(_Entry({'total': {'battles': 161762, 'winrate': 58.7}}), shows,
                         'battle', widths=widths)
    one = badges.extras(_Entry({'total': {'battles': 161762}}), shows, 'battle', widths=widths)
    neither = badges.extras(_Entry({}, known=False), shows, 'battle', widths=widths)

    check('a row missing a figure measures what a full row measures',
          markup_width(one) == markup_width(both) == markup_width(neither))
    check('because it still carries a slot per column',
          one.count('<IMG') == 2 and neither.count('<IMG') == 2)
    # Where the hole is, is the whole of it. One at the end of the row would
    # measure the same and leave every figure in the wrong column.
    check('and the hole stands in the column the figure is missing from',
          'blank.34.png' in one and one.index('blank.34') < one.index('161k'))

    check('a hole is a file of its own width, like every other badge',
          os.path.isfile(os.path.join(tmp, 'blank.34.png')))
    check('a column holds its figure and its hole at one width',
          markup_width(one) == markup_width(both))
    blank = badge_png.blank_png(34)
    check('and it is a PNG', blank[:8] == b'\x89PNG\r\n\x1a\n')
    # A hole that drew anything at all would be a black box on every row
    # that has nothing to say.
    check('whose every pixel is nothing at all', set(unpacked(blank)) == set(b'\x00'))
    check('no width, no slot: a column no row has is not a column',
          badges.spacer(0) == '' and badge_png.blank_png(0) is None)

    # A surface that is not a column asks for no widths, and gets what it
    # always got: the figures it has, and nothing where it has none.
    check('a surface with no columns draws no holes',
          badges.extras(_Entry({'total': {'battles': 161762}}), shows, 'battle').count('<IMG') == 1)

    row = ' ' + badges.spacer(widths['rating']) + both
    check('a row built of slots already measures the whole set',
          markup_width(row) == row_width(widths))
    check('so nothing is added in front of it',
          padded(row, row_width(widths), badges.spacer) == row)

    # A row on the tank its player brought carries the same columns as the
    # career row beside it, and fills one fewer: the tank's win rate stands
    # in the rating's column when there is no rating for the mode, so the
    # win rate column is a hole on every one of these rows.
    tank = _badges(tempfile.mkdtemp(), _VehicleScales()).vehicle(
        _Record(battles=70, wnx=1933.6), _Settings(winrate='total', battles='total'),
        'battle', widths=widths)
    check('a tank row carries a slot for every column too', tank.count('<IMG') == 3)
    check('with the hole in the win rate column, between the two it fills',
          tank.index('blank.34') > tank.index('wnx.1934') and
          tank.index('blank.34') < tank.index('70.4a4a4a'))
    check('so it measures the same as every other row', markup_width(tank) == row_width(widths))

    # The grey stand-in is text, not badges: it is measured rather than
    # drawn, so it is the one row that has to be made up to size.
    text = padded(' <font color="#8a8a8a">1934</font>', row_width(widths), badges.spacer)
    check('a row of text is filled up to the columns it stands in',
          markup_width(text) == row_width(widths))
    check('and filled in front, so what it does hold lands at the end',
          text.index('blank.') < text.index('1934'))


def check_badge_glyphs():
    """The masks a badge is laid out from, and the ones the new labels need."""
    from unicum.core import badge_png

    for label in ('59%', '58.7%', '161k', '9 999'):
        width = badge_png.width_of(label)
        check('a badge of %r has a width' % label, width > 0)
        drawn, rows = badge_png.pixels(label, '#4A92B7')
        check('and draws to exactly that width',
              drawn == width and len(rows) == badge_png.HEIGHT)

    # Every glyph these labels need must be in the set, or its cell comes out
    # blank and the badge silently loses a character.
    masks = badge_png._load()
    for char in '0123456789.%k':
        check('the mask set has %r' % char,
              char in masks['digits'] and char in masks['cells'])
    check('a digit keeps the grid cell the layout assumes',
          badge_png.cell_of('0') == badge_png.DIGIT_WIDTH)
    check('while a full stop is narrower than a digit',
          badge_png.cell_of('.') < badge_png.DIGIT_WIDTH)
    check('and a percent sign is wider', badge_png.cell_of('%') > badge_png.DIGIT_WIDTH)
    check('a rating still lays out grouped by thousands',
          ''.join(badge_png.layout(3818)) == '3 818')

    # A chip standing over a column sits directly above the badges it names,
    # and a square box over a rounded one is read as a mistake. The corner
    # mask is rendered for a twelve pixel badge and a chip is ten, so it is
    # fitted by keeping both of its ends -- never by scaling, which would
    # soften the curve into a different corner.
    def corners(rows):
        """The alpha of the four corner pixels of a drawing."""
        return [rows[y][x * 4 + 3] for y in (0, -1) for x in (0, -1)]

    _, chip_rows = badge_png.chip_pixels('WNX', 32)[1:]
    _, badge_rows = badge_png.pixels(5143, '#5A3175', 32)
    check('a chip is rounded with the very corner the badge under it has',
          corners(chip_rows) == corners(badge_rows))
    check('and that corner is a curve, not a square one drawn by accident',
          all(alpha < 255 for alpha in corners(chip_rows)))
    check('the middle of the chip is solid all the same',
          chip_rows[len(chip_rows) // 2][3] == 255)
    # Fitted, so the curve is the mask's own rows and not an average of them.
    check('a mask fitted to a shorter box keeps both of its ends',
          badge_png._corners(masks['left'], 10)[:2] == masks['left'][:2]
          and badge_png._corners(masks['left'], 10)[-2:] == masks['left'][-2:])
    check('and to a taller one stretches its solid middle',
          len(badge_png._corners(masks['left'], 20)) == 20
          and badge_png._corners(masks['left'], 20)[:2] == masks['left'][:2])


def check_entry_stat():
    """Unlike a rating, these never fall back to the other window."""
    from unicum.core.api.entry import Entry

    entry = Entry(known=True, ratings={'total': {'battles': 22565, 'winrate': 59.5},
                                       'recent': {'battles': None, 'winrate': None}})
    check('a figure comes from the window it was asked for',
          entry.stat('battles', 'total') == 22565)
    check('and a window the server has not filled says so, rather than lying',
          entry.stat('battles', 'recent') is None)
    check('a window that does not exist at all is the same answer',
          entry.stat('battles', 'nonsense') is None)
    check('while a rating still falls back to the career value',
          Entry(known=True, ratings={'total': {'wnx': 3274}, 'recent': {'wnx': None}})
          .rating('wnx', 'recent') == 3274)


def check_extras_setting():
    import os
    import tempfile
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate
    # The win rate and battle-count settings, and the reader that answers which
    # window each is shown over, are the Statistics mod's now: driven with its
    # section registered and read through the Reader the surfaces get.
    from unicum.statistics.settings import SECTION as statistics_section
    from unicum.statistics.reading import Reader
    S = (statistics_section,)

    check('battles are shown over a whole career by default', validate({}, S)['battles'] == 'total')
    check('so is the win rate', validate({}, S)['winrate'] == 'total')
    check('and the win rate is a whole percent', validate({}, S)['winrateDecimal'] is False)
    check('a nonsense value falls back to the default',
          validate({'battles': 'yesterday'}, S)['battles'] == 'total')
    check('and a real one survives', validate({'battles': 'recent'}, S)['battles'] == 'recent')
    check('the decimal survives a round trip',
          validate({'winrateDecimal': True}, S)['winrateDecimal'] is True)

    store_obj = Settings(Session(generation=0),
                         store=os.path.join(tempfile.mkdtemp(), 'settings.json'))
    store_obj.add_section(statistics_section)
    settings = Reader(store_obj)
    check('a fresh install draws both over the career',
          settings.extra('battles', 'battle') == 'total'
          and settings.extra('winrate', 'battle') == 'total')
    check('and to a whole percent', not settings.winrate_decimal())
    settings.update({'battles': 'off'})
    check('off means nothing to draw', settings.extra('battles', 'battle') is None)
    check('and leaves the win rate alone', settings.extra('winrate', 'battle') == 'total')
    # Deliberately NOT tied to the rating: contacts and the profile show a
    # name and a flag by default, and a player who asks for battle counts in
    # the garage means those two screens above all.
    settings.update({'battle': {'rating': False}})
    check('a surface showing flags but no rating still draws them',
          settings.extra('winrate', 'battle') == 'total')
    settings.update({'battle': {'rating': False, 'flags': False}})
    check('a surface turned off entirely draws nothing',
          settings.extra('winrate', 'battle') is None)
    settings.update({'enabled': False})
    check('the mod off draws nothing anywhere',
          settings.extra('winrate', 'contacts') is None)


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
