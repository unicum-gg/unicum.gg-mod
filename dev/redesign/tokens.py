"""The one source of truth for the restyle: colours, type and geometry.

Both the style guide (`styleguide.py`) and the image generators read this, so a
guide that says one thing while the build draws another is not possible. That
is the only reason this file exists rather than two lists of hex codes.

NOTHING HERE IS CHOSEN. Every value is either sampled off the running client or
read out of what the client ships, and each one says which. A restyle whose job
is to look native cannot invent its palette; the moment a colour is "what looked
right", the result reads as a mod.
"""

#: Colours sampled from a live garage, 2026-12-03, on a 2560x1440 screenshot.
#: These are composited over the 3D hangar, so they already include whatever
#: transparency the client gives its own panels.
SAMPLED = {
    'mission card': ('#1A1A1A', 'dominant colour across a whole mission card'),
    'mission card mean': ('#272624', 'its average, lifted by the hangar behind'),
    'card separator': ('#26221F', 'the rule between two mission entries'),
    'top banner': ('#191C1D', 'the resources strip along the top'),
}

#: Design tokens the client ships, read out of the 532 stylesheets in
#: res/packages/gui-part*.pkg. These are what the client writes text in.
GAMEFACE = {
    '--color-general-primary': '#ede6d9',
    '--color-general-secondary': '#b2afab',
    '--color-general-tertiary': '#8e867d',
    '--color-general-dark': '#353638',
    '--color-status-alert': '#ee7000',
    '--color-status-done': '#64ba21',
    '--color-status-error': '#f31201',
    '--color-status-link': '#fcf6eb',
    '--color-currency-gold': '#fecc88',
    '--color-currency-credits': '#c5cccc',
    '--color-currency-bond': '#baccbf',
    '--color-currency-free-experience': '#ecca9d',
    '--color-currency-combat-experience': '#dce0e0',
}

#: What the restyle actually paints with, derived from the two above.
#:
#: `surface` is the sampled card colour. `raised` and `sunken` are one step
#: either side of it, which is how the client separates a header and a footer
#: strip from a body: by a step of two or three levels, not by a line.
SURFACE = (26, 26, 26)        # #1A1A1A, sampled
RAISED = (32, 32, 31)         # the title bar
SUNKEN = (21, 21, 21)         # the footer strip
PRIMARY = (237, 230, 217)     # --color-general-primary
SECONDARY = (178, 175, 171)   # --color-general-secondary
ACCENT = (238, 112, 0)        # --color-status-alert, the client's own orange

#: A window must stay readable over any hangar, so it is nearly opaque.
WINDOW_ALPHA = 250
#: Alphas of the two line weights, over the surface.
BORDER_ALPHA = 46             # the outer edge of a window
HAIRLINE_ALPHA = 28           # a separation inside it

#: Fonts, as gui/flash/fontconfig.xml declares them. The four aliases on the
#: left are what every Scaleform text field asks for; the names on the right
#: are resolved out of gui/flash/fonts_sd.swf. Replacing that library, and not
#: the config, is what would move the type (see the README).
SCALEFORM_FONTS = {
    '$TitleFont': 'ZurichCondBold',
    '$FieldFont': 'ZurichCond',
    '$TextFont': 'Tahoma',
    '$UniversCondC': 'UniversCondC',
}

#: The faces the client's modern views use, by TTF path in the same file.
#: Warhelios is its default family, and it covers Russian, Ukrainian,
#: Belarusian, Serbian, Polish, Czech and Turkish completely: measured on the
#: font, so the type can move without breaking a language.
MODERN_FONTS = ('Warhelios', 'PFDINMax Compressed', 'DINRoundPro', 'Jura', 'Pacifico')

#: Nine-slice grids, read from the DefineScalingGrid tags of the libraries.
#: A band that stretches must be uniform along that axis or it smears; a line
#: that must stay one pixel has to live in a fixed band.
GRIDS = {
    'Window_BG': {'image': (826, 390), 'left': 24, 'right': 799, 'top': 30, 'bottom': 347},
    'Window_BGForm': {'image': (803, 340), 'left': 13, 'right': 789, 'top': 9, 'bottom': 329},
}

#: The art each control is actually made of, from deps.py. Sizes are the
#: originals and a replacement must match them: the shape that fills with the
#: image has its own bounds, so a different size scales rather than redraws.
ART = {
    'windows.swf': {
        2: ('826x390', 'the frame and title bar, the olive one'),
        1: ('803x340', 'a darker frame variant'),
        9: ('803x340', 'Window_BGForm, the content ground'),
        13: ('41x24', 'minimize button, state'),
        15: ('41x24', 'minimize button, state'),
        18: ('18x18', 'title bar button glyph'),
        23: ('18x18', 'title bar button glyph'),
        26: ('18x18', 'title bar button glyph'),
        30: ('18x18', 'title bar button glyph'),
        33: ('18x18', 'title bar button glyph'),
        36: ('18x18', 'title bar button glyph'),
        40: ('21x21', 'resize grip'),
        45: ('21x21', 'resize grip'),
    },
    'guiControlsLoginBattle.swf': {
        142: ('20x20', 'the checkbox tick'),
        145: ('20x20', 'the empty checkbox frame'),
        148: ('20x20', 'the checkbox third state'),
    },
}


def hexed(rgb):
    return '#%02X%02X%02X' % rgb
