"""Every colour a shape tag carries, with the byte offset it lives at.

The magenta probe proved that the controls of these libraries are VECTOR art:
their look is fill styles and line styles, not bitmaps. So a restyle of a
control is a rewrite of those colours IN PLACE, which keeps every tag length
and therefore every byte offset in the file. That is the safest edit possible
on a format the client parses with its own reader.

The probe's parser gave up at the first gradient. This one does not: it models
MATRIX and GRADIENT properly, so a gradient's stops are reachable too, and the
line styles after the fill array are reachable as well. Without that, a
restyle leaves the olive behind on exactly the elements that use a gradient,
which is most of the raised ones.

Offsets are absolute in the uncompressed body, and each is (offset, nbytes)
where nbytes is 3 for RGB and 4 for RGBA.
"""
import struct

from swftool import Reader

SHAPE_TAGS = {2: 'DefineShape', 22: 'DefineShape2', 32: 'DefineShape3', 83: 'DefineShape4'}
MORPH_TAGS = {46: 'DefineMorphShape', 84: 'DefineMorphShape2'}


def matrix(r):
    r.align()
    if r.bits(1):
        n = r.bits(5)
        r.bits(n)
        r.bits(n)
    if r.bits(1):
        n = r.bits(5)
        r.bits(n)
        r.bits(n)
    n = r.bits(5)
    r.bits(n)
    r.bits(n)
    r.align()


def gradient(r, alpha, focal, out):
    r.align()
    head = r.u8()
    count = head & 0x0F
    for _ in range(count):
        r.u8()                      # ratio
        out.append((r.p, 4 if alpha else 3))
        r.p += 4 if alpha else 3
    if focal:
        r.p += 2                    # FIXED8 focal point


def fill_styles(r, alpha, out, refs=None):
    count = r.u8()
    if count == 0xFF:
        count = r.u16()
    for _ in range(count):
        kind = r.u8()
        if kind == 0x00:
            out.append((r.p, 4 if alpha else 3))
            r.p += 4 if alpha else 3
        elif kind in (0x10, 0x12, 0x13):
            matrix(r)
            gradient(r, alpha, kind == 0x13, out)
        elif kind in (0x40, 0x41, 0x42, 0x43):
            bid = r.u16()           # bitmap character id
            if refs is not None:
                refs.append(bid)
            matrix(r)
        else:
            raise ValueError('unknown fill style 0x%02X' % kind)


def line_styles(r, alpha, shape4, out):
    count = r.u8()
    if count == 0xFF:
        count = r.u16()
    for _ in range(count):
        r.u16()                     # width
        if not shape4:
            out.append((r.p, 4 if alpha else 3))
            r.p += 4 if alpha else 3
            continue
        flags = r.u16()
        # JoinStyle is bits 5-4 of the FIRST byte of LINESTYLE2's bit field,
        # and u16 is little-endian, so the first byte is the low byte of
        # `flags`. Reading (flags >> 6) takes StartCapStyle instead, which
        # skips the two-byte MiterLimitFactor on a square-capped stroke and
        # fails to skip it on a mitred one. Every colour offset after such a
        # record is then two bytes out, and an offset two bytes out is not a
        # colour: it is geometry, which recolour.py would overwrite.
        join = (flags >> 4) & 0x03
        has_fill = bool(flags & 0x08)
        if join == 2:
            r.u16()                 # miter limit factor
        if has_fill:
            kind = r.u8()
            if kind == 0x00:
                out.append((r.p, 4))
                r.p += 4
            elif kind in (0x10, 0x12, 0x13):
                matrix(r)
                gradient(r, True, kind == 0x13, out)
            elif kind in (0x40, 0x41, 0x42, 0x43):
                r.u16()
                matrix(r)
            else:
                raise ValueError('unknown line fill 0x%02X' % kind)
        else:
            out.append((r.p, 4))
            r.p += 4


def colours(body, code, data_start, refs=None, data_end=None):
    """(offset, width) of every colour in one shape tag, or None if unparsable.

    None rather than a partial list on purpose: a half-read style array means
    the offsets after it are guesses, and writing a guessed offset corrupts
    geometry instead of colour.
    """
    alpha = code in (32, 83)
    out = []
    try:
        r = Reader(body, data_start)
        r.u16()
        r.rect()
        if code == 83:
            r.rect()
            r.u8()
        fill_styles(r, alpha, out, refs)
        line_styles(r, alpha, code == 83, out)
    except (ValueError, IndexError, struct.error):
        return None
    if data_end is not None:
        # A misparse does not usually raise: it walks off into the shape
        # records and keeps returning plausible offsets. Running past the end
        # of the tag is the one symptom it cannot hide, so it is checked, and
        # the whole list is thrown away rather than the offending entry: once
        # the walk is lost, every offset after it is a guess too.
        if any(off + width > data_end for off, width in out):
            return None
    return out


def read(body, off, width):
    if width == 3:
        return (body[off], body[off + 1], body[off + 2], 255)
    return (body[off], body[off + 1], body[off + 2], body[off + 3])
