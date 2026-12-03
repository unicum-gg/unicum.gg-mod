"""Rewrite the colours of a VECTOR control, in place, byte for byte.

Not every control in these libraries is made of bitmaps. A `FieldSet`, the box
drawn round a group of settings, is one shape with one solid fill, and the
olive it is drawn in lives in four bytes of a DefineShape tag. Replacing a
bitmap cannot reach it; this can.

The edit is deliberately the smallest one the format allows. It writes over
the four bytes of a fill or line colour and touches nothing else, so every tag
keeps its length, every character id keeps its meaning, and the file keeps the
exact shape the client's own parser expects. The tool refuses to write unless
the output is the same length as the input, which is the invariant that makes
that claim checkable rather than merely intended.

Usage:

    python recolour.py in.swf out.swf FieldSet:323023FF=D9D9D914

reads as: in every shape reachable from the exported symbol `FieldSet`,
replace the colour #323023 at alpha 255 with #D9D9D9 at alpha 20.

The target may also be the word `neutral`, which means the same colour with
its hue removed and its value untouched. That is for the places the modern kit
has no opinion about -- a dashed rule, a list item's ground -- where choosing
a replacement would be inventing and keeping the olive is the only thing worse.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from swftool import tags, unwrap, wrap_fws  # noqa: E402
from styles import SHAPE_TAGS, colours, read  # noqa: E402
from symbols import read_symbols  # noqa: E402
from census import build, walk  # noqa: E402
import kit  # noqa: E402


def parse(arg):
    name, rest = arg.split(':', 1)
    old, new = rest.split('=', 1)
    old = rgba(old)
    if new.strip().lower() == 'neutral':
        return name, old, kit.neutral_of(old) + (old[3],)
    return name, old, rgba(new)


def rgba(text):
    text = text.lstrip('#')
    if len(text) == 6:
        text += 'FF'
    if len(text) != 8:
        raise SystemExit('expected RRGGBB or RRGGBBAA, got %r' % text)
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4, 6))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    rules = [parse(a) for a in sys.argv[3:]]
    if not rules:
        raise SystemExit('nothing to do: give at least one Symbol:old=new')

    raw = open(src, 'rb').read()
    _sig, version, _length, body = unwrap(raw)
    define, sprites = build(body)
    syms = dict((n, c) for c, n in read_symbols(body))

    out = bytearray(body)
    done = []
    written = []
    for name, old, new in rules:
        if name not in syms:
            raise SystemExit('%s exports no symbol %r' % (os.path.basename(src), name))
        hits = 0
        for cid in walk(define, sprites, body, [syms[name]]):
            code, ds, de = define[cid]
            if code not in SHAPE_TAGS:
                continue
            found = colours(body, code, ds, None, de)
            if not found:
                continue
            for off, width in found:
                if read(body, off, width) != old:
                    continue
                out[off] = new[0]
                out[off + 1] = new[1]
                out[off + 2] = new[2]
                written.append((off, width))
                if width == 4:
                    out[off + 3] = new[3]
                elif new[3] != 255:
                    # An RGB fill has nowhere to put an alpha. Saying so beats
                    # writing the colour and silently dropping the opacity,
                    # which is the whole intent of the change.
                    raise SystemExit('char %d stores RGB only; %r cannot carry alpha %d'
                                     % (cid, name, new[3]))
                hits += 1
        if hits == 0:
            # A rule that matches nothing is a mistake every time, and a silent
            # one: the library looks restyled and the control is still olive.
            # The usual cause is the alpha -- #2B2B20 at alpha 177 is not the
            # same fill as #2B2B20 at 255, and the shorthand assumes 255.
            raise SystemExit('%s: no fill of %r is #%02X%02X%02X at alpha %d'
                             % (os.path.basename(src), name, old[0], old[1], old[2], old[3]))
        done.append((name, old, new, hits))

    # The length check this used to end on could not fail: `out` is only ever
    # mutated by single-index assignment, so it cannot change size, and the
    # tag walk advances by each tag's own length field, so the stream cannot
    # change shape either. Both were true by construction and proved nothing.
    #
    # What CAN go wrong is the only thing worth checking: whether the offset
    # the parser handed over was a colour at all. So compare the two bodies
    # byte for byte and require every difference to sit inside a span this
    # run meant to write. A misparsed shape would put the write in the middle
    # of a coordinate, and that is exactly what this catches.
    wrote = set()
    for off, width in written:
        wrote.update(range(off, off + width))
    stray = [i for i in range(len(body)) if out[i] != body[i] and i not in wrote]
    if stray:
        raise SystemExit('%d byte(s) changed outside any colour, first at %d; '
                         'the shape parser is lost and nothing was written'
                         % (len(stray), stray[0]))
    rebuilt = wrap_fws(version, bytes(out))

    # Read our own output back before it goes anywhere near the game.
    _s2, _v2, _l2, body2 = unwrap(rebuilt)
    before = [(c, n, de - ds) for c, n, _s, ds, de in tags(body)]
    after = [(c, n, de - ds) for c, n, _s, ds, de in tags(body2)]
    if before != after:
        raise SystemExit('the tag stream changed shape; refusing to write')

    open(dst, 'wb').write(rebuilt)
    for name, old, new, hits in done:
        print('  %-14s #%02X%02X%02X a%-3d -> #%02X%02X%02X a%-3d   %d fill%s'
              % (name, old[0], old[1], old[2], old[3], new[0], new[1], new[2], new[3],
                 hits, '' if hits == 1 else 's'))
    print('  checks   every changed byte sits inside a colour this run meant to write')
    print('  wrote    %s, %d bytes' % (dst, len(rebuilt)))


if __name__ == '__main__':
    main()
