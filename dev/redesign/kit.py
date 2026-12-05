"""The drawing primitives the modern client builds its controls out of.

Every control in the modern interface is the same handful of layers stacked in
the same order: a tinted plate, a tiled texture, a nine-sliced border-image,
and an overlay that only appears on hover or press. Nothing is a flat fill and
nothing is a one-pixel stroke, so a restyle that reaches for `draw.rectangle`
has already lost the look before it picks a colour.

This module is those layers, and only those. It is deliberately literal about
the CSS it implements, because the values are measured from the client's own
stylesheets and the point of writing them here is that they stay checkable:
every function says which declaration it is the equivalent of.

The one thing it CANNOT do is composite against the hangar. A CSS blend mode
reads the backdrop, and the backdrop of a Scaleform bitmap is whatever the
scene happens to be. So a blend is applied against the layers accumulated so
far and the result keeps its own alpha, which is exact wherever the stack below
is opaque and a close approximation where it is not.
"""
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, 'reference', 'ui_kit')


# ------------------------------------------------------------------ loading

def load(name):
    """A texture from the client's own ui_kit, by the file name it ships under.

    The names here are the flattened ones of reference/ui_kit, where a slash in
    `gui/maps/icons/ui_kit/common/secondary_background.png` became a double
    underscore. Keeping the client's own words means a CSS url() can be matched
    to a file by eye.
    """
    path = os.path.join(KIT, name)
    if not os.path.isfile(path):
        raise SystemExit('missing %s; extract the ui_kit first' % path)
    return Image.open(path).convert('RGBA')


# ------------------------------------------------------------------ cleaning
#
# The client's surface textures are not flat colour. They carry grain: dust,
# specks, hairline scratches, scuffed patches. Measured as the spread of what
# a 3px blur removes, on the assets this restyle composites:
#
#     common__secondary_background        3.90 alpha, no gradient under it
#     patterns__default_background        5.55 alpha, 10.15 luma, over a real gradient
#     common__primary_background          2.86 alpha,  8.62 luma, over a real gradient
#     patterns__dark_noise                3.34 alpha, nothing under it
#     checkbox__background                3.48 alpha, nothing under it
#     popover__background                 0.74 alpha, already clean
#
# That grain is invisible in the client, because what sits behind every one of
# those surfaces is the hangar: busy, sharp, and far louder than a scratch. It
# stops being invisible the moment there IS no hangar behind it, which is what
# the window's blurred backdrop did. Every speck then becomes the most
# structured thing in a smooth field, and the window reads as dirty glass.
#
# The restyle is modern, and modern surfaces are clean. So the grain comes
# out. The distinction that matters is between grain and SHAPE: a 32x32 border
# pattern varies enormously from pixel to pixel because it is an edge, and a
# gradient across a 1540px plate is a design decision. Only the high
# frequencies go.


def uniform(img):
    """The texture replaced by its own average, at the same size.

    For a texture that is grain and nothing else. What is left is the colour
    and the density the client chose, with none of the dirt.
    """
    pixels = list(img.convert('RGBA').getdata())
    n = float(len(pixels))
    mean = tuple(int(round(sum(p[i] for p in pixels) / n)) for i in range(4))
    return Image.new('RGBA', img.size, mean)


def degrain(img, radius=10, wrap=True):
    """The grain removed, the gradient kept.

    For a texture whose low frequencies are a real gradient. A blur wide
    enough to erase specks and scratches is still far narrower than anything
    drawn on purpose across hundreds of pixels.

    `wrap` tiles the texture three by three and blurs the middle copy, so a
    texture meant to repeat has no seam at the join and no darkened edge from
    the blur running off the end. Turn it off for one that is scaled to fill
    rather than repeated.
    """
    from PIL import ImageFilter
    img = img.convert('RGBA')
    if not wrap:
        return img.filter(ImageFilter.GaussianBlur(radius))
    w, h = img.size
    big = Image.new('RGBA', (w * 3, h * 3))
    for j in range(3):
        for i in range(3):
            big.paste(img, (i * w, j * h))
    return big.filter(ImageFilter.GaussianBlur(radius)).crop((w, h, w * 2, h * 2))


def blank(w, h):
    return Image.new('RGBA', (w, h), (0, 0, 0, 0))


# ------------------------------------------------------------------ margins

def inner(size, margins):
    """The box left once a bitmap's empty border is taken off it."""
    (w, h), (left, top, right, bottom) = size, margins
    iw, ih = w - left - right, h - top - bottom
    if iw < 1 or ih < 1:
        raise SystemExit('margins %s leave nothing of %dx%d to draw in'
                         % (margins, w, h))
    return iw, ih


def pad(img, size, margins):
    """A drawing put back in a bigger box, the rest left transparent.

    The empty border of a Scaleform bitmap is spacing, not slack: see
    padding.py, which measures it off the client's own art. This is the half
    that puts it back.
    """
    w, h = size
    out = blank(w, h)
    out.paste(img, (margins[0], margins[1]))
    return out


# -------------------------------------------------------- background-repeat

def tiled(texture, w, h):
    """`background-repeat: repeat` at the texture's natural size."""
    out = blank(w, h)
    tw, th = texture.size
    for y in range(0, h, th):
        for x in range(0, w, tw):
            out.paste(texture, (x, y))
    return out


def repeat_y(texture, w, h):
    """`background: ... center/100% auto repeat-y`, the scrollbar thumb's fill.

    The texture is scaled to the full width, keeping its aspect, then stacked
    down the height. Scaling to width and NOT to height is what keeps the grain
    the same size on a short thumb and a tall one.
    """
    tw, th = texture.size
    scaled = texture.resize((w, max(1, int(round(th * w / float(tw))))), Image.LANCZOS)
    return tiled(scaled, w, h)


def cover(texture, w, h):
    """`background-size: cover`, scaled up until it fills, centred."""
    tw, th = texture.size
    k = max(w / float(tw), h / float(th))
    scaled = texture.resize((max(1, int(round(tw * k))), max(1, int(round(th * k)))), Image.LANCZOS)
    out = blank(w, h)
    out.paste(scaled, ((w - scaled.size[0]) // 2, (h - scaled.size[1]) // 2))
    return out


def centred(texture, w, h, size=None):
    """One copy of a texture, centred, optionally resized. `no-repeat`."""
    if size:
        texture = texture.resize(size, Image.LANCZOS)
    out = blank(w, h)
    tw, th = texture.size
    out.paste(texture, ((w - tw) // 2, (h - th) // 2))
    return out


# --------------------------------------------------------- border-radius

def circle_mask(w, h, oversample=8):
    """`border-radius: 50%`: the coverage of the disc that fills the box.

    Drawn eight times too big and averaged down, because a disc fourteen
    pixels across has no good hard-edged answer: aliased it reads as a
    polygon, and the client's own ring is antialiased the whole way round. The
    reduction is a box filter, which is the average of the pixels it covers
    and nothing else -- a sharper filter rings, and a ring here is a bright
    halo outside the circle.
    """
    from PIL import ImageDraw
    big = Image.new('L', (w * oversample, h * oversample), 0)
    ImageDraw.Draw(big).ellipse((0, 0, w * oversample - 1, h * oversample - 1), fill=255)
    return big.resize((w, h), Image.BOX)


def clip(img, mask):
    """`img` kept only where `mask` is lit.

    What a radius does to a background: the layers are drawn square, as the
    CSS declares them, and the box cuts them at the end.
    """
    from PIL import ImageChops
    out = img.convert('RGBA').copy()
    out.putalpha(ImageChops.multiply(out.getchannel('A'), mask))
    return out


# ---------------------------------------------------------- border-image

def border_image(src, w, h, slice_px, width=None, sides='trbl'):
    """`border-image: url(src) <slice>/<width>rem round`.

    The four corners are placed unscaled and each edge is TILED along its
    length rather than stretched, which is what `round` means and what keeps
    the grain the same size on a 40 pixel checkbox and a 400 pixel button.

    `sides` drops edges the CSS drops: a tab that is not the first child gets
    `border-image-width: 1rem 1rem 1rem 0`, which is no left edge, so that
    neighbouring tabs share one line instead of drawing two.
    """
    sw, sh = src.size
    s = slice_px
    d = slice_px if width is None else width
    if d != s:
        # border-image-width differing from the slice scales each piece. The
        # kit only ever uses equal values, so this stays an explicit refusal
        # rather than a silently wrong resample.
        raise SystemExit('border-image-width %d != slice %d is not modelled' % (d, s))
    out = blank(w, h)

    top = src.crop((s, 0, sw - s, s))
    bottom = src.crop((s, sh - s, sw - s, sh))
    left = src.crop((0, s, s, sh - s))
    right = src.crop((sw - s, s, sw, sh - s))

    # An edge runs between the corners that are actually drawn, not between
    # the corners that would exist if every side were. Insetting by `s`
    # regardless of `sides` leaves an s-pixel notch at each end of the top and
    # bottom runs of a tab whose left edge is dropped, because the corner that
    # would have covered it is dropped with the side it belongs to.
    x0 = s if 'l' in sides else 0
    x1 = w - s if 'r' in sides else w
    if x1 > x0:
        for x in range(x0, x1, max(1, top.size[0])):
            if 't' in sides:
                out.paste(top, (x, 0))
            if 'b' in sides:
                out.paste(bottom, (x, h - s))
    y0 = s if 't' in sides else 0
    y1 = h - s if 'b' in sides else h
    if y1 > y0:
        for y in range(y0, y1, max(1, left.size[1])):
            if 'l' in sides:
                out.paste(left, (0, y))
            if 'r' in sides:
                out.paste(right, (w - s, y))

    # The corners go on last, over the tiled edges, as the renderer draws them.
    corners = (
        ('tl', (0, 0), src.crop((0, 0, s, s))),
        ('tr', (w - s, 0), src.crop((sw - s, 0, sw, s))),
        ('bl', (0, h - s), src.crop((0, sh - s, s, sh))),
        ('br', (w - s, h - s), src.crop((sw - s, sh - s, sw, sh))),
    )
    for name, pos, piece in corners:
        # A corner belongs to two edges, so it is drawn only when both of them
        # are. Drop the left edge and the two left corners go with it, which is
        # what makes a row of tabs read as one strip.
        if name[0] in sides and name[1] in sides:
            out.paste(piece, pos)
    return out


# ------------------------------------------------------------- flat layers

def solid(w, h, rgb, alpha=1.0):
    """`background-color` with an opacity, which is most of this kit's plates."""
    return Image.new('RGBA', (w, h), tuple(rgb) + (int(round(255 * alpha)),))


def radial_gradient(w, h, inner, outer, rx=0.51, ry=0.50):
    """`radial-gradient(<rx> <ry> at 50% 50%, inner 0%, outer 100%)`.

    The one gradient the kit uses, and it is what makes the primary button and
    the slider thumb read as LIT rather than as a flat pale rectangle. The
    radii are fractions of the box, so the ellipse stretches with it exactly
    as the CSS does.
    """
    out = Image.new('RGBA', (w, h))
    px = out.load()
    cx, cy = w / 2.0, h / 2.0
    a, b = max(1e-6, rx * w), max(1e-6, ry * h)
    for y in range(h):
        for x in range(w):
            dx, dy = (x + 0.5 - cx) / a, (y + 0.5 - cy) / b
            t = min(1.0, (dx * dx + dy * dy) ** 0.5)
            px[x, y] = tuple(int(round(inner[i] + (outer[i] - inner[i]) * t))
                             for i in range(3)) + (255,)
    return out


def stroke(w, h, rgb, alpha=1.0, width=1, inset=0):
    """`border: <width>rem solid <colour>` on a box inset from the edges.

    The tab's own rule is `border: 1rem solid rgba(40,40,40,.6)` with every
    side inset by 1rem, which is a rectangle one pixel in from the art's edge.
    """
    out = blank(w, h)
    px = out.load()
    c = tuple(rgb) + (int(round(255 * alpha)),)
    for i in range(width):
        t, b = inset + i, h - 1 - inset - i
        l, r = inset + i, w - 1 - inset - i
        if t > b or l > r:
            break
        for x in range(l, r + 1):
            px[x, t] = c
            px[x, b] = c
        for y in range(t, b + 1):
            px[l, y] = c
            px[r, y] = c
    return out


def inner_shadow(w, h, rgb, alpha, spread=1):
    """`box-shadow: inset 0 0 0 <spread>rem <colour>`, a band inside the edge."""
    return stroke(w, h, rgb, alpha, width=spread, inset=0)


def drop_shadow(w, h, box, rgb, alpha, dy=0, blur=8, spread=0):
    """`box-shadow: 0 <dy>px <blur>px <spread>px <colour>`, outside a box.

    The one shadow this kit CAN draw. The others are left out because they
    fall outside the bitmap and a bitmap has no outside -- but a panel whose
    art is smaller than its own bitmap does have one, and the client uses it:
    the context menu is a 199 pixel plate in a 273 pixel file, and the 36
    columns either side hold exactly this.

    `box` is (left, top, right, bottom) margins of the thing casting it.
    """
    from PIL import ImageFilter
    left, top, right, bottom = box
    mask = Image.new('L', (w, h), 0)
    mask.paste(255, (max(0, left - spread),
                     max(0, top - spread + dy),
                     min(w, w - right + spread),
                     min(h, h - bottom + spread + dy)))
    if blur:
        # CSS's blur radius is twice the standard deviation of the Gaussian,
        # which is the one conversion everybody gets wrong by a factor of two.
        mask = mask.filter(ImageFilter.GaussianBlur(blur / 2.0))
    out = Image.new('RGBA', (w, h), tuple(rgb) + (0,))
    out.putalpha(mask.point(lambda v: int(v * alpha)))
    return out


def retint(img, rgb, gain=1.0):
    """Keep a drawing's shape and shading, replace the hue it was drawn in.

    For the glyphs the modern kit has no equivalent of -- a minimise bar, a
    resize grip, a stepper arrow -- redrawing from scratch would mean inventing
    a shape, and inventing is what makes a copy read as a mod. So the client's
    own drawing is kept pixel for pixel and only its colour is replaced: the
    luminance becomes a multiplier on the target, the alpha is untouched.
    """
    out = Image.new('RGBA', img.size)
    sp, op = img.load(), out.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = sp[x, y]
            lum = (r * 299 + g * 587 + b * 114) // 1000
            k = min(255, int(lum * gain))
            op[x, y] = (rgb[0] * k // 255, rgb[1] * k // 255, rgb[2] * k // 255, a)
    return out


def retint_to(img, rgb):
    """`retint` with the gain that lands the drawing's own brightest pixel on rgb.

    For a piece whose shape is already right and only its hue is wrong: a rule
    that fades out at both ends, a track with a falloff either side. `retint`
    alone is no use there, because it multiplies the target by the pixel's own
    luminance and a dark olive line has almost none: #39362D is luminance 53,
    so the line would come out at a fifth of the colour asked for.

    Anchoring the gain on the brightest pixel keeps every other pixel in
    proportion to it, which is what preserves the ramp. And a pixel with no
    luminance at all stays black, which matters more than it sounds: the
    client draws these rules with a black halo above and below, and a halo
    retinted to a grey would read as a second line.
    """
    px = img.load()
    w, h = img.size
    peak = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a <= 8:
                continue
            peak = max(peak, (r * 299 + g * 587 + b * 114) // 1000)
    if peak <= 0:
        # Nothing lit to anchor on. Returning the drawing unchanged is the
        # honest answer; tinting it would be inventing a colour for an empty
        # bitmap.
        return img
    return retint(img, rgb, gain=255.0 / peak)


def neutralise(img):
    """Keep a drawing exactly as it is, minus the hue it was drawn in.

    The last of the olive is in places the modern kit has no opinion about: a
    range slider's end caps, a numeric stepper's arrows, the dashed rule of a
    tooltip. Redrawing them would mean inventing, and tinting them towards a
    chosen grey would change how light they are. Setting red, green and blue
    all to the pixel's own luminance changes neither its shape nor its value:
    it only stops it being khaki.
    """
    out = Image.new('RGBA', img.size)
    sp, op = img.load(), out.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = sp[x, y]
            lum = (r * 299 + g * 587 + b * 114) // 1000
            op[x, y] = (lum, lum, lum, a)
    return out


def repaint(img, rgb):
    """Keep a drawing's alpha exactly, replace its colour with one flat value.

    For a glow that is a shape made of alpha -- a slider's filled track is a
    bright core with a falloff either side, and all of that lives in the alpha
    channel -- this swaps the hue without touching the shape of the light.
    """
    out = Image.new('RGBA', img.size)
    sp, op = img.load(), out.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            op[x, y] = (rgb[0], rgb[1], rgb[2], sp[x, y][3])
    return out


def neutral_of(rgb):
    """The same value with no hue, for a solid fill rather than a bitmap."""
    lum = (rgb[0] * 299 + rgb[1] * 587 + rgb[2] * 114) // 1000
    return (lum, lum, lum)


def opacity(img, a):
    """CSS `opacity` on a layer: scale its alpha, leave its colour alone."""
    if a >= 1.0:
        return img
    out = img.copy()
    px = out.load()
    w, h = out.size
    for y in range(h):
        for x in range(w):
            r, g, b, al = px[x, y]
            px[x, y] = (r, g, b, int(round(al * a)))
    return out


# --------------------------------------------------------------- compositing

def _blend_normal(cb, cs):
    return cs


def _blend_screen(cb, cs):
    return 255 - (255 - cb) * (255 - cs) // 255


def _blend_overlay(cb, cs):
    if cb <= 127:
        return 2 * cb * cs // 255
    return 255 - 2 * (255 - cb) * (255 - cs) // 255


def _blend_dodge(cb, cs):
    if cs >= 255:
        return 255
    return min(255, cb * 255 // (255 - cs))


BLENDS = {
    'normal': _blend_normal,
    'screen': _blend_screen,
    'overlay': _blend_overlay,
    'color-dodge': _blend_dodge,
}


def over(base, layer, mode='normal'):
    """Composite `layer` onto `base`, the way the compositing spec says to.

        Co = as*(1-ab)*Cs + as*ab*B(Cb,Cs) + (1-as)*ab*Cb
        ao = as + ab*(1-as)

    Using the spec rather than a plain paste is what makes `screen` and
    `overlay` mean anything at all: with a simple paste a blend mode is just a
    colour change, and the pattern layers of this kit, which are ALL blended,
    come out as grey smears.
    """
    if base.size != layer.size:
        raise SystemExit('cannot composite %s onto %s' % (layer.size, base.size))
    fn = BLENDS[mode]
    out = Image.new('RGBA', base.size)
    bp, lp, op = base.load(), layer.load(), out.load()
    w, h = base.size
    for y in range(h):
        for x in range(w):
            br, bg, bb, ba = bp[x, y]
            sr, sg, sb, sa = lp[x, y]
            if sa == 0:
                op[x, y] = (br, bg, bb, ba)
                continue
            ao = sa + ba * (255 - sa) // 255
            if ao == 0:
                op[x, y] = (0, 0, 0, 0)
                continue
            res = []
            for cb, cs in ((br, sr), (bg, sg), (bb, sb)):
                v = (sa * (255 - ba) * cs
                     + sa * ba * fn(cb, cs)
                     + (255 - sa) * ba * cb)
                res.append(min(255, max(0, v // (255 * ao) if ao else 0)))
            op[x, y] = (res[0], res[1], res[2], ao)
    return out


def stack(w, h, layers, base=None):
    """Draw a list of (image, blend mode) bottom to top over `base`."""
    out = blank(w, h) if base is None else base
    for layer in layers:
        if layer is None:
            continue
        img, mode = layer if isinstance(layer, tuple) else (layer, 'normal')
        out = over(out, img, mode)
    return out


def flatten(w, h, layers, backdrop):
    """One translucent bitmap that LOOKS like a CSS stack full of blend modes.

    This is the step the first three attempts did not have, and the reason a
    faithful transcription of the cascade still came out wrong. A blend mode
    reads the backdrop. In the browser that backdrop is the dark window behind
    the control; baked into a Scaleform bitmap there is no backdrop at all, so
    `screen` against nothing returns the pattern's own light grey and a tab
    meant to be a whisper comes out a smear.

    So the stack is drawn twice. Once over transparency, which gives the
    COVERAGE the control should have, and once over the backdrop it will really
    sit on, which gives the COLOUR the player should see. Then solve

        seen = a * colour + (1 - a) * backdrop

    for the colour, and the bitmap composites back to exactly `seen` over that
    backdrop while still being translucent over anything else.

    `backdrop` is not invented: it is what the window's own face resolves to,
    which is the client's secondary_background texture, and it is measured
    rather than chosen. A control drawn for a different ground wants a
    different value here, which is why it is an argument and not a constant.
    """
    free = stack(w, h, layers)
    seen = stack(w, h, layers, base=Image.new('RGBA', (w, h), tuple(backdrop) + (255,)))
    out = Image.new('RGBA', (w, h))
    fp, sp, op = free.load(), seen.load(), out.load()
    for y in range(h):
        for x in range(w):
            a = fp[x, y][3]
            if a == 0:
                op[x, y] = (0, 0, 0, 0)
                continue
            px = []
            for i in range(3):
                v = (sp[x, y][i] * 255 - (255 - a) * backdrop[i]) // a
                px.append(min(255, max(0, v)))
            op[x, y] = (px[0], px[1], px[2], a)
    return out


# ------------------------------------------------------------------ reports

def describe(img):
    """What a generated bitmap actually came out as, in one line.

    Printed after every draw on purpose: the single most common way a layer
    stack goes wrong is coming out opaque, and the mean alpha says so instantly.
    """
    px = list(img.getdata())
    n = len(px)
    a = [p[3] for p in px]
    lit = [p for p in px if p[3] > 8]
    if not lit:
        return 'fully transparent'
    m = len(lit)
    return ('mean #%02X%02X%02X  alpha min %d max %d mean %d  covered %d%%'
            % (sum(p[0] for p in lit) // m, sum(p[1] for p in lit) // m,
               sum(p[2] for p in lit) // m, min(a), max(a), sum(a) // n,
               100 * m // n))
