"""Generate the restyle's style guide, from the same tokens the build draws with.

    python dev/redesign/styleguide.py

Writes `styleguide.html` beside this file. It is generated rather than written
by hand for one reason: a guide kept separately from the generators drifts from
them within days, and a guide that disagrees with the build is worse than none,
because it is believed.

Every control is shown twice: the client's own art, extracted from its library,
beside what the restyle intends. The point of the page is that comparison. A
design that cannot survive being put next to the thing it replaces is not
finished.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tokens as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def swatch(name, value, note=''):
    dark = int(value[1:3], 16) + int(value[3:5], 16) + int(value[5:7], 16) < 330
    return f'''
    <div class="swatch">
      <div class="chip" style="background:{value};color:{'#ede6d9' if dark else '#1a1a1a'}">{value}</div>
      <div class="meta"><b>{name}</b>{f'<span>{note}</span>' if note else ''}</div>
    </div>'''


def main():
    sampled = ''.join(swatch(k, T.hexed(v), 'measured on a modern screen')
                      for k, v in T.GROUND.items())
    tokens = ''.join(swatch(k.replace('--color-', ''), v, 'shipped by the client')
                     for k, v in T.GAMEFACE.items())
    painting = ''.join(swatch(n, T.hexed(v), note) for n, v, note in (
        ('surface top', T.SURFACE_TOP, 'the window ground, cool'),
        ('surface bottom', T.SURFACE_BOTTOM, 'the window ground, warm'),
        ('border rest', T.BORDER_REST, 'two levels off: felt, not seen'),
        ('border container', T.BORDER_CONTAINER, 'a thing that contains'),
        ('border selected', T.BORDER_SELECTED, 'a thing that is selected'),
        ('border selected tab', T.BORDER_SELECTED_TAB, 'the brightest edge there is'),
        ('hairline', T.HAIRLINE, 'a header from what it heads, opaque'),
        ('popover divider', T.resolved(T.POPOVER_DIVIDER),
         'rgba(217,217,217,.08) as it lands on the window face'),
        ('text active', T.TEXT_ACTIVE, 'measured on a selected tab'),
        ('text quiet', T.TEXT_QUIET, 'measured on an unselected one'),
        ('accent', T.ACCENT, T.ACCENT_IS_FOR),
    ))
    structure = ''.join('<li>%s</li>' % r for r in T.STRUCTURE)
    textures = ''.join(
        f'<tr><td><code>{path}</code></td><td>{size}</td><td>{what}</td></tr>'
        for path, (size, what) in T.TEXTURES.items())

    components = ''.join(
        '<tr><td><code>%s</code><br><span class="src">%s</span></td><td><ul>%s</ul></td></tr>'
        % (name, selector, ''.join('<li>%s</li>' % line for line in lines))
        for name, (selector, lines) in T.COMPONENTS.items())

    fonts = ''.join(
        f'<tr><td><code>{alias}</code></td><td><code>{name}</code></td></tr>'
        for alias, name in T.SCALEFORM_FONTS.items())

    grids = ''.join(
        f'''<tr><td><code>{name}</code></td><td>{g['image'][0]}&times;{g['image'][1]}</td>
            <td>{g['left']}</td><td>{g['image'][0] - g['right']}</td>
            <td>{g['top']}</td><td>{g['image'][1] - g['bottom']}</td></tr>'''
        for name, g in T.GRIDS.items())

    art_rows = ''
    for lib, items in T.ART.items():
        for cid, (size, what) in items.items():
            art_rows += (f'<tr><td><code>{lib}</code></td><td>{cid}</td>'
                         f'<td>{size}</td><td>{what}</td></tr>')

    css = f'''
    :root {{
      --surface-top: {T.hexed(T.SURFACE_TOP)};
      --surface-bottom: {T.hexed(T.SURFACE_BOTTOM)};
      --surface: {T.hexed(T.SURFACE_TOP)};
      --panel: {T.hexed(T.PANEL)};
      --primary: {T.hexed(T.PRIMARY)};
      --secondary: {T.hexed(T.SECONDARY)};
      --accent: {T.hexed(T.ACCENT)};
      --border: {T.hexed(T.BORDER_CONTAINER)};
      --border-rest: {T.hexed(T.BORDER_REST)};
      --border-selected: {T.hexed(T.BORDER_SELECTED_TAB)};
      --hairline: {T.hexed(T.HAIRLINE)};
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; padding: 0 24px 80px;
      background: #141414; color: var(--primary);
      font: 14px/1.6 "Segoe UI", system-ui, sans-serif;
    }}
    header {{ padding: 48px 0 8px; border-bottom: 1px solid var(--hairline); }}
    h1 {{ font-size: 28px; margin: 0 0 6px; letter-spacing: .01em; }}
    h2 {{ font-size: 18px; margin: 48px 0 4px; }}
    p.lede {{ color: var(--secondary); max-width: 68ch; margin: 0; }}
    p.note {{ color: var(--secondary); max-width: 72ch; }}
    .wrap {{ max-width: 1100px; margin: 0 auto; }}
    .swatches {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 16px; }}
    .swatch {{ width: 212px; }}
    .chip {{ height: 56px; border: 1px solid var(--border); border-radius: 2px;
             display: flex; align-items: flex-end; padding: 6px 8px;
             font: 12px ui-monospace, Consolas, monospace; }}
    .meta {{ padding: 6px 2px; font-size: 12px; }}
    .meta b {{ display: block; font-weight: 600; }}
    .meta span {{ color: var(--secondary); }}
    table {{ border-collapse: collapse; margin-top: 14px; font-size: 13px; width: 100%; }}
    .src {{ color: var(--secondary); opacity: .7; font-size: 12px; }}
    .recipes td {{ vertical-align: top; }}
    .recipes ul {{ margin: 0; padding-left: 18px; }}
    .recipes li {{ margin: 2px 0; }}
    th, td {{ text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--hairline); }}
    th {{ color: var(--secondary); font-weight: 600; }}
    code {{ font: 12px ui-monospace, Consolas, monospace; color: var(--accent); }}
    .pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 18px; }}
    .pane {{ border: 1px solid var(--hairline); padding: 14px; border-radius: 2px;
             background: #101010; }}
    .pane h3 {{ margin: 0 0 12px; font-size: 12px; text-transform: uppercase;
                letter-spacing: .08em; color: var(--secondary); font-weight: 600; }}
    .pane img {{ max-width: 100%; display: block; image-rendering: pixelated; }}

    /* The window, as the restyle draws it. */
    .win {{ background: linear-gradient(var(--surface-top), var(--surface-bottom));
            border: 1px solid var(--border); }}
    .win .title {{ height: 30px; display: flex;
                   align-items: center; padding: 0 10px;
                   border-bottom: 1px solid var(--hairline); }}
    .win .title b {{ font-size: 13px; font-weight: 700; }}
    .win .title .x {{ margin-left: auto; color: var(--primary); opacity: .8; }}
    .win .body {{ padding: 14px; min-height: 90px; }}
    .win .foot {{ border-top: 1px solid var(--hairline);
                  padding: 8px 10px; display: flex; gap: 8px; justify-content: flex-end; }}
    .btn {{ background: #242424; border: 1px solid var(--border); color: var(--primary);
            padding: 5px 18px; font-size: 12px; border-radius: 1px; }}
    .btn.primary {{ border-color: rgba(238,112,0,.55); }}
    .tabs {{ display: flex; gap: 2px; }}
    .tab {{ padding: 6px 14px; font-size: 12px; color: var(--secondary);
            background: #1c1c1c; border: 1px solid transparent; border-bottom: none; }}
    .tab.on {{ color: var(--primary); background: #2F3234;
               border: 1px solid var(--border-selected); }}
    .fs {{ border: 1px solid var(--hairline); padding: 12px; margin-top: 10px; }}
    .fs legend {{ padding: 0 6px; color: var(--secondary); font-size: 12px; }}
    .cb {{ display: flex; align-items: center; gap: 8px; margin: 7px 0; font-size: 13px; }}
    .box {{ width: 14px; height: 14px; border: 1px solid rgba(237,230,217,.34);
            background: #161616; }}
    .box.on {{ border-color: var(--border-selected); position: relative; }}
    .box.on::after {{ content: "\2713"; position: absolute; inset: -3px 0 0 1px;
                      color: var(--primary); font-size: 15px; line-height: 1; }}
    ul.rules {{ color: var(--secondary); max-width: 74ch; padding-left: 18px; }}
    ul.rules li {{ margin: 3px 0; }}
    footer {{ margin-top: 64px; color: var(--secondary); font-size: 12px;
              border-top: 1px solid var(--hairline); padding-top: 16px; }}
    '''

    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>unicum.gg window chrome</title>
<style>{css}</style>
</head>
<body>
<div class="wrap">

<header>
  <h1>Window chrome</h1>
  <p class="lede">The restyle of the client's Scaleform chrome, which is also the
  chrome its modern windows are built from. Every value on this page is sampled
  off the running client or read out of what it ships. None of it is chosen.</p>
</header>

<h2>How the modern interface is built</h2>
<p class="note">Read off the client's own screens rather than off a stylesheet,
because these are what make a drawing read as native or not.</p>
<ul class="rules">{structure}</ul>

<h2>The ground is not flat</h2>
<p class="note">One modern screen, four places. It is a vignette: cool at the top,
warm at the bottom, reddish under the glow at the top right. A flat fill reads
as dead beside it.</p>
<div class="swatches">{sampled}</div>

<h2>Design tokens the client ships</h2>
<p class="note">Read out of the 532 stylesheets in <code>res/packages/gui-part*.pkg</code>.
These are what the client writes its own text in.</p>
<div class="swatches">{tokens}</div>

<h2>What the restyle paints with</h2>
<p class="note">Three border weights, and which one an element gets is the whole
grammar: barely there at rest, a mid grey for a thing that contains, bright for
a thing that is selected. The accent is for meaning, never for selection.</p>
<div class="swatches">{painting}</div>

<h2>The textures the modern controls are made of</h2>
<p class="note">Greyscale, tinted by CSS, in
<code>gui/maps/icons/ui_kit/</code>. The primary button is a photograph of
concrete; the card grain is white noise carried in the alpha channel and used
as a border-image at a quarter opacity. Extracted to
<code>reference/ui_kit/</code> so a redraw can use the client's own rather than
invent one.</p>
<table><tr><th>file</th><th>size</th><th>what</th></tr>{textures}</table>

<h2>The recipes</h2>
<p>Each one transcribed from the stylesheets the client ships, with the
selector it came from, so a line can be checked against the client instead of
against this page.</p>
<table class="recipes"><tr><th>control</th><th>what it is made of</th></tr>{components}</table>

<h2>The window</h2>
<div class="pair">
  <div class="pane">
    <h3>The client today</h3>
    <img src="reference/original/settings_window_before.png" alt="the settings window before">
  </div>
  <div class="pane">
    <h3>In the client now</h3>
    <img src="reference/settings_window_after.png" alt="the settings window after">
  </div>
</div>

<h2>The parts, as intended</h2>
<p class="note">Drawn here in CSS from the same tokens the image generators use.
The tab strip, the group frames, the buttons and the scrollbar are still the
client's own: they live in the two control libraries, not in
<code>windows.swf</code>.</p>
<div class="pair">
  <div class="pane">
    <h3>Frame, today</h3>
    <img src="reference/original/window_frame.png" alt="the olive frame">
  </div>
  <div class="pane">
    <h3>Frame, intended</h3>
    <div class="win">
      <div class="title"><b>Settings</b><span class="x">&#10005;</span></div>
      <div class="body">
        <div class="tabs">
          <div class="tab on">General</div><div class="tab">Graphics</div>
          <div class="tab">Sound</div><div class="tab">unicum.gg</div>
        </div>
        <fieldset class="fs"><legend>Chat</legend>
          <div class="cb"><span class="box on"></span> Display date in messages</div>
          <div class="cb"><span class="box"></span> Hide spam</div>
        </fieldset>
      </div>
      <div class="foot">
        <button class="btn primary">OK</button>
        <button class="btn">Cancel</button>
        <button class="btn">Apply</button>
      </div>
    </div>
  </div>
</div>

<h2>The checkbox</h2>
<p class="note">Three 20&times;20 images in
<code>guiControlsLoginBattle.swf</code>: the frame, the tick and a third state.
Not yet redrawn.</p>
<div class="pair">
  <div class="pane"><h3>Frame and tick, today</h3>
    <img src="reference/original/checkbox_frame.png" style="width:120px" alt="">
    <img src="reference/original/checkbox_tick.png" style="width:120px;margin-top:8px" alt="">
  </div>
  <div class="pane"><h3>Intended</h3>
    <div class="cb"><span class="box"></span> unticked</div>
    <div class="cb"><span class="box on"></span> ticked</div>
  </div>
</div>

<h2>Type</h2>
<p class="note">Every Scaleform text field asks for one of four aliases, and
<code>gui/flash/fontconfig.xml</code> resolves each to a name inside
<code>gui/flash/fonts_sd.swf</code>. Moving the type means replacing that
library, not the config, which also lists the modern families and must not be
frozen.</p>
<table><tr><th>alias</th><th>resolves to</th></tr>{fonts}</table>
<p class="note">The client's own modern families are
{', '.join('<b>' + f + '</b>' for f in T.MODERN_FONTS)}, with Warhelios as the
default. Measured on the font itself: Warhelios covers Russian, Ukrainian,
Belarusian, Serbian, Polish, Czech and Turkish completely, so the type can move
without breaking a language.</p>

<h2>Nine-slice grids</h2>
<p class="note">A band that stretches has to be uniform along that axis or it
smears. A line that must stay one pixel has to live in a fixed band. The top
band of <code>Window_BG</code> is exactly the title bar.</p>
<table>
  <tr><th>symbol</th><th>image</th><th>left</th><th>right</th><th>top</th><th>bottom</th></tr>
  {grids}
</table>

<h2>The art behind each control</h2>
<p class="note">Sizes are the originals, and a replacement must match: the shape
that fills with the image has its own bounds, so a different size scales rather
than redraws.</p>
<table>
  <tr><th>library</th><th>char</th><th>size</th><th>what it is</th></tr>
  {art_rows}
</table>

<footer>
Generated by <code>dev/redesign/styleguide.py</code> from
<code>dev/redesign/tokens.py</code>, which is also what the image generators
read. Editing this file by hand would be overwritten, and would be a guide that
disagrees with the build.
</footer>

</div>
</body>
</html>
'''
    out = os.path.join(HERE, 'styleguide.html')
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(html)
    print('  %s  (%d bytes)' % (out, len(html)))


if __name__ == '__main__':
    main()
