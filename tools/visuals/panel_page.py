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
section { margin:0 0 42px; }
h2.screen { font-size:16px; margin:0 0 4px; color:var(--ink);
            display:block; text-transform:none; letter-spacing:0; }
h2.screen code { font-family:ui-monospace,Consolas,monospace; font-size:11px;
                 color:var(--dim); font-weight:400; }
h1 { font-size:21px; margin:0 0 4px; }
.lede { color:var(--dim); max-width:74ch; margin:0 0 22px; }
.teams { display:flex; gap:40px; justify-content:space-between;
         flex-wrap:wrap; }
.side { flex:1 1 440px; min-width:0; }
.side h2 { font-size:12px; text-transform:uppercase; letter-spacing:.09em;
           color:var(--dim); margin:0 0 8px; font-weight:600;
           display:flex; gap:8px; align-items:baseline; }
.side.team-allies h2 { color:var(--ally); }
.side.team-enemies h2 { color:var(--enemy); }
.side h2 span { color:var(--dim); font-weight:400; text-transform:none;
                letter-spacing:0; font-size:10px; }
.list { background:var(--panel); border:1px solid var(--edge);
        border-radius:3px; padding:4px 0; }
.row { position:relative; height:20px; display:flex; align-items:center;
       padding:0 8px; }
.row:nth-child(odd) { background:rgba(255,255,255,.015); }
.points-left .row { flex-direction:row-reverse; }
.name { font-size:11px; white-space:nowrap; overflow:hidden;
        text-overflow:ellipsis; width:124px; flex:none; }
.points-right .name { text-align:right; }
.tank { font-size:10px; color:var(--dim); white-space:nowrap; width:118px;
        flex:none; overflow:hidden; text-overflow:ellipsis; }
.points-right .tank { text-align:right; padding-right:6px; }
.points-left .tank { padding-left:6px; }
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
.points-left .average { flex-direction:row-reverse; }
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
    where = u'right of the icon' if side['ally'] else u'left of the icon'
    return (u'<div class="side team-%s %s"><h2>%s<span>%s</span></h2>%s'
            u'<div class="list">%s</div></div>'
            % ('allies' if side['title'] == 'Allies' else 'enemies',
               'points-right' if side['ally'] else 'points-left',
               side['title'], where, _average(side, roots), rows))


def _screen(title, where, what, sides, roots):
    return (u'<section><h2 class="screen">%s <code>%s</code></h2>'
            u'<p class="lede">%s</p><div class="teams">%s%s</div></section>'
            % (title, where, what, _side(sides[0], roots), _side(sides[1], roots)))


def page(model, screens):
    roots = model['roots']
    body = u''.join(_screen(title, where, what, sides, roots)
                    for title, where, what, sides in screens)
    widths = model['widths']
    legend = u'''<div class="legend">
<p><b>The side a team's columns go to is not the team's, it is the screen's.</b>
<code>VehicleMarkers.as</code> places every column with one line,
<code>badgeX = ally ? local + GAP : local - GAP - badgeWidth</code>, and each
screen decides what it passes for <code>ally</code>. The players panel and the
loading screen give the ally team True, so its columns point at the middle of
the screen where the icon is. The Tab gives its LEFT half False and its RIGHT
half True, because a Tab row packs edge to edge and the columns have to go
outside the table.</p>
<p>So the same ally carries their badge to the right of their vehicle icon in
the players panel and to the left of it on the Tab. Each screen is consistent
with itself; the three are not consistent with each other, and a player moving
between them is the one who has to notice.</p>
<p>Within a column it holds: Python pads every badge to one width before they
arrive, so a narrower figure does not slide inside its slot. The exception is
the row for a player the server will not name, which is the one row that is
never made up to the full width of the columns.</p>
<div class="rule">
<div><b>gap</b>%d px, icon to badges</div>
<div><b>space</b>%d px, badges to flags</div>
<div><b>row</b>%d px</div>
<div><b>columns measured</b>rating %d, win rate %d, battles %d</div>
<div><b>row width</b>%d px</div>
</div>
<p style="margin-top:14px">The vehicle icon is a stand-in %d px wide. The real
one is measured at runtime, and whatever else sits on that side of the row,
health bars, pings, spotted marks, pushes the columns further out. The random
battle's Tab is Gameface and has none of these objects, so none of this
reaches it.</p>
</div>''' % (panel.GAP, panel.SPACE, panel.HEIGHT, widths.get('rating', 0),
             widths.get('winrate', 0), widths.get('battles', 0),
             sum(4 + int(w or 0) for w in widths.values()), panel.ICON_WIDTH)
    return u'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Battle Screens</title>
<style>%s</style></head><body><main>
<h1>The three battle screens, both teams</h1>
<p class="lede">Fifteen a side on each, composed by the mod's own code and
placed at the offsets <code>VehicleMarkers.as</code> uses. Same roster, same
badges, three screens, and they do not agree on which side of a vehicle a
team's figures belong.</p>
<div class="zoom"><span class="dim">zoom</span>
<button data-factor="1" aria-pressed="true">x1, actual size</button>
<button data-factor="2">x2</button>
<button data-factor="4">x4</button></div>
%s
%s
</main><script>%s</script></body></html>''' % (
        STYLE % {'icon': panel.ICON_WIDTH}, body, legend, SCRIPT)
