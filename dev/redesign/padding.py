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


def measure(library, cid):
    """(left, top, right, bottom): the empty border of the original art."""
    body, found, decode, seen = _bitmaps(library)
    if cid in seen:
        return seen[cid]
    if cid not in found:
        raise SystemExit('%s has no bitmap for char %d, so there is nothing to '
                         'measure against' % (library, cid))
    code, ds, de = found[cid]
    img = decode(code, body[ds:de])
    if img is None:
        raise SystemExit('char %d of %s is a tag no decoder here reads (tag %d)'
                         % (cid, library, code))
    w, h = img.size
    px = img.convert('RGBA').load()
    left, top, right, bottom = w, h, -1, -1
    for y in range(h):
        for x in range(w):
            if px[x, y][3] <= THRESHOLD:
                continue
            if x < left:
                left = x
            if x > right:
                right = x
            if y < top:
                top = y
            if y > bottom:
                bottom = y
    if right < 0:
        # Nothing opaque at all. The original draws nothing, so there is no
        # margin to keep and the replacement may use the whole box.
        seen[cid] = (0, 0, 0, 0)
    else:
        seen[cid] = (left, top, w - 1 - right, h - 1 - bottom)
    return seen[cid]


def fit(library, cid, size, draw):
    """Draw at the size the original used, then pad back out to the bitmap."""
    margins = measure(library, cid)
    return kit.pad(draw(*kit.inner(size, margins)), size, margins)
