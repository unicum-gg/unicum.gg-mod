"""A minimal SWF reader/writer, for one experiment: does a client library SWF
dropped in res_mods actually win over the packaged one?

The probe has to be unmistakable (so the answer is never "maybe I can't see it")
and structurally safe (so a failed probe cannot break the lobby). That rules out
re-authoring anything: the only edit here rewrites the RGB bytes of solid fill
styles IN PLACE, so every tag keeps its length and the file keeps its shape.
"""
import struct
import sys
import zlib

# The tags that carry fill styles we can recolour, and how wide their colours are.
SHAPE_TAGS = {2: 'DefineShape', 22: 'DefineShape2', 32: 'DefineShape3', 83: 'DefineShape4'}
TAG_NAMES = {
    0: 'End', 1: 'ShowFrame', 9: 'SetBackgroundColor', 12: 'DoAction',
    20: 'DefineBitsLossless', 21: 'DefineBitsJPEG2', 24: 'Protect',
    26: 'PlaceObject2', 34: 'DefineButton2', 36: 'DefineBitsLossless2',
    37: 'DefineEditText', 39: 'DefineSprite', 43: 'FrameLabel',
    46: 'DefineMorphShape', 48: 'DefineFont2', 56: 'ExportAssets',
    57: 'ImportAssets', 69: 'FileAttributes', 70: 'PlaceObject3',
    71: 'ImportAssets2', 75: 'DefineFont3', 76: 'SymbolClass',
    77: 'Metadata', 78: 'DefineScalingGrid', 82: 'DoABC',
    86: 'DefineSceneAndFrameLabelData', 88: 'DefineFontName',
}


class Reader(object):
    """Just enough bit-level reading to walk a shape's style arrays."""

    def __init__(self, data, pos=0):
        self.d = data
        self.p = pos
        self.bit = 0

    def u8(self):
        v = self.d[self.p]
        self.p += 1
        return v

    def u16(self):
        v = struct.unpack_from('<H', self.d, self.p)[0]
        self.p += 2
        return v

    def u32(self):
        v = struct.unpack_from('<I', self.d, self.p)[0]
        self.p += 4
        return v

    def align(self):
        self.bit = 0

    def bits(self, n):
        v = 0
        for _ in range(n):
            if self.bit == 0:
                self._byte = self.d[self.p]
                self.p += 1
                self.bit = 8
            self.bit -= 1
            v = (v << 1) | ((self._byte >> self.bit) & 1)
        return v

    def rect(self):
        self.align()
        n = self.bits(5)
        for _ in range(4):
            self.bits(n)
        self.align()


def unwrap(raw):
    """Return (signature, version, uncompressed body after the 8-byte header)."""
    sig = raw[:3].decode('ascii')
    version = raw[3]
    length = struct.unpack_from('<I', raw, 4)[0]
    if sig == 'FWS':
        body = raw[8:]
    elif sig == 'CWS':
        body = zlib.decompress(raw[8:])
    elif sig == 'ZWS':
        raise SystemExit('LZMA SWF not handled; this experiment does not need it')
    else:
        raise SystemExit('not a SWF: %r' % (raw[:3],))
    return sig, version, length, body


def wrap_fws(version, body):
    """Write an uncompressed SWF. The engine reads FWS: our own build already
    ships one it rewrote this way."""
    return b'FWS' + bytes([version]) + struct.pack('<I', 8 + len(body)) + body


def tags(body):
    """Walk the tag stream after the header's RECT + frame rate + frame count.

    Yields (code, name, header_start, data_start, data_end).
    """
    r = Reader(body)
    r.rect()          # frame size
    r.p += 2          # frame rate (8.8 fixed)
    r.p += 2          # frame count
    while r.p < len(body):
        start = r.p
        code_and_len = struct.unpack_from('<H', body, r.p)[0]
        r.p += 2
        code = code_and_len >> 6
        size = code_and_len & 0x3F
        if size == 0x3F:
            size = struct.unpack_from('<I', body, r.p)[0]
            r.p += 4
        data_start = r.p
        data_end = data_start + size
        if data_end > len(body):
            raise SystemExit('tag %d overruns the body' % code)
        yield code, TAG_NAMES.get(code, SHAPE_TAGS.get(code, 'tag%d' % code)), start, data_start, data_end
        r.p = data_end
        if code == 0:
            break


def fill_colour_offsets(body, code, data_start, data_end):
    """Absolute offsets of every SOLID fill style colour inside one shape tag.

    A DefineShape is: ShapeId (UI16), ShapeBounds (RECT), then -- for
    DefineShape4 only -- EdgeBounds (RECT), flags (UI8), then the
    FILLSTYLEARRAY. A solid fill is type 0x00 followed by RGB (shape 1/2) or
    RGBA (shape 3/4). We stop at the fill array: the line styles and the edge
    records are left strictly alone, which is what keeps this safe.
    """
    alpha = code in (32, 83)
    r = Reader(body, data_start)
    r.u16()                      # character id
    r.rect()                     # shape bounds
    if code == 83:
        r.rect()                 # edge bounds
        r.u8()                   # flags (UsesFillWindingRule, etc.)
    count = r.u8()
    if count == 0xFF:
        count = r.u16()
    out = []
    for _ in range(count):
        if r.p >= data_end:
            return out           # malformed or a style we do not model: give up
        kind = r.u8()
        if kind == 0x00:
            out.append(r.p)
            r.p += 4 if alpha else 3
        elif kind in (0x10, 0x12, 0x13):
            # gradient: MATRIX, then a gradient record we skip by parsing it
            r.align()
            n = r.bits(5)
            scale = r.bits(n) if r.bits(1) else 0  # has scale
            # The matrix is awkward; a gradient we cannot skip safely means we
            # stop here rather than risk mis-reading the rest.
            return out
        elif kind in (0x40, 0x41, 0x42, 0x43):
            r.u16()              # bitmap id
            return out           # a MATRIX follows; stop rather than guess
        else:
            return out
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    action = sys.argv[3] if len(sys.argv) > 3 else 'report'
    raw = open(src, 'rb').read()
    sig, version, length, body = unwrap(raw)
    print('%s: %s v%d, header length %d, body %d o' % (src, sig, version, length, len(body)))

    counts = {}
    shapes = []
    for code, name, start, ds, de in tags(body):
        counts[name] = counts.get(name, 0) + 1
        if code in SHAPE_TAGS:
            shapes.append((code, ds, de))
    print('tags:', ', '.join('%s=%d' % (k, v) for k, v in sorted(counts.items(), key=lambda kv: -kv[1])))

    offsets = []
    for code, ds, de in shapes:
        offsets += fill_colour_offsets(body, code, ds, de)
    print('shapes: %d, solid fills reachable: %d' % (len(shapes), len(offsets)))

    if action == 'report':
        from collections import Counter
        seen = Counter()
        for off in offsets:
            seen[bytes(body[off:off + 3])] += 1
        print('top solid colours (RGB, count):')
        for rgb, n in seen.most_common(12):
            print('   #%02X%02X%02X  x%d' % (rgb[0], rgb[1], rgb[2], n))
        return 0

    if action == 'magenta':
        out = bytearray(body)
        for off in offsets:
            out[off] = 0xFF      # R
            out[off + 1] = 0x00  # G
            out[off + 2] = 0xFF  # B
        assert len(out) == len(body), 'the edit must not change a single length'
        open(dst, 'wb').write(wrap_fws(version, bytes(out)))
        print('wrote %s: %d solid fills forced to #FF00FF, every tag length untouched' % (dst, len(offsets)))
        return 0

    raise SystemExit('unknown action %r' % action)


if __name__ == '__main__':
    sys.exit(main())
