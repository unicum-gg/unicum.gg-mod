"""Every nine-slice grid the library declares, by character.

A bitmap under a scaling grid keeps its corners and edges crisp at any size.
One without it is stretched whole, so a one-pixel border drawn into it smears
the moment the control is wider than the art. Which of the two a control is
decides how its replacement has to be drawn.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swftool import unwrap, tags, Reader


def rect(data, pos):
    r = Reader(data, pos)
    r.align()
    n = r.bits(5)
    vals = [r.bits(n) for _ in range(4)]
    # SB is signed; these grids are all positive, but sign-extend anyway.
    out = []
    for v in vals:
        if n and (v >> (n - 1)) & 1:
            v -= 1 << n
        out.append(v / 20.0)
    return out


def main():
    raw = open(sys.argv[1], 'rb').read()
    _s, _v, _l, body = unwrap(raw)
    want = set(int(a) for a in sys.argv[2:])
    for code, _name, _start, ds, de in tags(body):
        if code != 78:
            continue
        cid = struct.unpack_from('<H', body, ds)[0]
        if want and cid not in want:
            continue
        x0, x1, y0, y1 = rect(body, ds + 2)
        print('  char %-5d grid left %g right %g top %g bottom %g' % (cid, x0, x1, y0, y1))


if __name__ == '__main__':
    main()
