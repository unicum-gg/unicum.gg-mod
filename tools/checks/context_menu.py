# -*- coding: utf-8 -*-
"""Checks for the entries added to the game's own right-click menus.

The property worth protecting is the one the file names in its own words: a
patched method outlives the generation that made it, so a dev reload purges
this module's globals to None while the client keeps hold of the old hook. The
hook must therefore read everything it needs from its closure, not from the
module, and -- whatever happens -- never swallow the player's click.

That is exactly what broke on 2026-12-23: `onOptionSelect` still read `OPEN`,
`AI_MENU` and `AI_PREFIX` from the module, so after a reload `'sell'.startswith(None)`
raised, and the `except` returned without calling the game's own handler. Every
option on the menu did nothing until a full restart.
"""

import sys
import types

from checks.common import check


class _FakeHandler(object):
    @staticmethod
    def _makeItem(*args, **kwargs):
        return {}

    def _makeSeparator(self):
        return {}


def _install_against_a_fake_manager():
    """Install the hooks on a throwaway ContextMenuManager, and return it.

    The real one lives in `gui.Scaleform.framework.managers.context_menu`,
    which the fake client does not provide, so one is stood up here with just
    the surface `install` touches. `acted` records every option the GAME's own
    handler was asked to carry out, which is what a swallowed click robs it of.
    """
    from unicum.core import context_menu

    acted = []

    class ContextMenuManager(object):
        def getCurrentHandler(self):
            return None

        def onOptionSelect(self, optionId):
            acted.append(optionId)

        def _sendOptionsToFlash(self, options):
            pass

    fake = types.ModuleType('gui.Scaleform.framework.managers.context_menu')
    fake.AbstractContextMenuHandler = _FakeHandler
    fake.ContextMenuManager = ContextMenuManager

    class _Session(object):
        def patch(self, cls, name, factory):
            setattr(cls, name, factory(getattr(cls, name)))

    held = sys.modules.get('gui.Scaleform.framework.managers.context_menu')
    sys.modules['gui.Scaleform.framework.managers.context_menu'] = fake
    try:
        context_menu.install(_Session(), object())
    finally:
        if held is not None:
            sys.modules['gui.Scaleform.framework.managers.context_menu'] = held
        else:
            sys.modules.pop('gui.Scaleform.framework.managers.context_menu', None)
    return context_menu, ContextMenuManager, acted


def check_a_stale_menu_hook_still_reaches_the_game():
    """A right-click still works after a reload has purged this module.

    Drives the real `onOptionSelect` the way the client does, then sets this
    module's own constants to None to stand in for the reload the comment in
    `install` describes. The hook must keep working off its closure.
    """
    from unicum.core import context_menu

    saved = {name: getattr(context_menu, name, None)
             for name in ('OPEN', 'AI_MENU', 'AI_PREFIX', '_open', '_ask',
                          '_make_item', '_settings')}
    try:
        _module, ContextMenuManager, acted = _install_against_a_fake_manager()
        open_id = saved['OPEN']

        # The reload: the client still holds the hook, the module is gutted.
        for name in ('OPEN', 'AI_MENU', 'AI_PREFIX', '_open', '_ask'):
            setattr(context_menu, name, None)

        # The bug, as a player met it: a plain game option did nothing.
        ContextMenuManager().onOptionSelect('sell')
        check("a stale hook hands the game's own option to the game",
              acted == ['sell'])

        # Our own entry is still recognised from the closure, not passed on.
        acted[:] = []
        ContextMenuManager().onOptionSelect(open_id)
        check('and still claims our own entry rather than handing it over',
              acted == [])

        # Belt and braces: even if our handling raises, the click is not eaten.
        acted[:] = []

        class Throwing(ContextMenuManager):
            def getCurrentHandler(self):
                raise RuntimeError('boom')

        Throwing().onOptionSelect(open_id)
        check('and a hook that throws still passes the click to the game',
              acted == [open_id])
    finally:
        for name, value in saved.items():
            setattr(context_menu, name, value)
