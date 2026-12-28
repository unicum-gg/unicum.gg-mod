"""Which mod each file belongs to, and what that costs.

THE WORDS. A **mod** is one shipped thing with its own page on the hub:
Statistics, Twitch, Reload Announcer, Detachment Sort. The **pack** is all
of them in one install, which is also the core's own page. "The mod" alone,
anywhere in this repo, still means the whole of unicum.gg, and a mod by
somebody else is said so.

The pack shipped as one archive until 0.12.0. It is now several: a core that
every mod requires, and one archive per mod, each with its own page. This
file is the boundary, and `tools/checks/boundaries.py` makes the CI refuse
any edge that crosses it.

WHY A MANIFEST RATHER THAN A FOLDER PER MOD

Because the package stays ONE package. `unicum` is a single Python namespace
split across archives, and that is MEASURED, not assumed: on 2026-12-01 two
throwaway archives were installed in the live client, one shipping
`unicum_probe/__init__.pyc` and the other shipping only
`unicum_probe/extra.pyc`. The second imported the first's package, read a name
out of its `__init__`, and `ResMgr.openSection('scripts/client/unicum_probe')`
listed `['__init__.pyc', 'extra.pyc']`, one file from each archive. So the
split is a build-time fact, not a source-tree fact, and moving 103 files to
express it would break every import in one commit and prove nothing.

No mod by anyone else on that machine relies on this: across 20+ archives
from several authors, the only directories two of them share are the common
ancestors `scripts/client`, `scripts/client/gui` and `scripts/client/gui/mods`.
The client's own loader is the precedent, since `gui.mods` is a package whose
submodules come from every installed .wotmod.

WHY THE CORE IS NOT OPTIONAL

It is the condition of using any of them: a player who wants the reload
announcement installs the core too, and the core is what carries the account
link and the uploads. That is deliberate. It also means the core never needs
a page to itself, because the pack IS its page: every mod's zip ships it
alongside, the way the vendored Gameface dependency already rides along at
the path other authors use, so the file is overwritten instead of existing
twice.

WHAT THE CLIENT FORCES

An app's service layer holds ONE view: a second view loaded into the same app
destroys the first. So the two Scaleform movies (`unicum.lobby.swf`,
`unicum.battle.swf`) and the Gameface layouts belong to the CORE, which owns
them as a shared canvas, and a mod ships what to draw rather than where.
Without that rule, the second mod to draw in the garage would take the
slot from the first.

And the client's mod loader iterates a `set`, so the order the archives are
initialised in is not defined. The core must therefore come up on first use,
idempotently, whichever mod asks first. Measured with the same probe: the
client MOUNTS the archives in alphabetical order (it logs each one) and then
ran the second archive's `init()` BEFORE the first's. The import worked anyway,
because a package's availability does not depend on which entry point ran, so
lazy initialisation is both necessary and sufficient.
"""
import collections
import io
import os

#: Where the package lives, relative to the repo root.
SRC = 'src'

Mod = collections.namedtuple('Mod', 'key title mod_id entry owns hub')

#: Where the repo root is, for reading the manifests off disk.
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _manifest(key):
    """One package's manifest, read from `src/unicum/<key>/mod.json`.

    JSON, not a Python module, so the Python 2.7 client and this Python 3 build
    both read it without importing the package (which imports the game). It is
    the one place a mod's identity lives: the title the hub shows, its mod_id
    and entry for the build, its hub page id, its install order, whether it is
    still in development, and what it ships from outside `src/`. `owns` is there
    only for the core, which owns the seam files beside its folder; every other
    mod owns its own package and says nothing.
    """
    import json
    # io.open, not the builtin: this module is imported by the Python 2.7
    # selftest as well as the Python 3 build, and 2.7's open() takes no
    # `encoding`. io.open is the same call in both and decodes as utf-8.
    with io.open(os.path.join(REPO, SRC, 'unicum', key, 'mod.json'), encoding='utf-8') as handle:
        return json.load(handle)


#: Every package under `src/unicum` that carries a `mod.json`: the core and
#: each mod. Nothing is hand-listed -- adding a mod is dropping its package with
#: a manifest, and this finds it. `MODS`, the ship list, the workshop map and
#: the development set are all read from here, so there is one source of truth.
_MANIFESTS = dict(
    (name, _manifest(name))
    for name in os.listdir(os.path.join(REPO, SRC, 'unicum'))
    if os.path.isfile(os.path.join(REPO, SRC, 'unicum', name, 'mod.json')))


def _owns(key):
    """What a mod owns: its own package, unless its manifest says otherwise.

    Only the core owns more than one path -- the seam (`unicum/__init__.py`,
    `unicum/products.py`) beside its folder -- so only the core's manifest
    carries an explicit `owns`.
    """
    return tuple(_MANIFESTS[key].get('owns', ('unicum/' + key,)))


#: The core first (it comes up before any mod), then the mods in install order:
#: ratings first, the one a player is most likely to be looking at while the
#: rest come up; restyle last, its art already mounted by the time code runs.
#: `entry` is the module the client imports out of `scripts/client/gui/mods/`,
#: and the loader lowercases and de-duplicates those names, so two mods may
#: never share one. `hub` is the mod's page on wgmods, or None while it has
#: none; 7928 is the pack, which is the core's page, so the core has no separate
#: page of its own. The page's own text lives beside the code as README.md and
#: README.ru.md, which `tools/hub_pages.py` pairs to the page by key.
_IN_ORDER = sorted(
    _MANIFESTS,
    key=lambda key: (-1 if key == 'core' else _MANIFESTS[key].get('order', 0), key))

MODS = collections.OrderedDict(
    (key, Mod(key=key,
              title=_MANIFESTS[key]['title'],
              mod_id=_MANIFESTS[key]['mod_id'],
              entry=_MANIFESTS[key]['entry'],
              owns=_owns(key),
              hub=_MANIFESTS[key]['hub']))
    for key in _IN_ORDER)

#: Mods that are not finished, and so reach no player.
#:
#: A status of its own, because the two facts this repo already carried are
#: different ones. `hub=None` says a mod has no page yet, which a finished mod
#: can be waiting for; `config.DISABLED_MODS`, out of a developer's gitignored
#: `local_settings.py`, says one machine is not loading it today. Neither says
#: "not ready for players", and that is the one a release has to obey.
#:
#: Read from each manifest's `in_development` flag rather than hand-listed, so a
#: mod declares its own status beside its code. The build of the pack leaves
#: these out, the release check fails if one is in a release, and the hub tools
#: skip them; `tools/release.py` keeps a commit that only touches one of them
#: out of the player notes, since announcing work nobody receives is worse than
#: announcing nothing.
#:
#: Nothing else changes for them. They are still built one archive at a time,
#: because a mod in development is real code that wants testing exactly as a
#: player would receive it; they still answer to `checks/boundaries.py`; and
#: the developer install reads `src/` whole, so one keeps running here.
IN_DEVELOPMENT = frozenset(
    key for key, m in _MANIFESTS.items() if m.get('in_development'))

#: The developer-side half of a mod: folders outside `src/` that are its work
#: and that ship nothing.
#:
#: Only the release notes read this, and they need it. `owns` places what runs
#: and `SHIPS` places what travels; neither can speak for a folder that does
#: neither, and the restyle has one, because its five libraries are drawn and
#: audited in `dev/redesign/` rather than written as code under `src/`.
#:
#: Measured on the span that becomes 0.13.0, where the restyle is the bulk of
#: the work: reading `src/` alone recognises 13 of its commits, and 33 more
#: would have been announced to players as changes to a mod they cannot
#: install. With this, 46.
WORKSHOP = dict(
    (key, tuple(m['workshop'])) for key, m in _MANIFESTS.items() if m.get('workshop'))

#: A developer's workbench: paths that belong to no mod and reach no player.
#:
#: `WORKSHOP` just above places a folder on a MOD, which is what the restyle
#: needs. These belong to nobody, because they are not about a mod at all:
#: they are how a hub page is made and how this repository builds itself.
#: `dev/screenshots.md` lists the shots to take in the game,
#: `assets/screenshots` holds the frames once they are taken, and
#: `tools/visuals` crops the covers out of them; nothing any of the three
#: produces enters an archive, which the assertion below keeps true.
#:
#: Note the entries under `assets` and not `assets` itself. The folder's
#: drawings -- `icon.svg`, the brand marks -- are the SOURCE of art a build
#: step rasterises into the archives, so changing one does reach a player and
#: belongs in the notes. What does not: `screenshots`, the frames taken in the
#: game; `hub`, the images actually sent to a hub page; and `icon.png`, which
#: exists only so `shots.py` can draw the mark on a caption bar, PIL being
#: unable to read the SVG beside it.
#:
#: `hub` is a build output kept anyway, which `build/` is not. A cover is
#: captured from a browser with a webfont, so re-running covers.py gives
#: something very close and not the same bytes; these are what a player is
#: looking at, and putting the same image back a year from now should not
#: depend on a font server.
#:
#: Measured on the span that becomes 0.13.0, before this existed: the player
#: notes offered "The screenshot list the five hub pages need", "The minimap
#: shots to the screenshot list" and "One cover template the six hub pages
#: share" under Added, to players who receive none of the three. A note that
#: announces the making of the notes is worse than no note.
BENCH = ('dev/screenshots.md', 'assets/screenshots', 'assets/hub', 'assets/icon.png',
         'tools/visuals', '.github')

#: Files that belong to no mod and are not meant to ship.
#:
#: `local_settings.py` is a developer's own overrides, gitignored, read the way
#: `config.py` reads a missing module. It is here rather than on the core
#: because owning it would ship it: the per-mod build stages what a
#: mod owns, so a dev file owned by the core lands in the core's archive.
#: Measured, before this: `local_settings.pyc` in a built core archive.
#:
#: `maneuvers_probe` was swept into a commit about badge columns: it asks the
#: client for a clan-gateway token and writes it to a scratchpad path from
#: another session. It draws nothing and sends nothing, and it is imported by
#: `__init__.py` under a TEMPORAIRE comment.
UNSHIPPED = ('unicum/maneuvers_probe.py', 'unicum/local_settings.py')

#: Crossings that are DELIBERATE and must not be "fixed" away.
#:
#: Empty now, and that is the point of the self-registering seam: the core
#: enumerates and installs mods WITHOUT naming one. `products.py` discovers a
#: mod by its `mod.json` and imports its package by key with
#: `__import__('unicum.' + key)`, so a module that is not installed raises
#: ImportError exactly where that means "that archive is not installed" rather
#: than taking the core down. That dynamic import is a crossing in spirit, but
#: what this check reads is a `from unicum.<mod>` statement, and there is none:
#: nothing here names a mod, so there is nothing to declare.
SEAMS = {}

#: Crossings that are a debt, each with why it is still there.
#:
#: Empty, and it was not. The core used to call into the Twitch mod from
#: `tank_button/sharing.py`, to route every hangar message whose item began
#: with `account` or `twitch`. That is a registry now (`button.follow_items`):
#: each mod claims its own prefix, and the core names none of them.
#:
#: WHAT NO CHECK HERE CAN SEE, AND IS STILL OWED: the hangar injector names
#: the Twitch panel's own files by path (`_PANEL_SCRIPT`, `_PANEL_STYLE`,
#: `_PANEL_ICONS` in `tank_button/button.py`), because it composes one script
#: for the whole hangar. Those are strings, not imports, so the boundary check
#: is blind to them; what saves it today is that the composition already drops
#: a part whose file is not there. Until a mod registers its own assets
#: with the injector, that tree stays where the core reads it.
DEBTS = {}


def owner(path):
    """The mod a path belongs to, or None when nothing claims it.

    Matching is on whole path components, so `unicum/battle` never claims
    `unicum/battles` or `unicum/battle_results`.
    """
    path = path.replace(os.sep, '/')
    for mod in MODS.values():
        for owned in mod.owns:
            if path == owned or path.startswith(owned + '/'):
                return mod.key
    return None


def unshipped(path):
    """Whether a path is deliberately not part of any mod."""
    path = path.replace(os.sep, '/')
    return any(path == entry or path.startswith(entry + '/') for entry in UNSHIPPED)


def bench(path):
    """Whether a repo-relative path is a developer's workbench, shipping nothing."""
    path = path.replace(os.sep, '/')
    return any(path == entry or path.startswith(entry + '/') for entry in BENCH)


#: What each mod ships from OUTSIDE src/, read from each manifest's `ships`.
#:
#: Kept apart from `owns` because these are a different question: `owns` says
#: who may import what, and this says which archive a built file goes into.
#: Paths under `build/` are generated (`tools/build_as3.py`, the npm steps in
#: `tools/flags` and `tools/badges`), so a missing one is a build that has not
#: run rather than a file nobody claims.
#:
#: What the notable ones carry, for the record the JSON cannot hold:
#:   core        the canvas -- `unicum.lobby.swf` (six features in one movie,
#:               the login account selector among them), `unicum.battle.swf`
#:               and `unicum.settings.swf` -- the Gameface declaration and
#:               layouts, and the icons. One file may never ship from two
#:               archives, so the core declares every layout and a mod's entry
#:               resolves to nothing until its archive is installed.
#:   statistics  a patched copy of the client's own markers app (replacing the
#:               client's, the right fallback without this archive) and 252
#:               language flags, kept out of the core so the archive everybody
#:               downloads stays smaller.
#:   restyle     three of the client's OWN shared libraries, rebuilt from the
#:               copies the installed client ships and put back at the paths it
#:               reads them from. The one shipped thing built against the client
#:               on the machine, so the build extracts them fresh every run.
SHIPS = dict((key, tuple(m.get('ships', ()))) for key, m in _MANIFESTS.items())

#: Build outputs that are inputs to another build step, never shipped.
#:
#: `unicum.markers.boot.swf` is here rather than under `statistics` because it
#: is what tools/build_as3.py compiles on its way to the patched copy of the
#: client's markers app, and only that copy ships. Claimed by a mod instead, it
#: made three separate places test for the name to keep it out of an archive
#: (the two builders and the release check), and none of the three could say
#: why it was claimed in the first place.
NOT_SHIPPED = ('build/as3/libs', 'build/as3/royale', 'build/as3/royale.zip',
               'build/as3/unicum.markers.boot.swf')


#: The rename of `ratings` to `statistics` reached MODS and left this
#: behind, and nothing noticed: `shipper()` matches a key against MODS, so
#: a SHIPS key naming no mod silently ships nothing. A built statistics
#: archive would have carried neither the 252 flags nor the patched markers
#: movie -- an archive that installs and quietly draws less than it promises,
#: which is worse than one that fails. One line of arithmetic says so instead.
_MISSPELT = set(SHIPS) - set(MODS)
if _MISSPELT:
    raise AssertionError('SHIPS names no such mod: %s' % ', '.join(sorted(_MISSPELT)))
_UNDECLARED = set(MODS) - set(SHIPS)
if _UNDECLARED:
    raise AssertionError('no SHIPS entry for %s; use () to say it ships nothing'
                         % ', '.join(sorted(_UNDECLARED)))

#: The same arithmetic for the development status: a key naming no mod would
#: hold nothing back, and silently.
_NO_SUCH = (IN_DEVELOPMENT | set(WORKSHOP)) - set(MODS)
if _NO_SUCH:
    raise AssertionError('IN_DEVELOPMENT or WORKSHOP names no such mod: %s'
                         % ', '.join(sorted(_NO_SUCH)))

#: And the one thing the two statuses may never say at once. A public page is a
#: promise a player can act on, so a mod that reaches nobody must not have one;
#: the day it ships, the page comes with it and this line is what asks.
# A workbench that ships would silence a note a player should have read, and
# the silence is the kind nobody can notice. So the two lists may never meet.
_SHIPPED_BENCH = sorted(path for paths in SHIPS.values() for path in paths if bench(path))
if _SHIPPED_BENCH:
    raise AssertionError('BENCH says these reach no player, and SHIPS puts them in an '
                         'archive: %s' % ', '.join(_SHIPPED_BENCH))

_PROMISED = sorted(key for key in IN_DEVELOPMENT if MODS[key].hub is not None)
if _PROMISED:
    raise AssertionError('in development and still carrying a hub page: %s; a page nobody '
                         'can install from is a promise this cannot keep' % ', '.join(_PROMISED))


def workshop(path):
    """The mod whose developer-side half a repo-relative path belongs to, or None."""
    path = path.replace(os.sep, '/')
    for key, folders in WORKSHOP.items():
        for folder in folders:
            if path == folder or path.startswith(folder + '/'):
                return key
    return None


def ships(key):
    """Whether this mod reaches players, which is every mod but the unfinished ones.

    Asked rather than tested against `IN_DEVELOPMENT` at eight call sites, so
    that the day the status grows a second reason -- a mod pulled for a client
    that broke it, say -- there is one place to teach.
    """
    return key not in IN_DEVELOPMENT


def shipped():
    """The keys that go out, in the manifest's own order."""
    return [key for key in MODS if ships(key)]


def label(key):
    """A mod's short name for a changelog: its hub title without the brand.

    The player sees exactly this on the hub (the page title is `unicum.gg
    <label>`), so a changelog that says `[<label>]` names the mod in the words
    they already know it by. The core's title is the brand alone, so it reads
    as `Core` -- the pack every download carries.
    """
    title = MODS[key].title
    short = title[len('unicum.gg'):].strip() if title.startswith('unicum.gg') else title
    return short or 'Core'


def shipper(path):
    """The mod that ships a repo-relative path, or None when none does."""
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
