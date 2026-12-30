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

from unicum.core import account_card, config, first_run, loadouts, measuring, mods_list, motion, replays, reporting, reviews, settings_tab, settings_window, tank_button, context_menu, battles, views
from unicum.core.game_link import GameLink
from unicum.core.game_link import insist
from unicum.core.runtime.session import Session
from unicum.core.settings import Settings

VERSION = '0.1.0-dev'

#: What this core offers the mods installed beside it.
#:
#: Raised only when something is taken away or changes meaning, never for an
#: addition, so a mod keeps working against every later core. Each
#: mod's entry point refuses politely when its own minimum is higher,
#: because the core arrives in every mod's zip at the same path and the
#: last zip a player unpacked is the core they have.
#:
#: 2 since the ratings drawing left the core for the Statistics archive
#: (`badges`, `figures`, `settings_window/preview`, the reading readers): a
#: core at 1 offered them, a core at 2 does not. So an archive built against
#: 1 that still expects them in the core is refused on a newer core by the
#: entry gate above, which is why `tools/build_mods.CORE_API` moves in step.
#: The mirror case -- a newer core beside an OLDER archive that no longer
#: carries a module the core now calls -- the gate cannot see (the core's API
#: only went up, which satisfies the older archive's lower minimum), so
#: `_start_product` tells it apart from a missing archive and names it.
API = 2

_logger = logging.getLogger('unicum')

#: The core's session, and one per mod installed on top of it.
_core = None
_products = {}
#: What the core built, handed to every mod. None while the core is down.
_shared = None


class _Shared(object):
    """The one of each that every mod draws on: the settings store, the game
    link, and the two settings surfaces.

    The ratings data and drawing -- the lookup, the rating scales, the flag
    cache and the badges -- were here too, built for every player whether or
    not they had the Statistics archive. They are that mod's own now, built in
    its own `setup` (like every mod's wiring) and held for the life of its
    session, so a player without it pays for none of it and the core knows
    nothing of ratings.
    """

    __slots__ = ('settings', 'link', 'window', 'tab')


def start(generation=0, mod=None):
    """Install the core, and the mod asked for or every one present.

    `generation` stays the first argument because the dev bootstrap passes it
    positionally, from a stub already installed in the client.
    """
    if mod is None:
        stop()
        _start_core(generation)
        try:
            for key in products.discovered():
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
    # No list to check the name against any more: an unknown or uninstalled mod
    # raises ImportError inside `_start_product`, which is where that already
    # means "that archive is not installed" and is logged rather than raised.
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
        # A successful link records its one opt-in -- the three uploads, off
        # for every account until it links -- so hand the settings over before
        # any path can open the link.
        from unicum.core.game_link import consent
        consent.set_settings(shared.settings)
        account_card.install(_core, shared.link)
        # And the link opens itself: a button the player may ignore
        # leaves them with a mod that is switched off and has not said so.
        insist.install(_core, shared.link)
        shared.window = settings_window.install(_core, shared.settings, shared.link)
        shared.tab = settings_tab.install(_core, shared.settings, shared.link)
        mods_list.install(_core)
        _install_probe(_core)
        # The ratings lookup, scales, flag cache and badges used to be built
        # here and shared; they are the Statistics mod's own now, built when it
        # installs, and the settings windows' ratings preview went with them.
        # The canvas. Its two views are module constants that register
        # themselves, so this depends on no surface having run: the position
        # it held in the old single sequence, between the battle screens and
        # the lobby, was incidental.
        views.install(_core)
        tank_button.install(_core, shared.settings)
        context_menu.install(_core, shared.settings)
        # After the button, whose registries it writes into: the menu entry
        # that opens the editor and the card that offers it are both drawn by
        # the hangar loader the button installs.
        reviews.install(_core, shared.settings, shared.link)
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
_PROBES = ()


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


from unicum import products


def _archive_present(key):
    """Whether a mod's archive is installed at all.

    A mod's `setup` imports its own modules; an ImportError out of it is
    either a missing archive or an archive whose install fails on an import,
    and only the second is worth surfacing. A mod's package shares its name
    with its key, and that package imports with nothing of the client to hand,
    so if `unicum.<key>` imports the archive is installed.
    What then failed -- one of its own modules, which an out-of-date archive
    would lack, or a dependency of one of them -- the traceback names; this
    only answers whether the archive is there to blame at all.
    """
    try:
        __import__('unicum.' + key)
        return True
    except ImportError:
        return False


def _start_product(key, generation):
    """Install one mod in a session of its own, or say why it did not."""
    if key in _products:
        stop(key)
    session = Session(generation)
    try:
        products.install(key, session, _shared)
    except ImportError:
        session.close()
        # An ImportError here is one of two things, told apart by whether the
        # mod's own package imports at all. If it does not, the archive is
        # simply not installed beside the core -- the normal case for a player
        # who unzipped one mod and not another -- and that is an info line. If
        # it DOES, the archive is installed but its install failed on an import,
        # which is worth an error with the traceback. The traceback names what
        # was missing: one of the mod's own modules, which an out-of-date
        # archive lacks (every zip ships a core at the same path, so the last
        # one unpacked wins and can be newer than a mod's own files), or a
        # dependency of one of them, which is not the archive's fault. So this
        # does not assert the archive is stale -- it says the install failed,
        # names the core to match against, and leaves the traceback to say which.
        if _archive_present(key):
            _logger.error('%s is installed but its install failed on an import '
                          'under this core (core %s, API %s); the traceback names '
                          'what was missing. If that names one of its own modules '
                          'the archive is out of date for this core -- reinstall '
                          'the matching release; otherwise a dependency failed.',
                          key, VERSION, API, exc_info=True)
        else:
            _logger.info('%s not started: its archive is not installed beside the core',
                         key, exc_info=True)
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
