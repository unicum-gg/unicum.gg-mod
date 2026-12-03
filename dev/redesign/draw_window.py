"""Draw the window frame in the client's own modern language.

Replaces char 2 of gui/flash/windows.swf, the 826x390 olive brushed-metal panel
that `Window_BG` stretches into the frame of every window in the game, old
Scaleform screens and modern Unbound ones alike.

THE GEOMETRY IS NOT FREE. Window_BG carries a nine-slice grid of left 24,
right 799, top 30, bottom 347:

    rows   0..29    the title bar, never stretched
    rows  30..346   the body, stretched vertically
    rows 347..389   the footer strip, never stretched
    cols   0..23    the left edge, never stretched
    cols 799..825   the right edge, never stretched

A line that must stay one pixel belongs in a fixed band. A gradient may cross a
stretched band, because scaling a gradient is invisible; a pattern may not,
because scaling a pattern is a smear.

WHAT CHANGED AFTER THE FIRST ATTEMPT, and why:

  The ground was flat. The client's is not: measured across three modern
  screens it runs #1C1E1F cool at the top to #22201D warm at the bottom. It is
  a vignette, and flat read as dead next to it.

  There was one border weight. The client has three, and the choice is the
  grammar: #1F2122 at rest, two levels off its ground and barely seen;
  #545455 for a thing that CONTAINS; #959595 and brighter for a thing that is
  SELECTED. A window frame is a container, so it takes the middle one.

  The grain was invented, and a cheap generator made a visible checker. The
  client ships its own, gui/maps/icons/ui_kit/card/noise_center.png, white
  noise carried in the alpha channel. Using theirs is both more faithful and
  one less thing of ours to be wrong.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image

import tokens as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
NOISE = os.path.join(HERE, 'reference', 'ui_kit', 'card__noise_center.png')

_GRID = T.GRIDS['Window_BG']
W, H = _GRID['image']
TOP, BOTTOM = _GRID['top'], _GRID['bottom']

#: How much of the client's grain to let through. Their cards use it as a
#: border-image at a quarter opacity; a whole window face is far more area, so
#: it takes much less before it stops being grain and starts being noise.
GRAIN = 0.05


def gradient(y):
    """The ground at a row, cool at the top and warm at the bottom."""
    t = y / float(H - 1)
    return tuple(int(round(a + (b - a) * t))
                 for a, b in zip(T.SURFACE_TOP, T.SURFACE_BOTTOM))


def main():
    img = Image.new('RGBA', (W, H))
    px = img.load()
    for y in range(H):
        row = gradient(y) + (T.WINDOW_ALPHA,)
        for x in range(W):
            px[x, y] = row

    # The client's own grain, tiled and barely let through.
    if os.path.isfile(NOISE):
        noise = Image.open(NOISE).convert('RGBA')
        nw, nh = noise.size
        npx = noise.load()
        for y in range(H):
            for x in range(W):
                a = npx[x % nw, y % nh][3]
                lift = int(round((a - 128) * GRAIN / 4.0))
                r, g, b, al = px[x, y]
                px[x, y] = (max(0, min(255, r + lift)),
                            max(0, min(255, g + lift)),
                            max(0, min(255, b + lift)), al)
    else:
        print('  no %s; drawing without the client grain' % NOISE)

    def line(x0, y0, x1, y1, colour):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                px[x, y] = colour + (T.LINE_ALPHA,)

    # A window CONTAINS, so its edge takes the container weight.
    edge = T.BORDER_CONTAINER
    line(0, 0, W - 1, 0, edge)
    line(0, H - 1, W - 1, H - 1, edge)
    line(0, 0, 0, H - 1, edge)
    line(W - 1, 0, W - 1, H - 1, edge)

    # Under the title and over the footer: one low-contrast line, which is how
    # the client separates a header from what it heads. Both in fixed bands, so
    # they stay one pixel at any window height.
    line(1, TOP - 1, W - 2, TOP - 1, T.DIVIDER)
    line(1, BOTTOM, W - 2, BOTTOM, T.DIVIDER)

    out = os.path.join(HERE, 'frame_new.png')
    img.save(out)
    print('  %s  %dx%d' % (out, W, H))
    print('  ground %s -> %s, edge %s, divider %s'
          % (T.hexed(T.SURFACE_TOP), T.hexed(T.SURFACE_BOTTOM),
             T.hexed(edge), T.hexed(T.DIVIDER)))


if __name__ == '__main__':
    main()
