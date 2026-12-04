"""The one source of truth for the restyle: colours, type, geometry, structure.

Both the style guide (`styleguide.py`) and the image generators read this, so a
guide that says one thing while the build draws another is not possible.

NOTHING HERE IS CHOSEN. Every value is measured on the client's own modern
screens or read out of what it ships, and each one says where from. A restyle
whose job is to look native cannot invent its palette; the moment a value is
"what looked right", the result reads as a mod.

WHAT THE FIRST ATTEMPT GOT WRONG, kept here because the mistakes are the most
useful part of the file:

  It drew a FLAT ground. The client's is not flat. The same screen runs #1A1A1C
  at the bottom left, #22201D at the bottom centre, #1C1E1F at the top left and
  turns reddish, #2D1D1F, under the glow at the top right.

  It drew ONE border weight at one opacity. The client has three, and which one
  an element gets is what says whether it is resting, containing, or selected.

  It assumed flat colour everywhere. The modern controls are TEXTURES tinted by
  CSS: ui_kit/button/primary_button_background_pattern.png is a photograph of
  concrete in greyscale, ui_kit/card/noise_center.png is white noise carried in
  the alpha channel and used as a border-image at a quarter opacity.

  And it put an accent underline on the selected tab. The client does not: a
  selected thing gets a lighter fill and a brighter border, and the accent
  colour is kept for meaning, not for selection.
"""

# ---------------------------------------------------------------- the ground

#: Measured across three modern screens at 2560x1440 (equipment, missions,
#: ammunition), 2026-12-03. The ground is a vignette, not a colour: cool at the
#: top left, warm at the bottom, with a reddish glow under the top right.
GROUND = {
    'cool': (28, 30, 31),       # #1C1E1F, ammunition top left
    'neutral': (26, 26, 28),    # #1A1A1C, missions bottom left
    'warm': (34, 32, 29),       # #22201D, ammunition bottom centre
    'glow': (45, 29, 31),       # #2D1D1F, under the top-right light
}
#: What a window should sit between. A window is its own surface rather than
#: the screen, so it takes the quiet end of that range.
SURFACE_TOP = (28, 30, 31)      # #1C1E1F
SURFACE_BOTTOM = (34, 32, 29)   # #22201D

#: A panel over the ground, measured on the missions screen.
PANEL = (28, 28, 28)            # #1C1C1C, the left panel's own ground

#: What a control inside a window really sits on, and therefore what its blend
#: modes read as a backdrop. It is the window's own face: the client's
#: secondary_background texture, whose mean colour is #0C0F10. Confirmed on a
#: screenshot of the rebuilt window, where the title bar and the footer strip,
#: the two bands with nothing drawn over them, measure #0B0D0D and #0B0C0D.
BACKDROP = (12, 15, 16)

# --------------------------------------------------------------- the borders

#: THREE weights, and which one an element gets is the whole grammar.
#: Measured on the equipment screen: a card at rest, the rectangle that
#: contains the tab strip, and the selected card and tab.
BORDER_REST = (31, 33, 34)      # #1F2122 over #1C1D1E: two or three levels, felt not seen
BORDER_CONTAINER = (84, 84, 85)  # #545455: a mid grey, clearly a frame
BORDER_SELECTED = (149, 149, 149)  # #959595 on a card
BORDER_SELECTED_TAB = (181, 178, 175)  # #B5B2AF, the brightest edge in the interface
#: The line that separates a header from what it heads, measured OPAQUE along
#: a modern card's top edge. It is what VECTORS writes into the group boxes,
#: where a DefineShape2 has nowhere to put an alpha, and what the tab strip's
#: own baseline is retinted to.
#:
#: It is NOT the same value as POPOVER_DIVIDER further down, and for two
#: builds it had the same NAME: the second assignment won, the opaque one was
#: dead, and styleguide.py raised a TypeError trying to format a pair of a
#: pair as a colour. Two measurements of one idea need two names.
HAIRLINE = (63, 64, 65)         # #3F4041, measured along a card's top edge

# ------------------------------------------------------------------ the text

#: Measured off the tab strip, and they land on the shipped tokens exactly.
TEXT_ACTIVE = (222, 216, 205)   # #DED8CD, and --color-general-primary is #ede6d9
TEXT_QUIET = (179, 175, 167)    # #B3AFA7, and --color-general-secondary is #b2afab

#: Design tokens the client ships, read out of the 532 stylesheets in
#: res/packages/gui-part*.pkg.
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

PRIMARY = (237, 230, 217)       # --color-general-primary
SECONDARY = (178, 175, 171)     # --color-general-secondary
ACCENT = (238, 112, 0)          # --color-status-alert
#: The accent is for MEANING, never for selection. The client marks a selected
#: tab with a brighter border, and keeps orange for alerts and green for gains.
ACCENT_IS_FOR = 'alerts and status, not selection'

# -------------------------------------------------------------- the textures

#: Greyscale, tinted by CSS, in gui/maps/icons/ui_kit/**. Extracted to
#: reference/ui_kit/ so a redraw can use the client's own grain rather than
#: inventing one. The alpha column is what the texture carries, not what it is
#: drawn at: the card noise is applied as a border-image at a quarter opacity.
TEXTURES = {
    'button/primary_button_background_pattern.png': ('554x258', 'concrete, opaque grey'),
    'button/secondary_button_background_pattern.png': ('620x280', 'dark, alpha 79'),
    'card/noise_center.png': ('297x166', 'white noise in the alpha, 102..208'),
    'card/noise_inner.png': ('102x57', 'the same, fainter'),
    'patterns/default_background_pattern.png': ('1540x716', 'the large ground pattern'),
    'patterns/concrete_texture.png': ('310x140', 'opaque grey concrete'),
    'patterns/default_border_pattern.png': ('', 'the border pattern'),
    'checkbox/primary_checkbox_border.png': ('', "the checkbox's own frame"),
    'horizontal_tabs/border_inner.png': ('', 'the tab strip frame'),
    'scroll/border.png': ('', 'the scrollbar frame'),
    'close_button/icon_medium.png': ('', 'the modern cross'),
}

# ------------------------------------------------------------- the structure

#: Rules read out of the shipped stylesheets and the ui_kit bitmaps. Three of
#: them correct what a first look at the screens suggested, and those are
#: marked, because a wrong rule held confidently is what produced two frames
#: that did not read as the client.
STRUCTURE = (
    'NOTHING is an opaque fill. The dark surface is a grain bitmap at about '
    '31% alpha over the live hangar, and a card sits at rgba(255,255,255,0) '
    'until it is selected. An opaque rectangle kills the scene behind, which '
    'is the first reason a copy reads as a mod.',
    'NO border is a line. Every one is a border-image whose bitmap varies in '
    'colour AND alpha pixel by pixel. A 1px stroke can only average that into '
    'a dead even edge.',
    'The corners are deliberately BROKEN. default_border_pattern.png has all '
    'four corner pixels at alpha 0 and its edge midpoints at 184..198. The '
    'frame fades at the angles. A closed rectangle is the opposite.',
    'CORRECTED: there IS a radius, 2rem on a button, not sharp corners.',
    'CORRECTED: the primary button is LIGHT with dark #353638 text on a '
    'radial gradient #d9d2c5 to #afb1a4. Dark plates with pale text read as '
    'the OLD client.',
    'CORRECTED: the interface is NOT uppercase. Seven uses of text-transform '
    'in the whole tree.',
    'A state change is a blend, never a colour swap: hover is #fff at 40% in '
    'mix-blend-mode overlay plus the texture going 0.48 to 0.70, and the '
    'border-image opacity going 0.8 to 1. Transitions are 0.1s ease-out.',
    '1rem is exactly 1 pixel, so every number in the CSS is already usable.',
)

#: The type, measured. The modern face is PF DIN Max Compressed, which the
#: Scaleform side cannot ask for; what it CAN ask for maps one to one, because
#: gui/unbound/styles/text_styles.unbound and gui/html_templates.xml define the
#: same styles in the four aliases.
TYPE = {
    'family': 'PFDINMax (Compressed cuts only)',
    'letter_spacing': '0.02em',
    'base_size': '14rem, and 1rem is 1px',
    'weight 400': '$FieldFont',
    'weight 600 or 700': '$TitleFont',
    'label': '#8C8C7E 14/400/1.3, the same as MainTextStyle',
    'value': '#E9E2BF, the same as StatsTextStyle',
    'section heading': '#E9E2BF 15/700/1.15, the same as MiddleTitleTextStyle',
    'dialog title': '#F2F2F7 36/700, the same as GrandTitleTextStyle',
}

#: Button geometry, read off the kit.
BUTTON = {
    'radius': '2rem',
    'heights': '24 / 32 / 40 / 48rem',
    'padding': '0 8 / 0 16 / 0 24 / 0 40rem',
    'font sizes': '18 / 20 / 24 / 28rem',
    'primary face': 'radial-gradient(51% 50% at 50% 50%, #d9d2c5, #afb1a4)',
    'primary text': '#353638 with text-shadow 0 1rem 0 rgba(255,255,255,.7)',
    'primary texture': 'ui_kit/common/primary_background.png at opacity .48',
    'border': 'border-image primary_button_border_pattern 2/2rem repeat',
    'halo': 'box-shadow 0 0 0 1rem rgba(13,14,16,.4)',
    'states': 'border-image opacity: rest .8, hover 1, active .9, disabled .5',
}

#: The recipe for each control, transcribed from the stylesheets the client
#: ships in res/packages/gui-part*.pkg. The selector is kept with every line so
#: any of them can be checked against the client rather than against this file,
#: which is the only thing that stops a transcription from quietly becoming a
#: preference.
COMPONENTS = {
    'tab': ('.Tab_*, .HorizontalTabs_*', (
        'border: 1rem solid rgba(40,40,40,.6), every side inset by 1rem',
        'background: #000 at .2; hover #6c6b6a at .2; '
        'selected --color-general-secondary at .3',
        'pattern: default_background_pattern, 100% auto, opacity .15, screen',
        'border-image: horizontal_tabs/border_inner 1/1rem repeat, opacity .3, '
        'and .99 when selected',
        'border-image-width 1rem 1rem 1rem 0 on every tab but the first',
        'content opacity .7, and .9 when hovered or selected',
    )),
    'button, secondary': ('.Button_base__theme-secondary', (
        'background::after: common/secondary_background, background-size cover',
        'background-color: none at rest; rgba(237,230,217,.32) on hover',
        'overlay: #000 at .24, blend overlay, while pressed',
        'border-image: common/secondary_border_pattern 4/4rem round, '
        'opacity .9 rest, 1 hover, .6 disabled',
        'box-shadow: 0 0 0 1rem rgba(13,14,16,.4), inset 0 0 0 1rem rgba(13,14,16,.32)',
        'colour rgba(--color-general-primary,.9), text-shadow 0 1rem 0 rgba(13,14,16,.4)',
    )),
    'button, primary': ('.Button_base__theme-primary', (
        'background: radial-gradient(51% 50% at 50% 50%, #d9d2c5, #afb1a4)',
        'background::after: common/primary_background, opacity .48, and .7 on hover',
        'colour #353638, text-shadow 0 1rem 0 rgba(255,255,255,.7)',
        'radius 2rem; heights 24 / 32 / 40 / 48rem',
    )),
    'checkbox': ('.Checkbox_*', (
        'background: checkbox/background, repeat, 100% auto',
        'border-image: checkbox/primary_checkbox_border 4/4rem repeat, '
        'opacity .9, and 1 on hover or when checked',
        'box-shadow: inset 0 0 0 1rem rgba(13,14,16,.24)',
        'check: checkbox/icon_check, 24rem on a 20rem box',
    )),
    'scrollbar': ('.Thumb_*, .VerticalBar_*', (
        'thumb background: scroll/vertical_texture, 100% auto repeat-y, opacity .6',
        'thumb innerBorder: #000 at .2, inset by 1rem',
        'thumb border-image: scroll/border 4/4rem round',
        'thumb grip: scroll/vertical_grip, 5x9rem, centred',
        'rail: patterns/dark_noise, 1rem wide, opacity .5',
        'arrow: scroll/vertical_arrow, 11x8rem, opacity .2 and 1 on hover',
    )),
    'slider thumb': ('.Thumb_base__medium', (
        'the primary button, light, with box-shadow 0 2rem 8rem rgba(13,14,16,.4)',
        'grip 4x16rem, ::before and ::after each 1rem wide, #353638, '
        'box-shadow 0 1rem 0 0 rgba(255,255,255,.7)',
    )),
    'divider': ('.Popover_divider', (
        'rgba(217,217,217,.08), one pixel',
    )),
}

#: Fonts, as gui/flash/fontconfig.xml declares them. The four aliases are what
#: every Scaleform text field asks for; the names resolve inside
#: gui/flash/fonts_sd.swf. Replacing that library, and not the config, is what
#: would move the type: the config also lists the modern families.
SCALEFORM_FONTS = {
    '$TitleFont': 'ZurichCondBold',
    '$FieldFont': 'ZurichCond',
    '$TextFont': 'Tahoma',
    '$UniversCondC': 'UniversCondC',
}
MODERN_FONTS = ('Warhelios', 'PFDINMax Compressed', 'DINRoundPro', 'Jura', 'Pacifico')

#: Nine-slice grids, from the DefineScalingGrid tags of the libraries. A band
#: that stretches must be uniform along that axis or it smears; a line that has
#: to stay one pixel belongs in a fixed band.
GRIDS = {
    'Window_BG': {'image': (826, 390), 'left': 24, 'right': 799, 'top': 30, 'bottom': 347},
    'Window_BGForm': {'image': (803, 340), 'left': 13, 'right': 789, 'top': 9, 'bottom': 329},
}

# ------------------------------------------------------------ the two alphas

#: How much of the scene survives behind a window. TWO numbers, and the order
#: they matter in is the opposite of what it looks like.
#:
#: The game does NOT dim the hangar behind a window: it COVERS it. Measured
#: behind the open settings window, every pixel of the scene reads #060605,
#: flat, everywhere -- and 180/255 of black over a #151A1E hangar is exactly
#: #060605. That curtain is `PopUpModal` in gui/flash/windows.swf, one shape
#: with one fill, and it is ours to change.
#:
#: So lowering the window's own face alone does nothing visible: what shows
#: through is the curtain, not the scene. The curtain has to lift first.
#:
#: Both values are judgements rather than measurements, which is why they live
#: together here and nowhere else. They were chosen off a six-cell comparison
#: rendered on a real hangar screenshot with the real window's content keyed
#: back on top, which is what preview_glass.py builds.
#:
#: The client itself ranges this far: the clan bulletin window draws no
#: curtain at all and the hangar behind it reads #949B9E.
#:
#: WHY THE FACE IS NOT LOWER, measured in the running client. The settings
#: window opens ON TOP OF the ESC menu, so what a transparent face reveals is
#: not the hangar, it is the words MENU, Disconnect from Server, Combat
#: Intelligence, Training Center, Exit Game and Back to Game, legibly, right
#: through the settings, overlapping the option labels they sit on. The scene
#: around the window is unaffected either way, because the curtain is what
#: governs that and the face does not.
#:
#: WHAT ACTUALLY SOLVED IT WAS NOT THIS NUMBER. A face opaque enough to hide
#: the menu is a face too opaque to show the hangar, which is the thing the
#: transparency was for. src/unicum/restyle/blur.py softens the menu instead,
#: with the client's own Flash pass, and that is what lets the face stay this
#: low. Watched on screen on 2026-12-04: with that pass off, every one of
#: those words reads through; with it on at radius 9, none of them does.
#:
#: An earlier draft of this comment compared a face at .55 against .78 and
#: said two curtains at 96 left the menu lit at 62%. None of those four
#: numbers ships, and the 62% did not follow from its own sentence: 62% is
#: ONE curtain at 96. What ships is 40 and 110, which pass
#: (1 - 40/255) * (1 - 110/255) = 48%.
CURTAIN_ALPHA = 40          # PopUpModal, down from the client's 180
MENU_CURTAIN_ALPHA = 110    # LobbyMenuUI, down from the client's 229
FACE_ALPHA = 0.20           # how much of the window's grain is opaque

#: BOTH OF THOSE MOVED AGAIN once there was a blur behind the window, and the
#: numbers above are the second set rather than the first.
#:
#: The curtain and an opaque face were doing one job between them: making a
#: window readable over a busy hangar. A blur does that job properly, and the
#: modern client proves it by having no curtain at all behind a popover. Its
#: own frosted surface, measured in gui/gameface/.../mono/lootbox/chunks/
#: home.css, is three declarations:
#:
#:     backdrop-filter: blur(20px)
#:     background-color: rgba(19, 19, 19, .4)
#:     a noise image at opacity .09
#:
#: Forty percent, where ours was eighty five. The grain's own alpha averages
#: 79 of 255, so FACE_ALPHA .20 gives 79 + 176*.20 = 114, which is 45%: as
#: close to the client's own as this composition reaches.
#:
#: The same stylesheet also ships the fallback for a player whose graphics
#: are not set high enough for a backdrop-filter, and it is `rgba(34,34,34,
#: .9)`, ninety percent. That is the honest reading of what the face is for:
#: with a blur it is a tint, without one it is a wall.
#:
#: SO THIS NUMBER IS NOT SELF-CONTAINED, and that is worth saying where it is
#: chosen rather than only in the readme. .20 is the tint half of that pair,
#: and it is only right while something is blurring behind it. The blur is
#: src/unicum/restyle/blur.py, which is code and not art, lives outside this
#: tooling, and can fail on a machine this file will never see. If it is off,
#: the honest value here is the client's own fallback and not this one.
#: The curtain's fill as it ships, so the recolour rule can name what it
#: replaces rather than assume it.
CURTAIN_WAS = 180

#: AND THERE ARE TWO CURTAINS, which is only obvious once the first one has
#: been lifted and the hangar stays dark anyway.
#:
#: PopUpModal is the one a window lays over the scene. The ESC menu lays its
#: OWN, and it is not the same symbol and not the same colour: LobbyMenuUI
#: char 7 is `#171611` at alpha 229, a near-black panel at ninety percent
#: covering the whole screen. Measured through it, the hangar falls from
#: #526370 to #1B1C19 before any window has opened.
#:
#: That matters here because the settings window is reached THROUGH the ESC
#: menu. Lifting PopUpModal alone buys nothing on the one screen the restyle
#: was built for: the garage behind was already gone.
#:
#: The colour is warm, which is the old palette again at a brightness the
#: audit's floor does not reach, so it is neutralised in the same edit.
MENU_CURTAIN_WAS = 229
MENU_CURTAIN_COLOUR = '171611'

#: .Popover_divider, the only line the modern kit draws between a header and
#: what it heads. It is nearly nothing on purpose: the separation is supposed
#: to come from the space around it, and where there is no space to give -- a
#: Scaleform title bar is thirty rows and the title fills eighteen of them --
#: a faint line is the only honest thing to draw. The frame's own material is
#: alpha 190 and lands two pixels under the descenders of the word Settings,
#: which reads as a rule struck through the title rather than under it.
POPOVER_DIVIDER = ((217, 217, 217), 0.08)

#: The art each control is made of, from deps.py. A replacement must match the
#: original size: the shape that fills with it has its own bounds, so a
#: different size scales rather than redraws.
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


def resolved(rgba, under=BACKDROP):
    """What an (rgb, alpha) pair actually comes out as over a given ground.

    So a value transcribed from CSS as rgba() can be shown beside one measured
    off a screenshot without either being quietly misreported: .08 of #D9D9D9
    over the window's own face is #1C1C1C, which is nothing like #D9D9D9 and
    nothing like the opaque HAIRLINE either.
    """
    rgb, alpha = rgba
    return tuple(int(round(rgb[i] * alpha + under[i] * (1 - alpha)))
                 for i in range(3))
