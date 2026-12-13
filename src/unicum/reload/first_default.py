# -*- coding: utf-8 -*-
"""What announcing starts at, which depends on how the mod was installed.

Downloaded on its own, from its own hub page, the announcer IS what the
player came for: it starts on, announcing every gun. Inside the pack it is
one surface among several, and nobody asked for their team chat to be written
in, so it starts off and waits to be turned on.

The same archive serves both, so the answer cannot be baked into
`defaults.py`. It is decided here, once, the first time a client runs with
the announcer present and no choice of its own on disk.

ONCE, AND NEVER AGAIN

`never_set` is the whole point: a player who turns announcing off has written
`"autoReload": "off"`, which reads exactly like the pack's default. Choosing
again on the next start would undo them every time, so the choice is made
only while the key is absent, and writing it is what makes it absent no
longer.

A TICK LATER, NOT AT INSTALL

`unicum.installed()` is the list of mods that came up, and this mod is third
of seven in that order (`unicum._ORDERED`): asked at install time it would
report the two before it and none of the four after, and a pack install would
look exactly like a lone one. A callback of zero seconds runs after the loop
has finished, where the list is complete and the question has an answer.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.reload.first_default')

#: The setting this chooses, and the two values it chooses between.
SETTING = 'autoReload'
ALONE, WITH_OTHERS = 'all', 'off'


def choose(settings, later, installed=None):
    """Pick the starting value if the player has never had one.

    `later` is the SESSION's callback, never BigWorld's: a callback the
    session does not hold is one `stop()` cannot cancel, and it would outlive
    the mod that armed it. The tests pass one that runs at once, having no
    frame to wait for, and their own `installed` for the same reason.
    """
    if installed is None:
        import unicum
        installed = unicum.installed

    def decide():
        try:
            if not settings.never_set(SETTING):
                return
            others = set(installed()) - {'core', 'reload'}
            value = WITH_OTHERS if others else ALONE
            settings.update({SETTING: value})
            _logger.info('announcing starts at %r: the announcer is installed %s',
                         value, ('with ' + ', '.join(sorted(others))) if others
                         else 'on its own')
        except Exception:
            _logger.exception('could not choose how announcing starts')

    later(0.0, decide)
