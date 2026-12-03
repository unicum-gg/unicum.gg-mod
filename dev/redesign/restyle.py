"""Replace named bitmaps inside a client library SWF, keeping everything else.

The art of a Scaleform control is a handful of small bitmaps that its shapes
fill with. Swapping those, and nothing else, restyles the control without
touching a character id, a symbol name, a frame label or the SymbolClass table
the client binds to.

Usage:
    python restyle.py in.swf out.swf 2=new_frame.png 9=new_form.png

The replacement must keep the ORIGINAL pixel size: the shape that fills with it
has its own bounds, and a different size would scale rather than redraw.

TWO TAGS, AND THE DIFFERENCE MATTERS. DefineBitsLossless2 (36) carries an
alpha channel; DefineBitsLossless (20) does not, and three of the scrollbar's
pieces are that one. A translucent replacement for an opaque character cannot
be stored, so rather than dropping the alpha and shipping a bitmap several
shades off, it is composited over the ground it will sit on -- the window face,
from tokens.BACKDROP -- and the line it prints says so.
"""
import io
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swftool import tags, unwrap, wrap_fws
import tokens as T

LOSSLESS = 20
LOSSLESS2 = 36


def encode(image):
    """A PIL RGBA image as DefineBitsLossless2 format 5 pixel data.

    Format 5 is (A, R, G, B) with the colour PREMULTIPLIED by alpha, which is
    the step that is silently wrong if you forget it: a half-transparent white
    stored unmultiplied renders as a bright halo.
    """
    out = bytearray()
    for r, g, b, a in image.getdata():
        out += bytes((a, r * a // 255, g * a // 255, b * a // 255))
    return zlib.compress(bytes(out), 9)


def encode_opaque(image, backdrop):
    """A PIL image as DefineBitsLossless format 5 data: (unused, R, G, B).

    The tag has no alpha channel, so a translucent source is resolved against
    the backdrop first. That is a lossy step and it is the reason it is stated
    out loud rather than done quietly.
    """
    out = bytearray()
    for r, g, b, a in image.getdata():
        if a != 255:
            r = (r * a + backdrop[0] * (255 - a)) // 255
            g = (g * a + backdrop[1] * (255 - a)) // 255
            b = (b * a + backdrop[2] * (255 - a)) // 255
        out += bytes((0xFF, r, g, b))
    return zlib.compress(bytes(out), 9)


def emit(code, data, long_header=False):
    """One tag, in the header form it came in.

    The short form is not always allowed: a bitmap definition tag must carry
    the long header even when its payload would fit in 62 bytes. Picking the
    form from the length alone silently demotes small replacements, and the
    client's own files never do it -- all 319 image tags across the three
    libraries use the long form, including payloads as small as 21 bytes.

    Carrying the original form through has a second benefit worth more than
    the first: every tag this tool does not touch comes back byte-identical,
    so a diff of input against output shows exactly the bitmaps that changed
    and nothing else.
    """
    if len(data) < 0x3F and not long_header:
        return struct.pack('<H', (code << 6) | len(data)) + data
    return struct.pack('<H', (code << 6) | 0x3F) + struct.pack('<I', len(data)) + data


def main():
    from PIL import Image
    src, dst = sys.argv[1], sys.argv[2]
    wanted = {}
    for arg in sys.argv[3:]:
        cid, path = arg.split('=', 1)
        wanted[int(cid)] = path

    raw = open(src, 'rb').read()
    _sig, version, _length, body = unwrap(raw)

    # The header up to the first tag is copied verbatim.
    from swftool import Reader
    r = Reader(body)
    r.rect()
    r.p += 4
    out = bytearray(body[:r.p])

    symbols_before = symbols_after = None
    replaced, kept = [], 0
    for code, _name, start, ds, de in tags(body):
        data = body[ds:de]
        # Six bytes of header means the long form; two means the short one.
        long_header = (ds - start) == 6
        if code == 76:
            symbols_before = bytes(data)
        if code in (LOSSLESS, LOSSLESS2):
            cid, fmt, w, h = struct.unpack_from('<HBHH', data, 0)
            if cid in wanted:
                if fmt != 5:
                    raise SystemExit('char %d is format %d, not the 32-bit one' % (cid, fmt))
                img = Image.open(wanted[cid]).convert('RGBA')
                if img.size != (w, h):
                    raise SystemExit('char %d is %dx%d, the replacement is %dx%d; '
                                     'the shape that fills with it expects the original size'
                                     % (cid, w, h, img.size[0], img.size[1]))
                if code == LOSSLESS2:
                    body_bytes = encode(img)
                    note = ''
                else:
                    body_bytes = encode_opaque(img, T.BACKDROP)
                    note = '  (opaque tag, flattened over the window face)'
                data = struct.pack('<HBHH', cid, 5, w, h) + body_bytes
                replaced.append((cid, w, h, len(data), note))
        else:
            kept += 1
        out += emit(code, data, long_header)

    rebuilt = wrap_fws(version, bytes(out))

    # Read our own output back before it goes anywhere near the game.
    _s2, _v2, _l2, body2 = unwrap(rebuilt)
    before = [(c, n) for c, n, _s, _a, _b in tags(body)]
    after = []
    for code, name, _start, ds2, de2 in tags(body2):
        after.append((code, name))
        if code == 76:
            symbols_after = bytes(body2[ds2:de2])
    assert before == after, 'the tag stream changed shape'
    assert symbols_before == symbols_after, 'SymbolClass differs; refusing to write'

    # The check that actually proves the docstring: every tag that was NOT
    # asked for comes back byte for byte. Comparing the tag stream's SHAPE
    # only proves the walk still works; comparing the bytes proves nothing
    # else moved. It became possible once emit() stopped choosing a header
    # form of its own.
    touched = set()
    for cid, _w, _h, _n, _note in replaced:
        touched.add(cid)
    spans_before = [(c, s, ds, de) for c, _n, s, ds, de in tags(body)]
    spans_after = [(c, s, ds, de) for c, _n, s, ds, de in tags(body2)]
    moved = []
    for i, ((ca, sa, dsa, dea), (cb, sb, dsb, deb)) in enumerate(zip(spans_before, spans_after)):
        if body[sa:dea] == body2[sb:deb]:
            continue
        # The character id is the first field of a define tag's DATA, so take
        # it from the data start the walk already gives. Working it out from
        # the header length is what broke the first version of this check:
        # a bitmap tag carries the long header even when its payload is tiny.
        cid = None
        if ca in (LOSSLESS, LOSSLESS2):
            cid = struct.unpack_from('<H', body, dsa)[0]
        if cid not in touched:
            moved.append((i, ca))
    if moved:
        raise SystemExit('%d tag(s) changed that were never asked for: %s'
                         % (len(moved), ', '.join('#%d tag %d' % m for m in moved[:6])))

    missing = set(wanted) - set(cid for cid, _w, _h, _n, _note in replaced)
    if missing:
        # A character that was asked for and never found means the file was
        # restyled less than the caller believes, and nothing else would say
        # so: the build prints a cheerful list of what it DID replace and the
        # control stays olive on screen. Twice today that was a path Git Bash
        # had mangled before Python ever saw it.
        raise SystemExit('%s has no replaceable bitmap for %s'
                         % (os.path.basename(src),
                            ', '.join('char %d' % c for c in sorted(missing))))

    open(dst, 'wb').write(rebuilt)
    for cid, w, h, size, note in replaced:
        print('  char %-4d %dx%-4d replaced (%d bytes)%s' % (cid, w, h, size, note))
    print('  checks   tag stream identical, SymbolClass byte-identical, '
          'every untouched tag byte for byte')
    print('  wrote    %s, %d bytes' % (dst, len(rebuilt)))


if __name__ == '__main__':
    main()
