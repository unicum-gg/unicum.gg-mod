# -*- coding: utf-8 -*-
"""Which replacements are BIGGER than the art they replace, by symbol.

`audit.py` asks the library what is still the old palette. This asks the
opposite question, and it exists because nobody asked it for three months: a
replacement can carry the right colours, sit in the right bitmap, pass every
check here, and still be visibly fatter than the drawing it stands in for.

The measurement needs no calibration and no screenshot, because it is the
SAME bitmap in both cases: the client's art fills some box inside it and ours
fills another. Reported on 2026-12-05 after a sub-tab plate had grown from
the client's 25 rows to 33, and the report that said "a height problem" was
read for an hour as "there is a gap around it" when it meant "it is taller".

    python dev/redesign/audit_size.py            # every library, worst first
    python dev/redesign/audit_size.py --html out.html

THE BOX IS NOT THE WHOLE MEASUREMENT, and the slider handle is why. Its
bitmap is 20x28; the client draws a 7x14 opaque block in the middle of it and
fills every remaining pixel with a drop shadow that reaches all four edges.
A bounding box over anything above alpha 8 therefore answers "20 by 28" for
the client and "20 by 28" for a replacement that is a solid rectangle, and
this audit printed `+0` for a handle eight times too heavy. Reported on
2026-12-05 as the handle still being enormous after the box said it matched.

So each drawing is weighed as well as bounded: INK is the mean alpha over the
whole bitmap, which a shadow cannot fake, and the ratio between the two is
what catches a replacement that fills a box the original only grazes. The box
catches a drawing that grew; the ink catches one that got heavier. Neither
subsumes the other, so both are printed.

WHAT A DIFFERENCE MEANS, and it is not always a fault. The restyle departs
from the original on purpose in places: a state the client draws as a whisper
and the modern kit draws as a plate will legitimately fill more. So this
prints the number and ranks it; it does not judge. What it is for is making
sure every departure is one somebody chose.
"""
import os
import struct
import sys
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image  # noqa: E402

from build import BITMAPS, PACKAGES, SOURCES  # noqa: E402
from swftool import tags  # noqa: E402
from symbols import read_symbols  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build')
#: Below this the difference is antialiasing, not a decision.
NOTABLE = 2


def client_art(library):
    """Every DefineBitsLossless2 of a library, as RGBA, straight from the pkg."""
    z = zipfile.ZipFile(os.path.join(PACKAGES, SOURCES[library]))
    raw = z.read('gui/flash/' + library)
    body = zlib.decompress(raw[8:]) if raw[:3] == b'CWS' else raw[8:]
    out = {}
    for code, _name, _start, ds, de in tags(body):
        if code not in (20, 36):
            continue
        cid, fmt = struct.unpack_from('<HB', body, ds)
        if fmt != 5:
            continue
        w, h = struct.unpack_from('<HH', body, ds + 3)
        data = zlib.decompress(body[ds + 7:de])
        im = Image.new('RGBA', (w, h))
        px = im.load()
        stride = ((w * 4) + 3) & ~3
        for y in range(h):
            for x in range(w):
                o = y * stride + x * 4
                a = data[o]
                if a:
                    px[x, y] = (min(255, data[o + 1] * 255 // a),
                                min(255, data[o + 2] * 255 // a),
                                min(255, data[o + 3] * 255 // a), a)
        out[cid] = im
    return out, dict((c, n) for c, n in read_symbols(body))


def box(im, floor=8):
    """(left, top, right, bottom, rows, cols) of what the drawing really covers."""
    w, h = im.size
    px = im.load()
    xs = [x for x in range(w) if any(px[x, y][3] > floor for y in range(h))]
    ys = [y for y in range(h) if any(px[x, y][3] > floor for x in range(w))]
    if not xs or not ys:
        return None
    return (xs[0], ys[0], w - 1 - xs[-1], h - 1 - ys[-1],
            ys[-1] - ys[0] + 1, xs[-1] - xs[0] + 1)


def rows(im, floor=8):
    """Rows covered down the MIDDLE column, which is what a plate's height is."""
    w, h = im.size
    px = im.load()
    return len([y for y in range(h) if px[w // 2, y][3] > floor])


def ink(im):
    """The mean alpha over the whole bitmap, 0 to 1: how much of it is drawn.

    Deliberately not restricted to the box. The point is to compare the same
    bitmap's two drawings by weight, and a shadow that reaches the edges is
    part of the client's weight exactly as a plate that reaches them is part
    of ours.
    """
    px = im.load()
    w, h = im.size
    return sum(px[x, y][3] for y in range(h) for x in range(w)) / float(w * h * 255)


#: How many times heavier than the client's own drawing a replacement has to
#: be before it is worth a line. 1.5, because the departures this restyle
#: makes on purpose -- a hover state the client whispers and the kit states --
#: land between 1.1 and 1.4, and the slider handle lands at 4.
HEAVY = 1.5


def compare():
    found = []
    for library in sorted(BITMAPS):
        if not BITMAPS[library]:
            continue
        art, names = client_art(library)
        for cid, png in sorted(BITMAPS[library].items()):
            path = os.path.join(OUT, png)
            if not os.path.isfile(path) or cid not in art:
                continue
            theirs, mine = art[cid], Image.open(path).convert('RGBA')
            tb, mb = box(theirs), box(mine)
            if tb is None or mb is None:
                continue
            found.append({
                'library': library, 'cid': cid, 'png': png,
                'size': theirs.size,
                'their_rows': tb[4], 'my_rows': mb[4],
                'their_cols': tb[5], 'my_cols': mb[5],
                'their_mid': rows(theirs), 'my_mid': rows(mine),
                'd_rows': mb[4] - tb[4], 'd_cols': mb[5] - tb[5],
                'd_mid': rows(mine) - rows(theirs),
                'their_ink': ink(theirs), 'my_ink': ink(mine),
                'name': names.get(cid, ''),
            })
    for f in found:
        f['heft'] = (f['my_ink'] / f['their_ink']) if f['their_ink'] else 0.0
    return found


def main():
    found = compare()
    fat = [f for f in found if f['d_rows'] >= NOTABLE or f['d_cols'] >= NOTABLE
           or f['d_mid'] >= NOTABLE or f['heft'] >= HEAVY]
    fat.sort(key=lambda f: -max(f['heft'] * 1000,
                                max(f['d_rows'], f['d_mid']) * 1000 + f['d_cols']))

    print('%d replacements measured, %d bigger or heavier than the art they '
          'replace\n' % (len(found), len(fat)))
    print('%-28s %-6s %-9s %-13s %-13s %-15s %s'
          % ('library', 'char', 'bitmap', 'rows them/us', 'cols them/us',
             'ink them/us', 'symbol'))
    for f in fat:
        print('%-28s %-6s %-9s %3d / %-3d %-4s %3d / %-3d %-4s %4.2f/%4.2f %-5s %s'
              % (f['library'][:28], f['cid'], '%dx%d' % f['size'],
                 f['their_rows'], f['my_rows'], '%+d' % f['d_rows'],
                 f['their_cols'], f['my_cols'], '%+d' % f['d_cols'],
                 f['their_ink'], f['my_ink'],
                 'x%.1f' % f['heft'] if f['heft'] >= HEAVY else '',
                 f['name']))
    if '--html' in sys.argv:
        write_html(found, fat, sys.argv[sys.argv.index('--html') + 1])


def write_html(found, fat, path):
    import base64
    import io as _io
    art_cache = {}

    def uri(im):
        b = _io.BytesIO()
        im.save(b, 'PNG')
        return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode()

    rowsout = []
    for f in fat:
        if f['library'] not in art_cache:
            art_cache[f['library']] = client_art(f['library'])[0]
        theirs = art_cache[f['library']][f['cid']]
        mine = Image.open(os.path.join(OUT, f['png'])).convert('RGBA')
        rowsout.append(
            u'<div class="r"><h3>%s <span class="c">char %s &middot; %dx%d &middot; %s</span></h3>'
            u'<div class="p"><figure><figcaption>client</figcaption><img src="%s">'
            u'<div class="m">%d lignes &middot; %d colonnes &middot; encre %.2f</div></figure>'
            u'<figure><figcaption>nous</figcaption><img src="%s">'
            u'<div class="m %s">%d lignes (%+d) &middot; %d colonnes (%+d) &middot; '
            u'encre %.2f (x%.1f)</div></figure></div></div>'
            % (f['name'] or f['library'], f['cid'], f['size'][0], f['size'][1], f['library'],
               uri(theirs), f['their_rows'], f['their_cols'], f['their_ink'],
               uri(mine),
               'bad' if (f['d_rows'] >= NOTABLE or f['heft'] >= HEAVY) else '',
               f['my_rows'], f['d_rows'], f['my_cols'], f['d_cols'],
               f['my_ink'], f['heft']))

    html = u'''<!doctype html>
<meta charset="utf-8"><title>Ce qui a grossi</title>
<style>
 body{margin:0;padding:28px;background:#17181a;color:#ede6d9;
      font:14px/1.5 "Segoe UI Variable Text",system-ui,sans-serif}
 h1{font-size:22px;margin:0 0 6px} .s{color:#8e867d;margin:0 0 20px;max-width:88ch}
 .bar{position:sticky;top:0;background:#17181a;padding:10px 0 14px;border-bottom:1px solid #3f4041;
      margin-bottom:24px;z-index:5}
 button{background:#232527;color:#ede6d9;border:1px solid #3f4041;border-radius:3px;
        padding:6px 12px;font:inherit;cursor:pointer;margin-right:6px}
 button[aria-pressed=true]{background:#3a3d40;border-color:#5a5d60}
 .r{margin:0 0 20px;border:1px solid #3f4041;border-radius:4px;padding:12px 14px 14px}
 h3{font-size:14px;font-weight:600;margin:0 0 10px;color:#b2afab}
 .c{color:#8e867d;font-weight:400;font-size:12px}
 .p{display:flex;gap:18px;align-items:flex-start}
 figure{margin:0;flex:0 0 auto}
 figcaption{color:#8e867d;font-size:11px;text-transform:uppercase;letter-spacing:.08em;margin-bottom:5px}
 img{display:block;image-rendering:pixelated;max-width:none;width:auto;outline:1px dashed #55585b}
 .m{color:#8e867d;font-size:11px;margin-top:5px;font-variant-numeric:tabular-nums}
 .m.bad{color:#ee7000}
 body.hangar .r{background:linear-gradient(170deg,#4a3a2c,#2a2320 60%,#211d1b)}
 body.light .r{background:#cfc8bd}
 body.zoom img{zoom:3}
</style>
<h1>Ce qui a grossi</h1>
<p class="s">__N__ remplacements mesures, __F__ plus gros que le dessin qu'ils remplacent, les pires
d'abord. La mesure ne demande aucune calibration : c'est le MEME bitmap des deux cotes, seule la
surface couverte change. Un ecart n'est pas forcement une faute, mais il doit etre un choix.</p>
<div class="bar">
 <button id="g0" aria-pressed="true">fond neutre</button>
 <button id="g1" aria-pressed="false">fond hangar</button>
 <button id="g2" aria-pressed="false">fond clair</button>
 <button id="z" aria-pressed="false">agrandir x3</button>
</div>
__ROWS__
<script>
 const b=document.body,g=[g0,g1,g2];
 g.forEach((btn,i)=>btn.onclick=()=>{b.classList.remove('hangar','light');
  if(i===1)b.classList.add('hangar'); if(i===2)b.classList.add('light');
  g.forEach((o,j)=>o.setAttribute('aria-pressed',String(i===j)));});
 z.onclick=()=>z.setAttribute('aria-pressed',String(b.classList.toggle('zoom')));
</script>'''
    html = (html.replace('__N__', str(len(found))).replace('__F__', str(len(fat)))
                .replace('__ROWS__', ''.join(rowsout)))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)
    print('\nwrote %s' % path)


if __name__ == '__main__':
    main()
