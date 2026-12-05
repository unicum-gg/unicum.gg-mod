"""What is still the old palette, by symbol, so the restyle stops being spot-it.

Hunting the khaki one screen at a time is how the settings tabs survived a
build: they were drawn, but they were a different symbol from the one that got
redrawn. This asks the library instead. For every exported symbol it walks the
art it is made of and reports anything that still reads as the old palette,
with the character ids to redraw and whether each one is a bitmap or a shape,
because the two need different tools.

    python dev/redesign/audit.py <library.swf> [--all]

THREE TESTS, because each of the first two reported a clean library while
something khaki was on screen, and each time the gap cost a build.

OLIVE is red and green close together with blue well below them, which is what
brushed khaki is. The same test catches the warm greys of the old plates, which
is intended: a tab at #50513E and one at #3D3D2F are the same decision.

RED is red well above green, and it was added after the olive test reported a
clean library while a slider still drew an orange bar across the screen:
RangeSliderPattern is #FF4B00, which is as far from khaki as a colour gets.
Unlike olive, red is not automatically wrong -- an alert is supposed to be
orange -- so these are reported separately and judged one at a time.

INK is the share of a bitmap's lit pixels that are khaki ONE BY ONE, and it
was added on 2026-12-05 after the radio button was reported by the player
rather than found here. Both tests above weigh a bitmap's colour as an
AVERAGE, and an average is the wrong question for art that is mostly dark:
the radio's ring is a khaki hairline, #565645 and #6E6E59, drawn round a
near-black disc, and over the whole 20x20 file that averages to #10100C --
sixteen points of red, under the floor where hue stops being tested. Its
selected dot is worse, because #CFD6A3 is as khaki as a pixel gets and twelve
of them among four hundred transparent ones average to #211D15.

A share cannot be diluted that way: the dark pixels are not counted, only
divided by. It is deliberately NOT the brightest-tenth test applied to
everything -- that one always answers, which is why it is fenced off to
strips, and unfenced it nearly doubles the report with gold coins and cream
medals. This one answers only when khaki is really there.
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


#: Red this far above green, as a fraction of the red, is an accent.
HEAT = 0.30

#: What share of a bitmap's LIT pixels must be khaki one by one before the
#: bitmap counts as khaki art, whatever its average says.
#:
#: .15, measured and not picked. The radio's three states sit at .19, .23 and
#: .18, so .20 loses two of them and .33 loses all three. At .15 this library
#: gains five symbols, and four of those are art already on build.py's
#: replacement list: the test finding what was known to be khaki is the
#: calibration, and the one genuinely new judgement is Shell_ico_bg.
INK = 0.15


def olive(rgb):
    r, g, b = rgb[0], rgb[1], rgb[2]
    return r > FLOOR and abs(r - g) < SPREAD and (r - b) > WARMTH * r


def red(rgb):
    r, g, b = rgb[0], rgb[1], rgb[2]
    return r > FLOOR and (r - g) > HEAT * r and (r - b) > HEAT * r


def strip(size):
    """A long thin bitmap: a track, a rail, a divider. Never an icon."""
    return min(size) <= 10 and max(size) >= 40


def classify(rgb):
    if olive(rgb):
        return 'olive'
    if red(rgb):
        return 'red'
    return None


def bitmap_mean(img):
    px = list(img.getdata())
    lit = [p for p in px if p[3] > 8]
    if not lit:
        return None
    n = len(lit)
    return (sum(p[0] for p in lit) // n, sum(p[1] for p in lit) // n,
            sum(p[2] for p in lit) // n)


def bitmap_ink(img):
    """How much of a bitmap is khaki PIXEL BY PIXEL, and that part's mean.

    Returns (share, mean of the khaki part), or (0.0, None). The mean is of
    the khaki pixels alone on purpose: it is what the report should print,
    because the flat mean of the whole bitmap is precisely the number that
    hid this art in the first place.
    """
    lit = [p for p in img.getdata() if p[3] > 8]
    if not lit:
        return 0.0, None
    khaki = [p for p in lit if olive(p)]
    if not khaki:
        return 0.0, None
    n = len(khaki)
    return len(khaki) / float(len(lit)), (sum(p[0] for p in khaki) // n,
                                          sum(p[1] for p in khaki) // n,
                                          sum(p[2] for p in khaki) // n)


def bitmap_brightest(img):
    """The mean of the brightest tenth of the lit pixels.

    The flat mean misses a glow. RangeSlider_Track_Bg averages #0E0605, under
    the floor where hue stops mattering, and drew a red bar across the FoV
    slider for a whole build while the audit called the library clean. Its
    bright pixels are unmistakably red; it is the dark ones around them that
    drown the average.
    """
    lit = [p for p in img.getdata() if p[3] > 8]
    if not lit:
        return None
    lit.sort(key=lambda p: p[0] * 299 + p[1] * 587 + p[2] * 114)
    top = lit[-max(1, len(lit) // 10):]
    n = len(top)
    return (sum(p[0] for p in top) // n, sum(p[1] for p in top) // n,
            sum(p[2] for p in top) // n)


def main():
    lib = sys.argv[1]
    show_all = '--all' in sys.argv
    raw = open(lib, 'rb').read()
    _s, _v, _l, body = unwrap(raw)
    define, sprites = build(body)

    flagged = {}
    skipped = set()
    for cid, name in read_symbols(body):
        hits = []
        for c in walk(define, sprites, body, [cid]):
            code, ds, de = define[c]
            if code in BITMAPS:
                img = decode(code, body[ds:de])
                if img is None:
                    # Nothing reads this format yet. Dropping it silently is
                    # how a report on half a library comes to read as a
                    # verdict on all of it, which is the one failure this
                    # tool exists to prevent.
                    skipped.add((c, code))
                    continue
                size = '%dx%d' % img.size
                mean = bitmap_mean(img)
                kind = classify(mean) if mean else None
                shown = mean
                if not kind and strip(img.size):
                    # The glow test, and only on strips. A strip -- a track, a
                    # rail, a divider -- is always chrome, so a warm highlight
                    # in one is always wrong. An icon is never a strip, and
                    # running the same test on icons floods the report with
                    # every gold coin and cream medal in the library.
                    peak = bitmap_brightest(img)
                    kind = classify(peak) if peak else None
                    shown = peak
                if not kind:
                    # Khaki by the pixel, for the art an average buries. The
                    # share goes in the line rather than into a variable: a
                    # measurement that only ever lands in a log is not a
                    # check, and one that lands nowhere is not a measurement.
                    share, inked = bitmap_ink(img)
                    if share >= INK:
                        kind, shown = 'olive', inked
                        size = '%dx%d %d%%' % (img.size + (round(share * 100),))
                if kind:
                    hits.append((kind, 'bitmap', c, size, shown))
            elif code in SHAPE_TAGS:
                found = colours(body, code, ds, None, de)
                for off, width in found or ():
                    rgba = read(body, off, width)
                    kind = classify(rgba) if rgba[3] > 24 else None
                    if kind:
                        hits.append((kind, 'shape', c, 'fill', rgba[:3]))
        if hits or show_all:
            flagged[name] = hits

    olives = sum(1 for h in flagged.values() for x in h if x[0] == 'olive')
    reds = sum(1 for h in flagged.values() for x in h if x[0] == 'red')
    print('%s: %d symbols, %d olive pieces, %d red ones'
          % (os.path.basename(lib), len([n for n in flagged if flagged[n]]), olives, reds))
    if skipped:
        kinds = sorted(set(code for _c, code in skipped))
        print('  NOT TESTED: %d bitmap characters no decoder here reads (tags %s)'
              % (len(skipped), ', '.join(str(k) for k in kinds)))
    for name in sorted(flagged, key=lambda n: (-len(flagged[n]), n)):
        hits = flagged[name]
        if not hits:
            if show_all:
                print('  %s: clean' % name)
            continue
        print('  %s' % name)
        seen = set()
        for kind, what, cid, size, rgb in hits:
            if (cid, kind) in seen:
                continue
            seen.add((cid, kind))
            print('      %-5s %-6s char %-5d %-10s #%02X%02X%02X'
                  % (kind, what, cid, size, rgb[0], rgb[1], rgb[2]))


if __name__ == '__main__':
    main()
