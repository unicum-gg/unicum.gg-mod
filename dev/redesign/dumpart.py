"""Extract the bitmaps one exported symbol is made of, as PNGs named by id.

A control's look is these files. Seeing them is the only way to know which one
is the plate, which is the hairline and which is the glow, and a replacement
must come back at the same pixel size.
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swftool import tags, unwrap
from styles import SHAPE_TAGS, colours
from symbols import read_symbols
from census import build, walk
from deps import BITMAPS


def decode(code, data):
    """A define-bitmap tag as (width, height, RGBA bytes), or None."""
    from PIL import Image
    if code == 36 or code == 20:
        cid, fmt, w, h = struct.unpack_from('<HBHH', data, 0)
        if fmt == 5:
            raw = zlib.decompress(data[7:])
            img = Image.frombytes('RGBA', (w, h), raw)
            # Format 5 is (A,R,G,B) premultiplied: unpremultiply so the PNG
            # shows the colour the artist drew rather than a darkened one.
            a, r, g, b = img.split()
            px = [(0, 0, 0, 0)] * (w * h)
            src = list(img.getdata())
            px = [((0, 0, 0, 0) if p[0] == 0 else
                   (min(255, p[1] * 255 // p[0]), min(255, p[2] * 255 // p[0]),
                    min(255, p[3] * 255 // p[0]), p[0])) for p in src]
            out = Image.new('RGBA', (w, h))
            out.putdata(px)
            return out
        if fmt in (3, 4):
            return None
    return None


def main():
    lib, name, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    raw = open(lib, 'rb').read()
    _s, _v, _l, body = unwrap(raw)
    define, sprites = build(body)
    syms = dict((n, c) for c, n in read_symbols(body))
    order = walk(define, sprites, body, [syms[name]])
    if not os.path.isdir(outdir):
        os.makedirs(outdir)
    for cid in order:
        code, ds, de = define[cid]
        if code not in BITMAPS:
            continue
        img = decode(code, body[ds:de])
        if img is None:
            print('  char %-5d tag %d: not a 32-bit lossless bitmap, skipped' % (cid, code))
            continue
        w, h = img.size
        path = os.path.join(outdir, '%s_%04d_%dx%d.png' % (name, cid, w, h))
        img.save(path)
        px = list(img.getdata())
        opaque = [p for p in px if p[3] > 8]
        if opaque:
            n = len(opaque)
            mr = sum(p[0] for p in opaque) // n
            mg = sum(p[1] for p in opaque) // n
            mb = sum(p[2] for p in opaque) // n
            ma = sum(p[3] for p in opaque) // n
            olive = 'OLIVE' if mr > 40 and abs(mr - mg) < 24 and mr - mb > 14 else ''
            print('  char %-5d %4dx%-4d mean #%02X%02X%02X a%-3d  %s' % (cid, w, h, mr, mg, mb, ma, olive))
        else:
            print('  char %-5d %4dx%-4d fully transparent' % (cid, w, h))
        print('      %s' % path)


if __name__ == '__main__':
    main()
