"""Making the client's own window refuse to be dismissed.

The account link is not optional: an unlinked client is a mod that does
nothing, so a window offering a way out of it is the mod saying otherwise.
Neither of the two ways out is a parameter of `BrowserController.load`, so
both are answered here, through the client's own hooks rather than by
editing its files.

Nothing here is permanent and nothing here is global. Both answers name our
own window and let go of it the moment it is gone, because the alias is the
shop's and the clan portal's too.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.game_link.no_exit')

#: Up only between asking the client for our window and being handed it.
#:
#: A list rather than a flag because the patches below look it up on the live
#: module every call: after a hot reload the function the client holds is the
#: old one, and a name captured in its closure would point at the old module
#: for good.
_NO_CROSS = []

#: The browser id of our window while it is open, for the same reason.
_SEALED = []

#: How long the cross may stay off if the window never arrives. The shop's
#: window and the clan portal's share the alias, and neither may lose its
#: cross because ours failed to open.
_CROSS_BACK_AFTER = 30.0


def _alias():
    from gui.Scaleform.daapi.settings.views import VIEW_ALIAS
    return VIEW_ALIAS.BROWSER_WINDOW_MODAL


def _patch_the_cross():
    """Draw OUR link window without the close cross in its title bar.

    The cross is not a parameter of `load`. The client reads `canClose` off
    the view settings the window's alias was registered with and hands it to
    Flash (`framework/managers/loaders.py` builds that config per load, and
    `Window.as` draws the button from it). That alias is registered once and
    shared, so the registration is left alone and the answer is given per
    load instead, only while the window being built is ours.
    """
    try:
        from gui.Scaleform.framework import GroupedViewSettings
        alias = _alias()
    except ImportError:
        _logger.info('linking: this client keeps its cross')
        return
    if getattr(GroupedViewSettings, 'unicumNoCross', False):
        return
    original = GroupedViewSettings.getDAAPIObject

    def getDAAPIObject(settings):
        config = original(settings)
        try:
            from unicum.core.game_link import no_exit as live
            if live._NO_CROSS and settings.alias == alias:
                config['canClose'] = False
        except Exception:
            pass
        return config

    GroupedViewSettings.getDAAPIObject = getDAAPIObject
    GroupedViewSettings.unicumNoCross = True
    _logger.info('linking: the window will be drawn without a close cross')


def _patch_the_escape():
    """And have it refuse the Escape key, which the cross's absence does not.

    Escape does not read `canClose`: it reads the window background's own
    label, and then asks Python for permission through `onTryClosing`. That
    hook is the sanctioned way to refuse, it is what the client uses for its
    own unclosable windows, and it covers every other way the window could be
    asked to close as well.

    Our own `delBrowser` does not go through it, so the mod can still take
    the window away when the attempt is finished or has given up.
    """
    try:
        from gui.Scaleform.daapi.view.lobby.BrowserWindow import BrowserWindow
    except ImportError:
        _logger.info('linking: this client keeps its escape key')
        return
    if getattr(BrowserWindow, 'unicumSealed', False):
        return
    original = BrowserWindow.onTryClosing

    def onTryClosing(view):
        try:
            from unicum.core.game_link import no_exit as live
            if live.holds(view):
                _logger.info('linking: the window was asked to close, and did not')
                return False
        except Exception:
            pass
        return original(view)

    BrowserWindow.onTryClosing = onTryClosing
    BrowserWindow.unicumSealed = True
    _logger.info('linking: the window will refuse to be closed')


def holds(view):
    """Whether `view` is the window we are holding shut."""
    if not _SEALED:
        return False
    # Name-mangled on the client's class, and read rather than guessed: a
    # window of ours and the shop's are the same class, and only the id tells
    # them apart.
    return getattr(view, '_BrowserWindow__browserID', None) in _SEALED


def opening(on):
    """Hold the cross off while the window is being built, and let go after."""
    if not on:
        del _NO_CROSS[:]
        return
    _patch_the_cross()
    _patch_the_escape()
    _NO_CROSS.append(True)
    try:
        import BigWorld
        # Through the live module, like the patches: a reload empties the
        # globals of the one this lambda was written in, and a name bound
        # here would fire into `None` thirty seconds later.
        BigWorld.callback(_CROSS_BACK_AFTER, _cross_back)
    except Exception:
        _logger.debug('linking: no clock to put the cross back on')


def _cross_back():
    try:
        from unicum.core.game_link import no_exit as live
        live.opening(False)
    except Exception:
        pass


def seal(browser_id):
    """From here the window answers no to every way of closing it but ours.

    Called only once the browser is back on our own domain, and that is the
    whole design rather than an accident of ordering. Sealed from the start,
    the window held the player on WARGAMING's pages, where we control
    nothing and where a page that fails to load leaves no button at all. It
    did exactly that twice within ten minutes of being written, to the one
    person who had the log open.

    On our own page there is always a door: it ends on "Back to the garage"
    and the mod answers it. So the refusal applies where it costs nothing
    and is lifted where it would trap.
    """
    del _SEALED[:]
    if browser_id is not None:
        _SEALED.append(browser_id)


def unseal():
    del _SEALED[:]
