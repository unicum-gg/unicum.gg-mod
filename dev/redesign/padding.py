"""What the client's own art leaves empty, measured instead of assumed.

A Scaleform bitmap is usually BIGGER than the control it draws, and the
difference is not slack. The quest tab is 243x39 in the file and the tab is
243x25 in the middle of it: the seven transparent rows above and below are the
gap between one tab and the next, and they are the only reason the strip reads
as tabs rather than as one bar. The dropdown is 134x28 with a pixel of air on
three sides and two underneath. The checkbox is 20x20 with one empty column on
the right, which is every pixel that separates the box from its label.

A replacement that fills its bitmap edge to edge takes all of that back. The
control gains ink nobody asked for, every neighbour closes up, and no check in
this directory notices: the size is right, the colours are right, the audit is
clean, and the screen is cramped. That is exactly what happened, and it is why
this measurement exists rather than a table of numbers someone typed.

So the margins are read, every build, out of the library the build has just
extracted from the installed client. A patch that re-cuts the art moves the
replacement with it, and a character that disappears raises instead of
quietly drawing at the wrong size.

    import padding
    img = padding.fit('guiControlsLobbyBattle', 712, (243, 39), draw)

`draw` is handed the size the ORIGINAL art actually used, and what comes back
is padded out to the bitmap's size with transparency.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kit  # noqa: E402
from swftool import tags, unwrap  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build')

#: Below this, a pixel is a stray from the original's own antialiasing rather
#: than something the art meant to draw. Measured both ways on the twelve tab
#: bitmaps: the answer is the same at 1 and at 8, so the threshold is not load
#: bearing, it only keeps a single faint row from counting as content.
THRESHOLD = 8

#: What counts as the art rather than its shadow, as a fraction of the densest
#: row or column. Used only to REPORT, never to decide: see describe().
#:
#: A BOUNDING BOX OVER SINGLE PIXELS IS NOT ENOUGH, and the context menu is
#: why. Its panel is a 199 pixel plate inside a 273 pixel bitmap, and the 36
#: columns either side are not empty: they hold a drop shadow that fades from
#: alpha 233 down to 8 and reaches the bitmap's edge with a handful of stray
#: pixels. The first version of this measured the box holding ANY pixel above
#: 8, answered "no margin at all", and the drawing filled all 273 -- a menu 73
#: pixels wider than the client's own, with its shadow painted over in flat
#: plate. On screen that is the first thing anyone notices.
#:
#: So the box is measured on the MEAN alpha of each row and column instead,
#: which a dozen strays cannot move. That is the fix, and it is deliberately
#: the small one: a fraction-of-the-densest rule looks more principled and is
#: worse, because it cannot tell a shadow from a gradient. Measured on this
#: library: at half the densest column, the tab plate at char 60 comes back
#: twelve rows short and the gleam at char 53 one row tall, both of which are
#: simply art that fades. Where the mean box and the dense box disagree,
#: describe() says so and a person decides, which is how char 85 is handled.
SOLID = 0.5

_cache = {}


def _bitmaps(library):
    """Every define-bitmap tag of the extracted original, by character id."""
    if library in _cache:
        return _cache[library]
    path = os.path.join(OUT, library + '.orig.swf')
    if not os.path.isfile(path):
        raise SystemExit('%s is missing: the margins are measured on the file '
                         'build.py extracts from the installed client, so the '
                         'generators run after the extraction, never before'
                         % path)
    from dumpart import decode
    body = unwrap(open(path, 'rb').read())[3]
    found = {}
    for code, _name, _start, ds, de in tags(body):
        if code in (6, 20, 21, 35, 36):
            cid = struct.unpack_from('<H', body, ds)[0]
            found[cid] = (code, ds, de)
    _cache[library] = (body, found, decode, {})
    return _cache[library]


def art(library, cid):
    """The original bitmap of one character."""
    body, found, decode, _seen = _bitmaps(library)
    if cid not in found:
        raise SystemExit('%s has no bitmap for char %d, so there is nothing to '
                         'measure against' % (library, cid))
    code, ds, de = found[cid]
    img = decode(code, body[ds:de])
    if img is None:
        raise SystemExit('char %d of %s is a tag no decoder here reads (tag %d)'
                         % (cid, library, code))
    return img.convert('RGBA')


def _span(means, floor):
    """The first and last index whose mean clears the floor."""
    lit = [i for i, value in enumerate(means) if value >= floor]
    return (lit[0], lit[-1]) if lit else None


#: How much of a row or column has to be drawn for the row to count, as a
#: fraction of its length. A dozen stray pixels cannot move the box; art that
#: is merely faint still can, which a threshold on the MEAN would not allow:
#: char 840 of the lobby library is a 10 by 27 glyph at low alpha in a 24 by
#: 48 bitmap, and its densest column averages under 8.
PRESENCE = 0.02


def _boxes(img):
    """(the box, the dense box), each as (left, top, right, bottom) margins."""
    w, h = img.size
    px = img.load()
    cols = [[px[x, y][3] for y in range(h)] for x in range(w)]
    rows = [[px[x, y][3] for x in range(w)] for y in range(h)]
    lit = lambda line: sum(1 for a in line if a > THRESHOLD)
    mean = lambda line: sum(line) / float(len(line))
    if not any(lit(c) for c in cols):
        return None, None

    def box(pick):
        sx, sy = _span([pick(c, h) for c in cols], 1), _span([pick(r, w) for r in rows], 1)
        if sx is None or sy is None:
            return None
        return (sx[0], sy[0], w - 1 - sx[1], h - 1 - sy[1])

    present = box(lambda line, n: 1 if lit(line) >= max(1, PRESENCE * n) else 0)
    peak = max(mean(c) for c in cols), max(mean(r) for r in rows)
    dense = box(lambda line, n: 1 if mean(line) >= (peak[0] if n == h else peak[1]) * SOLID else 0)
    return present, dense


def measure(library, cid):
    """(left, top, right, bottom): the border the original art leaves EMPTY."""
    seen = _bitmaps(library)[3]
    if cid in seen:
        return seen[cid]
    mean, _dense = _boxes(art(library, cid))
    # Nothing drawn at all: the original is blank, so there is no margin to
    # keep and the replacement may use the whole box.
    seen[cid] = mean if mean is not None else (0, 0, 0, 0)
    return seen[cid]


#: How far the two boxes must disagree before it is worth a word in the log.
#: Below this the difference is the art's own antialiasing; above it there is
#: something in the margin, and a drawing that fills to the edge paints over
#: it. Four, because the border patterns this restyle is built from are
#: sliced 4 and nothing softer than that has ever mattered here.
NOTABLE = 4


def dense(library, cid):
    """The box the art is SOLID in, as margins.

    Not what fit() uses, and deliberately: a fraction-of-the-densest rule
    cannot tell a shadow from a gradient. It is here for the drawings that
    know which of the two they are looking at, and there are three -- the
    context menu's panel and its two rules.
    """
    _present, dense_box = _boxes(art(library, cid))
    return dense_box or (0, 0, 0, 0)


def describe(library, cid):
    """The margins, and whether the original puts something soft beyond them.

    Saying it in the build log is what turns a shadow painted over into a
    thing noticed while building rather than on screen. It does not decide
    anything: the generator does, with a chosen margin, the way draw_menu does
    for the context menu's panel.
    """
    mean, dense = _boxes(art(library, cid))
    if mean is None:
        return 'blank'
    if dense is None or max(d - m for d, m in zip(dense, mean)) < NOTABLE:
        return '%s' % (mean,)
    return '%s, dense only to %s' % (mean, dense)


def sides_only(library, cid):
    """The measured margins with the top and bottom dropped.

    For the case where copying the original's margin is the WRONG answer, and
    it took a side-by-side of every tab state to see which one it was. On a
    settings tab the three states do not agree with each other:

        TabButtonUI 161x26     client      ours (before this)
          up        char 50    26/26       26/26
          gleam     char 53    13/26       15/26
          selected  char 60    24/26       26/26

    `up` and `selected` fill the tab. `gleam` fills a little over half of it,
    so the wash that comes up under the pointer is a band floating inside the
    tab with a gap above and below. Reported on 2026-12-05 as the hover
    background not being the size of the component, which is exactly what it
    is. SmallTabButton's gleam has the same shape, margins (1, 1, 1, 6).

    In the olive original this never showed: the plates are opaque and nearly
    the same colour, so a half-height wash reads as a patch getting lighter,
    not as a band. Translucent over a blurred hangar it is a rectangle.

    The modern kit settles the direction: a tab's state there is `#000` at .2
    going to `#b2afab` at .3, and the fill never changes SIZE, only colour and
    opacity. So the vertical margin goes. The horizontal one stays, because
    left and right are what still separates one tab from the next.
    """
    left, _top, right, _bottom = measure(library, cid)
    return (left, 0, right, 0)


def circle(library, cid):
    """The measured box squared off and centred on the art's own centre.

    For a control the kit draws with `border-radius: 50%`. The measured box of
    a circle is NOT square: char 232 of the lobby library comes back 14 wide
    and 15 tall, because one row of the client's own antialiasing clears the
    threshold and the row opposite it does not. A circle drawn into that box
    is either an ellipse or half a pixel off centre, and at fourteen pixels
    across both of those are visible.

    So the side is the smaller of the two measurements, and it is centred on
    the middle of the DENSE box, which is the circle's own centre rather than
    the centre of its halo. On char 232 the two agree exactly -- the dense box
    is (5, 5, 5, 5), so the centre is (9.5, 9.5), and the fourteen pixel
    square around it is (3, 3, 3, 3) -- which is the measurement saying the
    extra row was antialiasing all along.
    """
    present = measure(library, cid)
    img = art(library, cid)
    w, h = img.size
    box = dense(library, cid)
    cx = (box[0] + (w - 1 - box[2])) / 2.0
    cy = (box[1] + (h - 1 - box[3])) / 2.0
    side = min(w - present[0] - present[2], h - present[1] - present[3])
    left = int(round(cx - (side - 1) / 2.0))
    top = int(round(cy - (side - 1) / 2.0))
    return (left, top, w - side - left, h - side - top)


def centred(library, cid, size, rows):
    """The measured side margins, with the drawing centred at `rows` tall.

    Keeps `sides_only`'s reasoning horizontally and takes a decision
    vertically, for the case where NEITHER the original's margin nor filling
    the box is right. Measured on a screenshot of the sub-tabs, Screen and
    Details, on 2026-12-05: the client gives the tab a 39-row box with its own
    baseline rules drawn across the first and last of them, and the original
    art draws 25 rows in the middle, leaving 7 empty either side.

    At 25 the plate reads as a rectangle floating inside the tab. At 39 it
    touches both baseline rules, and the row reads as one thick bar -- which
    is the same complaint, from the other end. 33 is the chosen middle: three
    rows of air either side, enough to clear the rules, not enough to float.

    The number is a judgement, taken on screen against six rendered options,
    and it is written here rather than inlined so that changing it is one
    edit and so that the next person knows it was chosen rather than measured.
    """
    left, _top, right, _bottom = measure(library, cid)
    top = (size[1] - rows) // 2
    return (left, top, right, size[1] - rows - top)


def fit(library, cid, size, draw, margins=None):
    """Draw at the size the original used, then pad back out to the bitmap.

    `margins` overrides what the original leaves empty. Fidelity is the
    default for the reason this module exists; see `sides_only` for the case
    that earns the exception.
    """
    if margins is None:
        margins = measure(library, cid)
    return kit.pad(draw(*kit.inner(size, margins)), size, margins)
