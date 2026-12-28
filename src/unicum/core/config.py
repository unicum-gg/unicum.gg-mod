"""Settings that differ between a dev machine and a released mod."""
import os
import re

# The unicum.gg region this client plays on, from the client's own realm.
# unicum.gg covers the Wargaming servers only; anything else (a test server,
# a sandbox) reads as EU rather than guessing.
_REALM_REGIONS = {'EU': 'eu', 'NA': 'na', 'ASIA': 'asia'}


def region_of(realm):
    return _REALM_REGIONS.get(realm, 'eu')


try:
    from constants import CURRENT_REALM as _REALM
except ImportError:
    _REALM = None

REGION = region_of(_REALM)

#: The client's own realm string, kept apart from REGION for the one
#: decision that must tell a supported realm from an unknown one rather
#: than fold them together.
REALM = _REALM

#: Whether the in-game account link may run on this realm at all.
#:
#: Linking asks Wargaming for a sign-in on the player's own realm, and
#: only EU, NA and ASIA have an official endpoint the site is registered
#: for: the site's own /api/game/sign-in answers for exactly those three,
#: the realms it holds a Wargaming application for. `region_of` reads an
#: UNKNOWN realm as EU on purpose, which is harmless for a READ (the worst
#: of it is the wrong server's public ratings) but wrong for LINKING, where
#: it would send the player's game token to EU's sign-in. So linking keys
#: off the realm itself, not off REGION: on the Chinese realm, a test
#: server, or anything outside the three, the link is never offered and no
#: token is ever requested. Wargaming's review required this on 2026-12-22.
LINKABLE = _REALM in _REALM_REGIONS

_DEFAULT_API_BASE = 'https://unicum.gg'

# Overridden two ways, neither of which puts a LAN address in the repository.
#
# The environment variable is read once when the client starts, which is no
# use for a mod that is meant to be edited while the game runs. So a
# gitignored local_settings.py wins over it: dropping one in redirects the
# API on the next reload, without restarting anything.
try:
    from unicum import local_settings
except ImportError:
    local_settings = None

API_BASE = (
    getattr(local_settings, 'API_BASE', None)
    or os.environ.get('UNICUM_API_BASE')
    or _DEFAULT_API_BASE
).rstrip('/')

# Seconds before a player or clan is asked for again. It is never thrown
# away in the meantime -- a stale answer keeps being drawn while the fresh
# one is fetched, which is what the endpoint's stale-while-revalidate allows.
#
# Half an hour: /resolve carries ratings, which move with every crawl, where
# languages alone justified an hour. Still well above the endpoint's
# five-minute max-age, because the contacts list alone is ~3300 ids and at
# five minutes every rebuild after a short break would send 33 requests.
REFRESH_SECONDS = 1800

# Flags drawn per player or clan, in the API's order. About a third of players
# come back with more than one language, and declared clans list up to three.
MAX_FLAGS = 3

API_TIMEOUT = 10.0

# Development only: act as if this client were linked to nothing and followed
# no channel, to see the garage as a new player does, without forgetting the
# real links. Set in local_settings.py; takes effect on the next reload.
PREVIEW_SIGNED_OUT = bool(getattr(local_settings, 'PREVIEW_SIGNED_OUT', False))

# Development only: mods to leave uninstalled, by their key in tools/mods.py.
# Set in local_settings.py; takes effect on the next reload.
#
# It exists because a checkout is also somebody's live install. Playing or
# measuring without one mod otherwise means editing `_ORDERED`, which is a
# change to the tree that has to be remembered and reverted, and which a
# reload carries straight into the running client. This is gitignored, so it
# cannot be committed by accident and it cannot reach a release.
#
# `installed()` is read at render time, so a disabled mod simply has no
# sub-tab in the settings window, the same as one whose archive is absent.
DISABLED_MODS = frozenset(getattr(local_settings, 'DISABLED_MODS', None) or ())


def is_dev():
    """True in a developer checkout, False in every built archive.

    The build rewrites VERSION to the release number
    (tools/build_mods_lib.py), so the `-dev` suffix exists only in a checkout:
    a control gated on this is not in the package a player downloads and cannot
    reach them. Read lazily, because config is imported before
    `unicum.__init__` has finished defining VERSION.
    """
    import unicum
    return unicum.VERSION.endswith('-dev')


# Resolving a battle's players can take the site longer than the rest, and a
# timeout leaves the whole batch without ratings until it is asked again.
RESOLVE_TIMEOUT = 30.0

# Downloaded images, kept between sessions, inside the resource tree.
#
# They were briefly held outside it, in mods/configs, and handed to the
# engine with wg_addScaleformTexture so they would need no restart. That
# does not scale: with 252 flags registered before anything drew, a contacts
# list still rendered one. Memory textures are built for the single image
# the client uses them for -- a clan emblem, an achievement icon -- not for
# a list. Paths into the resource tree have no such ceiling.
#
# The cost is that ResMgr indexes at startup, so a flag downloaded now first
# appears next session. In practice the same handful of languages recur, so
# the cache is warm after a couple of sessions and nothing ships in the
# package.
FLAGS_RES_PATH = 'gui/maps/icons/unicum/flags'

# Rating badges, drawn in the client into this one folder (badges.py), which
# has to exist when the client starts, like the flags'.
BADGES_RES_PATH = 'gui/maps/icons/unicum/badges'

# The mod's icon in the modsListApi menu, rendered by tools/badges/icon.mjs
# like the hangar button's, in gui/maps/icons/unicum/tankButton.
ICON_RES_PATH = 'gui/maps/icons/unicum/icon.png'


# A client version folder and nothing else: digits and dots, as the client
# names the one it reads. res_mods holds whatever a player has put there, and
# a name of letters is not a version -- a folder parked by hand, a backup, an
# installer's own. MEASURED on 2026-12-16: a `_restyle_aside` folder sorted
# last and took every resource the mod writes, so Twitch badges were saved
# where the client never looks and the rating badges fell back to numbers for
# a week. The client reads res_mods/<its own version> and nothing beside it,
# so a folder that cannot be a version cannot be the one to write in.
_VERSION_NAME = re.compile(r'^\d+(\.\d+)*$')


def _version_key(name):
    """2.10.0.0 after 2.9.0.0, which a plain string sort gets backwards."""
    return [int(part) for part in name.split('.')]


# The res_mods version folder, found once. A client cannot be upgraded while
# it is running, so this cannot go stale within a session, and finding it is
# a directory listing plus a stat per entry.
#
# Measured before it was cached: `name_markers._sync` asks for a resource
# path nine times a second in battle and `views._watch` once a second, so
# this listing was 3% of all the Python the game's main thread ran, to
# recompute a string that never changed. A sampling profile of the client
# found it; nothing about the code looked expensive.
_VERSION_DIR = []


def _res_mods_root():
    if _VERSION_DIR:
        return _VERSION_DIR[0]
    root = 'res_mods'
    try:
        versions = sorted((name for name in os.listdir(root)
                           if _VERSION_NAME.match(name)
                           and os.path.isdir(os.path.join(root, name))), key=_version_key)
    except OSError:
        versions = []
    # Cached even when nothing was found: a client with no res_mods folder
    # would otherwise pay the failed listing on every call, forever.
    _VERSION_DIR.append(os.path.join(root, versions[-1]) if versions else None)
    return _VERSION_DIR[0]


def _res_mods_dir(res_path):
    """Where resource files live on disk, relative to the client's directory.

    The res_mods folder is version-named and the mod has no business
    hardcoding a client version, so the one that is there is the one used.
    """
    root = _res_mods_root()
    if root is None:
        return None
    return os.path.join(root, *res_path.split('/'))


def res_mods_file(res_path):
    """A resource file's path on disk, or None without a res_mods folder."""
    return _res_mods_dir(res_path)


CACHE_DIR = _res_mods_dir(FLAGS_RES_PATH)
BADGES_DIR = _res_mods_dir(BADGES_RES_PATH)

# Resolved players and clans, kept between sessions. Plain data read with
# plain file I/O, so unlike the flags it has no business being in the
# resource tree.
#
# Its job is the first paint: lookups are answered over the network but
# consumed synchronously, so without it every game start draws one unmarked
# contacts list before the answers arrive.
RESOLVE_STORE = os.path.join('mods', 'configs', 'unicum', 'resolve.json')

# The site's rating colour scales, refreshed at most daily.
SCALES_STORE = os.path.join('mods', 'configs', 'unicum', 'scales.json')
