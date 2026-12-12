"""One cover per hub page, drawn from one template so the set looks like a set.

    python tools/visuals/covers.py            write build/visuals/covers/*.html
    python tools/visuals/covers.py --list     what each cover is waiting for

A cover is the image at the top of a wgmods page and the thumbnail everywhere
that page is linked. There are six pages, so there are six covers, and the only
thing that makes them read as one product is that they are identical except
where they are meant to differ. Six hand-made files drift the first time one is
touched; one template cannot.

WHAT A COVER MAY SAY

Everything on a cover is text somebody already approved, pulled from where it
already lives rather than written here:

  the brand line     the brand
  the mod name       `mods.py`, which is also the name the client shows
  the line under it  the half of the mod's README `# ` heading after the colon
  the proof strip    a REAL crop of the game, never a reconstruction

That last rule is the one worth stating out loud, because this directory used
to break it: `pages.py` builds five "screenshots" out of invented players and
HTML that imitates the client's own panels. A cover is a designed object and
may be designed; a picture of the interface is a claim about the interface, and
a claim has to be true. So the proof strip takes a crop of a shot in
`dev/screenshots.md` and nothing else. Until that shot exists the cover renders
with the gap marked and `--list` names the shot it wants, which is also why
this tool cannot finish before a session in the game: the shots are the
material, not an afterthought.

WHAT STAYS FIXED ACROSS THE SIX

The ground, the scrim, the logo lock-up and its place, the type scale, the
accent, and the box the proof strip sits in. A different ground per mod would
be the fastest way to lose the family. What changes is three strings and one
crop.

Rendered at 600x338 CSS pixels and a device pixel ratio of 2, which is the
1200x675 the pack's own cover already is, and above the 412x218 the hub crops
its thumbnail to.
"""
from __future__ import annotations

import argparse
import html
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = REPO / 'build' / 'visuals' / 'covers'
SRC = REPO / 'src' / 'unicum'

sys.path.insert(0, str(HERE.parent))
import mods  # noqa: E402

#: The shot each cover crops its proof strip from, by `dev/screenshots.md` id.
#: A mod with no entry here has no cover, which today is only the unfinished one.
PROOF = {
    'core': 'G1',
    'statistics': 'B2',
    'twitch': 'B7',
    'reload': 'B10',
    'skirmish': 'D3',
    'minimap': 'B6',
    'accounts': 'L2',
}

#: Where a crop lands once it has been made, relative to this file.
CROPS = HERE / 'crops'

#: The brand, which is also the core's manifest name.
BRAND = 'unicum.gg'

#: The cover's own measurements, in CSS pixels, captured at a ratio of 2.
WIDTH, HEIGHT = 600, 338

STYLE = '''
@import url('https://fonts.googleapis.com/css2?family=Roboto+Condensed:wght@400;500;700&display=block');
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: %(w)dpx; height: %(h)dpx; overflow: hidden; background: #111; }
body { font-family: 'Roboto Condensed', sans-serif; color: #e9e4d6; position: relative; }

.bg { position: absolute; inset: 0; background-size: cover; background-position: center; }
.scrim { position: absolute; inset: 0;
         background: linear-gradient(90deg, rgba(8,8,10,.94) 0%%, rgba(8,8,10,.86) 46%%, rgba(8,8,10,.42) 100%%); }

.wrap { position: absolute; left: 40px; top: 46px; width: 330px; }
.lock { display: flex; align-items: center; gap: 13px; }
.lock img { width: 46px; height: 46px; }
.lock .brand { font-size: 35px; font-weight: 700; letter-spacing: .2px; color: #fff; line-height: 1; }
.name { margin-top: 15px; font-size: 22px; font-weight: 700; color: #fff; line-height: 1.12; }
.rule { margin-top: 11px; width: 34px; height: 3px; background: #F25322; }
.line { margin-top: 11px; font-size: 15px; font-weight: 500; color: #cfc9ba; line-height: 1.33; }

.proof { position: absolute; right: 34px; top: 46px; width: 186px; height: 246px;
         border: 1px solid rgba(255,255,255,.13); border-radius: 6px; overflow: hidden;
         background: rgba(8,8,10,.55); }
.proof img { width: 100%%; height: 100%%; object-fit: cover; display: block; }
.gap { position: absolute; inset: 0; display: flex; flex-direction: column;
       align-items: center; justify-content: center; gap: 7px; text-align: center; padding: 0 14px; }
.gap b { font-size: 26px; font-weight: 700; color: #F25322; letter-spacing: .5px; }
.gap span { font-size: 11.5px; color: #8d8779; line-height: 1.4; }
'''

PAGE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>%(title)s</title>
<style>%(style)s</style></head>
<body>
<div class="bg" style="background-image:url(../assets/garage_dim.jpg)"></div>
<div class="scrim"></div>
<div class="wrap">
  <div class="lock"><img src="../assets/icon.svg" alt=""><span class="brand">unicum.gg</span></div>
  <div class="name">%(name)s</div>
  <div class="rule"></div>
  <div class="line">%(line)s</div>
</div>
<div class="proof">%(proof)s</div>
</body></html>
'''

GAP = '<div class="gap"><b>%(shot)s</b><span>the crop this cover is waiting for,<br>see dev/screenshots.md</span></div>'


def heading(key):
    """A mod README's `# ` heading, as its hub page's title."""
    readme = SRC / key / 'README.md'
    first = readme.read_text(encoding='utf-8').split('\n', 1)[0]
    if not first.startswith('# '):
        raise SystemExit('%s must open with "# " and the page title' % readme)
    return first[2:].strip()


def parts(key):
    """The mod's name and the line under it, both out of text already written.

    The name is the manifest's, which is what the client shows too, so a cover
    can never call a mod something its own mod list does not. The line is what
    the README's heading says after the colon, which is the one sentence its
    author already chose to put at the top of the page.
    """
    name = mods.MODS[key].title
    if name == BRAND:
        # The core's manifest name IS the brand, because the pack is the whole
        # of unicum.gg. A cover that printed it would say "unicum.gg" twice,
        # so it takes the name the mod's own cross-links already give the pack.
        import hub_links
        name = '%s %s' % (BRAND, hub_links.BLURB[key][0])
    title = heading(key)
    _, colon, after = title.partition(':')
    if not colon or not after.strip():
        raise SystemExit('%s: the README heading carries no line after a colon' % key)
    return name, after.strip()


def crop(key):
    """The proof crop for this mod, or None while its shot has not been taken."""
    for suffix in ('.png', '.jpg'):
        found = CROPS / (key + suffix)
        if found.exists():
            return found.name
    return None


def cover(key):
    name, line = parts(key)
    found = crop(key)
    proof = ('<img src="crops/%s" alt="">' % found) if found else (GAP % {'shot': PROOF[key]})
    # The brand is already its own line, so a name that repeats it would say it
    # twice: "unicum.gg / unicum.gg Statistics".
    short = name[len('unicum.gg '):] if name.startswith('unicum.gg ') else name
    return PAGE % {
        'title': html.escape(name),
        'style': STYLE % {'w': WIDTH, 'h': HEIGHT},
        'name': html.escape(short),
        'line': html.escape(line),
        'proof': proof,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--list', action='store_true',
                        help='what each cover is waiting for, and write nothing')
    options = parser.parse_args()

    keys = [key for key in mods.MODS if key in PROOF and mods.ships(key)]
    missing = sorted(set(PROOF) - set(mods.MODS))
    if missing:
        raise SystemExit('PROOF names mods that do not exist: %s' % ', '.join(missing))

    if options.list:
        for key in keys:
            name, line = parts(key)
            found = crop(key)
            state = ('crops/%s' % found) if found else ('waiting for %s' % PROOF[key])
            print('%-11s %-34s %s' % (key, name, state))
        return

    OUT.mkdir(parents=True, exist_ok=True)
    # The crops go WITH the pages, because a cover is captured from the page
    # and a browser resolves `crops/<mod>.png` against the page, not against
    # this file. Making the folder and leaving it empty rendered every cover
    # with a broken image and no error anywhere.
    out_crops = OUT / 'crops'
    out_crops.mkdir(exist_ok=True)
    for key in keys:
        found = crop(key)
        if found:
            shutil.copyfile(CROPS / found, out_crops / found)
    for key in keys:
        path = OUT / (key + '.html')
        path.write_text(cover(key), encoding='utf-8')
        found = crop(key)
        print('%-11s %s%s' % (key, path.relative_to(REPO),
                              '' if found else '   (gap: %s)' % PROOF[key]))
    print('')
    print('capture each at %dx%d CSS px, device pixel ratio 2 -> %dx%d' % (
        WIDTH, HEIGHT, WIDTH * 2, HEIGHT * 2))
    print('put a crop at tools/visuals/crops/<mod>.png and it replaces the gap')


if __name__ == '__main__':
    main()
