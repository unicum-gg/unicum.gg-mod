"""Frosted glass behind a restyled window, and only behind it.

A Scaleform bitmap cannot blur what is behind it. There is no backdrop-filter
in Flash and no way for a drawing baked into a library to read the frame under
it, so the restyle's translucent windows sit on a perfectly sharp garage, which
is the one thing that still says "old screen" once the colours are right.

The engine can, and the client already does it behind its own translucent
panels. `CachedBlur` wraps two separate effects:

    SceneBlurConfig    the 3D scene, through GUI.WGUIBackgroundBlur, and it
                       takes RECTS: a list of boxes to blur and leave the
                       rest of the frame alone
    UILayerBlurConfig  a Flash BlurFilter over whole Scaleform containers
                       below a given layer, with no notion of a box

THE GLASS IS THE SCENE BLUR WITH ONE RECT, which is the client's own recipe
and not an invention here. Both of its translucent panels do exactly this and
neither passes an ownLayer:

    customization_style_info    CachedBlur(), then addRect of the panel column
    maps_training_view          CachedBlur(blurAnimRepeatCount=1,
                                blurRadius=0.1), then the panel's box

A rect is the region that IS blurred, which is what makes it glass rather than
a hole; and no rects at all means the whole screen, measured by running one
with no window in front, where the hangar dissolves completely.

THE FLASH PASS IS GONE ON PURPOSE. It was here, at ownLayer 10, and it worked:
the ESC menu behind the window went soft. But it filters whole containers, so
it softened that menu right across the screen, inside the window's box and
well outside it, and there is no rect to confine it to. A window with glass in
it is wanted; a soft screen is not. What that costs is honest and visible: the
menu's own button plates, being Flash and not scene, stay sharp behind the
glass.

THE RECT IS IN SCREEN PIXELS, AND FLASH IS NOT. AbstractApplication.as settles
it: given the real resolution `ow` and the interface scale, it stores
`appWidth = round(ow / scale)` and sets `stage.scaleX = stage.scaleY = scale`.
So the Flash stage is in logical units and a box on it reaches pixels by
multiplying by that scale. CustomizationStyleInfo.as does precisely that
before handing its rect over -- `onWidthUpdatedS(x * App.appScale, ...)` --
and the same number is readable here, synchronously, as
`settingsCore.interfaceScale.get()`.

THE BOX ARRIVES A FRAME OR TWO LATE. `as_getGeometry` answers
`[x, y, width, height]` off the AS3 window wrapper, and `null` while that
wrapper is still unset; the wrapper then centres itself in its own `draw()`.
Neither has happened by the time `_populate` returns, so this looks again a
few times and gives up without a blur rather than guessing a box. It is read
once and never chased: VIEW_ALIAS.SETTINGS_WINDOW is registered `canDrag=False`,
so the window cannot be moved out from under its glass.

AND IT HANGS ON `_populate`, which the Flash pass could not afford. That pass
had to be built at `__init__`, before the window was attached, or it caught
the window itself -- the whole trick of the previous version. With no Flash
pass there is nothing to exclude, and `_populate` is strictly safer:
LoaderManager.viewLoadError pulls a failed item out of its queue WITHOUT
destroying the pyEntity, so a view can be constructed and then dropped with no
_dispose and no onDispose ever running. A blur born in `__init__` would have
nothing left to end it. A view that reaches `_populate` is a view that will be
disposed.

A BLUR MUST BE FINISHED. BlurManager keeps weak references and nothing calls
`fini` for you, so a dropped CachedBlur leaves the engine's blur switched on
with nothing left to switch it off: the hangar stays soft until the client
restarts. Hence a release on dispose AND a release on the session closing,
which is what a reload goes through. One slot, released before another is
taken.
"""
import logging

_logger = logging.getLogger(__name__)

#: How soft. CachedBlur takes this directly and never reads
#: gui/blur_settings.xml: the aliases in that file belong to the other path,
#: the one the battle results screen uses.
#:
#: 20 because that is the client's own frosted surface, measured:
#: `backdrop-filter: blur(20px)` under `rgba(19,19,19,.4)`, in
#: gui/gameface/.../mono/lootbox/chunks/home.css.
BLUR_RADIUS = 20

#: How long it takes to get there, so the glass fades in with the window
#: instead of snapping.
FADE_TIME = 0.3

#: How often to look for the window's box, and how many times before giving
#: up. A second in all: long enough for a frame the client spent loading the
#: library, short enough that a failure is not a hang.
LOOK_AGAIN = 0.05
LOOKS = 20


class WindowBlur(object):
    """One blur behind one open window, confined to that window's box."""

    def __init__(self, session):
        self._session = session
        self._blur = None

    def install(self):
        from gui.Scaleform.daapi.view.common.settings.SettingsWindow import SettingsWindow
        self._session.patch(SettingsWindow, '_populate', self._wrap_populate)
        self._session.patch(SettingsWindow, '_dispose', self._wrap_dispose)
        self._session.on_close(self._release)
        _logger.info('installed on the settings window, radius %s', BLUR_RADIUS)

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
            # Before the client's own teardown, not after: a look that is
            # still pending has to find the slot empty, and the view is still
            # a live object here.
            try:
                self._release(view)
            except Exception:
                _logger.exception('could not lift the blur')
            return original(view, *args, **kwargs)

        return _dispose

    def _hold(self, view):
        """Blur behind one window, if there is a scene to blur."""
        from unicum.core.battles.sending import garage_ready
        # The same window opens over a battle. There is no hangar space then,
        # and a battlefield is not something to soften, not even a box of it:
        # the question is not "are we in a battle" but "is there a garage
        # behind this", and the client answers it through
        # IHangarSpace.spaceInited.
        if not garage_ready():
            _logger.debug('no hangar space, not blurring')
            return
        from gui.shared.view_helpers.blur_manager import CachedBlur
        # Whatever was held is released first. One slot, and the old one goes
        # before the new one is taken.
        self._release()
        # Disabled at birth, like the client's own two panels: there is
        # nothing to show until the box is known, and a blur enabled with no
        # rects is a blur over the whole screen, which is the thing this
        # version exists to stop.
        self._blur = CachedBlur(enabled=False, fadeTime=FADE_TIME,
                                blurRadius=BLUR_RADIUS)
        self._look(view, LOOKS)

    def _look(self, view, left):
        """Ask the AS3 for the window's box until it has one."""
        if self._blur is None:
            # Released while this look was pending: the window closed, or a
            # second one opened and took the slot.
            return
        box = self._box(view)
        if box is None:
            if left > 0:
                self._session.callback(LOOK_AGAIN,
                                       lambda: self._look(view, left - 1))
            else:
                _logger.warning('the settings window never reported a box, '
                                'no glass behind it')
            return
        # The rect first, then the switch: one engine apply, with the box
        # already in the config it reads.
        self._blur.addRect(box)
        self._blur.enable()
        _logger.debug('glass on %s, radius %s', box, BLUR_RADIUS)

    def _box(self, view):
        """The window's box in screen pixels, or None while the AS3 has none."""
        geometry = view.as_getGeometryS()
        if not geometry:
            return None
        x, y, width, height = [float(value) for value in geometry[:4]]
        if width <= 0 or height <= 0:
            # The wrapper exists but has not been laid out yet.
            return None
        scale = self._scale()
        return (int(round(x * scale)), int(round(y * scale)),
                int(round((x + width) * scale)),
                int(round((y + height) * scale)))

    @staticmethod
    def _scale():
        """The interface scale, which is what Flash units are short of pixels."""
        from helpers import dependency
        from skeletons.account_helpers.settings_core import ISettingsCore
        scale = dependency.instance(ISettingsCore).interfaceScale.get()
        # None before the setting has been read once, which is a state this
        # cannot reach from an open window, but a wrong box is worse than no
        # scaling at all.
        return scale or 1.0

    def _release(self, _view=None):
        blur, self._blur = self._blur, None
        if blur is None:
            return
        blur.disable()
        blur.fini()


def install(session, settings):
    WindowBlur(session).install()
