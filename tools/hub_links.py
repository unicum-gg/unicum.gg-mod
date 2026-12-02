"""Cross-link the hub pages: every page points at the others.

    python tools/hub_links.py            # rewrite every README's block
    python tools/hub_links.py --public   # link only to pages the hub serves

The pack points at the products and each product points at the pack and at its
siblings, generated from the manifest rather than typed into five files, so a
page added later is one entry in BLURB and not five edits of which four get
done. A product never links to itself: a page whose own name sits in its own
"see also" reads as a mistake.

`--public` is the option that matters on the day a page is created. The hub
serves a DRAFT to nobody, so a live page linking to one hands players four dead
links; with `--public` a page is listed only once an unauthenticated read can
see it. Run it again when the drafts are approved and the pack picks them up by
itself.

After this, `tools/hub_pages.py --check` reports the drift it just created, and
`--send` writes it to the hub.
"""
import argparse
import io
import os
import re
import sys
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'tools'))

from products import PRODUCTS  # noqa: E402

#: What each page is called in another page's list, and what it does in a few
#: words. Short on purpose: a signpost, not a second description.
BLURB = {
    'core': ('The full pack', 'every unicum.gg product in a single install'),
    'statistics': ('Statistics', 'player ratings and language flags across the game'),
    'twitch': ('Twitch', 'your Twitch chat in battle and in the garage'),
    'reload': ('Reload Announcer', 'tells your team you are reloading, as F8 does'),
    'skirmish': ('Detachment Sort', 'order the skirmish room member list'),
}

HEADING = '**More from unicum.gg**'


def public(mod_id):
    """Whether the hub serves this page to someone who is not its owner."""
    request = urllib.request.Request('https://wgmods.net/api/mods/%d/' % mod_id)
    request.add_header('X-Requested-With', 'XMLHttpRequest')
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return answer.status == 200
    except urllib.error.HTTPError as error:
        return error.code != 404
    except (urllib.error.URLError, TimeoutError, OSError):
        # Unreachable is not the same as unpublished. Leave the page listed
        # rather than silently stripping links because a network blinked.
        return True


def block(for_key, only_public=False):
    """One page's "More from unicum.gg" list, or '' when it would be empty."""
    lines = [HEADING, '']
    for key, product in PRODUCTS.items():
        if key == for_key or not product.hub:
            continue
        if only_public and not public(product.hub):
            continue
        name, what = BLURB[key]
        lines.append('- [%s](https://wgmods.net/%d/): %s' % (name, product.hub, what))
    return '\n'.join(lines) if len(lines) > 2 else ''


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--public', action='store_true',
                        help='link only to pages the hub already serves')
    args = parser.parse_args()

    for key, product in PRODUCTS.items():
        path = os.path.join(REPO, 'src', 'unicum', key, 'README.md')
        if not os.path.isfile(path):
            print('  %-11s no README' % key)
            continue
        text = io.open(path, encoding='utf-8').read()
        wanted = block(key, args.public)

        if HEADING in text:
            text = re.sub(re.escape(HEADING) + r'\n\n(?:- \[.*\n)+\n',
                          (wanted + '\n\n') if wanted else '', text)
        elif wanted:
            # Immediately above the Links block, which closes every page.
            marker = '\nLinks\n'
            if marker not in text:
                raise SystemExit('%s has no Links block to sit above' % path)
            text = text.replace(marker, '\n' + wanted + '\n' + marker, 1)

        io.open(path, 'w', encoding='utf-8', newline='\n').write(text)
        listed = wanted.count('\n- ') if wanted else 0
        print('  %-11s %s' % (key, '%d link(s)' % listed if listed else 'no public sibling yet'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
