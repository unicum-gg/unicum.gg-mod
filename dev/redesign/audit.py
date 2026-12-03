"""What is still olive, by symbol, so the restyle stops being a game of spot-it.

Hunting the khaki one screen at a time is how the settings tabs survived a
build: they were drawn, but they were a different symbol from the one that got
redrawn. This asks the library instead. For every exported symbol it walks the
art it is made of and reports anything that still reads as the old palette,
with the character ids to redraw and whether each one is a bitmap or a shape,
because the two need different tools.

    python dev/redesign/audit.py <library.swf> [--all]

An OLIVE bitmap is one whose lit pixels average a colour with red and green
close together and blue well below them, which is what brushed khaki is. The
same test catches the warm greys of the old plates, which is intended: a tab
at #50513E and one at #3D3D2F are the same decision.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from swftool import unwrap  # noqa: E402
from styles import SHAPE_TAGS, colours, read  # noqa: E402
from symbols import read_symbols  # noqa: E402
from census import build, walk  # noqa: E402
from dumpart import decode  # noqa: E402
from deps import BITMAPS  # noqa: E402

#: Below this the pixel is too dark for its hue to matter.
FLOOR = 40
#: Red and green within this of each other, and blue below them by at least
#: this FRACTION of the red.
#:
#: The fraction is what makes the test work, and an absolute threshold does
#: not. The modern kit's own neutrals are warm -- common/secondary_border_pattern
#: averages #9C958E, fourteen points of red over blue -- so a threshold low
#: enough to catch the FieldSet's #323023, fifteen points, also flags the
#: replacement as olive. As fractions they are far apart: .09 against .30.
SPREAD = 24
WARMTH = 0.15


def olive(rgb):
    r, g, b = rgb[0], rgb[1], rgb[2]
    return r > FLOOR and abs(r - g) < SPREAD and (r - b) > WARMTH * r


def bitmap_mean(img):
    px = list(img.getdata())
    lit = [p for p in px if p[3] > 8]
    if not lit:
        return None
    n = len(lit)
    return (sum(p[0] for p in lit) // n, sum(p[1] for p in lit) // n,
            sum(p[2] for p in lit) // n)


def main():
    lib = sys.argv[1]
    show_all = '--all' in sys.argv
    raw = open(lib, 'rb').read()
    _s, _v, _l, body = unwrap(raw)
    define, sprites = build(body)

    flagged = {}
    for cid, name in read_symbols(body):
        hits = []
        for c in walk(define, sprites, body, [cid]):
            code, ds, de = define[c]
            if code in BITMAPS:
                img = decode(code, body[ds:de])
                if img is None:
                    continue
                mean = bitmap_mean(img)
                if mean and olive(mean):
                    hits.append(('bitmap', c, '%dx%d' % img.size, mean))
            elif code in SHAPE_TAGS:
                found = colours(body, code, ds)
                for off, width in found or ():
                    rgba = read(body, off, width)
                    if rgba[3] > 24 and olive(rgba):
                        hits.append(('shape', c, 'fill', rgba[:3]))
        if hits or show_all:
            flagged[name] = hits

    total = sum(len(h) for h in flagged.values())
    print('%s: %d symbols still carry olive art, %d pieces in all'
          % (os.path.basename(lib), len([n for n in flagged if flagged[n]]), total))
    for name in sorted(flagged, key=lambda n: (-len(flagged[n]), n)):
        hits = flagged[name]
        if not hits:
            continue
        print('  %s' % name)
        seen = set()
        for kind, cid, size, rgb in hits:
            if cid in seen:
                continue
            seen.add(cid)
            print('      %-6s char %-5d %-10s #%02X%02X%02X'
                  % (kind, cid, size, rgb[0], rgb[1], rgb[2]))


if __name__ == '__main__':
    main()
