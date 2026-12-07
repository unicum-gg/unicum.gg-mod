"""When the login screen is up, and the view that is drawing it.

`LoginView` is the client's own Scaleform view for the sign-in form, and the
client announces neither end of it in a way a mod can hold on to:
`LoginEvent.LOGIN_VIEW_READY` says the form is ready but carries no reference
to it, the space change announces a space rather than a view, and nothing at
all is said when the form goes.

So the windows manager is asked, twice a second, which is the same question
`core/views.py` asks it and the answer is the view itself.

WHY NOT PATCH `LoginView._populate` AND `_dispose`, WHICH IS WHERE THE VIEW IS

Because it was, and the client answered with a LEAK. Another mod -- obfuscated,
so there is no name to look for and none to blame -- puts its own hook on
`LoginView._populate` every time the login screen is built, over whatever is
already there. One trip through the login screen was enough: by the next
reload ours was no longer on top, `Session.close` refused to restore it
(rightly: restoring would have deleted a live mod's hook), and ours stayed for
the life of the client. That is the exact failure `Session` reports as LEAK,
and on a player's machine it is not rare -- the client it was measured in had
twenty-five other mods in it.

Asking has none of that. It takes nothing from the client, so there is nothing
to give back and nothing anybody can stack under. It also answers for free the
case the patch needed its own code for -- a reload while the login screen is
already up -- because the first poll simply finds the form that is there.

Twice a second is a `findWindows` over a few dozen windows, which is what the
panel beside this already does on its own tick, and it buys the one thing the
patch could not: a hold on the login screen that no other mod can take.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.accounts.screen')

#: Long enough to be free, short enough that the panel the player is looking
#: at appears with the form rather than after it.
_POLL_SECONDS = 0.5

#: The client's own alias for the login window, as the log prints it:
#: `ViewKey[alias=login, name=login]`.
_FALLBACK_ALIAS = 'login'


def _alias():
    try:
        from gui.Scaleform.daapi.settings.views import VIEW_ALIAS
    except ImportError:
        return _FALLBACK_ALIAS
    return getattr(VIEW_ALIAS, 'LOGIN', _FALLBACK_ALIAS)


def _live_view():
    """The login view the client has on screen now, or None."""
    try:
        from frameworks.wulf import WindowStatus
        from helpers import dependency
        from skeletons.gui.impl import IGuiLoader
    except ImportError:
        return None
    manager = getattr(dependency.instance(IGuiLoader), 'windowsManager', None)
    if manager is None:
        return None
    alias = _alias()

    def mine(window):
        params = getattr(window, 'loadParams', None)
        key = getattr(params, 'viewKey', None)
        return (getattr(key, 'alias', None) == alias
                and window.windowStatus == WindowStatus.LOADED)

    try:
        found = manager.findWindows(mine)
    except Exception:
        _logger.debug('could not ask the windows manager for the login view',
                      exc_info=True)
        return None
    for window in found:
        view = getattr(window, 'content', None)
        if view is not None:
            return view
    return None


class LoginScreen(object):
    """Says when the sign-in form is up, and hands out the view drawing it."""

    def __init__(self, session):
        self._session = session
        self._view = None
        self._listeners = []

    def install(self):
        self._session.repeat(_POLL_SECONDS, self._poll)
        self._session.on_close(self._forget)
        # Now, not in half a second: a reload with the form already up should
        # put the panel back where it was, not blink it.
        self._poll()
        return True

    def on_change(self, listener):
        """Call listener(view_or_None) whenever the screen comes or goes."""
        self._listeners.append(listener)

    @property
    def view(self):
        return self._view

    @property
    def up(self):
        return self._view is not None

    def _poll(self):
        found = _live_view()
        if found is self._view:
            return
        self._view = found
        _logger.info('the login screen is %s', 'up' if found is not None else 'gone')
        self._announce()

    def _forget(self):
        if self._view is None:
            return
        self._view = None
        self._announce()

    def _announce(self):
        for listener in self._listeners:
            try:
                listener(self._view)
            except Exception:
                _logger.exception('a login screen listener failed')
