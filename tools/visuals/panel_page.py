# -*- coding: utf-8 -*-
"""The players panel's HTML: two teams, mirrored, at the real offsets.

Every number in the layout comes from panel.py, which reads them off
VehicleMarkers.as. The CSS says the same thing that file says, in the one
way a browser can: an ally's badge is flush to the left of its column and an
enemy's is flush to the right, because each hugs the side nearest its
vehicle icon.
"""
from __future__ import absolute_import

import board_page
import panel

STYLE = u'''
:root { --ink:#dcd9d2; --dim:#8a8a8a; --ground:#0e1013; --panel:#171a1f;
        --edge:#262b32; --icon:#2f3540; --ally:#8fbf5f; --enemy:#d4756b; }
* { box-sizing:border-box; }
body { margin:0; background:var(--ground); color:var(--ink);
       font:13px/1.5 "Segoe UI",system-ui,sans-serif; }
main { max-width:1280px; margin:0 auto; padding:28px 18px 80px; }
h1 { font-size:21px; margin:0 0 4px; }
.lede { color:var(--dim); max-width:74ch; margin:0 0 22px; }
.teams { display:flex; gap:40px; justify-content:space-between;
         flex-wrap:wrap; }
.side { flex:1 1 440px; min-width:0; }
.side h2 { font-size:12px; text-transform:uppercase; letter-spacing:.09em;
           color:var(--dim); margin:0 0 8px; font-weight:600; }
.side.allies h2 { color:var(--ally); }
.side.enemies h2 { color:var(--enemy); }
.list { background:var(--panel); border:1px solid var(--edge);
        border-radius:3px; padding:4px 0; }
.row { position:relative; height:20px; display:flex; align-items:center;
       padding:0 8px; }
.row:nth-child(odd) { background:rgba(255,255,255,.015); }
.enemies .row { flex-direction:row-reverse; }
.name { font-size:11px; white-space:nowrap; overflow:hidden;
        text-overflow:ellipsis; width:124px; flex:none; }
.allies .name { text-align:right; }
.tank { font-size:10px; color:var(--dim); white-space:nowrap; width:118px;
        flex:none; overflow:hidden; text-overflow:ellipsis; }
.allies .tank { text-align:right; padding-right:6px; }
.enemies .tank { padding-left:6px; }
.icon { width:%(icon)dpx; height:16px; flex:none; border-radius:2px;
        background:var(--icon); }
.markers { position:relative; flex:1 1 auto; height:20px; min-width:0; }
.slot { position:absolute; top:50%%; transform:translateY(-50%%);
        white-space:nowrap; }
.badge { image-rendering:pixelated; vertical-align:middle; }
.dim { color:var(--dim); font-family:ui-monospace,Consolas,monospace;
       font-size:11px; }
.empty { display:none; }
.average { display:flex; align-items:center; gap:6px; height:20px;
           padding:0 8px; margin-bottom:4px; font-size:11px;
           color:var(--dim); }
.enemies .average { flex-direction:row-reverse; }
.sign { font-size:13px; }
.legend { margin-top:26px; border-top:1px solid var(--edge); padding-top:14px;
          color:var(--dim); font-size:12px; }
.legend b { color:var(--ink); }
.legend code { font-family:ui-monospace,Consolas,monospace; font-size:11px; }
.rule { display:flex; gap:26px; flex-wrap:wrap; margin-top:10px; }
.rule div { font-size:11px; }
.rule b { display:block; color:var(--dim); text-transform:uppercase;
          letter-spacing:.07em; font-size:10px; font-weight:600; }
.zoom { display:flex; gap:8px; align-items:center; margin:0 0 18px; }
button { background:var(--panel); color:var(--ink); border:1px solid var(--edge);
         border-radius:3px; padding:5px 12px; font:inherit; font-size:11px;
         cursor:pointer; }
button[aria-pressed="true"] { border-color:var(--ink); }
@media (max-width:900px) { .teams { flex-direction:column; } }
'''

SCRIPT = u'''
const marks = document.querySelectorAll('.badge');
const sizes = [...marks].map(m => [+m.dataset.w, +m.dataset.h]);
document.querySelectorAll('.zoom button').forEach(b =>
  b.addEventListener('click', () => {
    const f = +b.dataset.factor;
    marks.forEach((m, i) => {
      m.style.width = (sizes[i][0] * f) + 'px';
      m.style.height = (sizes[i][1] * f) + 'px';
    });
    document.querySelectorAll('.zoom button').forEach(o =>
      o.setAttribute('aria-pressed', String(o === b)));
  }));
'''


def _slot(markup, roots, offset, ally):
    """One column of a row, placed by the side it is on."""
    where = u'left:%dpx' % offset if ally else u'right:%dpx' % offset
    return u'<span class="slot" style="%s">%s</span>' % (
        where, board_page.inline(markup, roots) if markup else u'')


def _row(row, roots, column, ally):
    gap, space = panel.GAP, panel.SPACE
    slots = u''.join((
        _slot(row['badge'], roots, gap, ally),
        _slot(row['flags'], roots, gap + column + space, ally),
    ))
    return (u'<div class="row"><span class="name">%s</span>'
            u'<span class="tank">%s</span><span class="icon"></span>'
            u'<span class="markers">%s</span></div>'
            % (row['name'], row['tank'], slots))


def _average(side, roots):
    sign, parts = side['average']
    if not sign:
        return u''
    figures = u' '.join(board_page.inline(markup, roots) for markup, _ in parts)
    return (u'<div class="average"><span>%s</span><span class="sign">%s</span>'
            u'<span>%s</span></div>'
            % (side['title'], sign, figures))


def _side(side, roots):
    rows = u''.join(_row(row, roots, side['column'], side['ally'])
                    for row in side['rows'])
    return (u'<div class="side %s"><h2>%s</h2>%s<div class="list">%s</div></div>'
            % ('allies' if side['ally'] else 'enemies',
               side['title'], _average(side, roots), rows))


def page(model, sides):
    roots = model['roots']
    legend = u'''<div class="legend">
<p><b>The two columns are mirrored.</b> Allies carry them to the right of the
vehicle icon, enemies to the left, each hugging the side nearest the icon,
because the icon is the edge nearest the middle of the screen. In
<code>VehicleMarkers.as</code> that is one line:
<code>badgeX = ally ? local + GAP : local - GAP - badgeWidth</code>. On the
ally side a badge narrower than its column therefore sits flush left in it,
and on the enemy side flush right.</p>
<p>Python has usually padded every badge to one width before they arrive, so
the two agree and nothing moves. Where it has not, the row slips, and which
way it slips depends on which team the player is on.</p>
<div class="rule">
<div><b>gap</b>%d px, icon to badges</div>
<div><b>space</b>%d px, badges to flags</div>
<div><b>row</b>%d px</div>
<div><b>ally badge column</b>%d px</div>
<div><b>enemy badge column</b>%d px</div>
<div><b>columns measured</b>rating %d, win rate %d, battles %d</div>
</div>
<p style="margin-top:14px">The vehicle icon is a stand-in %d px wide. The real
one is measured at runtime, and whatever else sits on that side of the row,
health bars, pings, spotted marks, pushes the columns further out.</p>
</div>''' % (panel.GAP, panel.SPACE, panel.HEIGHT, sides[0]['column'],
             sides[1]['column'], model['widths'].get('rating', 0),
             model['widths'].get('winrate', 0), model['widths'].get('battles', 0),
             panel.ICON_WIDTH)
    return u'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Players Panel</title>
<style>%s</style></head><body><main>
<h1>The players panel, both teams</h1>
<p class="lede">Fifteen a side, composed by the mod's own code and placed at
the offsets <code>VehicleMarkers.as</code> uses. A column of badges is either
a column or it is not, and one row never says which.</p>
<div class="zoom"><span class="dim">zoom</span>
<button data-factor="1" aria-pressed="true">x1, actual size</button>
<button data-factor="2">x2</button>
<button data-factor="4">x4</button></div>
<div class="teams">%s%s</div>
%s
</main><script>%s</script></body></html>''' % (
        STYLE % {'icon': panel.ICON_WIDTH},
        _side(sides[0], roots), _side(sides[1], roots), legend, SCRIPT)
