# -*- coding: utf-8 -*-
"""Every badge the mod draws, and every surface that draws one, on one page.

    python tools/visuals/board.py --game "C:/Games/World_of_Tanks_EU"

Run under either interpreter: the page is drawn by the mod's own code
rather than by an imitation of it, so the work happens in the client's Python
2.7 and relaunch.py hands it over when the command came from Python 3. The badges on the page are the PNG bytes `badge_png` writes into
a player's game folder, the widths are what `markup_width` measures, and each
row is composed by calling the same methods, in the same order, with the same
column widths as the surface it stands for. A page that imitated all that
would agree with the mod right up until the day it mattered.

What it is for is alignment. Surfaces that read alike in the source compose
differently, and one file at a time the difference is invisible: a battle row
pads every figure into a measured column and carries flags as a column of
their own, a hangar marker draws flags first and lets each badge take its own
width, a room list draws the rating alone, and the results screen is handed
figures and styles them itself. Put them on one page and the disagreements are
the first thing you see.

The rows are composed by board_rows.py and drawn by board_page.py.
"""
from __future__ import absolute_import

import sys

if sys.version_info[0] >= 3:
    # Drawn by the mod's own code, which is the client's Python 2.7. See
    # relaunch.py: this hands the whole command over and never returns.
    from relaunch import under_python27

    under_python27(__file__)

import json
import optparse
import os
import shutil
import sys
import tempfile

import board_env  # noqa: F401  (registers the client stand-ins)
import board_page
import board_rows

from unicum.core import badge_png, badge_text as badge_names
from unicum.core.api.scales import RatingScales
from unicum.statistics.badges import Badges
from unicum.core.settings.store import Settings
from unicum.statistics.battle.markup import ANON, UNKNOWN, WAITING, row_width

#: Where the client keeps the scales it fetched, under the game directory.
SCALES_STORE = os.path.join('mods', 'configs', 'unicum', 'scales.json')

#: The grey a figure falls back to, and the band an absent one is drawn on.
ABSENT = '#8a8a8a'

#: The metrics with a badge, in the order the settings window lists them.
METRICS = ('wn7', 'wn8', 'wnx', 'pr', 'wtr')


class _NoSession(object):
    """A Session that is never installed, which is all these classes need.

    `Settings` and `RatingScales` take one to register a timer in `install()`,
    and nothing here installs: the page is one pass over a fixed roster.
    """

    def repeat(self, seconds, call):
        raise AssertionError('board.py installs nothing')

    callback = repeat

    def fetch(self, url, received, timeout=None):
        """Asked for a flag that is not installed. Answer nothing, quietly.

        `FlagCache.source` offers to download one it cannot resolve. Letting
        that go out would put the network between this page and its subject;
        swallowing it draws exactly what a player sees the first time they
        meet that flag, which is the flag left out and the rest of the row
        drawn around the hole.
        """
        return None


def scales(store):
    """The real `RatingScales`, on the bands the client has on disk.

    The class rather than a reimplementation, because `color` is where a unit
    conversion lives (win rates moved from ratio to percent once already) and
    a second copy of that is a second answer. Its refresh is taken away rather
    than left to fail: the page states what the client draws today, and a
    scale fetched mid-run would make it a different page depending on the
    network.
    """
    found = RatingScales.__new__(RatingScales)
    found._session = _NoSession()
    found._api_base = ''
    found._store = store
    found._scales = {}
    found._fetched_at = 0.0
    found._in_flight = False
    found._load()
    if not found._scales:
        raise SystemExit('no scales in %s: start the client once, or point '
                         '--game at a scales.json' % store)
    return found


def settings(store):
    """The real `Settings`, on this repo's shipped defaults, wrapped in the
    ratings Reader the surfaces are handed.

    Written to a scratch file rather than read from the player's: the page is
    a statement about what the mod ships, and reading one developer's store
    would make it a statement about their machine. The ratings keys and the
    readers that answer them (metric, rating, win rate) are the Statistics
    mod's now, so the section is registered and the store is wrapped, exactly
    as `products._start_statistics` does it for the battle.
    """
    from unicum.statistics.reading import Reader
    from unicum.statistics.settings import SECTION as statistics_section
    store_obj = Settings(_NoSession(), store=store)
    store_obj.add_section(statistics_section)
    return Reader(store_obj)


def badges(scale_set, directory, res_path='gui/maps/icons/unicum/badges'):
    """A real `Badges` writing its PNGs into `directory`.

    Told outright that every badge is drawable, rather than left to the fake
    ResMgr the checks install: whether a given client could load a badge is a
    different question from what a badge looks like, and this page is about
    the second. The fallback for a client that cannot is still on the page,
    asked for on purpose.
    """
    found = Badges(scales=scale_set, directory=directory, res_path=res_path,
                   drawable=lambda path: True)
    if not found._ready:
        raise SystemExit('badges will not draw into %s' % directory)
    return found


def flags_dir(game):
    """The installed flag images, or None.

    They are rasterised ahead of time by tools/flags and copied into the
    client by tools/install_dev.py, so they are found under the game rather
    than drawn here.

    The fullest copy wins, not the newest path. A game directory collects
    folders that were set aside rather than deleted (`_restyle_aside`,
    `_dev_aside`), and one of those sorts after every version number while
    holding no flags at all. How many files are in it is the question worth
    asking; what it is called is not.
    """
    found = []
    for base in ('res_mods', 'mods'):
        root = os.path.join(game, base)
        for current, directories, files in os.walk(root) if os.path.isdir(root) else ():
            if os.path.basename(current) == 'flags' and 'unicum' in current:
                found.append((len([f for f in files if f.endswith('.png')]), current))
                directories[:] = []
    best = max(found) if found else None
    return best[1] if best and best[0] else None


def flag_cache(directory):
    """The real `FlagCache`, over the flags already on disk.

    Real because the markup it writes is part of what a row looks like: a
    flag is 16x12 beside a badge's 12, nudged by the same vspace, and a page
    that drew them at a size of its own choosing would be answering a
    different question about alignment than the one being asked.
    """
    from unicum.core.textures import FlagCache
    return FlagCache(_NoSession(), cache_dir=directory,
                     res_path='gui/maps/icons/unicum/flags')


def rated(store):
    """`Settings` with every surface's rating turned on.

    Two of the six ship with it off (`contacts` and `profile`, see
    `_RATED_BY_DEFAULT`), and a page drawn on the defaults would compare four
    compositions against two blanks. Turned on through `update`, the real
    one, so what the page draws is a state a player can actually reach.

    Leaving it off also hides the oddity the page should be showing: with the
    rating off but flags on, `shows(surface)` is still true, so `extras`
    draws a win rate and a battle count on a surface that is drawing no
    rating at all -- beside a comment saying those two are shown wherever a
    rating is.
    """
    found = settings(store)
    found.update(dict((name, {'rating': True})
                      for name, _, _, _ in board_rows.SURFACES))
    return found


def column_widths(roster, found):
    """The width each column needs over this roster.

    Mirrors `Drawing._column_widths`, which walks an arena rather than a
    list: same primitive (`badge_png.width_of`), same order, same three
    reasons a rating column is widened by a word instead of a number. Spelled
    out rather than imported because the real one asks a battle for its
    vehicles and the page has no battle, so this is the one measurement here
    that can drift from the mod.
    """
    widest = {}

    def widen(column, value):
        widest[column] = max(widest.get(column, 0), badge_png.width_of(value))

    winrate_window = found.extra('winrate', 'battle')
    battles_window = found.extra('battles', 'battle')
    for _, entry in roster:
        value = found.rating(entry, 'battle')
        if value is not None:
            widen('rating', int(round(value)))
        else:
            widen('rating', WAITING if entry is None else UNKNOWN)
        if entry is None or not entry.known:
            continue
        if winrate_window is not None:
            figure = entry.stat('winrate', winrate_window)
            if figure is not None:
                widen('winrate', badge_names.winrate(figure, found.winrate_decimal()))
        if battles_window is not None:
            figure = entry.stat('battles', battles_window)
            if figure is not None:
                widen('battles', badge_names.count(int(figure)))
    # The words stand in the rating's column too, so the column has to hold
    # the widest of them as well as the widest number.
    for word in (WAITING, UNKNOWN, ANON):
        widen('rating', word)
    return widest


def lexicon(drawer, scale_set):
    """Every band of every scale, as a badge, with the figure it was drawn for.

    Read off the scales rather than listed here, so a band the site adds or
    moves turns up on the page without anyone remembering to add it.
    """
    out = []
    for name in METRICS + ('winrate',):
        info = scale_set._scales.get(name)
        if info is None:
            continue
        bands = []
        for band in info.get('bands') or ():
            low, high = band.get('from'), band.get('to')
            if name == 'winrate':
                # Sampled in the unit the scale declares its own bands in,
                # then handed over in percent, which is what the drawing
                # asks for. The site has written this scale both ways --
                # `RatingScales.color` still converts between them -- and a
                # sample taken in the wrong one lands in a different band
                # from the one it is standing for, so the page would be
                # showing the wrong colour for a band while claiming to show
                # the scale.
                ratio = (info.get('unit') or 'percent') == 'ratio'
                value = _mid(low, high, 0.0, 1.0 if ratio else 100.0)
                if ratio:
                    value *= 100.0
                text, markup = (badge_names.winrate(value),
                                drawer.winrate_markup(value))
                painted = drawer.band('winrate', value, 'percent')
            else:
                value = int(_mid(low, high, 0, 4000))
                text, markup = u'%d' % value, drawer.markup(name, value)
                painted = drawer.band(name, value)
            # The colour the scale gave this sample, beside the colour the
            # band declares. They differ only if the sample fell outside the
            # band it stands for, which would be this page lying.
            bands.append({'label': band.get('color'), 'hex': band.get('hex'),
                          'from': low, 'to': high, 'text': text,
                          'painted': painted, 'markup': markup or u''})
        out.append({'scale': name, 'unit': info.get('unit'), 'bands': bands})
    return out


def _mid(low, high, floor, ceiling):
    """A value inside a band, for drawing the one badge that stands for it."""
    low = floor if low is None else low
    high = ceiling if high is None else high
    return low if high <= low else low + (high - low) / 2.0


def model(game, store_dir):
    """Everything the page needs, gathered in one pass."""
    scale_path = (game if game.endswith('.json')
                  else os.path.join(game, SCALES_STORE))
    scale_set = scales(scale_path)
    shipped = settings(os.path.join(store_dir, 'shipped.json'))
    found = rated(os.path.join(store_dir, 'rated.json'))
    badge_dir = os.path.join(store_dir, 'badges')
    drawer = badges(scale_set, badge_dir)
    widths = column_widths(board_rows.ROSTER, found)
    installed = flags_dir(game) if not game.endswith('.json') else None
    return {'scales_from': scale_path, 'scale_set': scale_set, 'drawer': drawer,
            'cache': flag_cache(installed) if installed else None,
            'flags_from': installed,
            'roots': [badge_dir] + ([installed] if installed else []),
            'found': found, 'badge_dir': badge_dir, 'widths': widths,
            'row_width': row_width(widths),
            'settings': json.loads(json.dumps(found.values())),
            'defaults': dict((name, dict(shipped[name]))
                             for name, _, _, _ in board_rows.SURFACES),
            'lexicon': lexicon(drawer, scale_set)}


def main(argv=None):
    parser = optparse.OptionParser(usage='%prog --game DIR [--out FILE]')
    parser.add_option('--game', default='C:/Games/World_of_Tanks_EU',
                      help='the game directory, or a scales.json outright')
    parser.add_option('--out', default=os.path.join(board_env.ROOT, 'build', 'visuals', 'board.html'),
                      help='where the page is written')
    options, _ = parser.parse_args(argv)
    scratch = tempfile.mkdtemp(prefix='unicum-board-')
    try:
        found = model(options.game, scratch)
        html = board_page.page(found, board_rows.absences(found['drawer'], found['widths']),
                               board_rows.sections(found), board_rows.alignment(found))
        directory = os.path.dirname(options.out)
        if directory and not os.path.isdir(directory):
            os.makedirs(directory)
        with open(options.out, 'wb') as handle:
            handle.write(html.encode('utf-8'))
        print('%s: %d badges, columns %s'
              % (options.out, len(os.listdir(found['badge_dir'])), found['widths']))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
