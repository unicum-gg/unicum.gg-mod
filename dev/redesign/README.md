# Restyling the client's Scaleform chrome

What is here is the working half of the window redesign: the tools that read
and rewrite a client library SWF, and the generator for the window frame. It
sits under `dev/` because nothing ships from it yet.

## Why it works at all

A Scaleform screen does not contain its controls. `gui/flash/settingsWindow.swf`
places 33 distinct classes 409 times and **defines none of them**: the art lives
in four shared library SWFs, and a screen asks for a symbol by name. So one
replaced library restyles every screen that uses it, and a control Wargaming
adds later is one more instance of a symbol we already redrew.

| symbols | file |
|---|---|
| `CheckBox`, `ButtonNormal`, `ButtonBlack`, `ScrollBar` | `gui/flash/guiControlsLoginBattle.swf` |
| `LabelControl`, `Slider`, `DropdownMenuUI`, `FieldSet`, `RadioButtonBar_UI`, `ContentTabBar` | `gui/flash/guiControlsLobbyBattle.swf` |
| `WindowUI`, `Window_BG`, `Window_BGForm`, `CloseButton`, `MinimizeButton`, `ResizeButton` | `gui/flash/windows.swf` |
| `ContextMenu`, `ContextMenuItem` | `gui/flash/guiControlsLobbyBattleDynamic.swf` |

That a replaced library is read at all was proven on 2026-12-02 by painting
`guiControlsLoginBattle.swf` magenta and watching the buttons change, while the
server dropdown beside them, which comes from the other library, stayed
untouched. Precedence holds, and it holds per file.

## Why `windows.swf` is the one to start with

It is the smallest of the four, and the widest reaching. Fourteen old
Scaleform screens reference `Window_BGForm` -- the settings window, battle
results, the confirmation dialogs, system messages, the clan profile, vehicle
buy and sell, legal info, team and common stats -- **and so do the client's own
modern windows**: `gui/unbound/views/common/standard_window/standard_window.unbound`
instantiates `Window_BG`, `Window_BGForm`, `CloseButton` and `MinimizeButton`
as Flash movie clips.

So there is no separate modern chrome to copy. The modern chrome IS this one,
and replacing it redesigns every window in the game at once.

## The measurements the drawing depends on

**The olive is one image.** Of the thirteen bitmaps in `windows.swf`, char 2
(826x390, average `#3D3D2F`) carries the brushed-metal khaki of the title bar
and frame. The other two backgrounds, char 1 and char 9, are already dark.

**The geometry is not free.** `Window_BG` carries a nine-slice grid of left 24,
right 799, top 30, bottom 347. The top 30 rows are the title bar and never
stretch; anything that must stay crisp belongs in a fixed band, and anything in
a stretched band must be uniform along that axis or it smears.

**The colours are sampled, not chosen.** From a live garage: the mission cards
run `#1A1A1A` to `#272624`, the top banner `#191C1D`. From the Gameface design
tokens in the packages: `--color-general-primary #ede6d9`, which is what the
client writes text in, with `--color-general-secondary #b2afab` and
`--color-general-tertiary #8e867d` under it.

**No grain.** The first attempt carried a faint per-pixel noise. The modern
panels are nearly flat -- one dominant colour across a whole card -- and a
cheap generator produced a short cycle that read as a checker at four times
zoom. Flat is both more faithful and has nothing to go wrong.

## The tools

- `swftool.py` reads a SWF: tags, shapes, fill colours, and writes it back
  uncompressed.
- `deps.py` walks one exported symbol down to the drawings it is made of.
  Two traps it had to learn: `DefineScalingGrid` also opens with a character id
  and will overwrite the real definition if taken for one, and in a
  `PlaceObject2` the character id is at offset 3, not 2, because the depth sits
  between the flags and the id.
- `restyle.py` replaces named bitmaps in a library and refuses to write unless
  the tag stream is unchanged and the `SymbolClass` table is byte-identical.
  Format 5 stores colour PREMULTIPLIED by alpha, which is the step that is
  silently wrong if forgotten.
- `draw_window.py` generates the frame.

## Where it stands

The window frame is done and verified in the running client: the olive title
bar is gone, the surface is flat and dark, the border is one pixel of
`#ede6d9` at low alpha. `reference/title_before_after.png` is the pair.

Still olive, and all of it in the other two libraries: the tab strip
(`ContentTabBar`), the group frames (`FieldSet`), the OK/Cancel/Apply buttons
(`ButtonNormal`) and the scrollbar.

## What has to be decided before this ships

It changes the modern windows too, not only the old ones. That is the whole
point of the leverage, and it is also the thing to be sure about.

## Install, by hand for now

    python dev/redesign/draw_window.py
    python dev/redesign/restyle.py windows.orig.swf windows.new.swf 2=frame_new.png
    copy windows.new.swf res_mods/<client>/gui/flash/windows.swf

The client indexes `res_mods` at startup, so a restart is needed, and the bytes
must come from the LIVE client's package rather than a mirror.
