"""Cross-link the hub pages: every page points at the others.

    python tools/hub_links.py            # rewrite every README's block
    python tools/hub_links.py --public   # link only to pages the hub serves
    python tools/hub_links.py --check    # say what would change, write nothing

The pack points at the mods and each mod points at the pack and at its
siblings, generated from the manifest rather than typed into five files, so a
page added later is one entry in BLURB and not five edits of which four get
done. A mod never links to itself: a page whose own name sits in its own
"see also" reads as a mistake.

`--public` is the option that matters on the day a page is created. The hub
serves a DRAFT to nobody, so a live page linking to one hands players four dead
links; with `--public` a page is listed only once an unauthenticated read can
see it. Run it again when the drafts are approved and the pack picks them up by
itself.

THE PACK HAS NO ROOM FOR THIS. `block` returns nothing for the core, because
its description spends what it has on saying what the mod sends. See the
ceiling below.

THE HUB'S CEILING. A description stops at about 3000 characters, and past it
the hub keeps the old text and says nothing -- no error, no truncation
visible in the form. So this writes the link NAMES and not the sentence each
BLURB holds: with the sentences the block costs 222 characters and pushes
every page over; without them it costs 75. `statistics` and `twitch` are over
on their own text, by about 1200, and no change here reaches that.

`--check` is a dry run and no more than that: it prints what each README would
become and returns 0 even when that differs from what the README holds. Giving
it teeth would be meaningless, because what a README "should" carry depends on
which option you pass -- `--public` legitimately strips four links from four
pages for as long as the hub is still sitting on the drafts. The verdict worth
failing a build on is `tools/hub_pages.py --check`, which compares a README
against the page the hub actually serves.

A mod still IN DEVELOPMENT is left out of BOTH ends of this, and deliberately
rather than incidentally. One end was already out: it has no URL to be listed
under, because `mods.py` refuses to let an unfinished mod carry a hub id at
all, so the `not mod.hub` test in `block` had been doing it by side effect.
That test is now joined by the real reason, because the two absences are
different facts -- one is mended by writing the page, the other only by
shipping the mod. The other end was NOT out, and that was the incidental half:
this tool had written a five-link list into the README of a mod with no page
(seen in `src/unicum/restyle/README.md`, 2026-12-07), which is upkeep on a page
no player can open. Such a README is left alone now, and picked up again the
day the mod ships.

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

import mods  # noqa: E402

#: What each page is called in another page's list, and what it does in a few
#: words. Short on purpose: a signpost, not a second description.
BLURB = {
    'core': ('The full pack', 'every unicum.gg mod in a single install'),
    'statistics': ('Statistics', 'player ratings and language flags across the game'),
    'twitch': ('Twitch', 'your Twitch chat in battle and in the garage'),
    'reload': ('Reload Announcer', 'tells your team you are reloading, as F8 does'),
    'skirmish': ('Detachment Sort', 'order the skirmish room member list'),
    'minimap': ('Player names on Minimap', 'who is on that flank, not just what they drive'),
    'discord': ('Discord Presence', 'what you are playing, on your Discord profile'),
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
    for key, mod in mods.MODS.items():
        # A mod in development has no URL to hand anyone, which is not the
        # same absence as a finished mod still waiting for its page: one is
        # fixed by shipping it, the other by writing the page.
        if key == for_key or not mods.ships(key) or not mod.hub:
            continue
        if for_key == 'core':
            # The pack's page has no room. Its description carries the whole
            # of what the mod sends, which is the one section that may not be
            # cut, and that leaves it within a hundred characters of the
            # hub's ceiling: measured 3084 refused, 2977 accepted, and this
            # block costs 111. The other pages are smaller and keep theirs.
            continue
        if only_public and not public(mod.hub):
            continue
        if key not in BLURB:
            # A page was written and this file was not. Say so, because the
            # KeyError this replaces named the mod and nothing else, and the
            # fix is one line rather than anything to investigate.
            raise SystemExit('%s has a hub page (%d) and no BLURB entry in '
                             'tools/hub_links.py: add the short name and the one '
                             'line every other page will link it by.' % (key, mod.hub))
        name, _what = BLURB[key]
        # The name alone, because the hub's description field stops at about
        # 3000 characters and silently drops anything longer -- no error, the
        # old text simply stays. Measured on 8311 the day this was written:
        # 3018 saved, 3188 did not. With `what` on each line the block costs
        # 222 characters and every one of the five pages lands just over;
        # without it, it costs 75 and four of the five fit.
        #
        # `what` stays in BLURB: it is the one line that says what each mod
        # is, the covers and the notes read it, and it goes back on these
        # lines the day the descriptions have the room.
        lines.append('- [%s](https://wgmods.net/%d/)' % (name, mod.hub))
    return '\n'.join(lines) if len(lines) > 2 else ''


def relink(text, wanted):
    """(text, problem): the README with its list replaced, and why it could not be.

    Split out of `main` so that `--check` asks this exact question rather than
    working the answer out a second way: a check that re-implements the edit
    ends up checking itself. The problem is handed back rather than exited on,
    because a dry run that dies at the first unplaceable list stops reporting
    the pages behind it -- and there is one: `src/unicum/minimap/README.md`
    carries neither block, so it has nowhere for a list to go.
    """
    if HEADING in text:
        return re.sub(re.escape(HEADING) + r'\n\n(?:- \[.*\n)+\n',
                      (wanted + '\n\n') if wanted else '', text), None
    if wanted:
        # Immediately above the Links block, which closes every page.
        marker = '\nLinks\n'
        if marker not in text:
            return text, 'has no Links block to sit above'
        return text.replace(marker, '\n' + wanted + '\n' + marker, 1), None
    return text, None


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--public', action='store_true',
                        help='link only to pages the hub already serves')
    parser.add_argument('--check', action='store_true',
                        help='dry run: say what would change, write nothing, fail on nothing')
    args = parser.parse_args()

    for key, mod in mods.MODS.items():
        if not mods.ships(key):
            print('  %-11s in development, so it has no page to link from' % key)
            continue
        path = os.path.join(REPO, 'src', 'unicum', key, 'README.md')
        if not os.path.isfile(path):
            print('  %-11s no README' % key)
            continue
        text = io.open(path, encoding='utf-8').read()
        wanted = block(key, args.public)
        after, problem = relink(text, wanted)
        listed = wanted.count('\n- ') if wanted else 0
        state = '%d link(s)' % listed if listed else 'no public sibling yet'

        if args.check:
            print('  %-11s %s, %s' % (key, state, problem if problem else
                                      'WOULD CHANGE' if after != text else 'up to date'))
            continue

        if problem:
            raise SystemExit('%s %s' % (path, problem))
        io.open(path, 'w', encoding='utf-8', newline='\n').write(after)
        print('  %-11s %s' % (key, state))
    return 0


if __name__ == '__main__':
    sys.exit(main())
