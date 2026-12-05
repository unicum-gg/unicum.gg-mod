"""Redraw the tab strip of every old Scaleform screen, state by state.

`ContentTabRendererUI` in gui/flash/guiControlsLobbyBattle.swf is twelve
bitmaps: three positions in the strip, four states each. The state table is not
guessed, it is read out of the sprite's own frame labels by frames.py:

    position        up     over   down   selected_up
    middle 239x39   677    683    688    693
    first  243x39   698    702    707    712
    last   243x39   717    721    726    731

The olive original marks the SELECTED tab with an orange underline. The modern
client does not: it marks it with a lighter plate and a brighter edge, and
keeps orange for alerts. That is the one deliberate departure here, and it is
the client's own rule rather than a preference.

Everything else is the .Tab_* cascade transcribed. Four layers, in the order
the DOM paints them:

    border            1rem solid rgba(40,40,40,.6), every side inset by 1rem
    background        #000 .2 at rest, #6c6b6a .2 on hover,
                      --color-general-secondary .3 when selected
    backgroundPattern default_background_pattern, 100% auto, opacity .15, screen
    innerBorderImage  horizontal_tabs/border_inner 1/1rem repeat, opacity .3,
                      and .99 when selected

The left edge is dropped on every tab but the first, which is the CSS's own
`border-image-width: 1rem 1rem 1rem 0`: neighbouring tabs then share one line
instead of drawing two against each other.

AND NONE OF THESE DRAW TO THE EDGE OF THEIR BITMAP. The client's own art for
the over, down and selected states is a 25-row plate in the middle of a 39-row
file: seven empty rows above and seven below, which is the gap between the
strip and what sits either side of it. Filling them is how the first build of
this file turned a row of tabs into one unbroken bar. The margins now come
from padding.py, which measures them off the library the build just extracted,
so a patch that re-cuts the art moves these with it.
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
LIB = 'guiControlsLobbyBattle'

#: .Tab_base__theme-primary .Tab_background, by state.
PLATE = {
    'up': ((0, 0, 0), 0.20),
    'over': ((0x6C, 0x6B, 0x6A), 0.20),
    'down': ((0x6C, 0x6B, 0x6A), 0.20),
    'selected_up': ((0xB2, 0xAF, 0xAB), 0.30),
}
#: .Tab_base__theme-primary.Tab_base__enabled:active .Tab_overlay
PRESSED = ((0, 0, 0), 0.24)
#: .Tab_border: a hairline one pixel in from the art's edge.
BORDER = ((40, 40, 40), 0.60)
#: .Tab_innerBorderImage, and its one state change: an OPACITY, not a colour.
INNER_OPACITY = {'up': 0.3, 'over': 0.3, 'down': 0.3, 'selected_up': 0.99}
PATTERN_OPACITY = 0.15

#: The settings window and its kin do NOT use ContentTabRenderer. They use
#: `TabButtonUI`, 161x26, and `SmallTabButton`, 161x22, and each of those is
#: three bitmaps rather than four: a plate, a second plate the client tweens
#: in under the pointer, and a selected plate drawn OVER the first two rather
#: than instead of them.
#:
#: That the olive survived the first build of this file is exactly why the
#: frame labels get read instead of assumed. ContentTabRenderer is the tab of
#: the quest screens; the one behind the word Settings is this one.
WINDOW_TABS = {
    'TabButtonUI': {'up': 50, 'gleam': 53, 'selected_up': 60, 'size': (161, 26)},
    'SmallTabButton': {'up': 76, 'gleam': 79, 'selected_up': 86, 'size': (161, 22)},
}


def window_tab(state, size):
    """One tab of a windowed screen. These stand apart rather than touching,
    so every one draws all four sides."""
    w, h = size
    if state == 'gleam':
        # The second plate, and MEASURED rather than reasoned about, because
        # the reasoning was wrong twice.
        #
        # Frame `up` places both 50 and 53, so this is not a hover state; the
        # only thing that changes between `up` and `over` is char 57, which is
        # a DefineEditText. The hover of a settings tab is its LABEL, coloured
        # by the screen, and no bitmap in this library can reach it.
        #
        # Nor is 53 drawn at rest, whatever the frame says. Blank in one build
        # and a 20% wash in the next, the tab plate measured #232523 both
        # times against the same content ground, so the client never brings it
        # forward in a settings window at all.
        #
        # It is left as the kit's hover background on the chance another
        # screen does use it, and it is a whisper either way:
        # .Tab_base__theme-primary:hover .Tab_background.
        rgb, alpha = PLATE['over']
        return kit.flatten(w, h, [kit.solid(w, h, rgb, alpha)], T.BACKDROP)
    rgb, alpha = PLATE[state]
    layers = [
        kit.stroke(w, h, BORDER[0], BORDER[1], width=1, inset=1),
        kit.solid(w, h, rgb, alpha),
        (kit.opacity(kit.repeat_y(kit.degrain(kit.load('patterns__default_background_pattern.png')), w, h),
                     PATTERN_OPACITY), 'screen'),
        kit.opacity(kit.border_image(kit.load('horizontal_tabs__border_inner.png'), w, h, 1),
                    INNER_OPACITY[state]),
    ]
    return kit.flatten(w, h, layers, T.BACKDROP)


#: AND THE STRIP ITSELF IS NOT A TAB. `ContentTabBar` carries its own
#: baseline, char 737, a 936x3 bitmap, and it survived every build of this
#: file because the generators were asked for tabs and this is the bar the
#: tabs sit in. audit.py found it: 936x3 is a STRIP by its own test, and a
#: long thin bitmap is always chrome and never an icon.
#:
#: It is retinted rather than redrawn, because the shape is already right and
#: measuring it says why. Rows 0 and 2 are pure black from alpha 16 up, the
#: soft halo above and below the line. Row 1 is the line: alpha 0 at each
#: end, ramping up over the first fifty columns, and #39362D at full alpha
#: across the middle. That ramp is what keeps the rule inside the strip
#: instead of running out past it, so it is kept exactly and only the hue
#: goes. The halo survives untouched because black has no luminance to
#: retint.
#:
#: The target is the opaque HAIRLINE, #3F4041, which is the same value the
#: build already writes into the group boxes: a line under a header is the
#: one thing both of them are.
BAR_RULE = 737

#: The selected tab's own marker, and the piece this file claimed to have
#: dropped without ever touching it.
#:
#: The docstring above says the olive original marks the selected tab with an
#: orange underline and that the modern client does not, so the restyle keeps
#: orange for alerts. True, and the plate and edge were redrawn accordingly --
#: but the underline is NOT part of the tab. It belongs to `ContentTabBar`,
#: two bitmaps the tab art cannot reach:
#:
#:     740   133x4    #D93E00   the rule itself
#:     743    64x64   #7B0800   the glow under it, whose lower half is the
#:                              chevron a player sees pointing at the tab
#:
#: On screen the two compose into a 59px rule with a triangle beneath it,
#: which is why hunting for a chevron-shaped drawing found nothing: neither
#: bitmap is chevron-shaped on its own. Reported on 2026-12-05.
#:
#: Retinted rather than removed. The marker earns its place -- a selected tab
#: is worth pointing at -- so what is wrong is only its hue, and the kit has
#: a colour for exactly this job: BORDER_SELECTED_TAB, "the brightest edge in
#: the interface", which is what the modern client marks a selected tab with.
#: retint_to keeps the ramp and leaves the black halo black, so the shape and
#: the falloff survive and only the colour changes.
SELECTION = (740, 743)


def selection_mark(cid):
    """The selected tab's rule and glow, off the orange and onto the kit."""
    return kit.retint_to(draw_chrome.original(LIB + '.swf', cid),
                         T.BORDER_SELECTED_TAB)


def bar_rule(cid):
    """ContentTabBar's baseline, kept shape for shape and moved off the khaki."""
    return kit.retint_to(draw_chrome.original(LIB + '.swf', cid), T.HAIRLINE)


#: How tall the plate is drawn inside the 39-row bitmap, every state alike.
#:
#: TWENTY-FIVE, which is what the client's own art draws, and the number this
#: file spent a night walking away from and back to.
#:
#: The report was "a height problem on the sub-tabs", and it was read as "the
#: plate floats with a gap around it" when it meant "the plate is taller than
#: it should be". So the plate was enlarged, twice, and each time the answer
#: came back that it was worse. The measurement that settles it needs no
#: calibration, because it is the same bitmap in both cases: the client fills
#: 25 of the 39 rows on the hover, pressed and selected states, and the
#: restyle had grown to 33. Eight rows taller than the thing it replaces.
#:
#: Every state is still drawn at ONE height, which was the right half of the
#: wrong change: the row should not get thicker depending on which tab is
#: selected. `up` therefore comes down from 39 to 25 as well, and that is the
#: only part of this value that is not simply the client's own.
PLATE_ROWS = 25

#: char id per (position, state), read from the sprite's frame labels.
TABS = {
    'middle': {'up': 677, 'over': 683, 'down': 688, 'selected_up': 693},
    'first': {'up': 698, 'over': 702, 'down': 707, 'selected_up': 712},
    'last': {'up': 717, 'over': 721, 'down': 726, 'selected_up': 731},
}
SIZE = {'middle': (239, 39), 'first': (243, 39), 'last': (243, 39)}
#: Only the first tab draws its left edge, exactly as the CSS says -- and the
#: SELECTED tab draws all four whatever its position, because the active rule
#: resets the width:
#:
#:   .Tab_base__theme-primary .Tab_innerBorderImage { border-image-width: 1rem 1rem 1rem 0 }
#:   .Tab_base__theme-primary:first-child .Tab_innerBorderImage { border-image-width: 1rem }
#:   .Tab_base__theme-primary.Tab_base__active .Tab_innerBorderImage { border-image-width: 1rem; opacity: .99 }
#:
#: The reset is half of what makes a selected tab read as lifted out of the
#: strip: the other half is the opacity going from .3 to .99, and drawing one
#: without the other gives a bright edge with a gap on its left.
SIDES = {'middle': 'trb', 'first': 'trbl', 'last': 'trb'}


def sides_for(position, state):
    return 'trbl' if state == 'selected_up' else SIDES[position]


def tab(position, state, w, h):
    rgb, alpha = PLATE[state]
    layers = [
        kit.stroke(w, h, BORDER[0], BORDER[1], width=1, inset=1),
        kit.solid(w, h, rgb, alpha),
        (kit.opacity(kit.repeat_y(kit.degrain(kit.load('patterns__default_background_pattern.png')), w, h),
                     PATTERN_OPACITY), 'screen'),
    ]
    if state == 'down':
        layers.append((kit.solid(w, h, PRESSED[0], PRESSED[1]), 'overlay'))
    layers.append(kit.opacity(
        kit.border_image(kit.load('horizontal_tabs__border_inner.png'), w, h, 1,
                         sides=sides_for(position, state)),
        INNER_OPACITY[state]))
    return kit.flatten(w, h, layers, T.BACKDROP)


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    made = []
    for position in ('middle', 'first', 'last'):
        for state in ('up', 'over', 'down', 'selected_up'):
            cid = TABS[position][state]
            # Every state at the same height, so the row does not change
            # thickness with which tab is selected. See padding.centred.
            margins = padding.centred(LIB, cid, SIZE[position], PLATE_ROWS)
            img = padding.fit(LIB, cid, SIZE[position],
                              lambda w, h, p=position, s=state: tab(p, s, w, h),
                              margins=margins)
            path = os.path.join(OUT, 'tab_%04d.png' % cid)
            img.save(path)
            made.append((cid, path))
            print('  %-7s %-12s char %-4d  margins %-14s %s'
                  % (position, state, cid, padding.measure(LIB, cid), kit.describe(img)))
    for name in sorted(WINDOW_TABS):
        spec = WINDOW_TABS[name]
        for state in ('up', 'gleam', 'selected_up'):
            cid = spec[state]
            # The hover wash fills the tab; `up` and `selected` already do.
            # See padding.sides_only for the three-state measurement.
            margins = padding.sides_only(LIB, cid) if state == 'gleam' else None
            img = padding.fit(LIB, cid, spec['size'],
                              lambda w, h, s=state: window_tab(s, (w, h)),
                              margins=margins)
            path = os.path.join(OUT, 'tab_%04d.png' % cid)
            img.save(path)
            made.append((cid, path))
            print('  %-15s %-12s char %-4d  margins %-14s %s'
                  % (name, state, cid, padding.measure(LIB, cid), kit.describe(img)))
    img = bar_rule(BAR_RULE)
    path = os.path.join(OUT, 'tab_%04d.png' % BAR_RULE)
    img.save(path)
    made.append((BAR_RULE, path))
    print('  %-15s %-12s char %-4d  %s'
          % ('ContentTabBar', 'baseline', BAR_RULE, kit.describe(img)))
    for cid in SELECTION:
        img = selection_mark(cid)
        path = os.path.join(OUT, 'tab_%04d.png' % cid)
        img.save(path)
        made.append((cid, path))
        print('  %-15s %-12s char %-4d  %s'
              % ('ContentTabBar', 'selection', cid, kit.describe(img)))
    print('  %d bitmaps in %s' % (len(made), OUT))


if __name__ == '__main__':
    main()
