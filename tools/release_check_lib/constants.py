# -*- coding: utf-8 -*-
from __future__ import absolute_import
import collections
import re

#: Where the package lives inside an archive, which is where ResMgr merges it.
_PACKAGE = 'res/scripts/client/unicum/'

#: Where a path the build ships from outside src/ lands inside an archive.
#:
#: `mods.SHIPS` says WHICH mod ships a file; this says WHERE it goes, the one
#: thing the manifest leaves to the builder (`members()` in build_mods.py).
#: Restated rather than imported because that builder runs on Python 3 and
#: this runs on the client's 2.7 -- and it is not a second source of truth: if
#: the two disagree, the archive is missing a file named here, which fails.
_INSIDE = (
    ('build/as3/', 'res/gui/flash/'),
    # The restyled client libraries keep the client's own file names and go in
    # at the client's own path: that IS the override.
    ('build/restyle/', 'res/gui/flash/'),
    ('build/flags/', 'res/gui/maps/icons/unicum/flags/'),
    ('build/icon/tankButton/', 'res/gui/maps/icons/unicum/tankButton/'),
    # res/ is already written in the archive's own layout, so it ships as it is.
    ('res/', 'res/'),
)

#: The two shipped files that are renamed on the way in (build_mods.ICONS).
_RENAMED = {
    'build/icon/unicum.png': 'res/gui/maps/icons/unicum/icon.png',
    'build/icon/twitch.png': 'res/gui/maps/icons/unicum/twitch.png',
}

#: Suffixes that are page text, not a runtime asset.
#:
#: A mod's README is what its hub page says (tools/hub_pages.py), written for
#: players reading the portal. Both builders exclude it now; they did not, and
#: the per-mod archives then carried all eight of them into the client, 35419
#: bytes of page text, which is why this is a check and not a comment.
_PAGES = ('.md',)

#: Package resources the code reads through `resources.py`, by the path it asks
#: for. Each is checked in the run that carries the mod `mods.owner()` gives
#: it, because a lone archive holds only its own.
_READS = (
    'core/web/hangar/tank_menu.js', 'core/web/hangar/tank_menu.css',
    'core/web/hangar/account_card.js', 'core/web/hangar/account_card.css',
    'core/web/results/replay_tab.js',
    'twitch/web/hangar/twitch_panel.js', 'twitch/web/hangar/twitch_panel.css',
    'statistics/web/stronghold/core.js', 'statistics/web/results/battle_results.js',
    'statistics/web/results/battle_results.css',
    'core/badge_glyphs.json',
)

#: Folders the code LISTS through `resources.py`, with a name that must be in
#: each, or None where only the listing itself can be asserted.
_LISTS = (
    ('core/web/hangar/panel_icons', 'settings.png'),
    ('twitch/web/hangar/panel_icons', 'collapse.png'),
    ('core/web/hangar/icons', None),
)

#: Paths the CLIENT reads itself, in C++, before any mod runs, so these are
#: asked of ResMgr rather than of a namelist. Leaving the Gameface declaration
#: out is how the tank page button and the Twitch window silently fail to
#: appear, and there is no second road to check it any more: openwg's res_map
#: half answers -1 on every WG realm (src/unicum/core/layouts.py). Which
#: archive must hold each is `mods.shipper()`'s answer, not a constant here.
_CLIENT_READS = ('gui/gameface/mods/unicum/TankButton/TankButton.js',
                 'gui/gen_resources/unicum.json')

_ID = re.compile(r'<id>\s*(.+?)\s*</id>')
_VERSION = re.compile(r'<version>\s*(.+?)\s*</version>')

Archive = collections.namedtuple('Archive', 'path names key version meta')
