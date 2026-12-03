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
    w = h = 0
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
        if fmt == 3:
            return _paletted(data, code, w, h)
        if fmt == 4:
            return _rgb555(data, w, h)
    if code == 35:
        return _jpeg_with_alpha(data, w_h=None)
    if code in (6, 21):
        return _jpeg(data)
    return None


def _rows(raw, w, h, stride, pick):
    """Walk a paletted or packed bitmap, whose rows are padded to 4 bytes."""
    from PIL import Image
    out = Image.new('RGBA', (w, h))
    px = out.load()
    for y in range(h):
        base = y * stride
        for x in range(w):
            px[x, y] = pick(raw, base, x)
    return out


def _paletted(data, code, w, h):
    """Format 3: a colour table, then one byte per pixel, rows padded to 4.

    DefineBitsLossless stores RGB entries, DefineBitsLossless2 RGBA ones, and
    the alpha of the second is PREMULTIPLIED exactly as format 5's is.
    """
    size = data[7] + 1
    raw = zlib.decompress(data[8:])
    wide = 4 if code == 36 else 3
    table = []
    for i in range(size):
        e = raw[i * wide:(i + 1) * wide]
        if wide == 4:
            a = e[3]
            table.append((0, 0, 0, 0) if a == 0 else
                         (min(255, e[0] * 255 // a), min(255, e[1] * 255 // a),
                          min(255, e[2] * 255 // a), a))
        else:
            table.append((e[0], e[1], e[2], 255))
    start = size * wide
    stride = (w + 3) & ~3
    return _rows(raw, w, h, stride,
                 lambda d, base, x: table[d[start + base + x]])


def _rgb555(data, w, h):
    """Format 4: two bytes per pixel, 0RRRRRGGGGGBBBBB, rows padded to 4."""
    raw = zlib.decompress(data[7:])
    stride = ((w * 2) + 3) & ~3

    def pick(d, base, x):
        v = (d[base + x * 2] << 8) | d[base + x * 2 + 1]
        return (((v >> 10) & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31,
                (v & 31) * 255 // 31, 255)
    return _rows(raw, w, h, stride, pick)


def _jpeg(data):
    """DefineBits / DefineBitsJPEG2: a JPEG, possibly behind the shared table."""
    import io as _io
    from PIL import Image
    payload = data[2:]
    # The erroneous-but-shipped EOI/SOI pair some encoders put at the front.
    if payload[:4] == b'\xff\xd9\xff\xd8':
        payload = payload[4:]
    try:
        return Image.open(_io.BytesIO(payload)).convert('RGBA')
    except Exception:
        return None


def _jpeg_with_alpha(data, w_h=None):
    """DefineBitsJPEG3: a JPEG, then a zlib alpha channel of the same size."""
    import io as _io
    from PIL import Image
    offset = struct.unpack_from('<I', data, 2)[0]
    jpeg = data[6:6 + offset]
    if jpeg[:4] == b'\xff\xd9\xff\xd8':
        jpeg = jpeg[4:]
    try:
        rgb = Image.open(_io.BytesIO(jpeg)).convert('RGB')
    except Exception:
        return None
    try:
        alpha = zlib.decompress(data[6 + offset:])
    except zlib.error:
        return rgb.convert('RGBA')
    w, h = rgb.size
    if len(alpha) < w * h:
        return rgb.convert('RGBA')
    out = rgb.convert('RGBA')
    out.putalpha(Image.frombytes('L', (w, h), alpha[:w * h]))
    return out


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
