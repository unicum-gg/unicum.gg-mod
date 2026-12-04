"""Redraw the dropdown and the slider.

Both live in gui/flash/guiControlsLobbyBattle.swf, and both are three bitmaps
whose roles were read from the sprites' frame labels:

    DropdownMenuUI  504  the plate at rest
                    513  the frame laid over it on hover and when open
                    507  the arrow button
    Slider          142  the track
                    145  the filled part of the track
                    152  the thumb

THE DROPDOWN is an input, and the modern kit draws inputs with the secondary
button's material: the same texture, the same border pattern, the same inset
shadow. So 504 is a secondary button and 513 is its border alone at full
opacity, laid on top rather than replacing it, which is the kit's own way of
saying "this control is active" without changing a colour.

The arrow button loses its plate. The modern scrollbar's arrows have none, and
a plate under a chevron inside a field is the old convention. What is left is
the kit's own arrow glyph, turned to point down.

THE SLIDER THUMB is the one place in this whole restyle where the LIGHT button
is correct, and it is worth saying why, because the rule everywhere else is the
opposite. A button's label is coloured by the screen, so a light plate under a
pale label is unreadable. A thumb has no label: what sits on it is the kit's
own grip, two one-pixel bars of #353638 each with a white highlight under it,
drawn dark precisely because the plate beneath them is light. So here the
primary button, radial gradient and all, is what the client itself draws.

    .Thumb_base__medium .Thumb_grip  4x16rem, ::before and ::after each
    1rem wide, #353638, box-shadow 0 1rem 0 0 rgba(255,255,255,.7)

EVERY ONE OF THEM KEEPS THE EMPTY BORDER ITS BITMAP CAME WITH. The field is
134x28 in the file and 132x25 of drawing inside it, and those few pixels are
the air between the field and the label above it. padding.py measures them off
the extracted original, so this file never has to carry the numbers.

THE FILLED PART of the track stops being orange. Orange is the client's own
alert colour and the kit keeps it for status, so a slider that is simply set
to a value should not be shouting: it takes --color-general-secondary instead.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image  # noqa: E402

import kit  # noqa: E402
import padding  # noqa: E402
import tokens as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build')
LIB = 'guiControlsLobbyBattle'

SLICE = 4
#: box-shadow: inset 0 0 0 1rem rgba(13,14,16,.32), the secondary button's
INSET = ((13, 14, 16), 0.32)
#: .Button_base__theme-primary .Button_background
PRIMARY_FACE = ((0xD9, 0xD2, 0xC5), (0xAF, 0xB1, 0xA4))
PRIMARY_TEXTURE_OPACITY = 0.48
#: .Thumb_grip and its highlight
GRIP = (0x35, 0x36, 0x38)
GRIP_HIGHLIGHT = ((255, 255, 255), 0.7)
#: The track's groove, and what fills it.
TRACK = ((0, 0, 0), 0.40)
FILL = (0xB2, 0xAF, 0xAB)


def field(w, h):
    """char 504: the dropdown at rest, which is a secondary button."""
    layers = [
        kit.cover(kit.uniform(kit.load('common__secondary_background.png')), w, h),
        kit.inner_shadow(w, h, INSET[0], INSET[1], spread=1),
        kit.opacity(kit.border_image(kit.load('common__secondary_border_pattern.png'),
                                     w, h, SLICE), 0.9),
    ]
    return kit.flatten(w, h, layers, T.BACKDROP)


def field_frame(w, h):
    """char 513: the same border at full opacity, laid over the plate."""
    layers = [kit.border_image(kit.load('common__secondary_border_pattern.png'),
                               w, h, SLICE)]
    return kit.flatten(w, h, layers, T.BACKDROP)


def arrow_button(w, h):
    """char 507: no plate, and the kit's own arrow pointing down."""
    icon = kit.load('scroll__vertical_arrow.png').rotate(180)
    return kit.centred(icon, w, h)


def track(w, h):
    """char 142: a groove, not a bar."""
    layers = [
        kit.solid(w, h, TRACK[0], TRACK[1]),
        kit.border_image(kit.load('scroll__border.png'), w, h, 1),
    ]
    return kit.flatten(w, h, layers, T.BACKDROP)


def track_fill(w, h):
    """char 145: the part behind the thumb, in the quiet text colour.

    Not orange. --color-status-alert means something is wrong or waiting, and
    a slider sitting at a value is neither.
    """
    return kit.solid(w, h, FILL, 0.9)


def thumb(w, h):
    """char 152: the light primary button, with the kit's grip on it."""
    layers = [
        kit.radial_gradient(w, h, PRIMARY_FACE[0], PRIMARY_FACE[1]),
        kit.opacity(kit.cover(kit.degrain(kit.load('common__primary_background.png'),
                                          wrap=False), w, h),
                    PRIMARY_TEXTURE_OPACITY),
        kit.border_image(kit.load('button__primary_button_border_pattern.png'), w, h, 2),
    ]
    face = kit.stack(w, h, layers)

    # The grip: two bars, each with its highlight one pixel below, exactly as
    # ::before and ::after draw them.
    grip_h = min(h - 8, 16)
    top = (h - grip_h) // 2
    bars = kit.blank(w, h)
    px = bars.load()
    for x in (w // 2 - 2, w // 2 + 1):
        if not (0 <= x < w):
            continue
        for y in range(top, top + grip_h):
            px[x, y] = GRIP + (255,)
        if top + grip_h < h:
            px[x, top + grip_h] = GRIP_HIGHLIGHT[0] + (int(255 * GRIP_HIGHLIGHT[1]),)
    return kit.over(face, bars)


def field_disabled(w, h):
    """The same field with its border at .6, which is the kit's whole idea of
    disabled: an opacity, not a different drawing."""
    layers = [
        kit.cover(kit.uniform(kit.load('common__secondary_background.png')), w, h),
        kit.inner_shadow(w, h, INSET[0], INSET[1], spread=1),
        kit.opacity(kit.border_image(kit.load('common__secondary_border_pattern.png'),
                                     w, h, SLICE), 0.6),
    ]
    return kit.flatten(w, h, layers, T.BACKDROP)


DRAW = {
    # LobbyMenuButton and SearchInputUI, both found by audit.py. They are the
    # same secondary surface as the dropdown, at other sizes.
    375: ('menu button, plate', (96, 31), field),
    390: ('menu button, disabled', (96, 31), field_disabled),
    163: ('search field, plate', (134, 28), field),
    180: ('search field, plate', (134, 28), field),
    177: ('search field, frame', (134, 28), field_frame),
    504: ('dropdown, plate', (134, 28), field),
    513: ('dropdown, frame', (134, 28), field_frame),
    507: ('dropdown, arrow', (32, 32), arrow_button),
    142: ('slider, track', (155, 16), track),
    # RangeSlider_Track_Bg, the groove of the slider with the end caps. Its
    # average is #0E0605, dark enough that the audit's hue test skipped it,
    # and it drew a red bar across the field of view for a whole build. It is
    # the same groove as the one above, at another size.
    210: ('range slider, track', (155, 7), track),
    145: ('slider, fill', (163, 5), track_fill),
    152: ('slider, thumb', (20, 28), thumb),
}


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for cid in sorted(DRAW):
        label, size, fn = DRAW[cid]
        img = padding.fit(LIB, cid, size, fn)
        path = os.path.join(OUT, 'lobby_%04d.png' % cid)
        img.save(path)
        print('  char %-4d %-20s margins %-14s %s'
              % (cid, label, padding.measure(LIB, cid), kit.describe(img)))
    print('  %d bitmaps in %s' % (len(DRAW), OUT))


if __name__ == '__main__':
    main()
