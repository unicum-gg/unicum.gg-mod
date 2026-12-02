"""Which product each file of the mod belongs to, and what that costs.

The mod ships as one archive today. It is becoming several: a core that every
product requires, and one archive per product, each with its own page on the
hub. This file is the boundary, and `tools/checks/products.py` makes the CI
refuse any edge that crosses it.

WHY A MANIFEST RATHER THAN A FOLDER PER PRODUCT

Because the package stays ONE package. `unicum` is a single Python namespace
split across archives, and that is MEASURED, not assumed: on 2026-12-01 two
throwaway archives were installed in the live client, one shipping
`unicum_probe/__init__.pyc` and the other shipping only
`unicum_probe/extra.pyc`. The second imported the first's package, read a name
out of its `__init__`, and `ResMgr.openSection('scripts/client/unicum_probe')`
listed `['__init__.pyc', 'extra.pyc']`, one file from each archive. So the
split is a build-time fact, not a source-tree fact, and moving 103 files to
express it would break every import in one commit and prove nothing.

No other mod installed on that machine relies on this: across 20+ archives
from several authors, the only directories two of them share are the common
ancestors `scripts/client`, `scripts/client/gui` and `scripts/client/gui/mods`.
The client's own loader is the precedent, since `gui.mods` is a package whose
submodules come from every installed .wotmod.

WHY THE CORE IS NOT OPTIONAL

It is the condition of using any of the products: a player who wants the
reload announcement installs the core too, and the core is what carries the
account link and the uploads. That is deliberate. It also means the core
never needs a page of its own: every product's zip ships it alongside, the
way the vendored Gameface dependency already rides along at the path other
mods use, so the file is overwritten instead of existing twice.

WHAT THE CLIENT FORCES

An app's service layer holds ONE view: a second view loaded into the same app
destroys the first. So the two Scaleform movies (`unicum.lobby.swf`,
`unicum.battle.swf`) and the Gameface layouts belong to the CORE, which owns
them as a shared canvas, and a product ships what to draw rather than where.
Without that rule, the second product to draw in the garage would take the
slot from the first.

And the client's mod loader iterates a `set`, so the order the archives are
initialised in is not defined. The core must therefore come up on first use,
idempotently, whichever product asks first. Measured with the same probe: the
client MOUNTS the archives in alphabetical order (it logs each one) and then
ran the second archive's `init()` BEFORE the first's. The import worked anyway,
because a package's availability does not depend on which entry point ran, so
lazy initialisation is both necessary and sufficient.
"""
import collections
import os

#: Where the package lives, relative to the repo root.
SRC = 'src'

Product = collections.namedtuple('Product', 'key title mod_id entry owns')

#: The core, then the products, in the order they are meant to ship.
#:
#: `owns` is a tuple of paths relative to `src`, each matching itself and
#: everything under it. `entry` is the module the client imports out of
#: `scripts/client/gui/mods/`, and the loader lowercases and de-duplicates
#: those names, so two products may never share one.
PRODUCTS = collections.OrderedDict((product.key, product) for product in (
    Product(
        key='core',
        title='unicum.gg',
        mod_id='gg.unicum',
        entry='mod_unicum',
        owns=(
            # The wiring, the session and the self-timer.
            'unicum/__init__.py',
            'unicum/runtime',
            'unicum/config.py',
            'unicum/local_settings.py',
            'unicum/measuring.py',
            'unicum/motion.py',
            'unicum/reporting.py',
            # The site.
            'unicum/api',
            'unicum/build.py',
            # The canvas: the two Scaleform views and the Gameface layouts.
            'unicum/views.py',
            'unicum/layouts.py',
            'unicum/resources.py',
            'unicum/textures.py',
            'unicum/first_run.py',
            # Drawing primitives every product draws WITH, not surfaces.
            'unicum/badges.py',
            'unicum/badge_png.py',
            'unicum/badge_files.py',
            'unicum/badge_text.py',
            'unicum/badge_chips.py',
            'unicum/badge_glyphs.json',
            'unicum/figures.py',
            'unicum/modes.py',
            # Settings: one window, one native tab, one file on disk.
            'unicum/settings',
            'unicum/settings_window',
            'unicum/settings_tab.py',
            'unicum/mods_list.py',
            # The account, and what the core is the condition for.
            'unicum/game_link',
            'unicum/account_token.py',
            'unicum/battles',
            'unicum/loadouts',
            'unicum/replays',
            'unicum/web/results/replay_tab.js',
            # Opening unicum.gg from the game. In the core because three of
            # its names are read by two ratings surfaces and by the Twitch
            # panel, and because the Gameface layout it declares is the one
            # the Tab and results screens draw into.
            'unicum/tank_button',
            'unicum/context_menu.py',
            'unicum/web/hangar/tank_menu.js',
            'unicum/web/hangar/tank_menu.css',
            'unicum/web/hangar/icons',
        ),
    ),
    Product(
        key='ratings',
        title='unicum.gg Ratings',
        mod_id='gg.unicum.ratings',
        entry='mod_unicum_ratings',
        owns=(
            'unicum/battle',
            'unicum/battle_results',
            'unicum/lobby',
            'unicum/tab_screen.py',
            'unicum/name_markers.py',
            'unicum/minimap_names.py',
            'unicum/extended_info.py',
            'unicum/browser.py',
            'unicum/browser_scripts.py',
            'unicum/web/battle',
            'unicum/web/stronghold',
            'unicum/web/results/battle_results.js',
            'unicum/web/results/battle_results.css',
        ),
    ),
    Product(
        key='twitch',
        title='unicum.gg Twitch',
        mod_id='gg.unicum.twitch',
        entry='mod_unicum_twitch',
        owns=(
            'unicum/twitch',
            'unicum/twitch_window',
            'unicum/twitch_panel.py',
            'unicum/twitch_send.py',
            'unicum/twitch_badges.py',
            'unicum/web/hangar/twitch_panel.js',
            'unicum/web/hangar/twitch_panel.css',
            'unicum/web/hangar/panel_icons',
            # The account card is the CORE's surface and lives here only
            # because `twitch_panel` grew it; see DEBTS.
            'unicum/web/hangar/account_card.js',
            'unicum/web/hangar/account_card.css',
        ),
    ),
    Product(
        key='reload',
        title='unicum.gg Reload Announcer',
        mod_id='gg.unicum.reload',
        entry='mod_unicum_reload',
        owns=('unicum/auto_reload.py',),
    ),
    Product(
        key='skirmish',
        title='unicum.gg Detachment Sort',
        mod_id='gg.unicum.skirmish',
        entry='mod_unicum_skirmish',
        owns=('unicum/room_sort.py',),
    ),
))

#: Files that belong to no product and are not meant to ship.
#:
#: `maneuvers_probe` was swept into a commit about badge columns: it asks the
#: client for a clan-gateway token and writes it to a scratchpad path from
#: another session. It draws nothing and sends nothing, and it is imported by
#: `__init__.py` under a TEMPORAIRE comment.
UNSHIPPED = ('unicum/maneuvers_probe.py',)

#: Crossings that are DELIBERATE and must not be "fixed" away.
#:
#: There is exactly one, and it is the seam the whole split turns on: the core
#: enumerates the products and imports each one INSIDE its own installer, so a
#: module that is not in this install raises ImportError exactly where that
#: means "that archive is not installed" rather than taking the core down.
#: Something has to enumerate the products for the single-tree developer
#: install and for a one-archive build, and the core is the only thing that
#: sees them all.
SEAMS = {
    'unicum/__init__.py': 'the core names the products and imports each inside its own installer',
}

#: Crossings that are a debt, each with why it is still there and what pays it.
#:
#: The check asserts SEAMS and DEBTS together, EXACTLY: a new crossing fails
#: the build, and so does a debt that has been paid and not deleted. That is
#: the point. Each entry is keyed by the file the check names.
DEBTS = {
    # The core's share-build action reaches into the Twitch panel to say what
    # it did. It has to be inverted: the panel subscribes to the core.
    'unicum/tank_button/sharing.py': 'tells the Twitch panel what it shared; the panel should subscribe',
}


def owner(path):
    """The product a path belongs to, or None when nothing claims it.

    Matching is on whole path components, so `unicum/battle` never claims
    `unicum/battles` or `unicum/battle_results`.
    """
    path = path.replace(os.sep, '/')
    for product in PRODUCTS.values():
        for owned in product.owns:
            if path == owned or path.startswith(owned + '/'):
                return product.key
    return None


def unshipped(path):
    """Whether a path is deliberately not part of any product."""
    path = path.replace(os.sep, '/')
    return any(path == entry or path.startswith(entry + '/') for entry in UNSHIPPED)


#: What each product ships from OUTSIDE src/, by repo-relative path prefix.
#:
#: Kept apart from `owns` because these are a different question: `owns` says
#: who may import what, and this says which archive a built file goes into.
#: The paths under `build/` are generated (`tools/build_as3.py`, the npm steps
#: in `tools/flags` and `tools/badges`), so a missing one is a build that has
#: not run rather than a file nobody claims.
SHIPS = {
    'core': (
        # The canvas. `unicum.lobby.swf` carries four features in one movie
        # and `unicum.battle.swf` two, because an app's service layer holds a
        # single view, so both belong to whoever owns the canvas.
        'build/as3/unicum.lobby.swf',
        'build/as3/unicum.battle.swf',
        'build/as3/unicum.settings.swf',
        # Both Gameface declarations, including the Twitch window's. They are
        # one file each and a file may never ship from two archives, so the
        # core declares every layout; the Twitch entry simply resolves to
        # nothing until that archive is installed, and the core is mandatory,
        # so a player never pays for the entries they do not use.
        'res/gui/gen_resources/unicum.json',
        'res/mods/configs/res_map/unicum.json',
        'res/gui/gameface/mods/unicum/TankButton',
        'build/icon/unicum.png',
        'build/icon/tankButton',
    ),
    'ratings': (
        # The markers are a patched copy of the CLIENT's own app plus the
        # mod's classes, and shipping it replaces the client's. It belongs to
        # the product that draws markers: without this archive the client
        # draws its own, which is the right fallback.
        'build/as3/battleVehicleMarkersApp.swf',
        'build/as3/unicum.markers.swf',
        'build/as3/unicum.markers.classes.swf',
        'build/as3/unicum.markers.boot.swf',
        # 252 flags, drawn only by ratings surfaces. The core's FlagCache is
        # the service that reads them; the files are this product's data, and
        # keeping them out of the core keeps the archive everybody downloads
        # smaller.
        'build/flags',
    ),
    'twitch': (
        'res/gui/gameface/mods/unicum/TwitchWindow',
        'build/icon/twitch.png',
    ),
    'reload': (),
    'skirmish': (),
}

#: Build outputs that are inputs to another build step, never shipped.
NOT_SHIPPED = ('build/as3/libs', 'build/as3/royale', 'build/as3/royale.zip')


def shipper(path):
    """The product that ships a repo-relative path, or None when none does."""
    path = path.replace(os.sep, '/')
    for key, owned in SHIPS.items():
        for prefix in owned:
            if path == prefix or path.startswith(prefix + '/'):
                return key
    return None


def not_shipped(path):
    """Whether a build file is an input to another step rather than an artefact."""
    path = path.replace(os.sep, '/')
    return any(path == prefix or path.startswith(prefix + '/') for prefix in NOT_SHIPPED)
