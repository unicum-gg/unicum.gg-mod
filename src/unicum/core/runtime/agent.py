"""How the mod names itself to the servers it asks.

Every request used to leave anonymous. `BigWorld.fetchURL` sends no
`User-Agent` of its own, and no caller in the mod set one, so a player's
client reached the API as an unnamed thing -- which is also all that
anti-bot protection has to decide about, and the API's logs could not tell
one version of the mod from another or from a scraper.

The client itself does not work that way: it builds `tanks-EU/<version>`
for its own platform requests (`gui/platform/base/request.py`), which is
also the proof that fetchURL sends whatever `User-Agent` the caller hands
it rather than one of its own.

The shape is the server's convention for the requests it makes to other
people (unicum.gg's `packages/shared/src/lib/bot-headers.ts`):
`name/region/version (+url)`, the Googlebot-style form a WAF reads to
classify a request as an identified bot. Both halves of the project then
announce themselves the same way.

Nothing here names a player. The mod's version, the region and the client's
build are facts about an install, and they travel to our own API and to the
Twitch CDN the chat badges come from.
"""
from unicum.core import config

_PRODUCT = 'unicum.gg-mod'
_HOME = 'https://unicum.gg'

# Everything a token of ours may carry. An allowlist rather than an escape,
# because a newline in a header value is a second header: the version comes
# from this package and the region from a fixed table, but the client's build
# is read from a file in the game directory that a launcher or another mod
# can write.
_ALLOWED = frozenset('abcdefghijklmnopqrstuvwxyz'
                     'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-')

# Built once per load. A reload purges the package, so a new version or a
# patched client is picked up on the next one without anything invalidating
# this.
_AGENT = None


def user_agent():
    """`unicum.gg-mod/eu/1.2.3 (+https://unicum.gg) WoT/2.4.0.2`."""
    global _AGENT
    if _AGENT is None:
        _AGENT = _build()
    return _AGENT


def _build():
    agent = '%s/%s/%s (+%s)' % (_PRODUCT, _safe(config.REGION),
                                _safe(_version()), _HOME)
    client = _client_version()
    # A second product token, so the client's build is still readable when
    # the version.xml it comes from says nothing and there is none.
    return '%s WoT/%s' % (agent, _safe(client)) if client else agent


def _version():
    """This package's version, stamped in at build time.

    Imported here rather than at the top of the file: `unicum/__init__.py`
    defines VERSION below the core's own imports, so a module-level import
    of it would be circular. By the time anything fetches, the package is
    whole.
    """
    try:
        from unicum import VERSION
        return VERSION
    except ImportError:
        return 'unknown'


def _client_version():
    """The client's own build, as `2.4.0.2`, or None.

    Through the battle uploads' reader rather than a second copy of it: that
    one already knows the version.xml string carries a `#build` suffix and
    non-breaking spaces, and that the exe's own number stops at `2.4.0.0`.
    """
    from unicum.core.battles import naming
    return naming.full_version()


def _safe(text):
    return str(''.join(c for c in '%s' % (text,) if c in _ALLOWED)) or 'unknown'
