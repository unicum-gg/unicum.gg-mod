# -*- coding: utf-8 -*-
"""The label a badge carries, the masks it is drawn from, and the width a
tag's own text does not add."""
from __future__ import absolute_import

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
