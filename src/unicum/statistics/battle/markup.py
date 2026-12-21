"""How wide a piece of markup draws, and the two columns a row is given.

The battle view is handed its markers as text and lays them out itself, so it
has to be told what each piece will take. Nothing here knows what a rating is
or where it came from: it counts images by the width they declare and text by
the character, which is the whole of it.
"""
from __future__ import absolute_import

import re

_IMG_WIDTH = re.compile(r'<IMG[^>]*\bwidth="(\d+)"', re.IGNORECASE)
# Any tag at all. Counting the text inside one as text was close enough while
# the only markup here was images, and stopped being close enough the day a
# figure could arrive as `<font color="#8a8a8a">` -- whose three 8s would have
# been measured as three digits of rating.
_TAG = re.compile(r'<[^>]+>')

# What stands in the rating column when there is no rating. Three cases, and
# a blank said nothing about which, so each gets its own word:
#
#   ANO  the game will not name this player. Their accountDBID arrives as 0 --
#        measured at 7 rows of 30 in one battle, the same 7 throughout -- so
#        they are never even asked about and no figure is ever coming.
#   UNK  the site answered and holds nothing for them: a new account, or none
#        with a figure in the window this surface reads.
#   ...  the answer is still on its way. This one does change.
#
# All three are measured here like any other markup, since the column has to
# be wide enough to hold them. Drawn by Badges.absent.
ANON = 'ANO'
UNKNOWN = 'UNK'
WAITING = '...'

# A space in markup; a bare number's digits, when a badge cannot draw.
_SPACE_WIDTH = 4
_DIGIT_WIDTH = 7


def absent_word(anonymous, entry, value, rated=True):
    """Which of the three stands in for a rating here, or None to draw one.

    Here because there are five surfaces and the cascade was written out at
    each of them. Three spellings of it existed by 2026-12-21: the battle
    markers, the Tab's own page, and the markers above the vehicles, which
    folded "will not be named" into the entry as a sentinel. Two of them
    said all three words, one said none, and nothing compared them -- which
    is how a screen ends up silent for a month without anybody's build ever
    going red.

    `anonymous` is "the server will not name this player", which is not the
    same as an answer that has not come: one is final and the other is a
    moment. `entry` is what the site sent back, None while that is still on
    its way. `value` is the figure this surface reads off it.

    The order is the order of certainty: nothing is ever coming, then
    nothing has come yet, then something came and held no figure.

    `rated` is whether this surface draws a rating at all. A reader who
    asked for flags alone has no rating column for a word to stand in, and
    UNK there answers a question they did not ask: every surface offers
    "flags only" and every one of them would have said it, since a surface
    with no metric has no figure for anybody.
    """
    if not rated:
        return None
    if anonymous:
        return ANON
    if entry is None:
        return WAITING
    return UNKNOWN if value is None else None


def markup_width(markup):
    """Pixels the markup takes: its images' widths, and text by the character."""
    images = sum(int(width) for width in _IMG_WIDTH.findall(markup))
    text = _TAG.sub('', markup)
    return images + text.count(' ') * _SPACE_WIDTH + sum(c.isdigit() for c in text) * _DIGIT_WIDTH


def row_width(widths):
    """How wide a row holding every column measures, in the order they are drawn.

    One slot per column, each after the single space that keeps two inline
    images from showing a seam, so the widths alone are not the answer.
    """
    return sum(_SPACE_WIDTH + int(width or 0) for width in (widths or {}).values())


def padded(markup, width, spacer):
    """`markup` with an empty image in front, so the whole measures `width`.

    What puts a row that is not built of badges under the columns anyway.

    A row of badges needs none of this: each of its slots is drawn to its
    column's width and a hole is an image of exactly that, so the row comes
    out the full width by construction and `short` is nothing. What this
    catches is the rows that are text -- the grey stand-in shown while a
    tank's record is still being fetched, and the grey figures of a mode
    the site publishes no per-tank record for. Text is measured rather than
    drawn, so it lands wherever its digits take it; the screens lay a row
    out from its far end, so filling the difference in front of it puts
    what the row does hold at the end of the columns instead of adrift
    between them.
    """
    short = int(width or 0) - markup_width(markup) - _SPACE_WIDTH
    hole = spacer(short) if short > 0 else ''
    return ' ' + hole + markup if hole else markup


def icon_markers(flags, badge):
    """[badge html, its width, flags html, their width], drawn as two columns."""
    badge, flags = badge.strip(), flags.strip()
    return [badge, markup_width(badge), flags, markup_width(flags)]
