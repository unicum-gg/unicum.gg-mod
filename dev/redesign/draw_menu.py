"""Redraw the context menu, which is the last old palette a player meets often.

Right-click a tank in the carousel, a player in the roster, a module in the
depot: the menu that opens is `ContextMenu` in
gui/flash/guiControlsLobbyBattleDynamic.swf, and it is untouched olive sitting
next to controls that are not. It is the first thing a restyled garage still
gives away.

THE STATE TABLE IS READ, NOT ASSUMED, and here it is unusually informative.
frames.py on `ContextMenuItem` gives:

    frame 1                places the icons and the submenu arrow, always
    up                     NOTHING
    over        bmp 62     the row under the pointer
    disabled    bmp 65     the row that cannot be chosen
    sub_up      bmp 69     a row that opens a submenu, at rest
    sub_over    bmp 62     the same hover as any other row
    sub_disabled bmp 65    the same veil as any other row

`up` placing nothing is the whole shape of the control: an ordinary row IS the
panel behind it, and every other state is one plate laid on top. So there are
three plates to draw, not six, and the panel is what a row looks like.

    ContextMenu              85   273x263  the panel
    ContextMenuItem          62   201x28   over, and sub_over
                             65   201x28   disabled, and sub_disabled
                             69   201x28   sub_up
                             10   7x4      the submenu arrow
    ContextMenuItemSeparate  75   200x1    the rule between two groups
    SeparatorUI               5   283x1    the same rule, at the panel's width

WHAT THE MODERN CLIENT GIVES, AND WHAT IT DOES NOT. The panel is a popover and
the kit says exactly what one is made of:

    .Popover_decoration  background: url(popover/background) repeat center/contain
                         border-radius: 3rem
                         box-shadow: 0 8px 16px -4px rgba(18,17,15,.2),
                                     0 8px 24px -4px rgba(18,17,15,.8)
    .Popover_border      border-image: url(popover/border) 4/4rem round
    .Popover_divider     rgba(217,217,217,.08), one pixel

Three of those cannot be drawn into a bitmap and are left out rather than
faked: the radius, because nothing here draws a corner, and both shadows,
because they fall OUTSIDE the border box and a bitmap has no outside.

And the rows have no modern counterpart at all. The new interface has no
context menu, so there is no .MenuItem_ to copy and nothing in the shipped
stylesheets to read. The hover therefore comes from the nearest component that
does the same job, a tab: `rgba(108,107,106,.2)`, the kit's own quiet wash.
That is a judgement, and it is the only one in this file.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import draw_chrome  # noqa: E402
import kit  # noqa: E402
import padding  # noqa: E402
import tokens as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build')
LIB = 'guiControlsLobbyBattleDynamic'

#: .Popover_border's slice, in the CSS's own units, which are pixels.
SLICE = 4

#: WHERE THE PLATE ACTUALLY IS INSIDE ITS BITMAP, measured on the client's own
#: char 85 and chosen rather than taken from padding.measure, because this is
#: the one character in the restyle whose margin is not empty.
#:
#: Its columns read 0 out to x=23, then climb 8, 10, 13, 15, 19, 24, 29, 35,
#: 42, 50, 66, 145 and hit 233 at x=36 where they stay until x=234, then fall
#: back the same way. That is a 199 pixel plate with a drop shadow either
#: side, in a 273 pixel file. Vertically the plate runs y=8 to y=247 and the
#: shadow reaches the bottom edge, which is the `0 8px` offset of the CSS.
#:
#: Filling the file instead, which the first version of this did, drew a menu
#: 73 pixels wider than the client's own with its shadow painted over in flat
#: plate. padding.measure does not catch it: a bounding box counts a dozen
#: stray pixels of shadow as content, and it answered "no margin". It reports
#: the disagreement now, and this is what a generator does with it.
PLATE = (35, 8, 37, 15)

#: .Popover_decoration's two shadows, in CSS order. Both are drawn here: the
#: bitmap is bigger than the plate precisely so they have somewhere to live.
SHADOWS = (
    ((18, 17, 15), 0.20, 8, 16, -4),
    ((18, 17, 15), 0.80, 8, 24, -4),
)

#: The hover wash. .Tab_base__theme-primary:hover .Tab_background, because the
#: modern interface has no context menu of its own to read one from.
HOVER = ((0x6C, 0x6B, 0x6A), 0.20)

#: Disabled. The kit expresses it as an opacity on the content, which a bitmap
#: behind the content cannot do, so the one lever left is a veil. The client's
#: own veil here is black at 113 of 255; this is quieter, and black because
#: any colour would be inventing a meaning the kit does not give.
VEIL = ((0, 0, 0), 0.35)


def panel(w, h):
    """char 85: the menu's own surface, which is a popover's.

    Handed the WHOLE bitmap rather than an inner box, because it places itself:
    the plate goes at PLATE and the two shadows go in the margin around it.

    The client's rule for the surface is `repeat center/contain`, which asks
    for two different things at once: `contain` scales the texture to fit the
    box and `repeat` tiles it. On a grain texture the two only differ in how
    big the grain comes out, and tiling at natural size is what keeps it the
    same size here as on every other surface in this restyle. That is the same
    reading as `round` on a border-image, and for the same reason.
    """
    left, top, right, bottom = PLATE
    pw, ph = w - left - right, h - top - bottom
    plate = kit.stack(pw, ph, [
        kit.tiled(kit.load('popover__background.png'), pw, ph),
        kit.border_image(kit.load('popover__border.png'), pw, ph, SLICE),
    ])
    layers = [kit.drop_shadow(w, h, PLATE, rgb, alpha, dy=dy, blur=blur, spread=spread)
              for rgb, alpha, dy, blur, spread in SHADOWS]
    layers.append(kit.pad(plate, (w, h), PLATE))
    return kit.flatten(w, h, layers, T.BACKDROP)


def hovered(w, h):
    """char 62: the row under the pointer, over and sub_over alike."""
    return kit.flatten(w, h, [kit.solid(w, h, HOVER[0], HOVER[1])], T.BACKDROP)


def disabled(w, h):
    """char 65: the row that cannot be chosen."""
    return kit.flatten(w, h, [kit.solid(w, h, VEIL[0], VEIL[1])], T.BACKDROP)


def submenu_row(w, h):
    """char 69: a row that opens a submenu, at rest.

    Nothing. The olive menu draws it darker than its neighbours, which is the
    old convention for a row that leads somewhere; the modern interface marks
    that with the chevron at the end of the row and nothing else, and the
    chevron is already there. Drawing both would say it twice.

    This is deliberate rather than an omission, and it is safe to be sure of
    because the frame labels say where the character is placed: `sub_up`, and
    only `sub_up`. Blanking a bitmap whose frame is not read is how the tab
    strip lost its hover for a build.
    """
    return kit.blank(w, h)


def divider(cid):
    """chars 75 and 5: the rule between two groups of items, and it FADES.

    Neither is a uniform line. char 5 is 283 wide and solid only from x=30 to
    x=249; char 75 is 200 wide and solid from x=7 to x=181. Those numbers are
    not arbitrary: the panel's own plate is inset 35 and 37, so a rule drawn
    to the full width of its bitmap would run out past the menu it is drawn
    in. The client fades it instead, and the fade is what keeps it inside.

    So the ends are taken from the measurement rather than guessed: solid
    across the dense span, ramped to nothing at each edge.
    """
    def draw(w, h):
        rgb, alpha = T.POPOVER_DIVIDER
        left, _t, right, _b = padding.dense(LIB, cid)
        line = kit.blank(w, h)
        px = line.load()
        peak = int(round(255 * alpha))
        for x in range(w):
            if x < left:
                a = peak * x // max(1, left)
            elif x > w - 1 - right:
                a = peak * (w - 1 - x) // max(1, right)
            else:
                a = peak
            for y in range(h):
                px[x, y] = tuple(rgb) + (a,)
        return kit.flatten(w, h, [line], T.BACKDROP)
    return draw


def arrow(w, h):
    """char 10: the chevron at the end of a row that opens a submenu.

    THE CLIENT'S OWN DRAWING, with the warmth taken out of it and nothing
    else. Seven pixels by four, and read pixel by pixel rather than guessed
    at: the alpha runs 172 201 35 0 41 209 167 along the top row and 0 0 44
    203 35 0 0 along the bottom, which is a chevron pointing DOWN, not the
    right-pointing one a submenu marker is usually drawn as.

    The first version of this replaced it with the kit's own arrow scaled into
    the box. At seven by four there is no room for that: the resampling came
    back 21% covered at alpha 45, a glyph nobody would see. A shape this small
    is all antialiasing, so the only thing worth keeping is the client's own,
    and the only thing worth changing is its hue.
    """
    return kit.neutralise(draw_chrome.original(LIB + '.swf', 10))


#: Characters that place themselves inside their bitmap, so padding.fit must
#: hand them the whole thing. One, and it is the panel: its margin is not
#: empty, it holds the shadow.
CHOSEN = {
    85: (0, 0, 0, 0),
    # Both rules place themselves too: their margin is the fade, not emptiness.
    75: (0, 0, 0, 0),
    5: (0, 0, 0, 0),
}

DRAW = {
    85: ('menu, panel', (273, 263), panel),
    62: ('item, hovered', (201, 28), hovered),
    65: ('item, disabled', (201, 28), disabled),
    69: ('item, has submenu', (201, 28), submenu_row),
    75: ('item separator', (200, 1), divider(75)),
    5: ('panel separator', (283, 1), divider(5)),
    10: ('submenu chevron', (7, 4), arrow),
}


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for cid in sorted(DRAW):
        label, size, fn = DRAW[cid]
        margins = CHOSEN.get(cid) or padding.measure(LIB, cid)
        img = kit.pad(fn(*kit.inner(size, margins)), size, margins)
        path = os.path.join(OUT, 'menu_%04d.png' % cid)
        img.save(path)
        note = '  chosen' if cid in CHOSEN else ''
        print('  char %-4d %-20s %-34s %s%s'
              % (cid, label, padding.describe(LIB, cid), kit.describe(img), note))
    print('  %d bitmaps in %s' % (len(DRAW), OUT))


if __name__ == '__main__':
    main()
