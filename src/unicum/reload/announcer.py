"""Sends the "Reloading!" chat command by itself, the way F8 does.

The message is the client's own: the battle's chat commands controller builds
it from the reload time and the shells left (sendReloadingCommand), special
reloads included, an overheated gun among them. This only chooses when, and
deciding.py is where that choice is made.

Fair play: this announces the player's own reload to their team, as F8
would. Nothing about other vehicles is read.
"""
import logging
import re

from unicum.reload import overheat
from unicum.reload.deciding import ReloadAnnouncer

_logger = logging.getLogger('unicum.reload.announcer')

_ATTACH_SECONDS = 0.5

_TICK_SECONDS = 0.1


class AutoReload(object):
    """Follows the battle's ammo controller and announces through the client."""

    def __init__(self, session, reader):
        self._session = session
        self._reader = reader
        self._ammo = None
        self._announcer = None
        # Notices the gun overheating, which arrives nowhere near a reload.
        self._overheat = overheat.Watch()
        # Every answer this battle has written down, so each is said once.
        self._said = set()
        # {name: wrapper} for each controller call we put our own over, so
        # _detach can take each back off again. Empty when nothing is
        # wrapped.
        self._wrapped = {}

    def install(self):
        self._session.repeat(_ATTACH_SECONDS, self._follow)
        self._session.repeat(_TICK_SECONDS, self._tick)
        self._session.on_close(self._detach)
        _logger.info('installed')

    def _follow(self):
        """Attach to the battle in progress, and let go of the last one."""
        ammo = _ammo()
        if ammo is self._ammo:
            return
        self._detach()
        if ammo is None:
            return
        import BigWorld
        self._ammo = ammo
        self._said = set()   # a new battle says them again
        self._overheat = overheat.Watch()
        self._announcer = ReloadAnnouncer(BigWorld.time, self._send, self._on_skipped,
                                          self._reader.announces_reload,
                                          self._reader.shows_auto_reload,
                                          self._reader.reload_floor)
        ammo.onShellsUpdated += self._on_shells
        ammo.onGunReloadTimeSet += self._on_reload
        ammo.onAmmoStatesUpdated += self._on_states
        self._watch_presses(ammo)
        _logger.info('following the reloads of this battle, announcing %s',
                     'on' if self._reader.shows_auto_reload() else 'off')

    def _tick(self):
        try:
            if self._announcer is not None:
                self._announcer.tick()
        except Exception:
            _logger.exception('could not decide on a shot')

    def _watch_presses(self, ammo):
        """Hear the two deliberate presses, by wrapping the calls they make.

        `changeSetting` is where a change of shell ends up, from the keys and
        from the panel alike (`handleAmmoChoice` reaches it through the view
        component, `_handleAmmoPressed` calls it outright), and it answers
        True only when the change was really dispatched to the server.

        `reloadClip` is the C key, straight from `Avatar.handleKey` on
        `CMD_RELOAD_PARTIAL_CLIP`. It answers nothing at all, so unlike a swap
        there is no telling from the call whether anything happened: the
        client drops the press on an autoloader, on a single-shot gun and on a
        full clip. That costs nothing, because an announcement waits on a
        reload being reported either way, and a press that started none pairs
        with nothing.

        Wrapping these rather than reading keys: the key is rebindable, and
        the reload event they lead to also fires at the start of a battle and
        whenever the panel refreshes, so neither the key nor the event says
        what the player did.

        Instance attributes rather than `session.patch`: the controller is
        built fresh for every battle, so a patch per battle would pile up
        undos for objects long gone. These come off in `_detach`, with the
        subscriptions, for the same reason and at the same time.
        """
        self._wrapped = {}
        self._wrap(ammo, 'changeSetting', lambda answer: bool(answer),
                   lambda announcer: announcer.swapped())
        # Answered by nothing, so every press arms the decision and the
        # pairing decides. See above.
        self._wrap(ammo, 'reloadClip', lambda answer: True,
                   lambda announcer: announcer.reloaded())

    def _wrap(self, ammo, name, happened, tell):
        """Put our own `name` over the controller's, remembering it to undo."""
        try:
            original = getattr(ammo, name)

            def wrapper(*args, **kwargs):
                answer = original(*args, **kwargs)
                try:
                    if self._announcer is not None and happened(answer):
                        tell(self._announcer)
                except Exception:
                    _logger.exception('could not follow %s', name)
                return answer

            setattr(ammo, name, wrapper)
            self._wrapped[name] = wrapper
        except Exception:
            # A client that will not take one wrapper keeps every other
            # announcement: only that one press goes unheard.
            _logger.exception('could not follow %s', name)

    def _detach(self):
        if self._ammo is not None:
            try:
                self._ammo.onShellsUpdated -= self._on_shells
                self._ammo.onGunReloadTimeSet -= self._on_reload
                self._ammo.onAmmoStatesUpdated -= self._on_states
            except Exception:
                _logger.exception('could not let go of the ammo controller')
            for name, wrapper in self._wrapped.items():
                try:
                    # Only our own wrapper is removed. Another mod may have
                    # wrapped ours since, and deleting the attribute then
                    # would throw that one away with it.
                    if self._ammo.__dict__.get(name) is wrapper:
                        delattr(self._ammo, name)
                except Exception:
                    _logger.exception('could not unwrap %s', name)
        self._wrapped = {}
        self._ammo = None
        self._announcer = None

    def _on_shells(self, shell, quantity, in_clip, result):
        try:
            if self._announcer is not None and shell == self._ammo.getCurrentShellCD():
                self._announcer.shells(shell, quantity, in_clip)
        except Exception:
            _logger.exception('could not follow the shells')

    def _on_reload(self, shell, state, *args):
        try:
            if self._announcer is None:
                return
            self._announcer.reload(state.getTimeLeft(), self._magazine())
        except Exception:
            _logger.exception('could not follow the reload')

    def _on_states(self, *args):
        """The vehicle's mechanics changed, and the gun may have overheated."""
        try:
            if self._announcer is None:
                return
            seconds = self._overheat.look(self._ammo)
            if seconds:
                self._say_once('overheat', 'the gun overheated for %.0fs' % seconds)
                self._announcer.overheated(seconds, self._magazine())
        except Exception:
            _logger.exception('could not follow the gun temperature')

    def _magazine(self):
        """Whether this gun holds a magazine, which an auto-shoot gun does."""
        gun = self._ammo.getGunSettings()
        return bool(gun.isCassetteClip) or gun.hasAutoReload()

    def _on_skipped(self, reason):
        # Keyed without its numbers, so "3 shells" and "2 shells" are one.
        self._say_once(re.sub(r'[\d.]+', 'N', reason),
                       'reload not announced: %s' % reason)

    def _send(self):
        if not self._reader.shows_auto_reload():
            self._say_once('off', 'reload not announced: switched off in the settings')
            return
        import BattleReplay
        from gui.battle_control import avatar_getter
        if BattleReplay.g_replayCtrl.isPlaying or not avatar_getter.isVehicleAlive():
            return
        commands = _session_provider().shared.chatCommands
        if commands is None:
            _logger.warning('reload not announced: no chat commands in this battle')
            return
        commands.sendReloadingCommand()
        self._say_once('on', 'reload announced')

    def _say_once(self, state, message):
        """Say each answer at INFO the first time a battle gives it.

        All DEBUG before, which this client does not write, so a silent
        battle left no trace of WHY. Once each: a fast gun would spam."""
        if state in self._said:
            return
        self._said.add(state)
        _logger.info('%s', message)


def _session_provider():
    from helpers import dependency
    from skeletons.gui.battle_session import IBattleSessionProvider
    return dependency.instance(IBattleSessionProvider)


def _ammo():
    """The battle's ammo controller, or None outside a battle."""
    try:
        from helpers import isPlayerAvatar
        if not isPlayerAvatar():
            return None
        return _session_provider().shared.ammo
    except Exception:
        return None


def install(session, settings):
    from unicum.reload.settings import Reader
    # The announcer reads its own keys through a reader the mod owns, not the
    # core's settings object: the core carries nothing of autoReload now. The
    # raw store still goes to first_default, which asks never_set/update of it.
    AutoReload(session, Reader(settings)).install()
    from unicum.reload import first_default  # alone or in the pack: see there
    first_default.choose(settings, session.callback)
