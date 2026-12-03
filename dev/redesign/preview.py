"""Composite generated art over the ground it will really sit on.

A PNG of a translucent control judged on a checkerboard says nothing: the
whole point of this kit is that the colour comes from what is behind. So the
preview puts the pieces on the window's own face, at the scale the player sees
them, and that is the only picture worth comparing to a screenshot.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image

import kit  # noqa: E402
import tokens as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def ground(w, h):
    """The window face: the client's own grain, as draw_window.py lays it."""
    face = kit.tiled(kit.load('common__secondary_background.png'), w, h)
    return kit.over(Image.new('RGBA', (w, h), (6, 7, 8, 255)), face)


def main():
    out = sys.argv[1]
    scale = int(sys.argv[2])
    paths = sys.argv[3:]
    imgs = [Image.open(p).convert('RGBA') for p in paths]
    pad = 12
    w = max(i.size[0] for i in imgs) + 2 * pad
    h = sum(i.size[1] + pad for i in imgs) + pad
    sheet = ground(w, h)
    y = pad
    for img in imgs:
        sheet = kit.over(sheet, _placed(img, w, h, pad, y))
        y += img.size[1] + pad
    sheet = sheet.convert('RGB').resize((w * scale, h * scale), Image.NEAREST)
    sheet.save(out)
    print(out, sheet.size)


def _placed(img, w, h, x, y):
    layer = kit.blank(w, h)
    layer.paste(img, (x, y))
    return layer


if __name__ == '__main__':
    main()
