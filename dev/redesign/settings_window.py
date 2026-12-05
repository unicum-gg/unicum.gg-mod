# -*- coding: utf-8 -*-
"""Redraw what lives inside `settingsWindow.swf` itself, and ship it nowhere.

THE SCREEN DEFINES ITS OWN DECORATION, which is the thing the README gets
slightly wrong one section up. A screen defines none of its CONTROLS -- those
come from the shared libraries, which is the whole leverage this directory is
built on -- but it carries its own ornaments, and settingsWindow.swf has 61
bitmaps and 77 shapes of its own. Anything that survives a pass over the
shared libraries is probably sitting here, where the leverage does not reach.

Found on 2026-12-05, all of it reported from screenshots rather than by any
check in this directory:

     85   1024x40   the scroll pane's shadow, opaque (17,17,11) for fourteen
                    rows then an alpha ramp 252 -> 7. BorderShadowScrollPane
                    lays one at the top of its viewport and one at the bottom,
                    and both fill from this single bitmap, so blanking it
                    removes both. Reported as a dark band spoiling the top of
                    the window.
     94    163x5    the slider's filled track, flat #CB0B00
     44   158x21    a red frame
    130     32x32   a red teardrop marker
    220      8x8    a red slider notch

AND IT IS NOT IN THE PIPELINE, deliberately. `build.py` does not know this
library and must not: settingsWindow.swf is 6.3 MB against a restyle archive
of 3.5 MB, so carrying it would nearly triple the download, six unused
798x498 graphics-settings screenshots included, and Scaleform loads the whole
file so one symbol cannot ship alone. That decision was taken on 2026-12-05
and is recorded in the README. This script exists so the work is reproducible
and reversible rather than a thing someone did once by hand.

    python dev/redesign/settings_window.py            # build into build/
    python dev/redesign/settings_window.py --install  # and into res_mods

Undo by deleting res_mods/<version>/gui/flash/settingsWindow.swf.
"""
import os
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image  # noqa: E402

import draw_chrome  # noqa: E402
import draw_lobby  # noqa: E402
import kit  # noqa: E402
import padding  # noqa: E402
import tokens as T  # noqa: E402
from build import PACKAGES, res_mods  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build')
LIB = 'settingsWindow.swf'
PKG = 'gui-part4.pkg'

#: char -> what to do with it. `None` blanks the bitmap entirely; an rgb
#: retints it, keeping every pixel's luminance and the ramp, which is what
#: preserves a soft edge and leaves a black halo black.
PIECES = {
    # The scroll pane shadow: removed, not recoloured. It is a 14-row opaque
    # band, and no colour makes a band that thick read as anything but a band
    # over a translucent window.
    85: None,
    # The handle: drawn, not recoloured, so the value here is unused. See
    # THUMB.
    103: T.PRIMARY,
    # The slider's filled track reads the VALUE, so it stays the brightest
    # thing in the control and takes the kit's primary.
    94: T.PRIMARY,
    130: T.PRIMARY,
    # A notch and a frame are structure, not value: they take the quieter
    # tokens rather than competing with the track.
    220: T.SECONDARY,
    44: T.BORDER_CONTAINER,
}

#: The slider handle of THIS window, and the one piece here that is DRAWN
#: rather than recoloured.
#:
#: Two wrong answers were shipped here before this one, and both are worth
#: keeping because each looks right on its own.
#:
#: The first scaled this bitmap down in place, on the theory that the handle
#: reported as enormous was this one. It is not: `Slider_ThumbUI` is this
#: window's own copy, the step sliders use it, and the 3D Render Resolution
#: slider uses `Slider` from guiControlsLobbyBattle. Scaling this one shrank
#: handles nobody had complained about and left the reported one untouched,
#: which is exactly what came back -- "still not".
#:
#: The second was the restyle's own handle in that shared library, drawn to
#: fill its whole 20x28 bitmap because padding.measure reads the client's
#: drop shadow as content and reports no margin at all. THAT is the enormous
#: one. draw_lobby.py now draws it in the dense box instead.
#:
#: So this bitmap takes the same drawing, at its own dense box, and the two
#: libraries' handles match again. Nothing here is scaled.
THUMB = 103


def extract():
    dst = os.path.join(OUT, LIB.replace('.swf', '.orig.swf'))
    with zipfile.ZipFile(os.path.join(PACKAGES, PKG)) as z:
        with z.open('gui/flash/' + LIB) as src, open(dst, 'wb') as out:
            shutil.copyfileobj(src, out)
    print('  %-24s %.1f MB' % (LIB, os.path.getsize(dst) / 1048576.0))
    return dst


def thumb(cid, _rgb):
    """The restyle's own handle, in the box the client's handle covers."""
    original = draw_chrome.original(LIB, cid)
    size = original.size
    margins = padding.dense(LIB.replace('.swf', ''), cid)
    out = padding.fit(LIB.replace('.swf', ''), cid, size, draw_lobby.thumb, margins)
    print('  char %-5s %-10s drawn in the dense box, margins %s'
          % (cid, '%dx%d' % size, (margins,)))
    return out


def draw(cid, rgb):
    if cid == THUMB:
        return thumb(cid, rgb)

    original = draw_chrome.original(LIB, cid)
    if rgb is None:
        blank = Image.new('RGBA', original.size, (0, 0, 0, 0))
        print('  char %-5s %-10s blanked' % (cid, '%dx%d' % original.size))
        return blank
    out = kit.retint_to(original, rgb)
    print('  char %-5s %-10s retinted to #%02X%02X%02X'
          % (cid, '%dx%d' % original.size, rgb[0], rgb[1], rgb[2]))
    return out


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    print('extracting from the installed client')
    original = extract()

    print('\ndrawing')
    args = []
    for cid in sorted(PIECES):
        img = draw(cid, PIECES[cid])
        path = os.path.join(OUT, 'settings_%04d.png' % cid)
        img.save(path)
        args.append('%d=%s' % (cid, path))

    final = os.path.join(OUT, LIB)
    print('\nrebuilding')
    code = subprocess.call([sys.executable, os.path.join(HERE, 'restyle.py'),
                            original, final] + args)
    if code:
        raise SystemExit('restyle.py failed')

    if '--install' not in sys.argv:
        print('\nnot installed; pass --install to copy it into res_mods')
        return
    dst = os.path.join(res_mods(), LIB)
    shutil.copyfile(final, dst)
    print('\ninstalled into %s' % dst)
    print('The client indexes res_mods at startup, so this needs a restart.')


if __name__ == '__main__':
    main()
