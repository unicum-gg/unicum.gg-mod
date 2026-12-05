# Restyling the client's Scaleform chrome

The old screens of the client are Scaleform and they are olive: a brushed khaki
that dates the whole interface the moment one of them opens over a modern
screen. What is here redraws them in the modern client's own material, without
touching a line of game code.

It sits under `dev/` because it is build tooling, the way `tools/build_as3.py`
is. What it produces is the `restyle` mod of the pack, declared in
`tools/mods.py` beside every other.

    python dev/redesign/build.py

extracts the libraries from the INSTALLED client, draws every replacement and
rebuilds the five SWFs into `build/restyle/`, which is what that mod's
archive is assembled from. Extracting every run is the point: the output is
always built against the version being played, so a game update cannot leave
it rebuilding stale art.

    python dev/redesign/build.py --install

does the same and then copies them into `res_mods`, which is the shortcut past
the packaging for looking at a change. Either way the client indexes at
startup, so it needs a restart.

## Why it works at all

A Scaleform screen does not contain its controls. `gui/flash/settingsWindow.swf`
places 33 distinct classes 409 times and **defines none of them**: the art lives
in shared library SWFs, and a screen asks for a symbol by name. So one
replaced library restyles every screen that uses it, and a control Wargaming
adds later is one more instance of a symbol we already redrew.

Five libraries are rebuilt:

| symbols | file |
|---|---|
| `CheckBox`, `ButtonNormal`, `ButtonBlack`, `ScrollBar`, `SimpleScrollBar` | `gui/flash/guiControlsLoginBattle.swf` |
| `TabButtonUI`, `SmallTabButton`, `ContentTabRendererUI`, `ContentTabBar`, `FieldSet`, `Slider`, `RangeSliderUI`, `DropdownMenuUI`, `SearchInputUI`, `LobbyMenuButton`, `NumericStepper`, `ArrowButtonUI` | `gui/flash/guiControlsLobbyBattle.swf` |
| `WindowUI`, `Window_BG`, `Window_BGForm`, `CloseButton`, `MinimizeButton`, `ResizeButton`, `PopUpModal` | `gui/flash/windows.swf` |
| `ContextMenu`, `ContextMenuItem` | `gui/flash/guiControlsLobbyBattleDynamic.swf` |
| `LobbyMenuUI`, the ESC menu's own curtain | `gui/flash/LobbyMenu.swf` |

**Five is not the whole surface, and this is the honest version of a claim an
earlier draft of this file got wrong twice.** The client declares fifteen
shared libraries by `ImportAssets2`. What is left and not started:
`ub_components.swf`, `guiControlsLobby.swf`, `guiControlsLoginBattleDynamic.swf`
(the tooltip background, preloaded in both lobby and battle) and
`popovers.swf`.

The claim this file carried until 2026-12-04 was that
`guiControlsLobbyBattleDynamic.swf` was *not* rebuilt and every right-click
menu was still the old palette. It is rebuilt, by `draw_menu.py`, and has been
for two builds. A README that overstates what is left to do is the same
failure as one that overstates what is done: both send the next session to the
wrong place.

That a replaced library is read at all was proven on 2026-12-02 by painting
`guiControlsLoginBattle.swf` magenta and watching the buttons change, while the
server dropdown beside them, which comes from the other library, stayed
untouched. Precedence holds, and it holds per file.

`windows.swf` is the one to start with: it is the smallest of the five and the
widest reaching. Fourteen old Scaleform screens reference `Window_BGForm`, and
so do the client's own modern windows -- `gui/unbound/views/common/standard_window/standard_window.unbound`
instantiates `Window_BG`, `Window_BGForm`, `CloseButton` and `MinimizeButton`
as Flash movie clips. There is no separate modern chrome to copy. The modern
chrome **is** this one.

## The five rules the drawing obeys

Four are read out of the stylesheets the client ships in
`res/packages/gui-part*.pkg`, and each one overturned an earlier attempt. The
fifth, **no grain**, is the one place this restyle deliberately departs from
what the client does, and it says why.

**Nothing is an opaque fill.** The dark surface of a modern panel is
`ui_kit/common/secondary_background.png`, a 620x280 grain bitmap whose own
alpha averages 31%, composited over the live hangar. A card sits at
`rgba(255,255,255,0)` until it is selected. Painting an opaque rectangle kills
the scene behind, and that is the first reason a copy reads as a mod.

**No border is a line.** Every one is a `border-image` whose bitmap varies in
colour *and* alpha pixel by pixel, and the corners are deliberately broken:
measured on `default_border_pattern.png`, all four corner pixels are at alpha 0
while the edge midpoints are at 184..198. A one-pixel stroke can only average
that into a dead even edge.

**No grain.** This one is NOT read out of the client's stylesheets, it
overrules them. The surface textures are dust, specks and hairline scratches:
`secondary_background.png` runs from alpha 0 to 82, so every mark is a hole.
That is invisible in the client, because behind every surface it uses sits the
hangar, sharp and far louder than a scratch. Put a blurred backdrop behind a
window instead and the field goes smooth, every speck becomes the most
structured thing in it, and the window reads as dirty glass. Reported on
2026-12-04 as stains and confirmed by matching the marks on screen against the
texture's own alpha, scratch for scratch.

So `kit.uniform` replaces a texture that is grain and nothing else with its own
average, and `kit.degrain` keeps the gradient and takes only the high
frequencies off one that has both. The alpha does not change, so the rule above
still holds: the scene comes through exactly as much as it did.

The line to not cross is between grain and SHAPE. A 32x32 border pattern varies
enormously pixel to pixel because it is an edge, and a gradient across a 1540px
plate is a decision. The test is a large surface plus a high spread in what a
3px blur removes, measured on alpha and on luma:

| texture | gradient | grain | |
|---|---|---|---|
| `common__secondary_background` | none | 3.90 a | `uniform` |
| `patterns__dark_noise` | none | 3.34 a | `uniform` |
| `checkbox__background` | none | 3.48 a | `uniform` |
| `patterns__default_background_pattern` | 15.29 L | 10.15 L | `degrain` |
| `common__primary_background` | 13.05 L | 8.62 L | `degrain` |
| `scroll__vertical_texture` | 5.40 L | 3.17 L | `degrain` |
| `popover__background` | none | 0.74 a | already clean |

**A state change is a blend or an opacity, never a new colour.** A button on
hover is the same plate with `rgba(237,230,217,.32)` over it and its border
going from opacity .9 to 1. A selected tab is the same tab with a lighter plate
and its border at .99 instead of .3. Nothing in the kit swaps one drawing for a
differently coloured drawing, which is precisely what the olive art does.

**The accent is for meaning.** The client marks a selected tab with a brighter
border, never with orange. `--color-status-alert` is kept for alerts, and the
orange glow under a tab that has something new in it was left exactly as it is.

**The empty border of a bitmap is spacing, not slack.** The quest tab is
243x39 in the file and the tab is 243x25 in the middle of it; the dropdown is
134x28 with a pixel of air on three sides; the scrollbar's rail is one lit
column in a thirteen-pixel bitmap. Fill a bitmap edge to edge and the control
gains ink nobody asked for, every neighbour closes up, and nothing here
notices: the size is right, the colours are right, the audit is clean, and the
screen is cramped. `padding.py` measures that border off the library the build
has just extracted, and the generators draw inside it.

The one margin that is **chosen** rather than measured is the checkbox. The
client's own box is 18x18 in a 20x20 file, so one empty column was all that
ever separated it from its label, and the label's position belongs to the
screen's layout. The box is drawn 16x16 against the left of the file, which
spends four columns on the gap: five pixels of air for four pixels of box.

And one measurement that makes the whole transposition possible: **1rem is one
pixel**. Every number in the modern CSS is directly usable in the old world.

## What `kit.py` is

The modern controls are all the same few layers in the same order, so the
layers are a module rather than a habit: `tiled`, `repeat_y`, `cover`,
`border_image` with `round` repetition, `solid`, `stroke`, `radial_gradient`,
`opacity`, and `over` implementing the compositing spec's blend formula.

`flatten` is the one that is not obvious, and it is why three earlier attempts
came out wrong. A CSS blend mode reads the backdrop. Baked into a Scaleform
bitmap there is no backdrop, so `screen` against nothing returns the pattern's
own light grey and a tab meant to be a whisper comes out a smear. So the stack
is drawn twice -- once over transparency for the coverage, once over the
backdrop the control will really sit on for the colour -- and then

    seen = a * colour + (1 - a) * backdrop

is solved for the colour. The backdrop is `tokens.BACKDROP`, which is what the
window's own face resolves to, measured and not chosen.

## What gets redrawn

Every character id below was read out of the sprites' own frame labels by
`frames.py`, never assumed. The first build of the tab strip redrew
`ContentTabRenderer`, which is the tab of the quest screens; the tabs behind
the word *Settings* are `TabButtonUI`, and they stayed olive until the labels
were read.

| file | symbols | chars |
|---|---|---|
| `draw_window.py` | `Window_BG`, `Window_BGForm` | 2, 1, 9 |
| `draw_tabs.py` | `ContentTabRendererUI` | 677 683 688 693 / 698 702 707 712 / 717 721 726 731 |
| | `TabButtonUI`, `SmallTabButton` | 50 53 60, 76 79 86 |
| | `ContentTabBar`, the strip's own baseline | 737 |
| `draw_buttons.py` | `ButtonNormal`, `ButtonBlack` | 161 184, 191 194 197 |
| `draw_controls.py` | `CheckBox`, `ScrollBar` | 142 145 148, 64 69 73 77 |
| `draw_lobby.py` | `DropdownMenuUI`, `Slider` | 504 507 513, 142 145 152 |
| `recolour.py` | `FieldSet`, `FieldSet_Line`, `FieldSetBg` | the four sides of a group box, three symbols |
| | `PopUpModal`, `LobbyMenuUI` | the two curtains: a window's, and the ESC menu's own |
| `draw_menu.py` | `ContextMenu`, `ContextMenuItem` | 85, 62 65 69, 75 and 5, 10 |

## Transparency: the knob is not where it looks

A window that lets the scene through was asked for twice, and the first
attempt to give it changed the wrong number.

**The game does not dim the hangar behind a window. It covers it.** Measured
behind the open settings window, every pixel of the scene reads `#060605` --
flat, everywhere, regardless of what the hangar was. And 180/255 of black
over a `#151A1E` hangar is exactly `#060605`. That is `PopUpModal` in
`windows.swf`: one shape, one fill, `#000000` at alpha 180. It is ours.

So lowering the window's own face does nothing visible on its own, because
what shows through is the curtain, not the scene. The curtain has to lift
first. Both numbers therefore live together in `tokens.py`, as
`CURTAIN_ALPHA` and `FACE_ALPHA`, and `preview_glass.py` renders them as a
six-cell grid over a real hangar screenshot with the real window's content
keyed back on top, so a choice is made by looking rather than by guessing.

And a second measurement decided the face. **The settings window opens on top
of the ESC menu**, so a transparent face reveals not the hangar but the words
*MENU*, *Combat Intelligence*, *Exit Game*, legibly, through the settings.
Two curtains stack between them, and lifting only one of them buys nothing:
`PopUpModal` is the window's, `LobbyMenuUI` is the menu's own, and the second
was invisible until the first came down.

What ships, and the arithmetic that goes with it: `CURTAIN_ALPHA` 40,
`MENU_CURTAIN_ALPHA` 110, `FACE_ALPHA` .20. Two curtains at those values pass
`(1 - 40/255) * (1 - 110/255)` = **48%** of the hangar, and the face's own
grain carries alpha 79, so .20 makes it `79 + 176 * .20` = 114, which is
**45% opaque**.

An earlier draft of this paragraph said the menu behind was *lit at 62%* and
compared a face at .55 against .78. None of those three numbers ships, and the
62% did not even follow from the sentence it was in: 62% is ONE curtain at 96,
which was a draft pair; two at 96 pass 39%. Arithmetic written beside a
measurement gets believed, so getting it wrong is worse than leaving it out.

Lowering the curtain changes **every** modal in the game, which is the intent
and is worth knowing before it ships.

### And the face assumes a blur that is code, not art

This is the one place where the drawing depends on something outside
`dev/redesign` entirely, and it was not written down anywhere until
2026-12-04.

`FACE_ALPHA` .20 is justified in `tokens.py` by the client's own frosted
surface -- `backdrop-filter: blur(20px)` under `rgba(19,19,19,.4)` -- and that
surface is 40% opaque *because something blurs behind it*. The same stylesheet
ships the fallback for a player whose graphics cannot do a backdrop-filter,
and it is `rgba(34,34,34,.9)`: **ninety** percent. With a blur the face is a
tint; without one it is supposed to be a wall.

The blur is `src/unicum/restyle/blur.py`, the only code this mod ships, and it
asks the engine to soften the scene inside the window's own box. So if that
file is ever refuted, disabled, or simply fails on a machine, the restyle is
left drawing a 45%-opaque face over a perfectly sharp hangar -- which is the
thing the first of the four rules above calls the first reason a copy reads as
a mod. The two numbers are one decision and they are kept in two files; this
paragraph is the link.

## A bounding box is not a size

Three reports over two days said the slider handle was enormous, and each fix
missed, which is worth writing down because the measurements all looked sound.

`padding.measure` finds the border the client's art leaves EMPTY, by taking
the box that holds every pixel above alpha 8. That is the right question for
a tab, whose bitmap really is transparent around the plate. It is the wrong
question for anything the client gives a drop shadow, and the slider handle is
the clearest case in the library:

    char 152   20x28 in the file
               a 7x14 opaque block at x 5..11, y 5..18
               a shadow filling every remaining pixel, out to all four edges

So the margin came back `(0, 0, 0, 0)`, the replacement filled 20 by 28, and
on screen a handle that should cover a fifth of its bitmap covered all of it.
Ink -- the mean alpha over the whole bitmap -- puts a number on it: 0.26 for
the client, 1.00 for ours.

Two things had to change, and only one of them is the drawing.

`padding.dense` already measured the right box and `padding.describe` already
printed it, every build, as `(0, 0, 0, 0), dense only to (5, 5, 7, 8)`. The
line was there and nobody read it. A measurement that only lands in a log is
not a check, so `audit_size.py` now weighs ink as well as bounding the box,
ranks by whichever is worse, and would have failed this handle at `x3.9` on
the first build. The box catches a drawing that grew; the ink catches one that
got heavier; neither subsumes the other.

The middle miss is its own lesson. The handle was first scaled down inside
`settingsWindow.swf`, which has its own copy of the slider art, because the
step sliders use that copy and the one that was reported does not. Shrinking
it changed handles nobody had complained about and left the reported one
exactly as it was. **The same control can be defined in more than one
library**, and the leverage this directory is built on -- redraw the shared
library, reach every screen -- stops at a screen that carries its own copy.
`census.py` answers which, in one command, and asking it costs less than a
build.

The filled part of the groove, `char 145`, was the same mistake at another
size: the client draws one bright row with a glow either side inside a 163x5
bitmap, because the groove it fills is three rows tall, and ours filled all
five. It is three rows now, which is the largest it can be without spilling
over the groove's own edges.

## An average is not a colour

The radio button was never redrawn at all, and the player found it before the
tool did. That is the same shape of failure as the one above, from the other
side: there the measurement was of SIZE and the art hid behind a shadow, here
the measurement is of COLOUR and the art hides behind its own background.

`audit.py` tests a bitmap's mean. The radio's ring is a khaki hairline drawn
round a near-black disc:

    char 232   20x20, 180 lit pixels, 34 of them khaki -- #565645, #6E6E59
               flat mean #10100C, sixteen points of red
               FLOOR is 40, so the hue test never even runs

The selected dot is worse, because `#CFD6A3` is as khaki as a pixel gets and
twelve of them among four hundred transparent ones average to `#211D15`.

The safety net was already there and already fenced off. `bitmap_brightest`
judges the brightest tenth instead of the mean, and it would have flagged all
three -- but it runs only on strips, because a fixed share of every bitmap
ALWAYS answers, and unfenced it nearly doubles the report with gold coins and
cream medals. The fence was right; the net was simply in the wrong place.

So there is a fourth test, and it is the colour version of the ink above: the
SHARE of a bitmap's lit pixels that are khaki one by one. A dark background
cannot dilute it, because the dark pixels are not counted, only divided by,
and unlike the brightest tenth it answers only when khaki is really there.
The threshold is .15, which is measured and not picked: the radio's three
states sit at .19, .23 and .18, so .20 loses two of them. It costs five extra
symbols on `guiControlsLobbyBattle`, and four of those are art already on
`build.py`'s replacement list -- the test finding what was known to be khaki
is the calibration.

Two things were done differently this time, both of them because of the
slider:

**The duplicate check came first.** All 468 bitmaps of the six libraries were
fingerprinted before anything was drawn. Chars 232, 235 and 242 each occur
exactly once, in `guiControlsLobbyBattle` alone, and `settingsWindow` holds no
radio art and no vector stand-in for one -- it copied the slider, not this.
So one redraw reaches every screen, which is the thing that was assumed last
time and turned out to be false.

**The state table was read off the display list, not the frame labels.** A
label says what ARRIVES on a state; it does not say what stays. Read depth by
depth, char 232 is placed on `up` and is still there on all ten states, and
char 235 is added from `over` onwards and stays through `selected_up`. So the
hover ring is worn permanently by every chosen radio, and anything opaque in
it would have made a selected radio darker than an unselected one.

## What stays olive, on purpose

`audit.py`, run on the five rebuilt libraries on 2026-12-04, reports zero
olive in `windows.swf` and `LobbyMenu.swf`, and in the other three only
symbols whose colour carries meaning: the gold toggle indicator, the green
and lime button variants, the currency and experience icons, the green
pagination badges, the progress dashes. Those are status, not chrome, and the
rule the whole restyle follows is that the accent belongs to meaning.

Every one of those is also ICON-SIZED -- 12x3, 16x16, 21x21, 24x24, 25x22,
36x28, 48x48, 110x41, 157x22, 157x31 -- which is the check that matters more
than the colour, and the one that was skipped for three builds. Nothing left
in the five is a strip.

One accent is kept for a different reason, and it is worth being explicit
about because it bends the rule. `ContentTabBar` marks the selected tab with
an orange glow, which by the kit's grammar should go: a selected thing gets a
lighter plate and a brighter border, which the restyle now gives it. But the
label on that tab is drawn gold by the screen, not by this library, and a
library replacement cannot reach it. Removing only the glow would leave a
gold word with nothing around it, which is a worse-looking half-change than
leaving both. It stays until the screen's own text styles can move with it.

The filled part of a slider's track does NOT get that exemption. It was a
bright orange core with a red falloff, and all of that shape lives in the
alpha channel, so it keeps its alpha exactly and takes the quiet text colour:
marking a value is not an alert.

And one piece was olive by OVERSIGHT rather than on purpose, which is worth
writing down because the audit had been reporting it all along.
`ContentTabBar` char 737 is the rule the whole tab strip sits on: 936x3,
`#39362D` at full alpha across the middle, fading to nothing at both ends,
with a black halo above and below. The audit flagged it as olive in every
build. Its output was read as "icons only" from the colours alone, and nobody
checked the sizes -- 936x3 is a *strip* by the audit's own test, and a long
thin bitmap is always chrome and never an icon. It is retinted to the opaque
`HAIRLINE`, `#3F4041`, with its ramp and its halo kept exactly: black has no
luminance, so a retint leaves it black.

The lesson is about reading the report, not about the report. An audit that
names the character id, the size and the colour has already said everything
needed; skimming the colours is what let this sit through three builds.

Two heraldic crests in `windows.swf`, chars 13 and 15, stay gold and red. They
are a window's title icon, ornament rather than chrome, and the modern kit has
nothing to put in their place. Stripping their colour would be vandalism, not
a restyle.

## The style guide

`styleguide.html`, generated by `styleguide.py` from `tokens.py`. Open it in a
browser. It shows every value with where it came from.

It is generated, and `tokens.py` is what the image generators read too, so a
guide that disagrees with the build is not possible. Editing the HTML by hand
would be overwritten, and would be the worst of both: a guide that is believed
and wrong.

    python dev/redesign/styleguide.py

## The tools

- `swftool.py` reads a SWF: tags, shapes, fill colours, and writes it back
  uncompressed.
- `styles.py` gives the byte offset of every colour a shape carries, gradients
  and line styles included. The magenta probe's parser gave up at the first
  gradient, which is most of the raised elements.
- `symbols.py` lists what a library exports, which is the only name a screen
  can ask for.
- `deps.py` and `census.py` walk one symbol down to the drawings it is made of.
  Three traps they had to learn: `DefineScalingGrid` also opens with a
  character id and will overwrite the real definition if taken for one; in a
  `PlaceObject2` the character id is at offset 3, not 2, because the depth sits
  between the flags and the id; and a shape **filled** with a bitmap names that
  bitmap in its fill style and never places it, so walking only `PlaceObject`
  reports a twelve-bitmap control as having none.
- `frames.py` reads the frame labels, which is what turns a pile of bitmaps
  into a state table: `up`, `over`, `down`, `selected_up`, `first_`, `last_`.
- `grids.py` lists the nine-slice grids. A band that stretches must be uniform
  along that axis or it smears; a line that has to stay one pixel belongs in a
  fixed band.
- `dumpart.py` extracts a symbol's bitmaps as PNGs, un-premultiplied.
- `padding.py` measures the transparent border of the client's own art and
  hands it back as margins, so a replacement occupies the same footprint as
  the drawing it replaces rather than its whole bitmap. It reports TWO boxes:
  the one holding anything drawn, and the one the art is solid in. Where they
  disagree the build log says so, and a generator picks.
- `audit_size.py` asks which replacements are bigger or heavier than the art
  they replace. The measurement needs no calibration, because it is the same
  bitmap on both sides.
- `sheet.py` and `preview.py` show them: the first on a checkerboard, the
  second over the window face they will really sit on. The second is the one
  worth trusting.
- `restyle.py` replaces named bitmaps and refuses to write unless the tag
  stream is unchanged and the `SymbolClass` table is byte-identical. Format 5
  stores colour PREMULTIPLIED by alpha, which is the step that is silently
  wrong if forgotten.
- `recolour.py` rewrites a vector control's fill colours in place and refuses
  to write unless the body came back the same length. A `FieldSet` is one
  shape with one solid fill; no bitmap swap can reach it. The box round a
  group of settings takes three rules, because the top line, the other three
  sides and the legend's rule are three different symbols, and the second of
  them keeps its colour in a style array declared halfway through its shape
  records rather than in the tag's head.
- `audit.py` asks the library what is left. It runs four tests, and each of
  the last three was added because the ones before it reported a clean library
  while something was still wrong on screen:
  - **olive**, red and green together with blue below them, as a fraction of
    the red rather than an absolute. The modern kit's own neutrals are warm,
    so an absolute threshold either flags the replacement or misses the
    original: `#9C958E` and `#323023` are fourteen and fifteen points apart
    in absolute terms, and .09 against .30 as fractions.
  - **red**, which the olive test cannot see at all, because
    `RangeSliderPattern` is `#FF4B00` and that is as far from khaki as a
    colour gets. Red is not automatically wrong, so it is reported separately
    and judged piece by piece.
  - **the glow, on strips only**. `RangeSlider_Track_Bg` averages `#0E0605`,
    under the floor where hue stops mattering, and drew an orange bar across
    the field of view while the audit called the library clean. So a long thin
    bitmap is also judged on the brightest tenth of its pixels. Only a strip:
    a track or a rail is always chrome, an icon never is, and running the same
    test on icons flags every gold coin in the library.
  - **khaki by the pixel**, the share of the lit pixels that are olive one at
    a time, at or above .15. The radio button's ring is a khaki hairline on a
    near-black disc and averages `#10100C`, under the floor, so the first test
    never looked and the third was fenced away from a 20x20 icon. A share
    cannot be diluted by a dark background. The share goes in the report line,
    because a measurement that lands nowhere is not a measurement.

Both rewriting tools now fail rather than under-deliver: `restyle.py` on a
character it never found, `recolour.py` on a rule that matched no fill. Each
caught a real silent miss the same day it was added.

And both now carry a self-check that **can** fail, which the first versions
did not. `recolour.py` used to assert that the body had not changed length
and that the tag stream had not changed shape: both were true by
construction, since the only writes are single-byte assignments and the walk
advances by each tag's own length field. Neither checked the one thing that
can go wrong, which is whether the offset was a colour at all. It now
compares the two bodies byte for byte and requires every difference to sit
inside a span the run meant to write. `restyle.py` likewise requires every
tag it was not asked for to come back byte-identical, which only became
possible once `emit()` stopped choosing a header form of its own.

## What has to be decided before this ships

It changes the modern windows too, not only the old ones. That is the whole
point of the leverage, and it is also the thing to be sure about.

### The scroll pane's shadow, and what it costs to remove

Reported on 2026-12-05 as a dark band spoiling the top of the settings window,
measured off the screenshot at RGB (17,17,11) flat for eight rows and then a
fourteen-row fade back to the ground.

It is the client's own `BorderShadowScrollPane`, which lays a `topShadow` at
the top of its viewport and a `bottomShadow` at the bottom:

    public var topShadow:MovieClip;
    public var bottomShadow:MovieClip;
    ...
    this.topShadow.y = 0;
    this.bottomShadow.y = height - this.bottomShadow.height;

Both fill from ONE bitmap, char 85 of `gui/flash/settingsWindow.swf`
(gui-part4.pkg): 1024x40, opaque RGB (17,17,11) for fourteen rows and then an
alpha ramp 252 -> 7 over the remaining twenty-six. The colour matches the
screenshot exactly, which is what identifies it. Sprite 87 is the top shadow
and sprite 110 the bottom; both are DefineShape fills, and both point at 85,
so replacing that one bitmap with a transparent 1024x40 removes both at once.
`restyle.py` does it cleanly -- 188 bytes, tag stream identical, SymbolClass
byte-identical.

AND THAT IS WHERE IT STOPS, because of what carrying it would cost.
`settingsWindow.swf` is 6.3 MB. The restyle archive is 3.5 MB. Shipping this
would very nearly TRIPLE it to remove one shadow, and would carry six 798x498
graphics-settings screenshots along for nothing. Scaleform loads the whole
file, so there is no way to ship one symbol.

It is installed into this developer's own `res_mods` and deliberately NOT in
`SOURCES` or `BITMAPS`: `build.py` does not know about this library and will
not package it. Reproduce with

    python dev/redesign/restyle.py <extracted>.swf out.swf 85=<transparent 1024x40>.png

then drop the result in `res_mods/<version>/gui/flash/`. Undo by deleting it.

THE WIDER POINT, which the section above gets slightly wrong: a screen
defines none of its CONTROLS, but it does define its own decoration.
settingsWindow.swf carries 61 bitmaps and 77 shapes of its own. Anything that
survives a pass over the shared libraries is likely to be sitting in the
screen's own file, where the leverage this whole approach is built on does
not apply and the price is the file's full weight.
