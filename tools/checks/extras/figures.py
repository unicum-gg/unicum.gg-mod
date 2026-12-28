# -*- coding: utf-8 -*-
"""The same figures wrapped for a page instead of Scaleform markup, and the
columns a row holds open when it has no figure for one."""
from __future__ import absolute_import

from checks.common import check
from checks.extras._helpers import (
    _Entry, _Record, _Scales, _Settings, _VehicleScales, _badges)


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
