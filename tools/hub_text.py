"""The hub page's text, written once as Markdown and rendered to its HTML.

Each wgmods page stores three fields per language -- title, description and
installation_guide -- and the last two are HTML. Measured across both
localisations of mod 7928 on 2026-12-02, the whole corpus uses exactly seven
tags: p, strong, ul, ol, li, a, br. Nothing else. So the text fits in a README
beside the product it describes, and the page becomes a rendering of a file in
this repo rather than the only copy of itself.

That it was the only copy is not hypothetical. The Russian text existed nowhere
but the hub, on a page that spent weeks returning 404 and came within one
purged version of being unrecoverable. And the English install guide told
players the mod lands in `mods/2.4.0.1/` for three client versions after that
stopped being true, because nothing could tell it had gone stale.

Two rules make this safe to run unattended, and they are the whole design:

  1. REFUSE WHAT YOU DO NOT UNDERSTAND. A Markdown construct with no HTML here
     raises `Refused` instead of being dropped. The failure to avoid is not a
     crash, it is a heading someone writes that never reaches the page and
     never reports that it did not.

  2. A NEWLINE IS A <br>. Standard Markdown folds a single newline into a
     space; the hub's own text does not, and its link block is one paragraph of
     five lines joined by <br>. Making the newline significant is what lets
     `render(parse(html))` come back byte-identical, which is what the drift
     check compares. Without it that check would differ forever and be switched
     off inside a week, which is worse than not having written it.

The round trip is pinned by `tools/checks/hub.py` against the real text of
every page in the manifest, so a hub that changes its markup fails a check here
rather than silently fighting the publisher.
"""
import re

#: The only tags the hub's own text uses. Anything else is a bug in a README,
#: or a change on their side worth knowing about.
TAGS = ('p', 'strong', 'ul', 'ol', 'li', 'a', 'br')


class Refused(Exception):
    """A README said something the hub has no shape for, or the reverse."""


def _escape(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _unescape(text):
    return text.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')


_PIECE = re.compile(r'\*\*[^*]+\*\*|\[[^\]]+\]\([^)\s]+\)')
_LINK = re.compile(r'\[([^\]]+)\]\(([^)\s]+)\)')
_BOLD = re.compile(r'\*\*([^*]+)\*\*')


def inline(text):
    """`**bold**` and `[label](url)`, and deliberately nothing else."""
    out, pos = [], 0
    for match in _PIECE.finditer(text):
        out.append(_escape(text[pos:match.start()]))
        piece = match.group(0)
        if piece.startswith('**'):
            out.append('<strong>%s</strong>' % _escape(_BOLD.match(piece).group(1)))
        else:
            label, url = _LINK.match(piece).groups()
            # A relative link on the hub resolves against wgmods.net, which is
            # never what a mod page means.
            if not url.startswith(('https://', 'http://', 'mailto:')):
                raise Refused('a link must be absolute, got %r' % url)
            out.append('<a href="%s">%s</a>' % (_escape(url), _escape(label)))
        pos = match.end()
    out.append(_escape(text[pos:]))
    rendered = ''.join(out)
    if '*' in rendered:
        raise Refused('unpaired * in %r; the hub has no shape for it' % text[:60])
    return rendered


def render(markdown):
    """Markdown to the hub's HTML. Raises `Refused` on anything unsupported."""
    html = []
    for block in re.split(r'\n\s*\n', markdown.strip('\n')):
        lines = [line.rstrip() for line in block.split('\n') if line.strip()]
        if not lines:
            continue
        if all(line.startswith('- ') for line in lines):
            html.append('<ul>%s</ul>'
                        % ''.join('<li>%s</li>' % inline(line[2:]) for line in lines))
        elif all(re.match(r'\d+\. ', line) for line in lines):
            html.append('<ol>%s</ol>'
                        % ''.join('<li>%s</li>' % inline(re.sub(r'^\d+\. ', '', line))
                                  for line in lines))
        else:
            for line in lines:
                # A heading, a quote, a fence, a table or a half-written list:
                # all of them would render as a paragraph and lose their point.
                if line.startswith(('#', '>', '```', '|', '---', '* ', '+ ')):
                    raise Refused('no hub shape for %r' % line[:60])
            html.append('<p>%s</p>' % '<br>'.join(inline(line) for line in lines))
    return ''.join(html)


_TAG = re.compile(r'<(/?)([a-zA-Z0-9]+)([^>]*)>')


def _inline_back(html):
    """The inverse of `inline`, for reading a live page into a README."""
    out = re.sub(r'<strong>(.*?)</strong>', lambda m: '**%s**' % m.group(1), html, flags=re.S)
    out = re.sub(r'<a href="([^"]+)">(.*?)</a>',
                 lambda m: '[%s](%s)' % (m.group(2), m.group(1)), out, flags=re.S)
    if '<' in out:
        raise Refused('a tag this cannot read back: %r' % out[:80])
    return _unescape(out)


def parse(html):
    """The hub's HTML back to Markdown, so a live page can seed a README."""
    for _slash, tag, _rest in _TAG.findall(html):
        if tag.lower() not in TAGS:
            raise Refused('the hub served <%s>, which is outside the seven' % tag)
    blocks = []
    for match in re.finditer(r'<(p|ul|ol)>(.*?)</\1>', html, re.S):
        kind, body = match.group(1), match.group(2)
        if kind == 'p':
            blocks.append('\n'.join(_inline_back(part) for part in body.split('<br>')))
        else:
            items = re.findall(r'<li>(.*?)</li>', body, re.S)
            mark = (lambda i: '- ') if kind == 'ul' else (lambda i: '%d. ' % (i + 1))
            blocks.append('\n'.join(mark(i) + _inline_back(item)
                                    for i, item in enumerate(items)))
    return '\n\n'.join(blocks)


#: What a README is split into, and the heading that ends the description.
#:
#: One file per language rather than three, because the three fields are one
#: piece of writing: a title, what it does, and how to install it. Splitting
#: them into separate files would make the page harder to read than the form it
#: replaces, which would defeat the point.
INSTALL_HEADING = '## Installation'


def split(markdown):
    """A README into (title, description, installation_guide), all Markdown.

    The title is the `# ` heading, the description everything up to
    `## Installation`, and the guide everything after it. A README with no
    guide is allowed: not every page needs one.
    """
    text = markdown.replace('\r\n', '\n').strip('\n')
    if not text.startswith('# '):
        raise Refused('a README must open with "# " and the page title')
    title, _, rest = text.partition('\n')
    title = title[2:].strip()
    if not title:
        raise Refused('the page title is empty')
    before, sep, after = rest.partition('\n' + INSTALL_HEADING)
    if sep and after.strip() and not after.startswith('\n'):
        raise Refused('%r must be alone on its line' % INSTALL_HEADING)
    return title, before.strip('\n'), after.strip('\n')


def compose(title, description, guide):
    """The inverse of `split`, for seeding a README from a live page."""
    parts = ['# %s' % title, '', description]
    if guide.strip():
        parts += ['', INSTALL_HEADING, '', guide]
    return '\n'.join(parts).rstrip('\n') + '\n'
