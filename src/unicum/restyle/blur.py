"""Frosted glass behind a restyled window, and only behind it.

A Scaleform bitmap cannot blur what is behind it. There is no backdrop-filter
in Flash and no way for a drawing baked into a library to read the frame under
it, so the restyle's translucent windows sit on a perfectly sharp garage, which
is the one thing that still says "old screen" once the colours are right.

The engine can, and the client already does it behind its own translucent
panels. `CachedBlur` wraps two separate effects:

    SceneBlurConfig    the 3D scene, through GUI.WGUIBackgroundBlur, and it
                       takes RECTS: a list of boxes to blur, leaving the rest
                       of the frame alone
    UILayerBlurConfig  a Flash BlurFilter over whole Scaleform containers
                       below a given layer, with no notion of a box

THE GLASS IS THE SCENE BLUR WITH ONE RECT, which is the client's own recipe
and not an invention here. Both of its translucent panels do exactly this and
neither passes an ownLayer:

    customization_style_info    CachedBlur(), then addRect of the panel column
    maps_training_view          CachedBlur(blurAnimRepeatCount=1,
                                blurRadius=0.1), then the panel's box

A rect is the region that IS blurred, which is what makes it glass rather than
a hole. Proved twice over, because getting it backwards would give a sharp
window on a blurred screen: customization passes the column of its own panel,
whose background is alpha .5 in the deferred pipeline, and the maps-training
Gameface bundle passes `blurRectUpdated(height - 219, 0, width, height)`,
which is the band at the bottom where that view lays its map panel. And no
rects at all means the whole screen, measured by running one with no window in
front, where the hangar dissolves completely.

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
and `settingsCore.interfaceScale.get()` is literally the same number: it is
`getScaleByIndex` of the same setting that options.py feeds into
`changeAppResolution`, which is what reaches `as_updateStage` and becomes
`App.appScale`.

That multiplication is UNTESTABLE on the machine this was written on, and
saying so is the point. `getInterfaceScalesList` offers only `auto` and `x1`
at 2560x1440, and both resolve to 1.0, so the scaling is a no-op here. It
needs a 4K screen, or a forced scale, to be seen working at all.

THE BOX ARRIVES LATE, AND THEN IT MOVES. `as_getGeometry` answers
`[x, y, width, height]` off the AS3 window wrapper, and `null` while that
wrapper is still unset; the wrapper then centres itself in its own `draw()`.
Neither has happened by the time `_populate` returns.

And `canDrag=False` on VIEW_ALIAS.SETTINGS_WINDOW is true but proves nothing,
which is the mistake the first version of this file made out loud. Dragging is
not what moves this window. THE RESOLUTION AND THE INTERFACE SCALE ARE CHANGED
IN THIS VERY WINDOW: each change runs `g_guiResetters`, which re-centres the
window through `as_updateStage` and POSITION_INVALID, and SettingsWindow's own
`_populate` registers on `g_guiResetters` for exactly that reason. So the box
is watched for a second after every open and after every reset, and the rect
is moved with `changeRect` whenever it differs, rather than read once.

NOTHING IS REGISTERED UNTIL THERE IS A BOX, and that is a correctness
requirement rather than tidiness. `BlurManager.registerBlur` calls
`Blur.register`, which DISABLES the previous non-persistent blur before
applying the new one. A CachedBlur built disabled therefore turns off whatever
was blurring and puts nothing in its place -- and there is a real path to it:
the battle queue holds a full-screen CachedBlur, its own Escape handler opens
the lobby menu, and Settings opens from there. Building ours at `_populate`
would kill the queue's frost for the whole life of the window, and leave it
dead even if no box was ever found. So the slot stays free while the box is
being looked for.

AND IT HANGS ON `_populate`, which the Flash pass could not afford. That pass
had to be built at `__init__`, before the window was attached, or it caught
the window itself. With no Flash pass there is nothing to exclude, and
`_populate` is strictly safer: LoaderManager.viewLoadError pulls a failed item
out of its queue WITHOUT destroying the pyEntity, so a view can be constructed
and then dropped with no _dispose and no onDispose ever running. A blur born
in `__init__` would have nothing left to end it. A view that reaches
`_populate` is a view that will be disposed.

A BLUR MUST BE FINISHED. BlurManager keeps weak references and nothing calls
`fini` for you, so a dropped CachedBlur leaves the engine's blur switched on
with nothing left to switch it off: the hangar stays soft until the client
restarts. Hence a release on dispose AND a release on the session closing,
which is what a reload goes through. One slot, released before another is
taken.
"""
import logging

_logger = logging.getLogger(__name__)

#: How soft, and this is NOT the 20 of the client's CSS, which is the mistake
#: the first version of this file shipped.
#:
#: `SceneBlurConfig.blurRadius` goes straight onto
#: `GUI.WGUIBackgroundBlur.blurRadius`, whose unit is readable nowhere: there
#: is no GUI stub in the decompiled tree. What IS readable is every value the
#: client itself passes to that field, and there are exactly two in the whole
#: client:
#:
#:     maps_training_view      0.1   a panel, rect-confined, barely softened
#:     base_exchange_window    0.8   a modal window over the hangar
#:
#: Nothing above 1. The 20 that got written here is `uiBlurRadius`, whose
#: default really is 20 and which really is measured in pixels -- and which
#: belongs to the Flash pass this file deliberately removed. A number lifted
#: from the measurement of a different parameter is worse than no number: the
#: docstring sounded like evidence.
#:
#: 0.8 because base_exchange_window is the same situation as this one, a modal
#: lobby window that wants the scene behind it softened, and because it is the
#: strongest the client asks for, which is the most likely to be seen.
BLUR_RADIUS = 0.8

#: How long it takes to get there, so the glass fades in with the window
#: instead of snapping.
FADE_TIME = 0.3

#: How often to look at the window's box, and how many times. A second in
#: all, which covers the frames the client spends laying the window out and
#: the frames it spends re-centring it after a resolution change. Each look
#: is one external call into Flash and only while the window is open.
LOOK_AGAIN = 0.05
LOOKS = 20

#: The interface scale is 2 ** (index - 1) with no upper bound in the client's
#: own code, and InterfaceScaleSetting.get hands back the RAW stored index
#: while a replay is playing instead of the corrected one. The index stored on
#: a machine whose screen no longer offers that many steps can be far out of
#: range -- 13 is a real value, and 2 ** 12 is 4096. A scale that cannot be
#: true is a rect somewhere the window is not, so it is refused rather than
#: multiplied.
SCALE_LIMIT = 8.0


class WindowBlur(object):
    """One blur behind one open window, confined to that window's box."""

    def __init__(self, session):
        self._session = session
        self._blur = None
        self._rect = None
        self._view = None
        self._resetter = None
        #: Bumped on every open and every reset, so a look still in flight
        #: from the previous one stops rather than fighting the new chain.
        self._generation = 0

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

    # ------------------------------------------------------------- the glass

    def _hold(self, view):
        """Start watching one window's box, if there is a scene to blur."""
        # The same window opens over a battle. There is no hangar space then,
        # and a battlefield is not something to soften, not even a box of it.
        if not self._hangar():
            _logger.debug('no hangar space, not blurring')
            return
        self._release()
        self._view = view
        # The same signal the window itself registers on, and for the same
        # reason: this is the screen where the resolution and the interface
        # scale get changed, and both move the box.
        from gui import g_guiResetters
        self._resetter = self._refresh
        g_guiResetters.add(self._resetter)
        self._watch(view)

    def _refresh(self):
        """The resolution or the scale changed, so the box has moved."""
        if self._view is not None:
            self._watch(self._view)

    def _watch(self, view):
        self._generation += 1
        self._look(view, self._generation, LOOKS, None)

    def _look(self, view, generation, left, last):
        """Read the box, move the rect to it, and keep looking for a second.

        Looking REPEATEDLY rather than once is what covers the two things a
        single read gets wrong: the wrapper has no box at all for the first
        frame or two, and the box it reports before the window is centred is
        not the box it settles on.
        """
        if self._view is not view or generation != self._generation:
            return
        box = self._box(view)
        if box is not None and box != last:
            self._apply(box)
            last = box
        if left > 0:
            self._session.callback(
                LOOK_AGAIN,
                lambda: self._look(view, generation, left - 1, last))
        elif self._rect is None:
            _logger.warning('the settings window never reported a box, '
                            'no glass behind it')

    def _apply(self, box):
        """Put the glass on the box, building the blur the first time only."""
        if self._blur is None:
            from gui.shared.view_helpers.blur_manager import CachedBlur
            # Built HERE and not at _populate. See the module docstring:
            # registering a blur switches off whatever was blurring, so the
            # manager's slot is left alone until there is a box to put in it.
            #
            # Disabled at birth, then the rect, then the switch. A blur
            # enabled with no rects is a blur over the whole screen, which is
            # the thing this version exists to stop.
            self._blur = CachedBlur(enabled=False, fadeTime=FADE_TIME,
                                    blurRadius=BLUR_RADIUS)
            self._rect = self._blur.addRect(box)
            self._blur.enable()
            _logger.debug('glass on %s, radius %s', box, BLUR_RADIUS)
            return
        self._blur.changeRect(self._rect, box)
        _logger.debug('glass moved to %s', box)

    def _release(self, _view=None):
        self._view = None
        self._generation += 1
        if self._resetter is not None:
            from gui import g_guiResetters
            g_guiResetters.discard(self._resetter)
            self._resetter = None
        blur, self._blur, self._rect = self._blur, None, None
        if blur is None:
            return
        blur.disable()
        blur.fini()

    # ----------------------------------------------------------- the reading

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
        try:
            scale = float(dependency.instance(ISettingsCore).interfaceScale.get())
        except Exception:
            _logger.exception('could not read the interface scale')
            return 1.0
        if not 1.0 <= scale <= SCALE_LIMIT:
            # See SCALE_LIMIT. Out of range means the stored index was never
            # corrected, and no rect is better than a rect off the screen.
            _logger.warning('interface scale %s is out of range, treating it '
                            'as 1', scale)
            return 1.0
        return scale

    @staticmethod
    def _hangar():
        """Is there a garage behind this window at all?

        Asked here rather than borrowed from core.battles.sending, whose own
        `garage_ready` answers TRUE when the service cannot be read. That is
        the right default for deciding whether to keep a battle for ever; it
        is the wrong one here, because the single state this must not blur in
        is the state the fallback would allow.
        """
        try:
            from helpers import dependency
            from skeletons.gui.shared.utils import IHangarSpace
            return bool(dependency.instance(IHangarSpace).spaceInited)
        except Exception:
            _logger.exception('could not read the hangar space')
            return False


def install(session, settings):
    WindowBlur(session).install()
