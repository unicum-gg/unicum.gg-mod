"""A contact sheet of PNGs over a checkerboard, so alpha is visible.

Art judged on a white page lies: half of this kit's pixels are translucent and
read completely differently over the hangar.
"""
import os
import sys

from PIL import Image, ImageDraw


def checker(w, h, size=8):
    bg = Image.new('RGB', (w, h), (58, 58, 58))
    d = ImageDraw.Draw(bg)
    for y in range(0, h, size):
        for x in range(0, w, size):
            if ((x // size) + (y // size)) % 2:
                d.rectangle([x, y, x + size - 1, y + size - 1], fill=(78, 78, 78))
    return bg


def main():
    out = sys.argv[1]
    scale = int(sys.argv[2])
    paths = sys.argv[3:]
    imgs = [(p, Image.open(p).convert('RGBA')) for p in paths]
    pad, label = 10, 16
    cw = max(i.size[0] for _p, i in imgs) * scale
    rows = [(os.path.basename(p), i) for p, i in imgs]
    H = sum(i.size[1] * scale + pad + label for _n, i in rows) + pad
    sheet = checker(cw + 2 * pad, H)
    d = ImageDraw.Draw(sheet)
    y = pad
    for name, img in rows:
        d.text((pad, y), name, fill=(255, 255, 255))
        y += label
        big = img.resize((img.size[0] * scale, img.size[1] * scale), Image.NEAREST)
        sheet.paste(big, (pad, y), big)
        y += big.size[1] + pad
    sheet.save(out)
    print(out, sheet.size)


if __name__ == '__main__':
    main()
