"""Redraw the checkbox and the scrollbar.

Both live in gui/flash/guiControlsLoginBattle.swf, and both are a handful of
tiny bitmaps whose state table was read from the sprites' frame labels:

    CheckBox  148  the box at rest
              145  the frame laid over it on hover and when checked
              142  the tick
    ScrollBar  64  the track, one pixel wide and stretched
               69  the arrow button's plate
               73  the thumb
               77  the arrow glyph

THE CHECKBOX, from .Checkbox_* in the shipped stylesheets:

    background  checkbox/background, repeat, 100% auto
    border      checkbox/primary_checkbox_border 4/4rem repeat, opacity .9,
                and 1 on hover or when checked
    box-shadow  inset 0 0 0 1rem rgba(13,14,16,.24)
    check       checkbox/icon_check, 24rem on a 20rem box

The hover and checked states differ from the resting one by the border's
OPACITY alone, which is why 145 is the same frame drawn at 1 rather than a
second, brighter drawing. That is the whole grammar of this kit: a state is a
blend or an opacity, never a new colour.

THE BOX IS DRAWN SMALLER THAN ITS BITMAP, and this is the one margin in the
restyle that is CHOSEN rather than measured. The client's own art is 18x18
inside the 20x20 file, so one empty column is all that ever separated the box
from the words beside it; the label's x is set by the screen's layout and no
bitmap can move it. Drawn to the edge, as the first build did, the box touched
the C of `Censor`. So the drawing is 16x16 pushed to the left of the file,
which spends four of the twenty columns on the gap and buys five pixels of air
without moving anything the layout owns. The box loses four pixels and the
line becomes readable, which is the right side of that trade.

THE SCROLLBAR, from .Thumb_*, .VerticalBar_* in the same stylesheets:

    thumb background  scroll/vertical_texture, 100% auto repeat-y, opacity .6
    thumb innerBorder #000 at .2, inset by 1rem
    thumb border      scroll/border, sliced 1 rather than the CSS's 4
    rail              patterns/dark_noise at opacity .5
    arrow             scroll/vertical_arrow

THE GRIP IS NOT DRAWN, and that is a measurement rather than a preference.
The thumb's shape nine-slices its bitmap: the one-pixel bands at each end hold
still and everything between them stretches to the thumb's real height. In the
settings window that thumb is about 190 pixels tall against the file's 33, so
the middle band is scaled by rather more than five -- and `scroll/vertical_grip`
is three bars ONE pixel each, which came out as three five-pixel slabs across
the middle of the thumb. There is no band in a nine-slice that both sits in the
centre and holds its size, so the grip has nowhere to go.

Two departures, both forced and both small. The border is sliced 1, not 4,
because the thumb's own nine-slice grid only holds two fixed pixels at each
end and a four-pixel corner would be dragged into the stretching band. And the
arrow is drawn at full strength instead of the CSS's opacity .2, because that
.2 belongs to a scrollbar that fades itself in when the pointer approaches,
which a Scaleform scrollbar does not do: copied literally it would be a
control nobody can see.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kit  # noqa: E402
import padding  # noqa: E402
import tokens as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build')
LIB = 'guiControlsLoginBattle'

CHECK_SLICE = 4
#: box-shadow: inset 0 0 0 1rem rgba(13,14,16,.24)
CHECK_INSET = ((13, 14, 16), 0.24)
#: .Thumb_innerBorder
THUMB_INNER = ((0, 0, 0), 0.20)
THUMB_TEXTURE_OPACITY = 0.6
RAIL_OPACITY = 0.5


def checkbox_box(w, h):
    """char 148: the box at rest."""
    layers = [
        kit.tiled(kit.uniform(kit.load('checkbox__background.png')), w, h),
        kit.inner_shadow(w, h, CHECK_INSET[0], CHECK_INSET[1], spread=1),
        kit.opacity(kit.border_image(kit.load('checkbox__primary_checkbox_border.png'),
                                     w, h, CHECK_SLICE), 0.9),
    ]
    return kit.flatten(w, h, layers, T.BACKDROP)


def checkbox_frame(w, h):
    """char 145: the frame laid over the box when hovered or checked.

    No background: it is the same border at full opacity, and it sits on top
    of 148 rather than replacing it.
    """
    layers = [kit.border_image(kit.load('checkbox__primary_checkbox_border.png'),
                               w, h, CHECK_SLICE)]
    return kit.flatten(w, h, layers, T.BACKDROP)


#: .Checkbox_icon: `checkbox/icon_check` at 24rem on a 20rem box. The glyph
#: is MEANT to overhang: drawn to the box it reads as a small mark inside a
#: large frame instead of a tick struck across it.
TICK_OVERHANG = 24 / 20.0


def checkbox_tick(w, h):
    """char 142: the tick, the kit's own glyph, overhanging as the CSS says."""
    icon = kit.load('checkbox__icon_check.png')
    size = (max(1, int(round(w * TICK_OVERHANG))), max(1, int(round(h * TICK_OVERHANG))))
    return kit.centred(icon, w, h, size=size)


def thumb(w, h):
    """char 73 and char 69's taller sibling: the draggable thumb."""
    layers = [
        kit.opacity(kit.repeat_y(kit.degrain(kit.load('scroll__vertical_texture.png')), w, h),
                    THUMB_TEXTURE_OPACITY),
        kit.stroke(w, h, THUMB_INNER[0], THUMB_INNER[1], width=1, inset=1),
        kit.border_image(kit.load('scroll__border.png'), w, h, 1),
    ]
    # No grip: it would sit in the stretched band of the nine-slice and come
    # out five times its height. See the module docstring.
    return kit.flatten(w, h, layers, T.BACKDROP)


def rail(w, h):
    """char 64: the track, dark noise, stretched down the bar.

    It arrives here ONE pixel wide, not thirteen. The bitmap is 13 across
    because that is the width of the whole scrollbar, but the client draws a
    single lit column in it -- chars 64 and 45 are alpha 255 at x=6 and alpha
    0 at the other twelve -- and padding.py hands that measurement over as a
    margin, so this function is only ever asked for the column itself. The CSS
    says the same thing from the other side: `.VerticalBar_rail { width: 1rem }`
    inside a `.VerticalBar { width: 9rem }`.
    """
    line = kit.opacity(kit.tiled(kit.uniform(kit.load('patterns__dark_noise.png')), w, h), RAIL_OPACITY)
    return kit.flatten(w, h, [line], T.BACKDROP)


def arrow_plate(w, h):
    """char 69: nothing at all.

    The modern scrollbar's arrow has no plate behind it, only the glyph. An
    empty bitmap is the faithful answer and it is also the honest one: the
    alternative is inventing a plate the client does not draw.
    """
    return kit.blank(w, h)


def arrow_glyph(w, h):
    """char 77: the kit's own arrow, fitted to the old art's box."""
    icon = kit.load('scroll__vertical_arrow.png')
    iw, ih = icon.size
    k = min(w / float(iw), h / float(ih))
    return kit.centred(icon, w, h, size=(max(1, int(round(iw * k))), max(1, int(round(ih * k)))))


#: Where a drawing is NOT given the box the client's own art used. Everything
#: else takes its margins from padding.py, measured off the extracted library.
CHOSEN = {
    148: (0, 2, 4, 2),
    145: (0, 2, 4, 2),
    142: (0, 2, 4, 2),
}

DRAW = {
    148: ('checkbox, box', (20, 20), checkbox_box),
    145: ('checkbox, frame', (20, 20), checkbox_frame),
    142: ('checkbox, tick', (20, 20), checkbox_tick),
    73: ('scrollbar, thumb', (13, 33), thumb),
    69: ('scrollbar, arrow plate', (13, 12), arrow_plate),
    77: ('scrollbar, arrow glyph', (7, 8), arrow_glyph),
    64: ('scrollbar, rail', (13, 1), rail),
}


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for cid in sorted(DRAW):
        label, size, fn = DRAW[cid]
        margins = CHOSEN.get(cid) or padding.measure(LIB, cid)
        img = kit.pad(fn(*kit.inner(size, margins)), size, margins)
        path = os.path.join(OUT, 'control_%04d.png' % cid)
        img.save(path)
        note = '  chosen' if cid in CHOSEN else ''
        print('  char %-4d %-24s margins %-14s %s%s'
              % (cid, label, margins, kit.describe(img), note))
    print('  %d bitmaps in %s' % (len(DRAW), OUT))


if __name__ == '__main__':
    main()
