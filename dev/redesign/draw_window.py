"""Draw the window frame the way the client draws its own: out of its textures.

Replaces char 2 of gui/flash/windows.swf, the 826x390 olive panel that
`Window_BG` stretches into the frame of every window in the game, old
Scaleform screens and modern Unbound ones alike.

TWO ATTEMPTS WERE WRONG BEFORE THIS ONE, and the measurements say why.

  A flat fill. There is no opaque fill anywhere in the modern kit. The dark
  surface is gui/maps/icons/ui_kit/common/secondary_background.png, a 620x280
  grain bitmap whose own alpha averages 31%, composited over the LIVE hangar.
  Cards go further and sit at rgba(255,255,255,0) until they are selected.
  Painting an opaque rectangle kills the scene behind, and that is the first
  reason a copy reads as a mod rather than as the client.

  A one-pixel line. Every border in the kit is a border-image whose bitmap
  varies in colour AND alpha pixel by pixel, and the corners are DELIBERATELY
  BROKEN: measured on default_border_pattern.png, all four corner pixels are
  at alpha 0 while the edge midpoints are at 184..198 of 255. The frame fades
  out at the angles and is only firm along the sides. A closed rectangle is
  the opposite of what the client does.

So this composites the client's own bitmaps rather than drawing shapes:
the face taken from the client's own surface texture, and a nine-sliced
border-image for the edge, with the real per-pixel alpha of both.

AND THE FACE IS NOW THAT TEXTURE'S AVERAGE, NOT THE TEXTURE. Read the
argument above carefully: what it actually proves is that the face must not
be OPAQUE. It says nothing about the grain, and the grain is what had to go.

secondary_background.png is dust, specks and hairline scratches; its alpha
runs from 0 to 82, so every mark is a hole. In the client that is invisible,
because behind every surface it is used on sits the hangar, sharp and far
louder than a scratch. Put a blurred backdrop behind the window instead and
the field goes smooth, every speck becomes the most structured thing in it,
and the window reads as dirty glass. Reported on 2026-12-04 as stains, and
confirmed by matching the marks on screen against the texture's own alpha,
scratch for scratch.

kit.uniform keeps the colour and the density the client chose and drops the
dirt. It is not a flat fill in the sense the paragraph above rejects: the
alpha is the texture's own average, 80 of 255, so the scene still comes
through exactly as much as it did.

THE GEOMETRY IS STILL NOT FREE. Window_BG's nine-slice is left 24, right 799,
top 30, bottom 347. The top 30 rows are the title bar and never stretch, so
the edge bands and the divider live inside the fixed margins, while the middle
may only hold things that survive being scaled.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image

import kit  # noqa: E402
import tokens as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, 'reference', 'ui_kit')
OUT = os.path.join(HERE, 'build')

_GRID = T.GRIDS['Window_BG']
W, H = _GRID['image']
TOP, BOTTOM = _GRID['top'], _GRID['bottom']

#: The client's own dark surface and its own frame, by the names it ships them
#: under. `4/4rem round` is how the CSS slices the border pattern, and 1rem is
#: one pixel, proven against four assets drawn at natural size.
GRAIN = 'common__secondary_background.png'
BORDER = 'common__secondary_border_pattern.png'
SLICE = 4

#: How much of the grain to let through. Its own alpha is about 31% over the
#: hangar, which is right for a card sitting on the scene; a window carries
#: dense text and needs more body behind it. The value lives in tokens.py
#: beside the curtain's, because neither means anything without the other.
FACE_ALPHA = T.FACE_ALPHA


def load(name):
    path = os.path.join(KIT, name)
    if not os.path.isfile(path):
        raise SystemExit('missing %s; run the ui_kit extraction first' % path)
    return Image.open(path).convert('RGBA')


def tiled(texture, w, h):
    """The texture repeated to fill w by h, as the client tiles its grain."""
    out = Image.new('RGBA', (w, h))
    tw, th = texture.size
    for y in range(0, h, th):
        for x in range(0, w, tw):
            out.paste(texture, (x, y))
    return out


def border_image(src, w, h, slice_px):
    """A nine-sliced frame, the way `border-image: ... N/Nrem round` draws one.

    The four corners are placed unscaled, and each edge is TILED along its
    length rather than stretched, which is what `round` means and what keeps
    the grain the same size everywhere. The middle is left empty: the frame is
    an edge, not a fill.
    """
    sw, sh = src.size
    s = slice_px
    out = Image.new('RGBA', (w, h))

    corners = {
        (0, 0): src.crop((0, 0, s, s)),
        (w - s, 0): src.crop((sw - s, 0, sw, s)),
        (0, h - s): src.crop((0, sh - s, s, sh)),
        (w - s, h - s): src.crop((sw - s, sh - s, sw, sh)),
    }
    top = src.crop((s, 0, sw - s, s))
    bottom = src.crop((s, sh - s, sw - s, sh))
    left = src.crop((0, s, s, sh - s))
    right = src.crop((sw - s, s, sw, sh - s))

    span = w - 2 * s
    for x in range(s, s + span, top.size[0]):
        out.paste(top, (x, 0))
        out.paste(bottom, (x, h - s))
    span = h - 2 * s
    for y in range(s, s + span, left.size[1]):
        out.paste(left, (0, y))
        out.paste(right, (w - s, y))
    for pos, piece in corners.items():
        out.paste(piece, pos)
    # The edges were tiled past the corners; put the corners back on top, which
    # is also the order the renderer draws them in.
    return out


def form_ground(w, h):
    """chars 1 and 9: the ground of a window's CONTENT area.

    The olive original paints this lighter than the window around it, which is
    the old convention: a raised plate holding the controls. The modern client
    has no such plate. Its window is one surface, and what gives the content
    its structure is the groups drawn ON it, not a second ground under it.

    So this is a recess rather than a plate: a tenth of black, no frame. It
    still separates the content from the title bar and the footer strip, which
    is the one job the original did that is worth keeping, and it stops the
    body reading as a different material from the window it sits in.
    """
    return kit.solid(w, h, (0, 0, 0), 0.10)


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    grain = load(GRAIN)
    frame = load(BORDER)

    face = tiled(kit.uniform(grain), W, H)
    px = face.load()
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            px[x, y] = (r, g, b, min(255, int(a + (255 - a) * FACE_ALPHA)))

    img = Image.alpha_composite(face, border_image(frame, W, H, SLICE))

    # The one line the client does draw: a divider between a header and what
    # it heads. It is .Popover_divider and nothing stronger. Drawn in the
    # frame's own material, which is alpha 190, it ran two pixels beneath the
    # descenders of the word Settings and read as a rule struck through the
    # title; there is no room to move it, because both dividers have to stay
    # inside the fixed bands of the nine-slice or they stretch with the window.
    # So the line gets quieter instead. Both stay one pixel at any height.
    rgb, alpha = T.POPOVER_DIVIDER
    px = img.load()
    for x in range(SLICE, W - SLICE):
        for y in (TOP - 1, BOTTOM):
            under = px[x, y]
            px[x, y] = tuple(
                [int(round(rgb[i] * alpha + under[i] * (1 - alpha))) for i in range(3)]
                + [min(255, int(round(under[3] + (255 - under[3]) * alpha)))])

    img.save(os.path.join(OUT, 'window_0002.png'))
    print('  char 2    the frame and title bar   %s' % kit.describe(img))

    fw, fh = T.GRIDS['Window_BGForm']['image']
    ground = form_ground(fw, fh)
    for cid in (1, 9):
        ground.save(os.path.join(OUT, 'window_%04d.png' % cid))
        print('  char %-4d the content ground        %s' % (cid, kit.describe(ground)))
    print('  3 bitmaps in %s' % OUT)


if __name__ == '__main__':
    main()
