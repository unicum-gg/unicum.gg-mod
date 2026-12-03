"""What colours one exported symbol is actually drawn in.

Run it on a control before redrawing it: it answers, per symbol, which colours
its shapes carry and how much area each is likely to cover, so a restyle maps
the OLD palette onto the new one rather than guessing which shape is the plate
and which is the hairline.
"""
import os
import struct
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swftool import tags, unwrap, TAG_NAMES
from styles import SHAPE_TAGS, colours, read
from symbols import read_symbols
from deps import character_id, placed_in_sprite, BITMAPS


def build(body):
    define, sprites = {}, {}
    for code, _name, _start, ds, de in tags(body):
        cid = character_id(code, body, ds)
        if cid is None or cid in define:
            continue
        define[cid] = (code, ds, de)
        if code == 39:
            sprites[cid] = (ds, de)
    return define, sprites


def walk(define, sprites, body, roots):
    seen, order, stack = set(), [], list(roots)
    while stack:
        cid = stack.pop()
        if cid in seen or cid not in define:
            continue
        seen.add(cid)
        order.append(cid)
        if cid in sprites:
            ds, de = sprites[cid]
            stack += placed_in_sprite(body, ds, de)
        code, ds, de = define[cid]
        if code == 34:              # DefineButton2: its states place characters
            stack += button_states(body, ds, de)
        if code in SHAPE_TAGS:
            # A shape FILLED WITH A BITMAP names that bitmap in its fill style
            # and never places it. Walking only PlaceObject therefore misses
            # exactly the art of a textured control, and the census comes back
            # saying a thirteen-shape tab renderer has one colour.
            refs = []
            colours(body, code, ds, refs, de)
            stack += refs
    return order


def button_states(body, ds, de):
    """A button's own records name the characters of its four states."""
    out = []
    p = ds + 2
    p += 1                          # flags
    p += 2                          # action offset
    while p < de:
        state = body[p]
        if state == 0:
            break
        p += 1
        out.append(struct.unpack_from('<H', body, p)[0])
        p += 2 + 2                  # character id, depth
        # a MATRIX follows, then maybe a CXFORMWITHALPHA; both are bit-packed,
        # so stop walking this record and rely on the sprite walk for the rest.
        break
    return out


def main():
    lib = sys.argv[1]
    names = sys.argv[2:]
    raw = open(lib, 'rb').read()
    _s, _v, _l, body = unwrap(raw)
    define, sprites = build(body)
    syms = dict((n, c) for c, n in read_symbols(body))

    for name in names:
        if name not in syms:
            print('%s: NOT EXPORTED by %s' % (name, os.path.basename(lib)))
            continue
        order = walk(define, sprites, body, [syms[name]])
        pal = Counter()
        shapes = bitmaps = unparsed = 0
        for cid in order:
            code, ds, de = define[cid]
            if code in SHAPE_TAGS:
                shapes += 1
                got = colours(body, code, ds, None, de)
                if got is None:
                    unparsed += 1
                    continue
                for off, width in got:
                    pal[read(body, off, width)] += 1
            elif code in BITMAPS:
                bitmaps += 1
        print('%s  (char %d): %d characters, %d shapes, %d bitmaps, %d unparsed'
              % (name, syms[name], len(order), shapes, bitmaps, unparsed))
        for (r, g, b, a), n in pal.most_common(14):
            olive = 'OLIVE' if r > 40 and abs(r - g) < 24 and r - b > 14 else ''
            print('    #%02X%02X%02X a%-3d x%-3d %s' % (r, g, b, a, n, olive))
        print()


if __name__ == '__main__':
    main()
