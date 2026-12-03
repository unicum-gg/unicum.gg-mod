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
sharp behind a translucent panel.

A BLUR MUST BE FINISHED. BlurManager keeps weak references and nothing calls
`fini` for you, so a dropped CachedBlur leaves the engine's blur switched on
with nothing left to switch it off: the hangar stays soft until the client
restarts. Hence a release on dispose AND a release on the session closing,
which is what a reload goes through.
"""
import logging

_logger = logging.getLogger(__name__)

#: The Flash pass over the views beneath the window, and what it costs to get
#: wrong. AS3's ElementBlurAdapter blurs every container whose `layer` is
#: BELOW this one, plus every child of the container whose layer EQUALS it,
#: and it reads `numChildren` off that container with no null check: a layer
#: nothing sits on raises inside the client's own code.
#:
#: Nine, because the settings window's own parent window reports layer 10,
#: read out of the running client rather than assumed. Ten would blur the
#: window along with everything else, which is why the client's own dialogs
#: pass `layer - 1`. Watched at 9: the garage behind goes soft, the window
#: stays sharp, nothing is raised.
OWN_LAYER = 9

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
        self._blurs = {}

    def install(self):
        from gui.Scaleform.daapi.view.common.settings.SettingsWindow import SettingsWindow
        self._session.patch(SettingsWindow, '_populate', self._wrap_populate)
        self._session.patch(SettingsWindow, '_dispose', self._wrap_dispose)
        self._session.on_close(self._release_all)

    def _wrap_populate(self, original):

        def _populate(view, *args, **kwargs):
            result = original(view, *args, **kwargs)
            try:
                self._hold(view)
            except Exception:
                _logger.exception('could not blur behind the settings window')
            return result

        return _populate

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
            _logger.info('no hangar space, not blurring')
            return
        from gui.shared.view_helpers.blur_manager import CachedBlur
        blur = CachedBlur(enabled=True, fadeTime=FADE_TIME,
                          blurRadius=BLUR_RADIUS, ownLayer=OWN_LAYER)
        self._blurs[id(view)] = blur
        _logger.info('blur on behind %s, radius %s, window layer %s',
                     view.__class__.__name__, BLUR_RADIUS,
                     getattr(view.getParentWindow(), 'layer', None))

    def _release(self, view):
        self._finish(self._blurs.pop(id(view), None))

    def _release_all(self):
        for key in list(self._blurs):
            self._finish(self._blurs.pop(key, None))

    @staticmethod
    def _finish(blur):
        if blur is None:
            return
        blur.disable()
        blur.fini()


def install(session, settings):
    WindowBlur(session).install()
