"""Show what the window would look like at several transparencies, side by side.

Two knobs decide how much of the hangar survives behind a window, and only one
of them is the window:

    PopUpModal   gui/flash/windows.swf char 52, one shape, #000000 at alpha
                 180. This is the CURTAIN the client lays over the whole scene
                 when a modal opens, and at 180 it is the reason the hangar
                 disappears: measured behind the open settings window, every
                 pixel of the scene reads #060605, flat, everywhere. Seventy
                 per cent black over a #151A1E hangar is exactly #060605, so
                 the curtain alone accounts for all of it.

    the face     how much of the window's own surface is opaque. Lowering this
                 alone changes nothing visible while the curtain is at 180,
                 because what shows through is the curtain, not the scene.

So the first knob has to move before the second one means anything, and that
is the whole reason this preview exists rather than a guess.

THE PREVIEW IS NOT A MOCK-UP. The hangar is a real screenshot, the grain is
the client's own texture, and the window's content -- its text, its checkboxes,
its borders -- is keyed out of a real screenshot of the real window by
luminance and composited back on top unchanged. So the only thing that varies
from cell to cell is the two numbers under test.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw

import kit  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

#: Where the settings window sits on a 2560x1440 screen, measured.
WINDOW = (870, 410, 1690, 1040)
#: What the window's body currently resolves to, measured on the screenshot.
FACE_NOW = (10, 10, 11)

#: The pairs to compare. The first is what ships today.
CASES = [
    (180, 0.82, 'what it does now'),
    (120, 0.70, 'curtain lifted'),
    (96, 0.55, 'half and half'),
    (64, 0.45, 'the scene stays'),
    (40, 0.35, 'glass'),
    (0, 0.30, 'no curtain at all'),
]


def key_out(shot, face):
    """The window's content, lifted off its own background by luminance.

    A Scaleform window is light text and light borders on a dark plate, so the
    plate is the floor: anything above it is content. The matte is linear in
    luminance above that floor, which keeps the antialiasing of the text
    instead of cutting it into jagged edges.
    """
    floor = (face[0] * 299 + face[1] * 587 + face[2] * 114) // 1000
    out = Image.new('RGBA', shot.size)
    sp, op = shot.load(), out.load()
    w, h = shot.size
    for y in range(h):
        for x in range(w):
            r, g, b = sp[x, y][:3]
            lum = (r * 299 + g * 587 + b * 114) // 1000
            a = 0 if lum <= floor else min(255, (lum - floor) * 255 // max(1, 255 - floor))
            op[x, y] = (r, g, b, a)
    return out


def cell(hangar, content, curtain_alpha, face_alpha):
    w, h = hangar.size
    out = hangar.convert('RGBA')
    if curtain_alpha:
        out = kit.over(out, kit.solid(w, h, (0, 0, 0), curtain_alpha / 255.0))
    grain = kit.tiled(kit.load('common__secondary_background.png'), w, h)
    px = grain.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            px[x, y] = (r, g, b, min(255, int(a + (255 - a) * face_alpha)))
    out = kit.over(out, grain)
    out = kit.over(out, kit.border_image(kit.load('common__secondary_border_pattern.png'), w, h, 4))
    return kit.over(out, content)


def main():
    shot_path = sys.argv[1]
    hangar_path = sys.argv[2]
    out_path = sys.argv[3]

    x0, y0, x1, y1 = WINDOW
    shot = Image.open(shot_path).convert('RGB').crop(WINDOW)
    hangar = Image.open(hangar_path).convert('RGB').crop(WINDOW)
    content = key_out(shot, FACE_NOW)

    # Half size: six of these side by side is already 2460 pixels wide.
    size = (shot.size[0] // 2, shot.size[1] // 2)
    cells = []
    for curtain, face, label in CASES:
        img = cell(hangar, content, curtain, face).convert('RGB').resize(size, Image.LANCZOS)
        cells.append((img, 'curtain %d / face %.2f  -  %s' % (curtain, face, label)))

    pad, head = 14, 22
    cols = 3
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (size[0] + pad) + pad,
                              rows * (size[1] + pad + head) + pad), (18, 18, 19))
    draw = ImageDraw.Draw(sheet)
    for i, (img, label) in enumerate(cells):
        cx = pad + (i % cols) * (size[0] + pad)
        cy = pad + (i // cols) * (size[1] + pad + head)
        draw.text((cx, cy + 4), label, fill=(225, 225, 220))
        sheet.paste(img, (cx, cy + head))
    sheet.save(out_path)
    print('  %s  %dx%d' % (out_path, sheet.size[0], sheet.size[1]))


if __name__ == '__main__':
    main()
