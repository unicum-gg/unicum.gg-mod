"""When a reload is announced: pairs a shot with the reload it starts.

After a shot that starts a reload: every shot of a single-shot gun, the last
shell of a magazine or autoloader. Which of the two is announced is a setting:
a gun firing one shell at a time reloads after every shot, an autoloader only
when its magazine runs out.

And after either of the two presses that reload the gun on purpose, neither of
which left anything to announce at all: the decision only ever armed on a
shot, and a press fires nothing, so the reload arrived, paired with nothing
and was dropped.

    change of shell    `ammo.changeSetting`, from the keys or the panel
    reload the clip    `ammo.reloadClip`, the C key (CMD_RELOAD_PARTIAL_CLIP)

Neither is gated on the magazine/all setting the way a shot is. That setting
is there to keep a single-shot gun from announcing every shot, and these are
deliberate acts a player performs a handful of times. The C key is a magazine
gun's alone: the client drops the press on an autoloader and on a single-shot
gun, which is left to the client rather than predicted here.

And when the gun overheats, which on an auto-shoot gun is the only stop it
ever makes. That one reaches no reload report at all: see overheat.py.

The server lets the same command through once every 5 seconds
(messenger_common_chat2._SAME_BATTLE_CHAT_CMD_COOLDOWN_DURATION), which is
what spaces the announcements. How short a reload is still worth announcing is
a setting on top of that, because a gun reloading under the five seconds would
otherwise have been silent with nothing saying why.

No client code here, so it can be tested.
"""

# The server's cooldown on the same battle chat command, in seconds.
COOLDOWN = 5.0

# Longest a shot and the reload it starts are apart: the client learns of
# each from a different message.
_PAIRING = 1.0

# How long after a shot the decision waits, when no report has settled it on
# its own. The client can report the end of the previous reload about when the
# shot lands, and the new reload a moment later: of what came in by then, the
# longest reload is the one the shot started.
#
# A fallback, not the usual path: a report at or over the cooldown is acted on
# as it arrives (see `reload`), because nothing arriving later could change
# the answer. What waits here is the ambiguous case, which ends in silence
# anyway, so the wait costs nobody anything.
_SETTLE = 0.5

# What armed the decision. Kept apart because one rule applies to a shot and
# not to a swap, and because the reason a skipped reload gives should name
# what the player actually did.
_SHOT = 'shot'
_SWAP = 'change of shell'
_CLIP = 'manual reload'

# The two deliberate presses, as against a shot. Both reload the gun on
# purpose and with shells still in the magazine, which is the whole point of
# either, so neither is judged by the rule that sends a shot away when the
# magazine is not empty.
_PRESSES = (_SWAP, _CLIP)


class ReloadAnnouncer(object):
    """When to announce: pairs a shot with the reload it starts.

    No client code here, so it can be tested: `clock` gives seconds, `send`
    announces, and tick() is called often to decide on a settled shot.
    """

    def __init__(self, clock, send, skipped=None, allows=None,
                 allows_press=None, floor=None):
        self._clock = clock
        self._send = send
        # skipped(reason): a shot that is not announced, and why.
        self._skipped = skipped or (lambda reason: None)
        # allows(magazine): whether this kind of reload is announced at all.
        self._allows = allows or (lambda magazine: True)
        # allows_press(): whether a deliberate press is announced, meaning a
        # change of shell or a manual clip reload. See the module docstring
        # for why neither asks `allows`.
        self._allows_press = allows_press or (lambda: True)
        self._floor = floor or (lambda: COOLDOWN)
        self._quantities = {}
        self._pending = None
        self._reloads = []
        self._last_sent = None

    def shells(self, shell, quantity, in_clip):
        """The current shell's count changed: one fewer is a shot."""
        previous = self._quantities.get(shell)
        self._quantities[shell] = quantity
        if previous is not None and quantity < previous:
            self._pending = (self._clock(), _SHOT, in_clip)

    def swapped(self):
        """The player changed shell, which reloads the gun with the new one.

        Not over a shot already waiting: that shot started a reload of its
        own, and a swap pressed in the same half second would take its place
        and then be judged by the rule for a swap. The shot came first and
        its reload is the one on the way.
        """
        if self._pending is None:
            self._pending = (self._clock(), _SWAP, 0)

    def reloaded(self):
        """The player asked for the clip to be reloaded, which is the C key.

        A magazine gun only, and deliberately: the client refuses the press
        outright on an autoloader and on a single-shot gun
        (`ammo_ctrl.reloadClip` requires `isMagazineClip` and not
        `hasAutoReload`), and refuses it on a clip that is already full. None
        of that is predicted here. Whether a reload actually followed is
        observed, exactly as it is for a swap, so a press that did nothing
        pairs with nothing and is never announced.

        Not over a shot already waiting, for the reason given in `swapped`.
        """
        if self._pending is None:
            self._pending = (self._clock(), _CLIP, 0)

    def overheated(self, seconds, magazine):
        """The gun overheated and is locked for `seconds`.

        Judged as a shot whose magazine has just emptied, which is what it is:
        the gun carries a clip of several hundred shells and not one of them
        can be fired until the barrel cools. The shot that overheated it goes
        with it, so the two can never both be announced.
        """
        self._pending = None
        self._decide(self._clock(), _SHOT, 0, seconds, magazine)

    def reload(self, time_left, magazine):
        """A reload was reported, `time_left` seconds to go; `magazine` for a clip or autoloader."""
        if time_left <= 0:
            return
        now = self._clock()
        self._reloads = [r for r in self._reloads if now - r[0] <= 2 * _PAIRING]
        self._reloads.append((now, time_left, magazine))
        # Decided here, rather than at the next settled tick, when this one
        # report already settles it.
        #
        # The waiting is there to tell the tail of the previous reload -- a
        # fraction of a second left, reported about when the shot lands --
        # from the reload the shot started, by taking the longest of what
        # arrives. A report already at or over the cooldown cannot lose that
        # comparison: the longest can only be longer. And nothing else in
        # the decision varies between reports, since `magazine` is a
        # property of the gun, `in_clip` was read when the shot was, and the
        # rest is settings.
        #
        # So the half second bought nothing in the one case that ends in an
        # announcement, and was heard as lag.
        if time_left < COOLDOWN or self._pending is None:
            return
        armed_at, kind, in_clip = self._pending
        if now - armed_at > _PAIRING:
            return
        self._pending = None
        self._decide(now, kind, in_clip, time_left, magazine)

    def tick(self):
        if self._pending is None:
            return
        armed_at, kind, in_clip = self._pending
        now = self._clock()
        if now - armed_at < _SETTLE:
            return
        self._pending = None
        # Whether a reload followed is never predicted, only observed. For a
        # swap that matters: a press the client refuses, or one that only
        # queues the shell for after the reload already running, brings no
        # reload of its own and so pairs with nothing and ends here.
        paired = [r for r in self._reloads if abs(r[0] - armed_at) <= _PAIRING]
        if not paired:
            self._skipped('no reload came with the %s' % kind)
            return
        _, time_left, magazine = max(paired, key=lambda r: r[1])
        self._decide(now, kind, in_clip, time_left, magazine)

    def _decide(self, now, kind, in_clip, time_left, magazine):
        """Announce this reload or say why not; the reloads seen are spent."""
        self._reloads = []
        if kind in _PRESSES:
            if not self._allows_press():
                self._skipped('a %s is not announced by the settings' % kind)
                return
        else:
            # A magazine with shells left starts no reload of its own, so the
            # reload that came with the shot belongs to something else. A
            # press is the exception and is handled above: it reloads whatever
            # is still in the magazine, which is the point of announcing it.
            if magazine and in_clip > 0:
                self._skipped('%d shells still in the magazine' % in_clip)
                return
            if not self._allows(magazine):
                self._skipped('this gun is not announced by the settings')
                return
        if time_left < self._floor():
            self._skipped('a %.1fs reload, under the %.0fs floor set in the settings' % (time_left, self._floor()))
            return
        if self._last_sent is not None and now - self._last_sent < COOLDOWN:
            self._skipped('%.1fs after the last announcement' % (now - self._last_sent))
            return
        self._last_sent = now
        self._send()
