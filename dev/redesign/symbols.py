"""List the exported symbols of a library SWF: the names a screen can ask for."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swftool import tags, unwrap


def read_symbols(body):
    out = []
    for code, _name, _start, ds, de in tags(body):
        if code != 76:
            continue
        count = struct.unpack_from('<H', body, ds)[0]
        p = ds + 2
        for _ in range(count):
            cid = struct.unpack_from('<H', body, p)[0]
            p += 2
            end = body.index(b'\x00', p)
            out.append((cid, body[p:end].decode('utf-8', 'replace')))
            p = end + 1
    return out


def main():
    raw = open(sys.argv[1], 'rb').read()
    _s, _v, _l, body = unwrap(raw)
    syms = read_symbols(body)
    needle = sys.argv[2].lower() if len(sys.argv) > 2 else ''
    print('%d exported symbols' % len(syms))
    for cid, name in sorted(syms, key=lambda s: s[1]):
        if needle and needle not in name.lower():
            continue
        print('  %-6d %s' % (cid, name))


if __name__ == '__main__':
    main()
