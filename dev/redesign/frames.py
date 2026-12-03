"""Which bitmap a control shows in which STATE.

A Scaleform control is a sprite whose frames are labelled with the state names
the AS3 side jumps to: up, over, down, disabled, selected_up and so on. Reading
those labels is what turns twelve anonymous bitmaps into a state table, and a
restyle that guesses the table paints the hover art onto the resting button.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swftool import unwrap, tags
from symbols import read_symbols
from census import build, walk
from deps import BITMAPS
from styles import SHAPE_TAGS, colours


def sprite_frames(body, ds, de):
    """[(frame label or None, [characters placed on that frame])] for a sprite."""
    out, label, placed = [], None, []
    pos = ds + 4                       # sprite id, frame count
    while pos < de:
        header, = struct.unpack_from('<H', body, pos)
        code, size = header >> 6, header & 0x3F
        head = 2
        if size == 0x3F:
            size, = struct.unpack_from('<I', body, pos + 2)
            head = 6
        start = pos + head
        if code == 43:                 # FrameLabel
            end = body.index(b'\x00', start)
            label = body[start:end].decode('utf-8', 'replace')
        elif code in (4, 26, 70):
            if code == 4:
                placed.append(struct.unpack_from('<H', body, start)[0])
            else:
                flags = body[start]
                off = start + (4 if code == 70 else 3)
                if flags & 0x02:
                    placed.append(struct.unpack_from('<H', body, off)[0])
        elif code == 1:                # ShowFrame
            out.append((label, placed))
            label, placed = None, []
        pos = start + size
        if code == 0:
            break
    return out


def main():
    lib, name = sys.argv[1], sys.argv[2]
    raw = open(lib, 'rb').read()
    _s, _v, _l, body = unwrap(raw)
    define, sprites = build(body)
    syms = dict((n, c) for c, n in read_symbols(body))
    order = walk(define, sprites, body, [syms[name]])

    # Which bitmap each shape is filled with, so a frame that places a shape
    # can be reported as the bitmap the player actually sees.
    fill_of = {}
    for cid in order:
        code, ds, de = define[cid]
        if code in SHAPE_TAGS:
            refs = []
            colours(body, code, ds, refs)
            if refs:
                fill_of[cid] = refs

    for cid in order:
        if cid not in sprites:
            continue
        ds, de = sprites[cid]
        frames = sprite_frames(body, ds, de)
        if not any(lbl for lbl, _p in frames):
            continue
        print('sprite %d' % cid)
        for i, (lbl, placed) in enumerate(frames):
            shown = []
            for c in placed:
                # A frame places a sprite, which places a shape, which is
                # filled with the bitmap. Only the bitmap is worth naming.
                art = [b for b in walk(define, sprites, body, [c])
                       if define.get(b, (0,))[0] in BITMAPS]
                shown.append('%d%s' % (c, ('=bmp' + ','.join(str(a) for a in art)) if art else ''))
            print('   frame %-3d %-22s %s' % (i + 1, lbl or '', ' '.join(shown)))
        print()


if __name__ == '__main__':
    main()
