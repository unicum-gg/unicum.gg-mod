"""Redraw the push buttons of every old Scaleform screen.

`ButtonNormal` is the OK / Cancel / Apply of the settings window and of every
dialog; `ButtonBlack` is its quiet sibling. Both live in
gui/flash/guiControlsLoginBattle.swf, and between them they are five bitmaps:

    ButtonNormal  161  the plate, used for up, over AND down
                  184  the plate when disabled
    ButtonBlack   191  up        194  over        197  down

That ButtonNormal has ONE plate for three states is not a gap: the client
applies its own colour transform per state on top, so a hover lightens and a
press darkens whatever art is there. Giving it three plates would fight that.

WHICH MODERN BUTTON THIS IS. The modern kit has two, and the choice is forced
rather than preferred. The primary button is LIGHT, a radial gradient from
#d9d2c5 to #afb1a4 with dark #353638 text. Its text colour is half of what
makes it work, and a Scaleform button's label is coloured by the screen, not by
this library: a light plate here would put the client's own pale label on a
pale plate. The secondary button is dark with pale text, which is exactly the
contrast the existing labels already assume, so that is the one to copy.

Its recipe, from .Button_base__theme-secondary in the shipped stylesheets:

    ::after      common/secondary_background, background-size cover
    background   nothing at rest; rgba(237,230,217,.32) on hover
    overlay      #000 at .24, blend overlay, while pressed
    border       common/secondary_border_pattern 4/4rem round,
                 opacity .9 at rest, 1 on hover, .6 when disabled
    box-shadow   inset 0 0 0 1rem rgba(13,14,16,.32)

The outer `0 0 0 1rem rgba(13,14,16,.4)` halo of that same rule is the one
declaration NOT drawn: it falls outside the border box, and a bitmap has no
outside. Drawing it inward would eat a pixel of the border instead.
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

SLICE = 4
#: .Button_base__theme-secondary .Button_border, by state.
BORDER_OPACITY = {'up': 0.9, 'over': 1.0, 'down': 0.9, 'disabled': 0.6}
#: :hover .Button_background
HOVER = ((237, 230, 217), 0.32)
#: :active .Button_overlay
PRESSED = ((0, 0, 0), 0.24)
#: box-shadow: inset 0 0 0 1rem rgba(13,14,16,.32)
INSET = ((13, 14, 16), 0.32)

#: char id -> state, read from the sprites' frame labels by frames.py.
BUTTONS = {
    161: ('up', (160, 22)),
    184: ('disabled', (160, 22)),
    191: ('up', (160, 22)),
    194: ('over', (160, 22)),
    197: ('down', (160, 22)),
    # IconTextBigButton_UI, the same control at another size. Found by
    # audit.py rather than by opening the screen it appears on.
    100: ('up', (96, 31)),
    115: ('disabled', (96, 31)),
}


def button(state, size):
    w, h = size
    layers = [kit.cover(kit.uniform(kit.load('common__secondary_background.png')), w, h)]
    if state == 'over':
        layers.append(kit.solid(w, h, HOVER[0], HOVER[1]))
    if state == 'down':
        layers.append((kit.solid(w, h, PRESSED[0], PRESSED[1]), 'overlay'))
    layers.append(kit.inner_shadow(w, h, INSET[0], INSET[1], spread=1))
    layers.append(kit.opacity(
        kit.border_image(kit.load('common__secondary_border_pattern.png'), w, h, SLICE),
        BORDER_OPACITY[state]))
    return kit.flatten(w, h, layers, T.BACKDROP)


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for cid in sorted(BUTTONS):
        state, size = BUTTONS[cid]
        img = padding.fit(LIB, cid, size,
                          lambda w, h, s=state: button(s, (w, h)))
        path = os.path.join(OUT, 'button_%04d.png' % cid)
        img.save(path)
        print('  char %-4d %-9s margins %-14s %s'
              % (cid, state, padding.measure(LIB, cid), kit.describe(img)))
    print('  %d bitmaps in %s' % (len(BUTTONS), OUT))


if __name__ == '__main__':
    main()
