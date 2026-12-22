"""Entry point for the reloadable half of the pack, mod by mod.

The dev bootstrap calls `start(generation)` and `stop()`, and reimports this
package whenever a source file under src/ changes, which is what lets the game
stay running across edits. A released archive's entry calls
`start(mod=...)` and `stop(mod=...)` for the one mod it carries
(dev/mod_unicum_entry.py.in).

Both functions must be safe to call at any time and in any order: a reload is
nothing more than stop() followed by a fresh start().

WHY THE CORE AND THE MODS ARE SEPARATE FUNCTIONS

The pack ships as a core plus one archive per mod (tools/mods.py). The
core owns what the client only gives once -- the two Scaleform views, the
Gameface layouts, the settings window, the session -- and a mod adds its
own surfaces on top. So the core is brought up first and only once, and each
mod gets its OWN session, which is what lets one be taken back off
without touching the others.

NOTHING A MOD OWNS IS IMPORTED AT THE TOP OF THIS FILE

It used to import all five, which is what `mods.DEBTS` recorded: in a
split install those modules are in archives this one does not carry, so a
top-level import of them would take the whole core down on a player who
unzipped one mod and not another. Each mod's imports sit inside its
own function instead, and an ImportError there means that archive is simply
not installed.
"""
import logging

from unicum.core import account_card, config, first_run, loadouts, measuring, mods_list, motion, replays, reporting, settings_tab, settings_window, tank_button, context_menu, battles, views
from unicum.core.badges import Badges
from unicum.core.game_link import GameLink
from unicum.core.game_link import insist
from unicum.core.api.resolve import Lookup
from unicum.core.api.scales import RatingScales
from unicum.core.runtime.session import Session
from unicum.core.settings import Settings
from unicum.core.textures import FlagCache

VERSION = '0.1.0-dev'

#: What this core offers the mods installed beside it.
#:
#: Raised only when something is taken away or changes meaning, never for an
#: addition, so a mod keeps working against every later core. Each
#: mod's entry point refuses politely when its own minimum is higher,
#: because the core arrives in every mod's zip at the same path and the
#: last zip a player unpacked is the core they have.
API = 1

_logger = logging.getLogger('unicum')

#: The core's session, and one per mod installed on top of it.
_core = None
_products = {}
#: What the core built, handed to every mod. None while the core is down.
_shared = None


class _Shared(object):
    """The one of each that every surface draws on.

    Each feature used to build its own lookup, and every one of them loaded
    languages.json and wrote it back: whichever saved last dropped what the
    others had learned that session.
    """

    __slots__ = ('settings', 'link', 'window', 'tab', 'lookup', 'scales', 'flags', 'badges')


def start(generation=0, mod=None):
    """Install the core, and the mod asked for or every one present.

    `generation` stays the first argument because the dev bootstrap passes it
    positionally, from a stub already installed in the client.
    """
    if mod is None:
        stop()
        _start_core(generation)
        try:
            for key in _PRODUCTS:
                if key in config.DISABLED_MODS:
                    _logger.info('%s disabled in local_settings, not installed', key)
                    continue
                _start_product(key, generation)
        except Exception:
            # Rolled back for the reason `_start_core` rolls itself back, and
            # it is easy to miss here: a mod's modules are imported inside
            # its own install function, so a module that does not compile no
            # longer breaks the package import, it breaks AFTER the core is
            # up. Leaving the core installed while the loader forgets the
            # module orphans the session: nothing can call stop() on it again,
            # the package is purged under it, and its callbacks outlive it.
            stop()
            raise
        return
    if mod == 'core':
        if _core is None:
            _start_core(generation)
        return
    if mod not in _PRODUCTS:
        raise ValueError('no such mod: %s' % mod)
    if _core is None:
        _start_core(generation)
    _start_product(mod, generation)


def stop(mod=None):
    """Release the mod asked for, or every mod and then the core."""
    global _core, _shared
    if mod is not None and mod != 'core':
        session = _products.pop(mod, None)
        if session is None:
            return
        _logger.info('stop %s: generation=%s', mod, session.generation)
        session.close()
        return
    for key in list(_products):
        stop(key)
    if _core is None:
        return
    _logger.info('stop: generation=%s', _core.generation)
    try:
        _core.close()
    finally:
        _core = None
        _shared = None


def installed():
    """Which mods are up, the core included, as a set of their keys.

    Read at render time rather than passed once, because the settings window
    draws whatever is installed WHEN it draws: a player who has the core and
    the reload announcer is shown two sub-tabs, not the five the mod knows
    how to draw.
    """
    return set(_products) | ({'core'} if _core is not None else set())


def _start_core(generation):
    """Everything the client only gives once, built before any mod."""
    global _core, _shared
    if _core is not None:
        stop()
    _core = Session(generation)
    _shared = _Shared()
    _logger.info('start: version=%s api=%s generation=%s', VERSION, API, generation)
    # Before anything else installs: a feature that fails on the way up is
    # exactly what an author never hears about otherwise.
    reporting.install(_core, VERSION)
    # Before any feature that draws: a folder made now is not in the client's
    # index, so nothing written into it can be drawn until the client starts
    # again. Asking for that restart is the whole point.
    _restart_after_first_run(first_run.prepare())
    try:
        shared = _shared
        shared.settings = Settings(_core)
        shared.settings.install()
        # Right after the settings and before anything that hooks: the meter
        # measures whatever is installed after it, and the box that turns it
        # on has to be readable from the first frame.
        measuring.install(_core, shared.settings)
        shared.link = GameLink(_core)
        shared.link.install()
        account_card.install(_core, shared.link)
        # And the link opens itself: a button the player may ignore
        # leaves them with a mod that is switched off and has not said so.
        insist.install(_core, shared.link)
        shared.window = settings_window.install(_core, shared.settings, shared.link)
        shared.tab = settings_tab.install(_core, shared.settings, shared.link)
        mods_list.install(_core)
        _install_probe(_core)
        shared.lookup = Lookup(_core, config.REGION)
        shared.scales = RatingScales(_core)
        shared.flags = FlagCache(_core)
        shared.badges = Badges(shared.scales)
        # Both settings windows draw their preview with these: the same badges
        # and the same flag files the battle itself draws with.
        shared.window.follow_badges(shared.badges, shared.flags)
        shared.tab.follow_badges(shared.badges, shared.flags)
        # The canvas. Its two views are module constants that register
        # themselves, so this depends on no surface having run: the position
        # it held in the old single sequence, between the battle screens and
        # the lobby, was incidental.
        views.install(_core)
        tank_button.install(_core, shared.settings)
        context_menu.install(_core, shared.settings)
        loadouts.install(_core, shared.settings, shared.link)
        # Before the reporter: it hands the samples over when a battle ends.
        tracks = motion.install(_core)
        # Also before it, and for the same reason: the reporter tells it which
        # battles were written down, and it looks for their files at the
        # garage. It must exist by then.
        files = replays.install(_core, shared.settings, shared.link)
        battles.install(_core, shared.settings, shared.link, tracks, files)
    except Exception:
        # A feature that fails halfway leaves the ones before it installed.
        # Without this the session is orphaned: the loader sees start() fail
        # and forgets the module, so the next reload has nothing to call
        # stop() on, the package is purged, and the surviving patches are
        # left pointing at torn-down module globals. Undo, then report.
        _logger.exception('start failed, rolling back')
        stop()
        raise


#: A developer's own throwaway probes, by module name under `unicum`.
#:
#: Each is present on one machine and absent everywhere else, the released
#: archives included, because `tools/mods.py` ships them with no mod.
#:
#: Empty, and that is the resting state. `maneuvers_probe` lived here until
#: 2026-12-09: it wrote the client's wgcg token to a scratch file on every
#: start, for a validation that the server-side minting replaced on
#: 2026-11-16, and it was the one file in the repository written in French.
#: A probe outlives its question quietly, so the question to ask of one
#: found here is what it is still answering.
_PROBES = ('webview_probe',)


def _install_probe(session):
    """Whichever probes this checkout has.

    Read like `config.py` reads `local_settings`: an absent module is the case
    this is written for, not a break. A probe that RAISES is logged and
    skipped rather than rolling the core back, which is the opposite of the
    rule every feature here follows, and deliberate: a throwaway module that
    answers one question is never worth a player's client coming up without
    its flags.
    """
    for name in _PROBES:
        try:
            module = __import__('unicum.' + name, fromlist=['install'])
        except Exception as exc:
            # Absent is the normal case, so this is not a warning. It is
            # still logged: a probe whose own imports do not resolve in the
            # client -- ctypes, say -- is skipped by this very branch, and a
            # silent skip cost a client restart to tell apart from a module
            # that ran and found nothing.
            #
            # EVERY exception, not just ImportError, because a probe's module
            # BODY runs here too: one that touched ctypes at class-definition
            # time raised TypeError straight through this handler and took the
            # whole mod down with it, which is the exact opposite of what the
            # exemption below is for.
            _logger.info('probe %s not loaded: %s', name, exc)
            continue
        try:
            module.install(session)
        except Exception:
            _logger.exception('probe %s failed to install', name)


def _start_statistics(session, shared):
    """Ratings and language flags, wherever a player's name is drawn."""
    from unicum.statistics import battle, battle_results, browser, lobby, tab_screen
    from unicum.core.extended_info import ExtendedInfo
    # One reader of the extended info key for every surface that can wait for
    # it: the battle screens, the skirmish room and the stronghold.
    alt = ExtendedInfo(session)
    alt.install()
    browser.install(session, shared.lookup, shared.flags, shared.scales, shared.settings, alt)
    battle.install(session, shared.lookup, shared.flags, shared.badges, shared.settings, alt)
    battle_results.install(session, shared.lookup, shared.flags, shared.badges, shared.scales,
                           shared.settings)
    tab_screen.install(session, shared.lookup, shared.flags, shared.badges, shared.scales,
                       shared.settings, alt)
    lobby.install(session, shared.lookup, shared.flags, shared.badges, shared.settings, alt)


def _start_twitch(session, shared):
    """The Twitch chat, in the garage panel and over the battle.

    This wires itself INTO the core's two settings surfaces rather than the
    core reaching for it: the core must not name a mod, and a player can
    have the core without this archive, in which case neither window is ever
    told about a chat.
    """
    from unicum import twitch
    from unicum.twitch import garage, sending, window
    chat = twitch.install(session, shared.settings, shared.link)
    shared.window.follow_twitch(chat)
    shared.tab.follow_twitch(chat)
    sender = sending.install(session, shared.link, chat)
    garage.install(session, shared.settings, chat, shared.link, sender)
    window.install(session, shared.settings, chat, shared.link)


def _start_reload(session, shared):
    """Announcing your own reload in the team chat."""
    from unicum.reload import announcer
    announcer.install(session, shared.settings)


def _start_restyle(session, shared):
    """The old screens, redrawn in the material of the new ones.

    The art is mounted by the client, so there is nothing for this to install
    yet. It is here because every mod is installed from here, and because the
    one thing a bitmap cannot do -- blur what is behind it -- lands in this
    package when it lands.
    """
    from unicum import restyle
    restyle.install(session, shared.settings)


def _start_skirmish(session, shared):
    """The detachment member list's own sort, kept across its refreshes."""
    from unicum.skirmish import sorting
    sorting.install(session, shared.settings)


def _start_accounts(session, shared):
    """The accounts this PC signs in with, listed on the login screen.

    It asks the site for nothing, so it takes neither the lookup nor the
    link: the settings are the whole of what it needs from the core, plus
    the Gameface canvas, which it reaches through the core's own layouts.
    """
    from unicum import accounts
    accounts.install(session, shared.settings)


def _start_minimap(session, shared):
    """The minimap's labels, written with the player as well as the tank."""
    from unicum import minimap
    from unicum.core.extended_info import ExtendedInfo
    # Its own reader of the extended info key, and not the one Statistics
    # builds, because a mod may not see another mod: this archive installs
    # without that one. The cost is two boolean assignments per key event,
    # and the two readers always agree because they read the same two
    # sources. Sharing one would mean lifting it into the core, which is a
    # separate job: `watch_outside_battle` counts up with nothing to count
    # it back down, and today only the mod session ending bounds it.
    alt = ExtendedInfo(session)
    alt.install()
    minimap.install(session, shared.settings, alt)


#: Every mod, in the order they are installed. Ratings first, because it is
#: the one a player is most likely to be looking at while the rest come up.
_ORDERED = (
    ('statistics', _start_statistics),
    ('twitch', _start_twitch),
    ('reload', _start_reload),
    ('skirmish', _start_skirmish),
    ('minimap', _start_minimap),
    # Before restyle and after the rest: it is the only mod whose surface is
    # the LOGIN screen, so it is the first thing a player sees of the pack and
    # the one most worth having up before the form is drawn.
    ('accounts', _start_accounts),
    # Last, and it costs nothing to be: its archive is art the client has
    # already mounted by the time anything here runs.
    ('restyle', _start_restyle),
)
_PRODUCTS = tuple(key for key, _ in _ORDERED)
_INSTALLERS = dict(_ORDERED)


def _start_product(key, generation):
    """Install one mod in a session of its own, or say why it did not."""
    if key in _products:
        stop(key)
    session = Session(generation)
    try:
        _INSTALLERS[key](session, _shared)
    except ImportError:
        session.close()
        # Either the archive is not installed beside the core, which is the
        # normal case for a player who unzipped one mod and not another,
        # or one of its modules does not import, which is a bug. The two look
        # identical from here, so the traceback is logged rather than dropped.
        _logger.info('%s not started: its modules are not importable', key, exc_info=True)
        return
    except Exception:
        session.close()
        _logger.exception('%s failed to start', key)
        raise
    _products[key] = session
    _logger.info('%s installed', key)


def _restart_after_first_run(made):
    """Restart straight away when a folder was just created.

    Here rather than at the garage, which is where this waited first: the mod
    loads while the client is still starting, so restarting now throws away a
    few seconds, where waiting for `onAccountShowGUI` throws away a sign-in
    and a full garage load as well. `restart_if_idle` is what keeps that safe,
    by refusing whenever the client already has a player.
    """
    if not made:
        return
    _logger.info('image folders created; restarting so the client indexes them')
    first_run.restart_if_idle()
