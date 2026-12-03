"""Draw the window frame, in the client's own modern colours.

Replaces char 2 of gui/flash/windows.swf, the 826x390 olive brushed-metal
panel that `Window_BG` stretches into the frame of every window in the game,
old Scaleform screens and modern Unbound ones alike.

THE GEOMETRY IS NOT FREE. Window_BG carries a nine-slice grid of
left 24, right 799, top 30, bottom 347, so:

    rows   0..29    the title bar, never stretched
    rows  30..346   the body, stretched vertically
    rows 347..389   the footer strip, never stretched
    cols   0..23    the left edge, never stretched
    cols 799..825   the right edge, never stretched

Anything drawn in a stretched band has to be uniform along that axis, or it
smears. Anything that must stay crisp -- a border, a hairline -- belongs in a
fixed band.

THE COLOURS ARE NOT INVENTED. They are sampled from the client's own modern
panels in a garage screenshot (mission cards #1A1A1A..#272624, the top banner
#191C1D) and from the Gameface design tokens shipped in the packages
(--color-general-primary #ede6d9, which is what the client writes text in).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image

# Read from tokens.py rather than repeated here, so the style guide and this
# cannot drift: a guide that disagrees with the build is worse than none.
import tokens as T

_GRID = T.GRIDS['Window_BG']
W, H = _GRID['image']
LEFT, RIGHT, TOP, BOTTOM = _GRID['left'], _GRID['right'], _GRID['top'], _GRID['bottom']

SURFACE = T.SURFACE
TITLE = T.RAISED
FOOTER = T.SUNKEN
PRIMARY = T.PRIMARY
ALPHA = T.WINDOW_ALPHA
HAIRLINE = T.HAIRLINE_ALPHA
BORDER = T.BORDER_ALPHA


# NO GRAIN, and that is a decision rather than an omission.
#
# The first attempt carried a faint per-pixel noise, on the assumption that the
# client's surfaces are textured. Two measurements say otherwise. The modern
# panels sampled off a live garage are nearly flat: one dominant colour,
# #1A1A1A, across the whole mission card. And a cheap generator produced a
# SHORT CYCLE, which at four times zoom was a visible checker across the title
# bar -- a screen door, not a texture. A flat surface is both more faithful to
# what the client draws and has nothing to go wrong.


def main():
    img = Image.new('RGBA', (W, H), SURFACE + (ALPHA,))
    px = img.load()

    for y in range(H):
        if y < TOP:
            base = TITLE
        elif y >= BOTTOM:
            base = FOOTER
        else:
            base = SURFACE
        for x in range(W):
            px[x, y] = base + (ALPHA,)

    def line(x0, y0, x1, y1, alpha):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                px[x, y] = PRIMARY + (alpha,)

    # The outer border, one pixel, inside the fixed margins so it never smears.
    line(0, 0, W - 1, 0, BORDER)
    line(0, H - 1, W - 1, H - 1, BORDER)
    line(0, 0, 0, H - 1, BORDER)
    line(W - 1, 0, W - 1, H - 1, BORDER)

    # Under the title bar and over the footer: the two separations the eye
    # needs, both in fixed bands so they stay one pixel at any window height.
    line(1, TOP - 1, W - 2, TOP - 1, HAIRLINE)
    line(1, BOTTOM, W - 2, BOTTOM, HAIRLINE)

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame_new.png')
    img.save(out)
    print('  %s  %dx%d' % (out, W, H))


if __name__ == '__main__':
    main()
