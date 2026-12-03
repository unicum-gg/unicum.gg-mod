"""Which drawings one exported symbol is actually made of.

A restyle has to touch the art of a control and nothing else, so the first
question is which characters a symbol owns. A DefineSprite places other
characters, which place others again; the leaves are the shapes and the
bitmaps, and those are what gets redrawn.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swftool import Reader, SHAPE_TAGS, TAG_NAMES, tags, unwrap

BITMAPS = {6: 'DefineBits', 20: 'DefineBitsLossless', 21: 'DefineBitsJPEG2',
           35: 'DefineBitsJPEG3', 36: 'DefineBitsLossless2'}
TEXTS = {11: 'DefineText', 33: 'DefineText2', 37: 'DefineEditText'}
SPRITES = {39: 'DefineSprite'}
BUTTONS = {7: 'DefineButton', 34: 'DefineButton2'}


def character_id(code, body, ds):
    """Every define tag opens with the character it defines."""
    # Tags that carry a character id but MODIFY rather than define it: letting
    # one of these into the map overwrites the real definition, and the walk
    # then finds a scaling grid where a sprite should be.
    if code in (0, 1, 9, 43, 56, 69, 76, 77, 78, 82, 86, 88):
        return None
    try:
        return struct.unpack_from('<H', body, ds)[0]
    except struct.error:
        return None


def placed_in_sprite(body, ds, de):
    """The characters a DefineSprite's own tag stream places."""
    r = Reader(body, ds)
    r.u16()   # sprite id
    r.u16()   # frame count
    out = []
    pos = r.p
    while pos < de:
        header, = struct.unpack_from('<H', body, pos)
        code, size = header >> 6, header & 0x3F
        head = 2
        if size == 0x3F:
            size, = struct.unpack_from('<I', body, pos + 2)
            head = 6
        start = pos + head
        if code in (4, 26, 70):          # PlaceObject, 2, 3
            try:
                if code == 4:
                    # PlaceObject: CharacterId, Depth.
                    out.append(struct.unpack_from('<H', body, start)[0])
                else:
                    # PlaceObject2: Flags(1) Depth(2) [CharacterId(2)]
                    # PlaceObject3: Flags(1) Flags2(1) Depth(2) [CharacterId(2)]
                    # The depth is what sits between the flags and the id, and
                    # forgetting it reads the depth as the character.
                    flags = body[start]
                    off = start + (4 if code == 70 else 3)
                    if flags & 0x02:        # PlaceFlagHasCharacter
                        out.append(struct.unpack_from('<H', body, off)[0])
            except struct.error:
                pass
        elif code in (7, 34):             # a button defines its own states
            pass
        pos = start + size
        if code == 0:
            break
    return out


def main():
    want = int(sys.argv[2]) if len(sys.argv) > 2 else 159
    raw = open(sys.argv[1], 'rb').read()
    _sig, _ver, _len, body = unwrap(raw)

    define, kind, sprite_span = {}, {}, {}
    for code, name, start, ds, de in tags(body):
        cid = character_id(code, body, ds)
        if cid is None:
            continue
        if cid in define:
            continue        # first definition wins, as the player does
        define[cid] = (code, ds, de)
        kind[cid] = TAG_NAMES.get(code, SHAPE_TAGS.get(code, 'tag%d' % code))
        if code in SPRITES:
            sprite_span[cid] = (ds, de)

    seen, order, stack = set(), [], [want]
    while stack:
        cid = stack.pop()
        if cid in seen or cid not in define:
            continue
        seen.add(cid)
        order.append(cid)
        if cid in sprite_span:
            ds, de = sprite_span[cid]
            stack += placed_in_sprite(body, ds, de)

    buckets = {}
    for cid in order:
        buckets.setdefault(kind.get(cid, '?'), []).append(cid)

    print('symbol %d pulls in %d characters' % (want, len(order)))
    for k in sorted(buckets, key=lambda k: -len(buckets[k])):
        ids = buckets[k]
        print('  %-22s %3d   %s%s' % (k, len(ids), ids[:14], ' ...' if len(ids) > 14 else ''))

    art = [c for c in order if define[c][0] in BITMAPS or define[c][0] in SHAPE_TAGS]
    print()
    print('ART TO REDRAW: %d characters' % len(art))
    for cid in art:
        code, ds, de = define[cid]
        print('   char %-5d %-20s %6d bytes' % (cid, kind[cid], de - ds))


if __name__ == '__main__':
    main()
