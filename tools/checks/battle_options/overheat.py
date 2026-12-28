# -*- coding: utf-8 -*-
"""The gun overheating: a stop the reload reports never describe, noticed and
announced the same way as any reload."""
from __future__ import absolute_import

from checks.common import check


def check_overheated_gun():
    """The gun overheating, which reaches no reload report at all.

    An auto-shoot gun fires 200 shells a minute out of a clip of 400: it never
    reloads in a way the announcer could hear, and the only time it stops is
    the half minute it spends cooling. The client already says the right thing
    when asked then, since `sendReloadingCommand` picks the overheat command up
    by itself, so all of this is about noticing.
    """
    import os
    import re

    from checks.common import REPO
    from unicum.reload.announcer import AutoReload
    from unicum.reload.deciding import ReloadAnnouncer
    from unicum.reload.overheat import OVERHEATED, SECONDS, Watch, cooldown

    class Gun(object):
        # A clip of 400 shells, which on these guns is the whole load.
        isCassetteClip = True

        def hasAutoReload(self):
            return False

    class Ammo(object):
        """The ammo controller as the overheat mechanic leaves it."""

        def __init__(self):
            self.special = None

        def overheat(self, seconds):
            # What OverheatGunAmmoState.getSpecialReloadMessage answers: its
            # own chat command, and messageArgs(floatArg1=ceil(the cooldown)).
            self.special = (OVERHEATED, {SECONDS: seconds, 'strArg1': ''})

        def getSpecialReloadMessage(self):
            return self.special

        def getGunSettings(self):
            return Gun()

    ammo = Ammo()
    check('a gun that is not overheated reports nothing', cooldown(ammo) is None)
    ammo.special = ('RELOADING_UNAVAILABLE', {SECONDS: 12.0})
    check('and another mechanic\'s special reload is not an overheat', cooldown(ammo) is None)
    ammo.overheat(27.0)
    check('an overheated gun reports the seconds it is locked for', cooldown(ammo) == 27.0)
    # getCoolingTime answers -1 until the gun is actually cooling: better to
    # wait an update than to announce a figure the client does not have.
    ammo.overheat(-1.0)
    check('a cooldown the client cannot state yet is not one', cooldown(ammo) is None)

    watch = Watch()
    ammo.overheat(27.0)
    check('the watch answers the moment the gun overheats', watch.look(ammo) == 27.0)
    check('and not again while it cools, however often the mechanics update',
          [watch.look(ammo) for _ in range(5)] == [None] * 5)
    ammo.special = None
    check('a gun coming back says nothing by itself', watch.look(ammo) is None)
    ammo.overheat(27.0)
    check('and the next overheat is answered again', watch.look(ammo) == 27.0)

    now = [100.0]
    sent = []
    announcer = ReloadAnnouncer(lambda: now[0], lambda: sent.append(now[0]))
    announcer.overheated(27.0, True)
    check('an overheat is announced', sent == [100.0])

    # The shot that overheated the gun and the overheat are one thing to the
    # team. The shot would have been dropped anyway, with 399 shells still in
    # the clip, but it is dropped here rather than left to the pairing.
    now[0] += 60.0
    announcer.shells(1, 400, 400)
    now[0] += 0.1
    announcer.shells(1, 399, 399)
    announcer.overheated(27.0, True)
    now[0] += 0.6
    announcer.tick()
    check('the overheat is announced once, with the shot that caused it dropped',
          len(sent) == 2)

    now[0] += 1.0
    announcer.overheated(27.0, True)
    check('a second overheat inside the chat cooldown is not announced', len(sent) == 2)

    off = []
    never = ReloadAnnouncer(lambda: now[0], lambda: off.append(1),
                            allows=lambda magazine: False)
    never.overheated(27.0, True)
    check('and none at all with announcements off', off == [])

    short = []
    picky = ReloadAnnouncer(lambda: now[0], lambda: short.append(1), floor=lambda: 5.0)
    picky.overheated(2.0, True)
    check('a lock shorter than the floor is left alone, like any reload', short == [])

    class Recorder(object):
        def __init__(self):
            self.overheats = []

        def overheated(self, seconds, magazine):
            self.overheats.append((seconds, magazine))

    follower = AutoReload(None, None)
    follower._ammo = ammo
    follower._announcer = Recorder()
    ammo.special = None
    follower._on_states()
    ammo.overheat(27.0)
    follower._on_states()
    follower._on_states()
    check('the follower hands the overheat over once, with the gun it is on',
          follower._announcer.overheats == [(27.0, True)])

    # Nothing stays attached to a battle that is over. The overheat is the
    # third event this follows, and letting go of a controller built fresh for
    # every battle is the one thing _detach is there for.
    source = open(os.path.join(REPO, 'src', 'unicum', 'reload', 'announcer.py')).read()
    followed = set(re.findall(r'\.(on\w+) \+=', source))
    released = set(re.findall(r'\.(on\w+) -=', source))
    check('every battle event the follower takes, it gives back: %s'
          % ', '.join(sorted(followed)),
          followed == released and 'onAmmoStatesUpdated' in followed)
