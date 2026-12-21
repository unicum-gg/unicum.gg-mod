# -*- coding: utf-8 -*-
"""The HTML of the badge board: board.py's model, drawn.

Self contained on purpose. Every badge is the PNG the mod wrote, inlined as a
data URI, so the page can be opened from anywhere and still shows the bytes a
player's client would load rather than a browser's idea of them.

The page is dark because the badges are: white text on a colour band, drawn
to sit on the client's own panels. On white they would read as something the
mod does not draw.
"""
from __future__ import absolute_import

import base64
import os
import re

#: `badge_files.IMG`, read back. Captures the resource path and the size the
#: markup declares, which is what the surfaces lay out against: a page that
#: let the browser size the image instead would hide a badge whose declared
#: width and real width disagree.
_IMG = re.compile(r'<IMG\s+SRC="img://([^"]+)"\s+width="(\d+)"\s+height="(\d+)"[^>]*/?>',
                  re.IGNORECASE)

#: `badges._DIM`, the grey text a figure falls back to.
_FONT = re.compile(r'<font[^>]*color="(#[0-9a-fA-F]{6})"[^>]*>(.*?)</font>',
                   re.IGNORECASE | re.DOTALL)

STYLE = u'''
:root { --ink:#e8e6e1; --dim:#8a8a8a; --panel:#1b1d21; --edge:#2b2f36;
        --ground:#121417; --warn:#d7b600; }
* { box-sizing:border-box; }
body { margin:0; background:var(--ground); color:var(--ink); font:13px/1.55
       "Segoe UI",system-ui,sans-serif; }
main { max-width:1180px; margin:0 auto; padding:32px 20px 96px; }
h1 { font-size:22px; margin:0 0 4px; letter-spacing:-.01em; }
h2 { font-size:16px; margin:44px 0 6px; padding-bottom:6px;
     border-bottom:1px solid var(--edge); }
h3 { font-size:13px; margin:22px 0 8px; color:var(--dim);
     text-transform:uppercase; letter-spacing:.08em; font-weight:600; }
p, li { max-width:72ch; }
.lede { color:var(--dim); margin:0 0 24px; }
code, .mono { font-family:ui-monospace,"Cascadia Mono",Consolas,monospace;
              font-size:11px; }
.meta { display:flex; flex-wrap:wrap; gap:8px 28px; padding:12px 14px;
        background:var(--panel); border:1px solid var(--edge); border-radius:4px;
        margin:0 0 8px; }
.meta div { font-size:11px; }
.meta b { display:block; color:var(--dim); font-weight:600;
          text-transform:uppercase; letter-spacing:.07em; font-size:10px; }
table { border-collapse:collapse; width:100%; margin:8px 0 4px; }
th, td { text-align:left; padding:6px 10px; border-bottom:1px solid var(--edge);
         vertical-align:middle; }
th { font-size:10px; text-transform:uppercase; letter-spacing:.07em;
     color:var(--dim); font-weight:600; }
td.num { text-align:right; font-family:ui-monospace,Consolas,monospace;
         font-size:11px; font-variant-numeric:tabular-nums; }
.row { background:var(--panel); border:1px solid var(--edge); border-radius:3px;
       padding:7px 10px; display:inline-block; min-width:260px; }
.row.right { text-align:right; }
.badge { image-rendering:pixelated; vertical-align:middle; }
.dim { color:var(--dim); font-family:ui-monospace,Consolas,monospace; }
.empty { color:#5a5f66; font-style:italic; font-size:11px; }
.note { color:var(--warn); font-size:11px; margin:6px 0 0; }
.swatch { display:inline-block; width:11px; height:11px; border-radius:2px;
          vertical-align:middle; margin-right:6px; border:1px solid #00000055; }
.grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr));
        gap:10px; margin:10px 0; }
.card { background:var(--panel); border:1px solid var(--edge); border-radius:4px;
        padding:10px 12px; }
.card b { display:block; font-size:11px; margin-bottom:6px; }
.card .mono { color:var(--dim); display:block; margin-top:6px;
              word-break:break-all; }
.zoom { position:sticky; top:0; z-index:5; background:var(--ground);
        padding:10px 0; border-bottom:1px solid var(--edge);
        display:flex; gap:8px; align-items:center; margin-bottom:18px; }
button { background:var(--panel); color:var(--ink); border:1px solid var(--edge);
         border-radius:3px; padding:5px 12px; font:inherit; font-size:11px;
         cursor:pointer; }
button[aria-pressed="true"] { border-color:var(--ink); }
.tag { display:inline-block; font-size:10px; padding:1px 6px; border-radius:2px;
       border:1px solid var(--edge); color:var(--dim); margin-left:6px;
       text-transform:uppercase; letter-spacing:.06em; }
.tag.gameface { color:var(--warn); border-color:var(--warn); }
@media (max-width:640px) { .meta { flex-direction:column; } }
'''

SCRIPT = u'''
const marks = document.querySelectorAll('.badge');
const sizes = [...marks].map(m => [+m.dataset.w, +m.dataset.h]);
function zoom(factor, button) {
  marks.forEach((m, i) => {
    m.style.width = (sizes[i][0] * factor) + 'px';
    m.style.height = (sizes[i][1] * factor) + 'px';
  });
  document.querySelectorAll('.zoom button').forEach(b =>
    b.setAttribute('aria-pressed', String(b === button)));
}
document.querySelectorAll('.zoom button').forEach(b =>
  b.addEventListener('click', () => zoom(+b.dataset.factor, b)));
'''


def _data_uri(roots, res_path):
    """An image's bytes as a data URI, found by name in one of `roots`.

    Two folders, because a row carries two kinds of image: the badges this
    run drew into a scratch folder, and the flags that were rasterised ahead
    of time and installed into the game. The client resolves both through one
    resource tree, so the markup gives no hint which is which.
    """
    name = res_path.rsplit('/', 1)[-1]
    for root in roots:
        path = os.path.join(root, name)
        if os.path.isfile(path):
            with open(path, 'rb') as handle:
                return 'data:image/png;base64,' + base64.b64encode(handle.read())
    return None


def inline(markup, roots):
    """Scaleform htmlText as browser HTML, every badge inlined.

    Sizes come from the markup, never from the file: a surface lays its row
    out against the width the tag declares, so that is the width the page has
    to show. The two disagreeing is a defect this page should be able to
    show, not one it should quietly correct.
    """
    if not markup:
        return u'<span class="empty">nothing at all</span>'

    def image(match):
        found = _data_uri(roots, match.group(1))
        if found is None:
            return u'<span class="empty">[missing %s]</span>' % match.group(1)
        return (u'<img class="badge" src="%s" width="%s" height="%s" '
                u'data-w="%s" data-h="%s" alt="">'
                % (found, match.group(2), match.group(3),
                   match.group(2), match.group(3)))

    out = _IMG.sub(image, markup)
    out = _FONT.sub(lambda m: u'<span class="dim" style="color:%s">%s</span>'
                    % (m.group(1), m.group(2)), out)
    return out.replace(u'\t', u'<span class="empty"> \\t </span>')


def _row(markup, roots, right=False):
    return u'<div class="row%s">%s</div>' % (u' right' if right else u'',
                                             inline(markup, roots))


def _head(model):
    settings = model['settings']
    widths = model['widths']
    return u'''<h1>Every badge, and every surface that draws one</h1>
<p class="lede">Drawn by the mod's own code, not imitated: the badges below are
the PNG bytes <code>badge_png</code> writes into a player's game folder, and
each row was composed by calling the same methods, in the same order, with the
same column widths as the surface it stands for.</p>
<div class="meta">
<div><b>scales</b>%s</div>
<div><b>metric</b>%s</div>
<div><b>window</b>%s</div>
<div><b>win rate</b>%s</div>
<div><b>max flags</b>%s</div>
<div><b>columns measured</b>rating %s, win rate %s, battles %s</div>
<div><b>row width</b>%s px</div>
</div>''' % (os.path.basename(model['scales_from']), settings.get('metric'),
             settings.get('window'),
             'one decimal' if settings.get('winrateDecimal') else 'whole percent',
             settings.get('maxFlags'), widths.get('rating', 0),
             widths.get('winrate', 0), widths.get('battles', 0),
             model['row_width'])


def _zoom():
    return (u'<div class="zoom"><span class="mono">zoom</span>'
            u'<button data-factor="1" aria-pressed="true">x1, actual size</button>'
            u'<button data-factor="3">x3</button>'
            u'<button data-factor="6">x6</button></div>')


def _lexicon(model):
    out = [u'<h2>The lexicon</h2>',
           u'<p class="lede">Every band of every scale the site serves, read off '
           u'the scales themselves rather than listed here. A badge is 12&nbsp;px '
           u'tall, 3&nbsp;px of padding either side, 6&nbsp;px a digit and '
           u'2&nbsp;px between thousands.</p>']
    for scale in model['lexicon']:
        out.append(u'<h3>%s <span class="tag">%s</span></h3>'
                   % (scale['scale'], scale['unit'] or '?'))
        out.append(u'<table><tr><th>band</th><th>from</th><th>to</th>'
                   u'<th>hex</th><th>badge</th><th>width</th></tr>')
        for band in scale['bands']:
            drift = (u'<span class="note">painted %s</span>' % band['painted']
                     if band['painted'] and band['painted'].lower() != (band['hex'] or '').lower()
                     else u'')
            out.append(u'<tr><td>%s</td><td class="num">%s</td><td class="num">%s</td>'
                       u'<td class="mono"><span class="swatch" style="background:%s"></span>%s%s</td>'
                       u'<td>%s</td><td class="num">%s</td></tr>'
                       % (band['label'], _or(band['from']), _or(band['to']),
                          band['hex'], band['hex'], drift,
                          inline(band['markup'], model['roots']),
                          _declared(band['markup'])))
        out.append(u'</table>')
    return u''.join(out)


def _or(value):
    return u'&mdash;' if value is None else (u'%g' % value)


def _declared(markup):
    """The width the markup declares, which is what a row is laid out against."""
    found = _IMG.search(markup or u'')
    return found.group(2) if found else u'&mdash;'


def _absences(model, rows):
    out = [u'<h2>The three absences</h2>',
           u'<p class="lede">A row with no figure has three different reasons, '
           u'and the UNK work gave each its own word. They are drawn on one grey '
           u'band, so the reader is told which reason applies but never which of '
           u'the three words means what.</p>', u'<div class="grid">']
    for word, why, markup in rows:
        out.append(u'<div class="card"><b>%s</b>%s<span class="mono">%s</span></div>'
                   % (why, inline(markup, model['roots']), word))
    out.append(u'</div>')
    return u''.join(out)


def _surfaces(model, sections):
    defaults = model.get('defaults') or {}
    out = [u'<h2>The surfaces</h2>',
           u'<p class="lede">One dropdown per surface in the settings window '
           u'suggests six of the same thing. Underneath there are five ways of '
           u'building a row, and the rows below are each built by the real one. '
           u'Every surface is drawn here with its rating turned ON, so the '
           u'compositions can be compared; what each ships with is noted '
           u'beside it.</p>']
    for title, module, kind, what, rows in sections:
        tag = u'<span class="tag %s">%s</span>' % (kind, kind)
        out.append(u'<h3>%s %s</h3>' % (title, tag))
        shipped = defaults.get(title)
        note = u''
        if shipped is not None:
            note = (u' Ships with rating <b>%s</b>, flags <b>%s</b>.'
                    % (u'on' if shipped.get('rating') else u'off',
                       u'on' if shipped.get('flags') else u'off'))
            if not shipped.get('rating') and shipped.get('flags'):
                note += (u' <span class="note">And still draws a win rate and a '
                         u'battle count, because <code>extras</code> is gated on '
                         u'<code>shows()</code>, which flags alone satisfy.</span>')
        out.append(u'<p class="lede"><code>%s</code> &mdash; %s%s</p>'
                   % (module, what, note))
        out.append(u'<table><tr><th>state</th><th>what it draws</th>'
                   u'<th>markup</th></tr>')
        for state, markup, right in rows:
            out.append(u'<tr><td>%s</td><td>%s</td><td class="mono">%s</td></tr>'
                       % (state, _row(markup, model['roots'], right),
                          _escape(markup) or u'<span class="empty">empty string</span>'))
        out.append(u'</table>')
    return u''.join(out)


def _escape(text):
    return (text or u'').replace(u'&', u'&amp;').replace(u'<', u'&lt;').replace(u'>', u'&gt;')


def _alignment(model, rows):
    out = [u'<h2>The same player, every surface</h2>',
           u'<p class="lede">One answer, drawn by each composer in turn, left '
           u'edges flush. What differs here differs for no reason the player '
           u'can see.</p>',
           u'<table><tr><th>surface</th><th>the row</th><th>width</th></tr>']
    for title, markup, width in rows:
        out.append(u'<tr><td>%s</td><td>%s</td><td class="num">%s</td></tr>'
                   % (title, _row(markup, model['roots']), width))
    out.append(u'</table>')
    return u''.join(out)


def page(model, absences, sections, alignment):
    """The whole document."""
    return u'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Badge Board</title>
<style>%s</style></head><body><main>
%s
%s
%s
%s
%s
%s
</main><script>%s</script></body></html>''' % (
        STYLE, _head(model), _zoom(), _lexicon(model),
        _absences(model, absences), _surfaces(model, sections),
        _alignment(model, alignment), SCRIPT)
