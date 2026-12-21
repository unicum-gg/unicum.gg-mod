# -*- coding: utf-8 -*-
"""The players panel's HTML: two teams, mirrored, at the real offsets.

Every number in the layout comes from panel.py, which reads them off
VehicleMarkers.as. The CSS says the same thing that file says, in the one
way a browser can: an ally's badge is flush to the left of its column and an
enemy's is flush to the right, because each hugs the side nearest its
vehicle icon.
"""
from __future__ import absolute_import

import re

import board_page
import panel

#: Every image of a piece of markup, for reading its slots back out, the
#: way `VehicleMarkers.IMAGES` reads them.
#: One slot of a row, as `VehicleMarkers.SLOTS` reads it: a badge, the
#: coloured text a figure falls back to, or the bare digits left when
#: even that has no colour.
_SLOT = re.compile(r'<IMG[^>]*>|<font[^>]*>.*?</font>|[^\s<]+', re.IGNORECASE)

STYLE = u'''
:root { --ink:#dcd9d2; --dim:#8a8a8a; --ground:#0e1013; --panel:#171a1f;
        --edge:#262b32; --icon:#2f3540; --ally:#8fbf5f; --enemy:#d4756b;
        --warn:#d7b600; }
* { box-sizing:border-box; }
body { margin:0; background:var(--ground); color:var(--ink);
       font:13px/1.5 "Segoe UI",system-ui,sans-serif; }
main { max-width:1280px; margin:0 auto; padding:28px 18px 80px; }
section { margin:0 0 42px; }
h2.screen { font-size:16px; margin:0 0 4px; color:var(--ink);
            display:block; text-transform:none; letter-spacing:0; }
h2.screen code { font-family:ui-monospace,Consolas,monospace; font-size:11px;
                 color:var(--dim); font-weight:400; }
h2.screen em { font-style:normal; font-size:11px; color:var(--warn);
               font-weight:400; margin-left:10px; }
.sentence { position:absolute; left:6px; bottom:2px; white-space:nowrap;
            font-size:11px; }
.row.average.in-name { height:38px; }
.row.average.in-name .group.chips { bottom:21px; }
.points-left .sentence { left:auto; right:6px; }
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
.row.average { height:34px; align-items:flex-end; padding-bottom:1px;
               margin-bottom:2px; color:var(--dim); }
.row.average .name { font-size:11px; font-weight:600; color:var(--ink); }
.icon.ghost { background:transparent; }
.group { position:absolute; bottom:4px; height:12px; }
.group.chips { bottom:17px; height:10px; }
.row.average.names { height:16px; }
.row.average.names .group.chips { bottom:2px; }
.group .slot { position:absolute; top:0; transform:none; }
.gap { display:inline-block; vertical-align:top; }
.sign { font-size:12px; bottom:4px; top:auto; transform:none; }
.chips img.badge { opacity:.92; }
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


#: The one markup space between a row's two groups, which is the gap the
#: client's single field carries between them.
_GROUP_GAP = u'<span class="gap" style="width:%dpx"></span>' % panel.SPACE


def _slot(markup, roots, offset, ally):
    """One column of a row, placed by the side it is on."""
    where = u'left:%dpx' % offset if ally else u'right:%dpx' % offset
    return u'<span class="slot" style="%s">%s</span>' % (
        where, board_page.inline(markup, roots) if markup else u'')


def _mirrored(markup):
    """The same slots the other way round, as `VehicleMarkers.mirrored` does.

    A row is mirrored as a block by its placing; its slots are mirrored
    here. Without it the rating hugs the vehicle icon on one side and the
    battle count hugs it on the other, and the words standing in for a
    rating go wherever their column went.

    By SLOT and not by image, like the real one: a figure that could not be
    drawn as a badge comes as coloured text, a row can hold both at once,
    and reversing the images alone left such a row in the ally order under
    mirrored captions.
    """
    if not markup:
        return markup
    found = _SLOT.findall(markup)
    return u' '.join(reversed(found)) if len(found) > 1 else markup


def _row(row, roots, column, ally):
    """One row's markers, in ONE group, which is how the client draws them.

    They were two fields with a measured offset between them until
    2026-12-21, and the flags landed 2px above the badges on every row;
    they are one field now, where the gap between the two groups is the
    single markup space the row already carries and the baseline is shared
    by construction. Two absolutely placed slots here could reproduce
    neither, and placing the flags one column along kept them against the
    vehicle icon on the enemy side, where the client has them furthest from
    it.

    `column` is kept: a caller still knows the row's column width, and the
    group no longer needs to be told it.
    """
    figures = row['badge'] if ally else _mirrored(row['badge'])
    pieces = [figures]
    if row['flags']:
        # Outwards from the icon on both sides: figures first on the ally
        # side, which reads away from it, and last on the enemy side, which
        # reads towards it. The flag group travels whole and in the site's
        # order either way.
        pieces = [figures, row['flags']] if ally else [row['flags'], figures]
    inner = _GROUP_GAP.join(board_page.inline(piece, roots)
                            for piece in pieces if piece)
    where = u'left:%dpx' % panel.GAP if ally else u'right:%dpx' % panel.GAP
    slots = u'<span class="slot" style="%s">%s</span>' % (where, inner)
    return (u'<div class="row"><span class="name">%s</span>'
            u'<span class="tank">%s</span><span class="icon"></span>'
            u'<span class="markers">%s</span></div>'
            % (row['name'], row['tank'], slots))


def _names(side, roots):
    """The names of the columns, over the columns, on every screen now.

    Built from the widths the rows were drawn to and placed by the same rule
    the rows are: left of the icon or right of it, whichever way that screen
    sends that team's columns.
    """
    names = side.get('names') or []
    if not names:
        return u''
    ally = side['ally']
    where = u'left' if ally else u'right'
    group = sum(part['width'] for part in names) + panel.BADGE_GAP * (len(names) - 1)
    at, placed = 0, []
    for part in (names if ally else list(reversed(names))):
        placed.append((at + (part['width'] - part['chip_width']) / 2.0, part['chip']))
        at += part['width'] + panel.BADGE_GAP
    chips = u''.join(
        u'<span class="slot" style="left:%gpx">%s</span>'
        % (where_at, board_page.inline(chip, roots))
        for where_at, chip in placed)
    return (u'<span class="group chips" style="%s:%dpx;width:%gpx">%s</span>'
            % (where, panel.GAP, group, chips))


def _average(side, roots):
    """The team's line: its name, the sign, its averages, and the chips.

    Laid out as `placeAverage` and `placeColumnNames` lay it out. The group
    of averages is placed as a whole at GAP from the icon's edge, each chip
    is centred on the badge it names, and the sign goes to the offset of the
    FLAGS column, which is why it sits clear of the figures rather than
    beside them.
    """
    sign, parts = side['average']
    if not sign or not parts:
        return u''
    if side.get('header') == 'in-name':
        # Written in the team name the client set, where Python put it, and
        # left there. Nothing is moved into a column, so nothing stands over
        # one: this line is a sentence, not a header.
        figures = u' '.join(board_page.inline(part['markup'], roots)
                            for part in parts)
        return (u'<div class="row average in-name"><span class="name">%s</span>'
                u'<span class="tank"></span><span class="icon ghost"></span>'
                u'<span class="markers">%s<span class="sentence">%s %s</span>'
                u'</span></div>'
                % (side['title'], _names(side, roots), sign, figures))
    ally = side['ally']
    group = sum(part['width'] for part in parts) + panel.BADGE_GAP * (len(parts) - 1)
    where = (u'left' if ally else u'right')
    at, laid = 0, []
    for part in (parts if ally else list(reversed(parts))):
        laid.append((at, part['markup']))
        at += part['width'] + panel.BADGE_GAP
    figures = u''.join(
        u'<span class="slot" style="left:%gpx">%s</span>'
        % (where_at, board_page.inline(markup, roots))
        for where_at, markup in laid)
    sign_at = panel.GAP + side['column'] + panel.SPACE
    return (u'<div class="row average"><span class="name">%s</span>'
            u'<span class="tank"></span><span class="icon ghost"></span>'
            u'<span class="markers">%s'
            u'<span class="group figs" style="%s:%dpx;width:%gpx">%s</span>'
            u'<span class="slot sign" style="%s:%gpx">%s</span>'
            u'</span></div>'
            % (side['title'], _names(side, roots),
               where, panel.GAP, group, figures, where, sign_at, sign))


def _side(side, roots):
    rows = u''.join(_row(row, roots, side['column'], side['ally'])
                    for row in side['rows'])
    line = _average(side, roots)
    if not line:
        line = (u'<div class="row average names"><span class="name"></span>'
                u'<span class="tank"></span><span class="icon ghost"></span>'
                u'<span class="markers">%s</span></div>' % _names(side, roots))
    where = u'right of the icon' if side['ally'] else u'left of the icon'
    drift = side.get('drift') or []
    if drift:
        where += (u' &middot; header off its columns by %s px'
                  % u', '.join(u'%g' % abs(value) for value in drift))
    return (u'<div class="side team-%s %s"><h2>%s<span>%s</span></h2>%s'
            u'<div class="list">%s</div></div>'
            % ('allies' if side['title'] == 'Allies' else 'enemies',
               'points-right' if side['ally'] else 'points-left',
               side['title'], where, line, rows))


#: What each screen's team line is, said plainly over the reproduction.
HEADERS = {
    'names-only': u'no team line: the column names, and no average',
    'column': u'the average moved into the badge column, the names over it',
    'in-name': u'the names over the columns, the average left in the team name',
}


def _screen(title, where, what, header, sides, roots):
    return (u'<section><h2 class="screen">%s <code>%s</code>'
            u'<em>%s</em></h2>'
            u'<p class="lede">%s</p><div class="teams">%s%s</div></section>'
            % (title, where, HEADERS.get(header, u''), what,
               _side(sides[0], roots), _side(sides[1], roots)))


def page(model, screens):
    roots = model['roots']
    body = u''.join(_screen(title, where, what, header, sides, roots)
                    for title, where, what, header, sides in screens)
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
<p><b>And the order inside a row mirrors too.</b> The block was mirrored from
the start and its slots were not, so the rating sat against the vehicle icon
on one side and at the far end on the other, with the battle count against the
icon instead. Two screens of the same battle disagreed about which figure
matters most, and the words that stand in for a rating went wherever their
column had gone: ANO under the battles on one side while UNK sat under the
rating on the other. The slots run the way their columns run now, so the
rating touches the icon on both sides and the header follows it.</p>
<p>Within a column it holds: Python pads every badge to one width before they
arrive, so a narrower figure does not slide inside its slot. The row for a
player the server will not name carries the empty slots too, which is what
keeps it in the rating's column rather than wherever its own edge fell.</p>
<p>The names hold as well. They are drawn at the widths the rows were drawn
to, and AS WIDE as their columns rather than as wide as their letters: a chip
at its own size sits in the middle of a width it does not claim. The file's
own comment is the best statement of why that matters: a header one column
out does not look wrong, it looks like an answer.</p>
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
