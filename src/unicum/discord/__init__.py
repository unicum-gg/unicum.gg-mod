# -*- coding: utf-8 -*-
"""Discord Rich Presence: what the player is doing, on their Discord profile.

One mod of unicum.gg (tools/mods.py). It opens a Discord connection on its own
thread (rpc.py), reads the garage-or-battle state every few seconds
(activity.py), and hands Discord whatever changed. Nothing is drawn in the
client and nothing is sent to unicum.gg; this talks only to the local Discord.

Installed by `unicum.start(mod='discord')`, in a session of its own, on top of
a core that is already up. Like every mod here, it holds nothing directly: the
Discord thread and the poll are given to the Session, so a hot reload takes
them both back and the next load starts clean.
"""
from __future__ import absolute_import

import logging
import os

from unicum.discord.activity import Activity
from unicum.discord.rpc import Presence

_logger = logging.getLogger('unicum.discord')

#: The "World of Tanks" Discord application, which is what the title reads --
#: the "Playing X" line is the app's name, not anything the activity can set,
#: so the brand rides in the icon (the unicum.gg mark), the button and, later,
#: the image text instead. Public by nature: every Rich Presence ships its
#: client id the same way. (The unicum.gg bot app, 1526167806025138246, is a
#: different thing and is left alone.)
CLIENT_ID = '1585518741767331914'

#: How often the game state is read, and so the fastest the activity changes.
#: Kept at 5s on purpose: Discord rate-limits SET_ACTIVITY (only a few per 20s,
#: a RATE_LIMITED error past that), and one send per 5s stays comfortably under
#: it while a garage-to-battle change still shows within a few seconds.
_POLL_SECONDS = 5.0


def install(session, settings):
    """Bring the presence up and keep it following the player's state."""
    from unicum.discord.settings import SECTION
    # The mod owns its settings: it hands the core its section and takes it back
    # when it stops, so the core never carries a word of Discord's switches.
    settings.add_section(SECTION)
    session.on_close(lambda: settings.drop_section(SECTION.KEY))

    presence = Presence(CLIENT_ID, os.getpid())
    presence.start()
    # The thread is the session's now: close() stops it, so a reload cannot
    # leave a second one talking to Discord beside the first.
    session.on_close(presence.stop)

    activity = Activity(settings)

    def update():
        try:
            presence.set(activity.current())
        except Exception:
            _logger.exception('could not update the presence')

    update()                               # show something at once, not after a wait
    session.repeat(_POLL_SECONDS, update)
    _logger.info('installed')


def setup(session, shared):
    """A Discord Rich Presence for what the player is doing.

    The mod's entry point, discovered by the seam beside this package's
    `mod.json`; `install` above holds the whole of its wiring.
    """
    install(session, shared.settings)
