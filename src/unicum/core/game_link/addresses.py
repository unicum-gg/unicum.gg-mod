"""The addresses this flow answers, and how an ending is read off one.

Split out of `in_game` because it is a different question from opening a
browser: which of OUR addresses the navigation filter must stand in front of,
and what each one means. The filter itself stays where the window is, since
it closes that window.
"""
from __future__ import absolute_import

import re

#: Every link on the page the player lands on points here, and nowhere else.
#: The destinations are the site's business: this only has to recognise that
#: the player clicked something, and send the same address to a browser that
#: can open it.
OUT_PATH = '/connect/out'

#: Where the link ends up when it did not work. Wargaming sends the browser
#: to the site's game callback (`proof.game_link_url`); refused, that callback
#: redirects here with a state saying which way it failed.
DONE_PATH = '/connect/done'

#: The one of those states the mod has a screen for: Wargaming did not finish
#: the sign-in, so nothing was sent and nothing changed. The others
#: (`wrong-account`, `taken`) are left to the site, which explains each one
#: properly and which the mod would only be able to answer vaguely.


#: The endings the mod has a screen for. `linked` is deliberately NOT one of
#: them: a success is not taken from an address, it is taken from the site
#: answering that the account is really linked, which the polling does within
#: a tick of landing here.
#:
#: `twitch` is not one either, and cannot be: a link that chains to Twitch
#: never opens the game's browser at all (`attempt.start`), because twitch.tv
#: is not an address this browser will load.
REFUSALS = ('error', 'wrong-account', 'taken')


def _refusal(url):
    """Which refusal this address carries, or None.

    Written as "which refusal is it" rather than "did it succeed", and that
    is the whole of it. The first attempt asked for a token and a status
    that said ok, and treated everything else as a refusal -- which caught a
    REAL sign-in on its way through and left the player pressing CONFIRM to
    no effect. The one thing this must never do is stand in front of a link
    that worked, so anything it does not recognise goes to the site.
    """
    for state in REFUSALS:
        if 'state=' + state in url:
            return state
    return None


def _named(url):
    """The nickname the site put in the address, bounded, or ''.

    Only `wrong-account` carries one, and it is Wargaming's answer for
    somebody else: shown so the player can see WHICH account answered.
    """
    import re
    found = re.search(r'[?&]name=([^&#]{1,32})(?:&|$)', url)
    if not found:
        return ''
    try:
        from urllib import unquote
        name = unquote(found.group(1))
    except Exception:
        name = found.group(1)
    return name if re.match(r'^[\w\-. ]{1,32}$', name) else ''


def _without_token(url):
    """The address with every credential taken out, for the log.

    A token belongs in the client's browser and in nothing we write to a file
    that players post in support threads. Wargaming's review refused a release
    on 2026-12-11 over the CLIENT logging one of ours; writing one ourselves
    would be the same defect with nobody else to blame.

    It used to match `access_token` alone, and the plain `token` of
    Wargaming's sign-in went straight through: six lines of one in a real
    game.log on 2026-12-09, written by a logger of ours that has since gone.
    So the match is on the parameter NAME, every spelling of it, and the first
    parameter counts too -- it is the one that carries the `?`, which is why
    the name is taken from after it.
    """
    out = []
    for part in url.split('&'):
        name = part.split('=', 1)[0]
        bare = name.rsplit('?', 1)[-1].lower()
        if bare == 'token' or bare.endswith('_token') or bare.endswith('access_token'):
            out.append(name + '=<token>')
        else:
            out.append(part)
    return '&'.join(out)


#: The one of them that is not a link out but a door. The page ends on
#: "Back to the garage", and a page cannot close a window the client owns,
#: so it asks for an address instead and this takes the window away. Handing
#: this one to a browser would open unicum.gg's home page on the player's
#: second screen for no reason at all.
CLOSE = OUT_PATH + '?to=close'


def home_url(base):
    """unicum.gg's home page, for the last screen's Explore link."""
    return base.rstrip('/') + '/'


def profile_url(base, region, name):
    """The linked player's own page: `<base>/<region>/players/<name>`.

    These two are our OWN addresses, not the site's `/connect/out` redirector:
    the last screen opens them directly in the player's browser. Falls back to
    the players index when there is no name, so the link always leads somewhere
    rather than to a half-formed path.
    """
    base = base.rstrip('/')
    if not name:
        return '%s/%s/players' % (base, region)
    try:
        from urllib import quote
        slug = quote(name.encode('utf-8'), safe='')
    except Exception:
        slug = name
    return '%s/%s/players/%s' % (base, region, slug)
