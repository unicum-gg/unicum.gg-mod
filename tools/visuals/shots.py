"""The gallery images a hub page shows, composed from the shots in the game.

    python tools/visuals/shots.py            write build/visuals/gallery/*.jpg
    python tools/visuals/shots.py --list     what each image is waiting for

A hub gallery holds up to five images per page. Posted raw, a 2560x1440 battle
frame puts the thing the page is about in a corner two hundred pixels wide,
and the reader of a page called "Player names on Minimap" cannot read a single
name. So each image is composed: the frame as it was, the region that matters
enlarged beside it, and a line naming what is on screen.

WHAT MAY BE DONE TO A SCREENSHOT

`covers.py` states the rule this file obeys: a cover is a designed object and
may be designed; a picture of the interface is a claim about the interface,
and a claim has to be true. Cropping, enlarging and labelling keep the claim
true, because every pixel of both panels comes from one real frame and the
orange box says which part. Retouching the interface, compositing two moments
into one, or captioning a thing the frame does not show would break it, and
nothing here can do any of those: this file only ever crops and scales.

The captions are the client's own words -- a setting's name and the value it
is on -- and not a sentence written here. That is deliberate twice over: a
caption is public text, and a caption that paraphrases can drift from the
screen above it, where "Minimap labels: Player" cannot.

TWO LAYOUTS, ONE HEIGHT

`compare` is the frame plus the enlarged region, for anything whose subject is
small inside a battle. `single` is the region alone, for a settings window,
where the frame around it is a dimmed garage that teaches nothing. Both render
at the same panel height, so five images of one gallery follow each other
without jumping.

Zones are fractions of the frame, not pixels, so a shot retaken at another
resolution crops to the same place instead of silently sliding off it.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SHOTS = REPO / 'assets' / 'screenshots'
OUT = REPO / 'build' / 'visuals' / 'gallery'
#: The mark, as a raster. `assets/icon.svg` is the source and `covers.py` hands
#: it to a browser, which reads SVG; PIL does not, so the same drawing sits
#: beside it as a PNG and a gallery image carries the mark its cover carries.
#:
#: NOT `build/icon/unicum.png`, which is the mark the archives ship: that one
#: is a WHITE hexagon outlined in orange, drawn to hold up over whatever the
#: garage puts behind it. On this bar it read as a different brand.
ICON = REPO / 'assets' / 'icon.png'

sys.path.insert(0, str(HERE.parent))
import mods  # noqa: E402

WIDTH = 1920
#: The height of a panel, shared by both layouts so a gallery does not jump.
PANEL = 708
GROUND = (16, 16, 18)
ACCENT = (242, 83, 34)
TEXT = (238, 234, 222)
MUTED = (138, 132, 118)
PAD = 44
GAP = 36
BAR = 88
#: The mark in the caption bar, below the 50px the raster is drawn at so it is
#: never scaled up.
MARK = 44
BRAND = 'unicum.gg'

#: The minimap, bottom right of a 16:9 frame, and the settings window, middle.
MINIMAP = (0.7559, 0.5639, 0.9414, 1.0)
SETTINGS = (0.3267, 0.2599, 0.6725, 0.7366)
#: The Skirmish window, middle of the garage: the member list, its header and
#: the dropdown above it. Measured on the frames taken 2026-12-08.
ROOM = (0.1660, 0.1320, 0.7820, 0.6000)
#: The team chat, bottom left of a 16:9 frame: the lines themselves and the
#: TO TEAM row under them. Re-measured on B10 on 2026-12-14, which is the frame
#: this crops. The first reading, taken on B6, ran to 0.27 of the width and
#: 0.655 of the height: a chat line is about 0.08 of the width, so three fifths
#: of the panel came out ground, and the lines sat small inside it. Narrower is
#: not emptier here -- `single` centres the panel and the gallery already shows
#: a narrow one for every settings window.
CHAT = (0.0, 0.6880, 0.1450, 0.8450)
#: The settings window down to where the Twitch group ends, rather than the
#: whole of it: that sub-tab holds four lines, and SETTINGS below would give
#: them the top left corner of a panel two thirds empty window. The tab row
#: stays in, because "unicum.gg" beside the client's own tabs is half of what
#: the image says. Measured on S3 of 2026-12-16.
SETTINGS_TWITCH = (0.3439, 0.2780, 0.6604, 0.5420)
#: The Twitch panel in the garage, under the account card on the mission
#: column. Measured on G8 of 2026-12-16. The panel is where the player left
#: it, so this frames the panel of THAT shot and not a place in the hangar: a
#: retake that drags it elsewhere wants this read again, which is why the one
#: it was measured on is written down.
PANEL_ZONE = (0.8539, 0.5643, 0.9914, 0.7311)
#: The left players panel: the vehicle rows, the WNX/WR/BTL columns with the
#: rating hugging the icon, and the language flags. Measured on B2 of
#: 2026-12-24. The frame beside it in `compare` carries the right panel, which
#: mirrors this one since 0.16.0, so the enlargement reads one side and the
#: frame proves the pair.
PANEL_LEFT = (0.0, 0.022, 0.178, 0.303)
#: The allied vehicles that carry a name marker, name over rating over flags.
#: Measured on B4 of 2026-12-24, which is the frame this crops: a retake that
#: puts the tanks elsewhere wants this read again.
MARKERS = (0.178, 0.100, 0.460, 0.420)

#: Each page's gallery, in the order the hub shows it: the shot id from
#: `dev/screenshots.md`, the layout, the region, and the caption.
#:
#: The first two of a row are the ones that have to be right: the hub crops
#: its thumbnail from the first, and the second is what a reader sees next.
GALLERY = {
    # The players panel first: it is the core shot of the whole mod and the
    # hub crops its thumbnail from it. Then the names above the vehicles, the
    # same ratings where the player meets them in the world.
    'statistics': (
        ('B2', 'compare', PANEL_LEFT, 'The players panel, both sides'),
        ('B4', 'compare', MARKERS, 'Names above vehicles'),
        ('S2', 'single', SETTINGS, 'unicum.gg settings, Statistics'),
    ),
    'skirmish': (
        ('D2', 'single', ROOM, 'The detachment member list, sort dropdown open'),
        ('D1', 'single', ROOM, 'The detachment member list'),
        ('S9', 'single', SETTINGS, 'unicum.gg settings, Detachment'),
        # The dropdown in this frame reads "By vehicle", which is one of the
        # game's own four orders. The caption said "sorted by rating" and was
        # published that way: a claim about the interface that the interface
        # does not make. The rating order is the mod's whole point and no shot
        # of it exists yet (`dev/screenshots.md`, D4).
        ('D3', 'single', ROOM, 'The same list, sorted by vehicle'),
    ),
    # A chat line is wide and short, so `compare` cannot hold it: at that
    # ratio the two panels shrink to fit the width and the gallery would
    # jump from one image to the next, which is the one thing both layouts
    # are built to avoid. The line says where it is on its own anyway, which
    # is what the frame beside it would have been for.
    'reload': (
        ('B10', 'single', CHAT, 'Announce reloading: Every gun'),
        ('S4', 'single', SETTINGS, 'unicum.gg settings, Reload'),
        ('B11', 'single', CHAT, 'Announce reloading: Autoloaders only'),
    ),
    # The panel first: it is the one image where the whole thing is visible at
    # once, badges, colours and all, and the hub crops its thumbnail from it.
    # Then the same chat in the game's own, which is the other half of what the
    # page offers, and only then the settings and the receiver. `single`
    # throughout: the panel and the chat are both small corners of a hangar or
    # a battle, and the frame around them is scenery.
    'twitch': (
        ('G8', 'single', PANEL_ZONE, 'The Twitch chat panel in the garage'),
        ('B7', 'single', CHAT, 'The same chat in the battle chat'),
        ('S3', 'single', SETTINGS_TWITCH, 'unicum.gg settings, Twitch'),
        ('B8', 'single', CHAT, 'Writing back: the TO TWITCH receiver'),
    ),
    'minimap': (
        ('B6', 'compare', MINIMAP, 'Minimap labels: Player'),
        ('B12', 'compare', MINIMAP, 'Minimap labels: Vehicle and player'),
        ('S6', 'single', SETTINGS, 'unicum.gg settings, Minimap'),
        ('B13', 'compare', MINIMAP, 'Minimap labels: Vehicle'),
        ('S8', 'single', SETTINGS, 'unicum.gg settings, Minimap labels'),
    ),
}

_FONTS = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts'
_FACES = {'bold': ('segoeuib.ttf', 'arialbd.ttf'), 'plain': ('segoeui.ttf', 'arial.ttf')}


def font(weight, size):
    for name in _FACES[weight]:
        path = _FONTS / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def shot(name):
    """The frame a gallery entry is cut from, whatever extension it was saved with."""
    for suffix in ('.jpg', '.png', '.jpeg'):
        found = SHOTS / (name + suffix)
        if found.exists():
            return found
    return None


def box(frame, zone):
    """A fractional zone as pixels of this frame."""
    return (int(zone[0] * frame.width), int(zone[1] * frame.height),
            int(zone[2] * frame.width), int(zone[3] * frame.height))


def mark(size):
    """The unicum.gg mark at `size`, or None with a word about where it lives."""
    if not ICON.is_file():
        raise SystemExit('no %s: it is the PNG beside assets/icon.svg, and it is '
                         'committed, so a missing one means something deleted it.'
                         % ICON.relative_to(REPO))
    return Image.open(ICON).convert('RGBA').resize((size, size), Image.LANCZOS)


def caption(image, draw, height, text):
    bottom = height - BAR
    draw.rectangle([0, bottom, WIDTH, height], fill=(10, 10, 11))
    logo = mark(MARK)
    image.paste(logo, (PAD, bottom + (BAR - MARK) // 2), logo)
    draw.text((PAD + MARK + 20, bottom + (BAR - 34) // 2), text, font=font('bold', 29), fill=TEXT)
    plain = font('plain', 23)
    draw.text((WIDTH - PAD - draw.textlength(BRAND, font=plain), bottom + (BAR - 29) // 2),
              BRAND, font=plain, fill=MUTED)


def compare(source, zone, text, out):
    """The frame as it was, and the region that matters enlarged beside it."""
    frame = Image.open(source).convert('RGB')
    area = box(frame, zone)
    ratio_zone = (area[2] - area[0]) / float(area[3] - area[1])
    ratio_frame = frame.width / float(frame.height)
    panel = PANEL
    left, right = int(panel * ratio_frame), int(panel * ratio_zone)
    if left + right + 2 * PAD + GAP > WIDTH:
        panel = int((WIDTH - 2 * PAD - GAP) / (ratio_frame + ratio_zone))
        left, right = int(panel * ratio_frame), int(panel * ratio_zone)
    height = panel + 2 * PAD + BAR

    image = Image.new('RGB', (WIDTH, height), GROUND)
    draw = ImageDraw.Draw(image)
    image.paste(frame.resize((left, panel), Image.LANCZOS), (PAD, PAD))
    draw.rectangle([PAD - 1, PAD - 1, PAD + left, PAD + panel], outline=(70, 68, 62))

    x = PAD + left + GAP
    image.paste(frame.crop(area).resize((right, panel), Image.LANCZOS), (x, PAD))
    draw.rectangle([x - 2, PAD - 2, x + right + 1, PAD + panel + 1], outline=ACCENT, width=2)

    # The same box on the frame, so the enlargement is not a claim about some
    # other moment: it names the place it was cut from.
    scale = left / float(frame.width)
    draw.rectangle([PAD + int(area[0] * scale), PAD + int(area[1] * scale),
                    PAD + int(area[2] * scale), PAD + int(area[3] * scale)],
                   outline=ACCENT, width=2)
    caption(image, draw, height, text)
    image.save(out, quality=94)
    return image.size


def single(source, zone, text, out):
    """The region alone, for a window whose surroundings teach nothing."""
    frame = Image.open(source).convert('RGB')
    area = frame.crop(box(frame, zone))
    width = int(PANEL * area.width / float(area.height))
    height = PANEL + 2 * PAD + BAR
    image = Image.new('RGB', (WIDTH, height), GROUND)
    draw = ImageDraw.Draw(image)
    x = (WIDTH - width) // 2
    image.paste(area.resize((width, PANEL), Image.LANCZOS), (x, PAD))
    draw.rectangle([x - 1, PAD - 1, x + width, PAD + PANEL], outline=(70, 68, 62))
    caption(image, draw, height, text)
    image.save(out, quality=94)
    return image.size


LAYOUTS = {'compare': compare, 'single': single}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--list', action='store_true',
                        help='what each image is waiting for, and write nothing')
    parser.add_argument('--mod', help='one mod rather than every one with a gallery')
    options = parser.parse_args()

    keys = [key for key in GALLERY if options.mod in (None, key)]
    if options.mod and not keys:
        raise SystemExit('%s has no gallery in GALLERY' % options.mod)
    missing = sorted(set(GALLERY) - set(mods.MODS))
    if missing:
        raise SystemExit('GALLERY names mods that do not exist: %s' % ', '.join(missing))

    if not options.list:
        OUT.mkdir(parents=True, exist_ok=True)
    for key in keys:
        for position, (name, layout, zone, text) in enumerate(GALLERY[key], 1):
            source = shot(name)
            if source is None:
                print('%-9s %d  %-4s waiting for the shot (dev/screenshots.md)' % (key, position, name))
                continue
            if options.list:
                print('%-9s %d  %-4s %-8s %s' % (key, position, name, layout, text))
                continue
            out = OUT / ('%s-%d-%s.jpg' % (key, position, name))
            size = LAYOUTS[layout](source, zone, text, out)
            print('%-9s %d  %-4s %dx%d  %s' % (key, position, name, size[0], size[1],
                                               out.relative_to(REPO)))


if __name__ == '__main__':
    main()
