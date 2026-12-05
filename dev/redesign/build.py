"""Build the restyled libraries and put them where the client will read them.

One command, because the steps have to happen in this order and because the
bytes have to come from the LIVE client rather than from a mirror: a library
is extracted from the installed packages every time, so a client update can
never leave the restyle rebuilding a stale file.

    python dev/redesign/build.py            draw, rebuild, report
    python dev/redesign/build.py --install  and copy into res_mods, for testing

The five libraries land in `build/restyle/`, which is what the restyle mod's
archive is built from: see SHIPS in tools/mods.py. `--install` is the shortcut
past the packaging, for looking at a change without building a .wotmod, and it
writes into res_mods, which paths.xml mounts above everything else.

What it produces, per library:

    windows.swf                 the frame, the title bar, the content ground
    guiControlsLobbyBattle.swf  the tab strip, the group frames
    guiControlsLoginBattle.swf  the buttons, the checkbox, the scrollbar
    guiControlsLobbyBattleDynamic.swf  the context menu
    LobbyMenu.swf               the curtain the ESC menu lays over the hangar

The vector edit runs before the bitmap edit, and that is not arbitrary.
recolour.py writes over four bytes and asserts the body did not change size;
restyle.py re-emits the tag stream and asserts the SymbolClass table came back
byte-identical. Running them in that order means each check still covers the
whole file at the moment it runs.
"""
import io
import os
import re
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tokens as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build')
#: Where the finished libraries go, which is NOT where they are assembled.
#: build/restyle is the repo's artefact directory, the one tools/mods.py
#: hands to the restyle mod's archive, so it holds the five files that ship
#: and nothing else; OUT keeps the extracted originals, the drawn PNGs and
#: the intermediate vector pass, which are working material.
REPO = os.path.dirname(os.path.dirname(HERE))
SHIPPED = os.path.join(REPO, 'build', 'restyle')
#: Where the client is. Everything this build reads comes out of it, so it is
#: the one path worth letting someone else set.
GAME = os.environ.get('WOT_DIR') or r'C:\Games\World_of_Tanks_EU'
PACKAGES = os.path.join(GAME, 'res', 'packages')
PYTHON = sys.executable

#: Which package each library ships in, as `7z l` reports it.
SOURCES = {
    'windows.swf': 'gui-part1.pkg',
    'guiControlsLobbyBattle.swf': 'gui-part1.pkg',
    'guiControlsLoginBattle.swf': 'gui-part3.pkg',
    'guiControlsLobbyBattleDynamic.swf': 'gui-part4.pkg',
    'LobbyMenu.swf': 'gui-part2.pkg',
}

#: char id -> the PNG that replaces it, by library. The ids are not guesses:
#: every one was read out of the sprite frame labels by frames.py, and the
#: generators carry the same table.
BITMAPS = {
    'windows.swf': dict(
        [(cid, 'window_%04d.png' % cid) for cid in (1, 2, 9)] +
        [(cid, 'chrome_win_%04d.png' % cid) for cid in (18, 23, 26, 30, 33, 36, 40, 45)]
    ),
    'guiControlsLobbyBattle.swf': dict(
        [(cid, 'tab_%04d.png' % cid) for cid in
         (677, 683, 688, 693, 698, 702, 707, 712, 717, 721, 726, 731,
          50, 53, 60, 76, 79, 86,
          # ContentTabBar's own baseline, the strip the tabs sit on,
          # and the selected tab's orange rule and glow, which belong to the
          # bar rather than to the tab and so survived every earlier pass.
          737, 740, 743)] +
        [(cid, 'lobby_%04d.png' % cid) for cid in
         (504, 507, 513, 142, 145, 152, 210, 375, 390, 163, 177, 180,
          # RadioButton, which no pass before 2026-12-05 touched: its art is
          # khaki pixels around a transparent middle, which averages dark
          # enough that audit.py reported the library clean.
          232, 235, 242)] +
        [(cid, 'chrome_lobby_%04d.png' % cid) for cid in
         (212, 325, 2, 3, 4, 198, 203, 205, 221, 223, 225,
          319, 322, 342, 840,
          # Found by the khaki-by-the-pixel test: the stepper's other arrow
          # plate, the search field's magnifier, a page button's frame in
          # one state, and a tile nothing in the sources names.
          333, 167, 861, 160)]
    ),
    'guiControlsLoginBattle.swf': dict(
        [(cid, 'button_%04d.png' % cid) for cid in (161, 184, 191, 194, 197, 100, 115)] +
        [(cid, 'control_%04d.png' % cid) for cid in (142, 145, 148, 64, 69, 73, 77)] +
        [(cid, 'chrome_login_%04d.png' % cid) for cid in (45, 50, 54, 58, 268, 247)]
    ),
    # The context menu, which is the last old palette a player meets often:
    # the first right-click on a tank in the carousel opens it next to
    # controls that are already restyled.
    'guiControlsLobbyBattleDynamic.swf': dict(
        [(cid, 'menu_%04d.png' % cid) for cid in (85, 62, 65, 69, 75, 5, 10)]
    ),
    # No bitmaps at all: the ESC menu is here for its curtain, which is a
    # shape. The entry exists so the library is extracted and rebuilt with
    # the rest, and restyle.py copies it through untouched.
    'LobbyMenu.swf': {},
}

#: Vector controls, which no bitmap swap can reach. The box drawn round a
#: group of settings is one shape with one solid fill, and that fill is the
#: olive.
#:
#: The replacement is #3F4041, the divider measured along a modern card's top
#: edge, and it is OPAQUE because it has to be: char 497 is a DefineShape2,
#: which stores RGB and has nowhere to put an alpha. The modern kit would
#: rather draw this as rgba(217,217,217,.08), and recolour.py refuses that
#: outright instead of writing the colour and silently dropping the opacity.
VECTORS = {
    'guiControlsLobbyBattle.swf': [
        'FieldSet:323023=3F4041',
        # FieldSet_Line is a SEPARATE symbol with its own shape, not something
        # FieldSet's walk reaches. Leaving it out recoloured the top edge of
        # every group box and left the other three olive.
        'FieldSet_Line:323023=3F4041',
        # And FieldSetBg is a third. It keeps the colour of the other three
        # sides in a style array declared HALFWAY THROUGH its shape records,
        # where nothing here could read it until styles.py learned to walk
        # them: its head array holds one fill, black at alpha 2, which is a
        # hit area. So the library reported clean, twice, while the box round
        # every group of settings was khaki on three sides.
        'FieldSetBg:323023=3F4041',
        # ButtonSmallGrayUI's plate, the last olive fill audit.py found here.
        'ButtonSmallGrayUI:8D8A7E=909090',
        'DashLine_UI:39352D=neutral',
    ],
    'guiControlsLoginBattle.swf': [
        # The list an open dropdown drops: its ground, in the measured
        # surface colour rather than khaki.
        'DropdownMenu_ScrollingList:434334=1C1E1F',
        'DropdownMenu_ScrollingList:515140=neutral',
        # The item renderer has two grounds in the same colour at two
        # different opacities, and the shorthand assumes 255: writing the rule
        # once left the translucent one olive and said nothing.
        'DropDownListItemRendererSound:2B2B20FF=neutral',
        # AND THE OTHER FOUR, which is the whole row rather than its hem.
        # Each state of this renderer is THREE stacked bands in one shape --
        # a bottom hairline, an eighteen-row body, a top highlight -- and
        # #2B2B20 is only the hairline. The two rules above recoloured one
        # pixel of twenty and left the body khaki under the pointer, in a
        # control the settings window is full of. Written with the alpha,
        # because the same colour exists at 177 for hover and 255 for press
        # and a rule matches on RGBA.
        'DropDownListItemRendererSound:424231B1=neutral',
        'DropDownListItemRendererSound:5B5B44B1=neutral',
        'DropDownListItemRendererSound:3F3F33FF=neutral',
        'DropDownListItemRendererSound:5B5B44FF=neutral',
        'DropDownListItemRendererSound:2B2B20B1=neutral',
    ],
    'LobbyMenu.swf': [
        # The ESC menu's own curtain, and the reason lifting PopUpModal alone
        # changed nothing on the screen this restyle was built for: the
        # settings window is reached THROUGH this menu, so the hangar behind
        # it had already been flattened to a tenth of itself before any
        # window opened. Neutralised in the same edit, because `#171611` is
        # the old warm palette at a brightness the audit's floor never
        # reaches.
        'LobbyMenuUI:%s%02X=161616%02X' % (T.MENU_CURTAIN_COLOUR,
                                           T.MENU_CURTAIN_WAS,
                                           T.MENU_CURTAIN_ALPHA),
    ],
    'windows.swf': [
        # The resize corner's own fill, the one piece of this library that is
        # a shape rather than a bitmap.
        'ResizeButton:969687=909090',
        # PopUpModal: the curtain the client lays over the whole scene when a
        # modal opens. At the shipped 180 the hangar behind a window is gone,
        # flat #060605 everywhere, and no amount of transparency in the window
        # itself can show anything but that. This is the knob, and it changes
        # EVERY modal, which is the intent.
        'PopUpModal:000000%02X=000000%02X' % (T.CURTAIN_WAS, T.CURTAIN_ALPHA),
    ],
}

GENERATORS = ('draw_window.py', 'draw_tabs.py', 'draw_buttons.py',
              'draw_controls.py', 'draw_lobby.py', 'draw_chrome.py',
              'draw_menu.py')


def run(*args):
    print('  $ %s' % ' '.join(os.path.basename(a) for a in args[1:]))
    code = subprocess.call(list(args))
    if code:
        raise SystemExit('failed: %s' % ' '.join(args))


def extract(name):
    """The library as the INSTALLED client ships it, not as a mirror has it."""
    pkg = os.path.join(PACKAGES, SOURCES[name])
    member = 'gui/flash/' + name
    dst = os.path.join(OUT, name.replace('.swf', '.orig.swf'))
    with zipfile.ZipFile(pkg) as z:
        with z.open(member) as src, open(dst, 'wb') as out:
            shutil.copyfileobj(src, out)
    print('  %-28s %d bytes from %s' % (name, os.path.getsize(dst), SOURCES[name]))
    return dst


def res_mods():
    """The versioned res_mods folder of the INSTALLED client.

    version.xml is the authority, as tools/install_dev.py already treats it.
    Picking the last folder alphabetically happens to be right today and
    stops being right at 2.4.10.0, which sorts before 2.4.2.1: the restyle
    would then install into a version the player is no longer running and the
    only symptom would be that nothing changed.
    """
    root = os.path.join(GAME, 'res_mods')
    versions = sorted(d for d in os.listdir(root)
                      if os.path.isdir(os.path.join(root, d)) and d[0].isdigit())
    if not versions:
        raise SystemExit('no versioned folder under %s' % root)

    marker = os.path.join(GAME, 'version.xml')
    if os.path.isfile(marker):
        with io.open(marker, encoding='utf-8', errors='replace') as handle:
            found = re.search(r'v\.([\d.]+)', handle.read())
        if found and found.group(1) in versions:
            return os.path.join(root, found.group(1), 'gui', 'flash')

    if len(versions) == 1:
        return os.path.join(root, versions[0], 'gui', 'flash')
    raise SystemExit('cannot tell which client version is installed: %s' % ', '.join(versions))


def main():
    install = '--install' in sys.argv
    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    # EXTRACT FIRST, DRAW SECOND, and the order is not cosmetic. draw_chrome.py
    # keeps some of the client's own drawings and replaces only the colour they
    # were drawn in, so it reads build/<lib>.orig.swf. Drawing before
    # extracting means it reads the PREVIOUS run's originals, or on a clean
    # checkout none at all. After a client patch that would retint last
    # version's art and say nothing, which is the exact opposite of this file's
    # own promise that the bytes come from the installed client every time.
    print('extracting from the installed client')
    originals = dict((name, extract(name)) for name in sorted(BITMAPS))

    print('\ndrawing')
    for gen in GENERATORS:
        run(PYTHON, os.path.join(HERE, gen))

    built = []
    for name in sorted(BITMAPS):
        print('\n%s' % name)
        current = originals[name]
        if name in VECTORS:
            step = os.path.join(OUT, name.replace('.swf', '.vector.swf'))
            run(PYTHON, os.path.join(HERE, 'recolour.py'), current, step, *VECTORS[name])
            current = step
        final = os.path.join(OUT, name)
        args = ['%d=%s' % (cid, os.path.join(OUT, png))
                for cid, png in sorted(BITMAPS[name].items())]
        run(PYTHON, os.path.join(HERE, 'restyle.py'), current, final, *args)
        built.append((name, final))

    if not os.path.isdir(SHIPPED):
        os.makedirs(SHIPPED)
    print('\nshipping into %s' % SHIPPED)
    for name, path in built:
        shutil.copyfile(path, os.path.join(SHIPPED, name))
        print('  %s' % name)

    if not install:
        print('\nrun tools/build_mods.py to package them, or pass --install '
              'to copy them straight into res_mods')
        return

    target = res_mods()
    if not os.path.isdir(target):
        os.makedirs(target)
    print('\ninstalling into %s' % target)
    for name, path in built:
        shutil.copyfile(path, os.path.join(target, name))
        print('  %s' % name)
    print('\nThe client indexes res_mods at startup, so this needs a restart.')


if __name__ == '__main__':
    main()
