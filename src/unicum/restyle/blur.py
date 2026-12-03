"""The hangar, blurred behind a restyled window.

A Scaleform bitmap cannot blur what is behind it. There is no backdrop-filter
in Flash and no way for a drawing baked into a library to read the frame under
it, so the restyle's translucent windows sit on a perfectly sharp garage, which
is the one thing that still says "old screen" once the colours are right.

The client already has the missing half and already uses it behind its own
legacy views. `CachedBlur` wraps two effects at once:

    SceneBlurConfig    the 3D scene, through GUI.WGUIBackgroundBlur
    UILayerBlurConfig  a Flash BlurFilter over every Scaleform view sitting
                       below a given layer

and resolves the controller itself, so there is nothing to wire: constructing
one turns it on, `fini()` turns it off.

THE PRECEDENT IS EXACTLY THIS CASE. `WebViewTransparent`, a legacy Scaleform
view, sets its own background to alpha .67 and then does

    self.__blur = CachedBlur(enabled=True, ownLayer=window.layer)

in `setParentWindow`, and `fini()`s it in `_dispose`. A translucent Scaleform
window over a blurred backdrop is shipped behaviour, not an experiment.

BOTH HALVES ARE USED, and both were watched in the running client before
being left on. The scene blur alone is invisible behind this particular
window: the modal curtain has already flattened the hangar to near black, so
blurring black gives black. It was proved to work by turning it on with no
window in front of it at all, where the hangar dissolves completely and the
interface over it stays sharp. That also settled a question no code here
could answer, which is what a CachedBlur with no rects means: the whole
screen.

The UI pass is what this window actually needed. Without it the garage's own
interface, and the ESC menu the settings window opens over, stay perfectly
sharp behind a translucent panel, and the menu's button plates read as grey
blocks straight across the settings text.

AND IT IS HUNG ON `__init__`, NOT ON `_populate`, which looks wrong and is the
whole trick. ElementBlurAdapter blurs every CURRENT child of the container at
`ownLayer`, so the answer depends on whether this window is a child of that
container yet when the blur is built:

    patched at _populate, ownLayer 10   the window blurs ITSELF, unreadable
    patched at _populate, ownLayer 9    the window is sharp, the ESC menu is
                                        sharp too: it sits at 10, with us
    patched at __init__,  ownLayer 10   the window is sharp and the ESC menu
                                        is a soft blur behind it

All three were tried in the running client, in that order. The third is the
one that does what the restyle is for, and it works because `__init__` runs
before the window is attached: the children captured are the ones that were
already there, which is exactly the menu this window opened from.

That is an ordering fact about the client rather than a contract, so it is
written down here and it fails quietly: a blur that cannot be built is logged
and the window opens without it.

ONE AT A TIME, AND THE OLD ONE GOES FIRST. The settings window is modal and
there is only ever one, so holding a dictionary of them bought nothing and
cost a leak: LoaderManager.viewLoadError pulls a failed item out of its queue
WITHOUT destroying the pyEntity, so no _dispose runs and no onDispose fires.
The view was constructed, so a blur was born; nothing is left to end it, and
SceneBlur keeps its engine handle on a class global, so the hangar stays soft
until the client restarts. A restyle that rebuilds windows.swf is exactly what
makes a failed load plausible. Keeping a single slot and releasing it before
taking a new one turns that from a permanent fault into one stale blur that
the next open clears.

A BLUR MUST BE FINISHED. BlurManager keeps weak references and nothing calls
`fini` for you, so a dropped CachedBlur leaves the engine's blur switched on
with nothing left to switch it off: the hangar stays soft until the client
restarts. Hence a release on dispose AND a release on the session closing,
which is what a reload goes through.
"""
import logging

_logger = logging.getLogger(__name__)

#: AND IT IS NOT GENERALISABLE AS IT STANDS, which is worth knowing before
#: anyone extends this to the other legacy windows. Ten is right here because
#: the settings window is registered at WindowLayer.TOP_WINDOW. Thirty seven
#: of the sixty one legacy windows are registered at WindowLayer.WINDOW, 7,
#: and for those the AS3 takes the OTHER branch: a container whose layer is
#: BELOW ownLayer is pushed as one DisplayObject and filtered whole, and a
#: Flash filter on a container covers children added to it afterwards. Such a
#: window would blur itself, the same failure this file already measured for
#: _populate.
#:
#: Nor can the right layer simply be read here. ViewFactory builds the view
#: and calls setSettings AFTER, so at __init__ `view.layer` is the default 0,
#: and ownLayer 0 matches no container at all: the AS3 then dereferences null
#: on the far side of the boundary, where no Python try can catch it. The
#: layer is a property of the view's ALIAS rather than its class in any case
#: -- LegalInfoWindow is TOP_WINDOW in the lobby and WINDOW at login.
#:
#: The seam that does carry it is `app.loaderManager.onViewLoadInit`, which
#: fires after setSettings and before the AS3 is told, but it is an Event and
#: not a SafeEvent: it re-raises, and a raise there leaves the alias in the
#: loader's queue for ever, unopenable.

#: The Flash pass, and the layer it works from. Ten, because the settings
#: window's own parent window reports layer 10, read out of the running client
#: rather than assumed, and because of the ordering in the module docstring:
#: at `__init__` time ten means everything that is ALREADY on that layer,
#: which is the ESC menu, and not this window.
#:
#: The client's own dialogs pass `layer - 1`. They can: they are built after
#: being attached, so they have to exclude themselves by layer. This one
#: excludes itself by being early.
#:
#: Not a free number either way. ElementBlurAdapter reads `numChildren` off
#: the container at this layer with no null check, so a layer nothing sits on
#: raises inside the client's own code.
OWN_LAYER = 10

#: How soft, and how long it takes to get there. CachedBlur takes these
#: directly and never reads gui/blur_settings.xml: the aliases in that file
#: belong to the other path, the one the battle results screen uses.
#:
#: 20 because that is the client's own frosted surface, measured:
#: `backdrop-filter: blur(20px)` under `rgba(19,19,19,.4)`, in
#: gui/gameface/.../mono/lootbox/chunks/home.css.
BLUR_RADIUS = 20
FADE_TIME = 0.3


class WindowBlur(object):
    """One blur per open window, released when that window goes."""

    def __init__(self, session):
        self._session = session
        self._blur = None

    def install(self):
        from gui.Scaleform.daapi.view.common.settings.SettingsWindow import SettingsWindow
        # __init__ rather than _populate, and the docstring says why at length.
        self._session.patch(SettingsWindow, '__init__', self._wrap_init)
        self._session.patch(SettingsWindow, '_dispose', self._wrap_dispose)
        self._session.on_close(self._release)

    def _wrap_init(self, original):
        """Before the window is attached, which is the point. See the module."""

        def __init__(view, *args, **kwargs):
            result = original(view, *args, **kwargs)
            try:
                self._hold(view)
            except Exception:
                _logger.exception('could not blur behind the settings window')
            return result

        return __init__

    def _wrap_dispose(self, original):

        def _dispose(view, *args, **kwargs):
            # Before the client's own teardown, not after: the view is still
            # a live object here and it is the key the blur is held under.
            try:
                self._release(view)
            except Exception:
                _logger.exception('could not lift the blur')
            return original(view, *args, **kwargs)

        return _dispose

    def _hold(self, view):
        """Blur the scene behind one window, if there is a scene to blur."""
        from unicum.core.battles.sending import garage_ready
        # The same window opens over a battle. There is no hangar space then,
        # and a battlefield is not something to soften: the question is not
        # "are we in a battle" but "is there a garage behind this", and the
        # client answers it itself through IHangarSpace.spaceInited.
        if not garage_ready():
            _logger.debug('no hangar space, not blurring')
            return
        from gui.shared.view_helpers.blur_manager import CachedBlur
        # Whatever was held is released first. See the module docstring: a
        # window can be built and then dropped without ever being disposed.
        self._release()
        self._blur = CachedBlur(enabled=True, fadeTime=FADE_TIME,
                                blurRadius=BLUR_RADIUS, ownLayer=OWN_LAYER)
        # Not getParentWindow(): there is no parent window yet, which is the
        # whole reason this runs here. It was logged once to prove it, and it
        # answered None.
        _logger.debug('blur on behind %s, radius %s, ui layer %s',
                      view.__class__.__name__, BLUR_RADIUS, OWN_LAYER)

    def _release(self, _view=None):
        blur, self._blur = self._blur, None
        if blur is None:
            return
        blur.disable()
        blur.fini()


def install(session, settings):
    WindowBlur(session).install()
