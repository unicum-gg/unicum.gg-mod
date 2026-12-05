"""Redraw what is left: the title-bar buttons, the second scrollbar, two stragglers.

`audit.py` is what found these. Hunting khaki one screen at a time is how the
settings tabs survived a whole build, so after every pass the question is put
to the library instead of to a screenshot: which exported symbols still carry
art that reads as the old palette. These are the answers that matter for a
window.

    windows.swf   CloseButton     30 up   33 over  36 down
                  MinimizeButton  18 up   23 over  26 down
                  ResizeButton    40 up   45 over
    login         SimpleScrollBar 45 track  50 arrow plate  54 thumb  58 arrow
    lobby         RangeSlider_Track   212   the orange bar under the FoV slider
                  NumericStepper      325   the stepper's arrows

TWO WAYS TO REDRAW, and which one applies is decided by whether the modern kit
has the thing at all.

The close button it has, in three states, at four sizes:
close_button/icon_extraSmall and its _hover and _active. Those map one to one
onto up, over and down, so the glyph is the client's own and nothing is drawn
by hand.

The minimise bar, the resize grip and the stepper arrows it does NOT have:
modern windows neither minimise nor resize. Drawing replacements would mean
inventing shapes, which is the surest way to make a copy read as a mod. So
those keep the original drawing pixel for pixel and only lose the olive, via
kit.retint: the luminance stays, the hue becomes the kit's own neutral.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kit  # noqa: E402
import padding  # noqa: E402
import tokens as T  # noqa: E402
from swftool import unwrap  # noqa: E402
from census import build  # noqa: E402
from dumpart import decode  # noqa: E402
from deps import BITMAPS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build')

#: The output name carries the library, because the character ids of two
#: libraries collide: char 45 is a resize grip in windows.swf and the
#: scrollbar's rail in guiControlsLoginBattle.swf. One shared file name would
#: have silently put a 21x21 grip where a 13x1 rail belongs.
SHORT = {'windows.swf': 'win', 'guiControlsLoginBattle.swf': 'login',
         'guiControlsLobbyBattle.swf': 'lobby'}


def name(lib, cid):
    return os.path.join(OUT, 'chrome_%s_%04d.png' % (SHORT[lib], cid))

#: The glyphs keep the kit's own grey rather than the text colour: a window
#: button is chrome, and chrome in the modern client is quieter than the text.
GLYPH = (0x90, 0x90, 0x90)
#: --color-general-secondary, what a filled track is drawn in.
FILL = (0xB2, 0xAF, 0xAB)
#: .VerticalBar_button is at opacity .2 at rest and 1 on hover. A Scaleform
#: title bar has no such reveal, so the states are the kit's three drawings.
CLOSE = {30: 'close_button__icon_extraSmall.png',
         33: 'close_button__icon_extraSmall_hover.png',
         36: 'close_button__icon_extraSmall_active.png'}
#: Retinted originals: luminance kept, hue replaced. The gain is what the
#: state used to be worth, read off the originals' own mean alpha.
RETINT = {
    'windows.swf': {18: 0.85, 23: 1.0, 26: 1.15, 40: 0.85, 45: 1.0},
    'guiControlsLobbyBattle.swf': {325: 1.0},
}
#: The leftovers: pieces the modern kit has no equivalent of at all. A range
#: slider's end caps, a numeric stepper's arrows and its field, an arrow
#: button. They keep their drawing and lose their hue, nothing more, because
#: anything more would be invention.
#:
#: FOUR OF THESE WERE FOUND ONLY AFTER audit.py LEARNED TO COUNT KHAKI BY THE
#: PIXEL, and three of the four are the second half of a pair whose first half
#: was already here, which is the part worth noticing: a drawing does not come
#: alone. char 333 is the stepper's arrows and 322, the same 361 pixels, was
#: neutralised a pass ago. char 247 is the slim button's plate and its heavy
#: twin 268 is the only entry the login library had. char 861 is the page
#: button's frame in its `inactive` state, 141 lit pixels against char 850's
#: identical 141, and 850 is already neutral in the client's own art, so the
#: khaki one is a variant nobody looked for. char 167 is the search field's
#: magnifier, sitting beside a clear-cross at 0% khaki.
NEUTRALISE = {
    'guiControlsLobbyBattle.swf': (2, 3, 160, 167, 198, 203, 205, 221, 223,
                                   225, 319, 322, 333, 342, 840, 861),
    'guiControlsLoginBattle.swf': (247, 268),
}
#: The second scrollbar, drawn exactly like the first one.
SIMPLE_SCROLLBAR = {45: 'rail', 50: 'arrow_plate', 54: 'thumb', 58: 'arrow_glyph'}


def original(lib, cid):
    """The client's own drawing of one character, as a PIL image."""
    raw = open(os.path.join(OUT, lib.replace('.swf', '.orig.swf')), 'rb').read()
    _s, _v, _l, body = unwrap(raw)
    define, _sprites = build(body)
    if cid not in define:
        raise SystemExit('%s has no character %d' % (lib, cid))
    code, ds, de = define[cid]
    if code not in BITMAPS:
        raise SystemExit('char %d of %s is not a bitmap' % (cid, lib))
    img = decode(code, body[ds:de])
    if img is None:
        raise SystemExit('char %d of %s is not a 32-bit lossless bitmap' % (cid, lib))
    return img


def close_glyph(cid, size):
    return kit.centred(kit.load(CLOSE[cid]), size[0], size[1])


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    made = 0

    for cid in sorted(CLOSE):
        img = original('windows.swf', cid)
        out = close_glyph(cid, img.size)
        out.save(name('windows.swf', cid))
        print('  windows  char %-4d close button    %s' % (cid, kit.describe(out)))
        made += 1

    for lib in sorted(RETINT):
        for cid, gain in sorted(RETINT[lib].items()):
            img = original(lib, cid)
            out = kit.retint(img, GLYPH, gain)
            out.save(name(lib, cid))
            print('  %-8s char %-4d retinted       %s'
                  % (lib.replace('guiControlsLobbyBattle.swf', 'lobby')
                        .replace('windows.swf', 'windows'), cid, kit.describe(out)))
            made += 1

    for lib in sorted(NEUTRALISE):
        for cid in NEUTRALISE[lib]:
            out = kit.neutralise(original(lib, cid))
            out.save(name(lib, cid))
            print('  %-8s char %-4d hue removed     %s' % (SHORT[lib], cid, kit.describe(out)))
            made += 1

    # The second scrollbar is the same control, so it is the same drawing: the
    # generator for the first one is imported rather than copied, which is the
    # only way the two cannot drift apart.
    import draw_controls
    fns = {'rail': draw_controls.rail, 'arrow_plate': draw_controls.arrow_plate,
           'thumb': draw_controls.thumb, 'arrow_glyph': draw_controls.arrow_glyph}
    for cid, role in sorted(SIMPLE_SCROLLBAR.items()):
        img = original('guiControlsLoginBattle.swf', cid)
        # Through padding.fit for the same reason the first scrollbar goes
        # through it: char 45 is a 13 pixel bitmap holding a ONE pixel rail,
        # and a drawing handed the whole 13 fills the bar.
        out = padding.fit('guiControlsLoginBattle', cid, img.size, fns[role])
        out.save(name('guiControlsLoginBattle.swf', cid))
        print('  login    char %-4d %-15s margins %-14s %s'
              % (cid, role, padding.measure('guiControlsLoginBattle', cid),
                 kit.describe(out)))
        made += 1

    # RangeSliderPattern, the two pixels that tile into the filled part of a
    # slider's track. Every bit of its shape is in the alpha channel -- a
    # bright core with a falloff either side -- so the alpha is kept exactly
    # and only the hue is swapped, to the same quiet colour the other filled
    # track already uses. Orange here would be the accent marking a value,
    # which is the one job the kit does not give it.
    img = original('guiControlsLobbyBattle.swf', 4)
    out = kit.repaint(img, FILL)
    out.save(name('guiControlsLobbyBattle.swf', 4))
    print('  lobby    char 4    range fill      %s' % kit.describe(out))
    made += 1

    # The FoV slider's track is one pixel tall and orange. The kit's groove is
    # what it should be, at the width the original holds.
    img = original('guiControlsLobbyBattle.swf', 212)
    out = kit.flatten(img.size[0], img.size[1],
                      [kit.solid(img.size[0], img.size[1], (0, 0, 0), 0.40)], T.BACKDROP)
    out.save(name('guiControlsLobbyBattle.swf', 212))
    print('  lobby    char 212  range track     %s' % kit.describe(out))
    made += 1

    print('  %d bitmaps in %s' % (made, OUT))


if __name__ == '__main__':
    main()
