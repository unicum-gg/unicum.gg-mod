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

AND THE SCENE BLUR IS NOT ENOUGH ON ITS OWN, which was measured on screen
rather than argued. With the Flash pass removed the settings window opened
over a perfectly sharp ESC menu, and the words MENU, Disconnect from Server,
Combat Intelligence, Training Center, Exit Game and Back to Game read
straight through the glass, overlapping the settings text they sat on. A
translucent face only works if everything behind it is softened, and half of
what is behind this one is Flash, which the scene blur cannot touch.

So BOTH passes run, and each is driven the way it has to be:

    the scene     a CachedBlur with one rect, built late, when the box is
                  known, so the manager's slot is left alone until then
    the Flash     `app.blurBackgroundViews(...)` called DIRECTLY, at __init__,
                  before the window is attached

Calling the app method directly is not a shortcut around the manager, it is
the way to avoid it. `UILayerBlur.apply` is exactly this one line, so nothing
is being done that the client does not do; what is skipped is the
REGISTRATION, which is what disables the blur underneath. The Flash pass has
no rects to wait for and must be on before the window attaches, so it has no
use for the manager's stack and no business disturbing it.

What it still costs is real and worth knowing: the Flash filter covers whole
containers, so the ESC menu goes soft across the whole screen rather than
only inside the window. There is no rect for Flash. The scene is what stops
the GARAGE going with it.

AND THE OBVIOUS WAY ROUND THAT COST DOES NOT WORK. If the trouble is that the
ESC menu is in front of the garage, stand it aside: hide it while the window
is open and put it back after. It was built and watched on 2026-12-04 and it
looked exactly right -- the whole screen sharp, the garage softened inside
the window's box and nothing else touched at all.

Then the menu came back and its buttons were dead. `flashObject.visible` set
to False and then back to True leaves the view drawing and hovering normally,
because that is local AS3, and its calls never reach Python again. One cycle
is enough, there is no error in game.log, and only a client restart repairs
it: the player is left with an ESC menu that cannot open settings or return
to the game.

Diagnosing that is worth writing down too, because the first answer was
wrong. The filter was blamed, and lifting it changed nothing; what settled it
was calling `showSettingsWindow()` from Python, which opened the window
perfectly while the button stayed dead. A view that opens from Python but not
from its button means the CALLER's bridge is broken, not the callee.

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

TWO HOOKS, AND THE TIMING IS THE WHOLE REASON FOR BOTH.

ElementBlurAdapter blurs every CURRENT child of the container at `ownLayer`,
so whether the window blurs itself depends on whether it is a child yet.
Measured in the running client, in this order:

    at _populate, ownLayer 10   the window blurs ITSELF, unreadable
    at _populate, ownLayer 9    the window is sharp, and so is the ESC menu:
                                it sits at 10, with us
    at __init__,  ownLayer 10   the window is sharp and the menu behind it
                                is soft

So the Flash pass hangs on `__init__`, and the box watch hangs on
`_populate`, which is where it belongs anyway: it needs a view that exists.

`__init__` is the riskier of the two and it is used only for what needs it.
LoaderManager.viewLoadError pulls a failed item out of its queue WITHOUT
destroying the pyEntity, so a view can be constructed and then dropped with
no _dispose and no onDispose ever running, and whatever `__init__` turned on
would stay on. A Flash blur survives that as a stale filter the next open
clears, because the next `__init__` releases before it takes; a registered
CachedBlur would not, which is the other half of why the scene blur is built
late.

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
#: client itself passes to that field, and there are five, across THREE script
#: roots -- a census run only over res/scripts/client misses three of them and
#: reports two:
#:
#:     res/scripts/client     maps_training_view      0.1
#:     res/scripts/client     base_exchange_window    0.8
#:     res/comp7              purchase_dialog         0.5
#:     res/comp7              shop_page               0.5
#:     res/comp7_core         prime_time_view         0.5
#:
#: Nothing above 1. The other field, uiBlurRadius, is passed 35, 35 and 50 in
#: the same tree, on top of its default of 20. Two parameters, two disjoint
#: scales, and that is the whole proof that 20 was written in the wrong one. The 20 that got written here is `uiBlurRadius`, whose
#: default really is 20 and which really is measured in pixels -- and which
#: belongs to the Flash pass this file deliberately removed. A number lifted
#: from the measurement of a different parameter is worse than no number: the
#: docstring sounded like evidence.
#:
#: AND THE CENSUS IS A CENSUS, NOT A CEILING. That is the part this file got
#: wrong twice, in both directions, and it is worth being exact about which
#: half was right.
#:
#: Right: 20 belonged to the other parameter, and the reading that put it
#: here was a number borrowed from the measurement of something else.
#:
#: Wrong: treating 0.8, the strongest value the client happens to pass, as
#: the strongest value that MAY be passed. The client's five call sites all
#: do the same thing, which is soften a scene behind a panel that is opaque
#: or nearly so. Not one of them puts a translucent window over the hangar.
#: So their range describes their taste, and says nothing about what this
#: needs.
#:
#: What this needs was settled on screen, twice, and the second reading
#: overturned the first. Both are kept, because the pair is the finding.
#:
#: FIRST READING, with the backdrop up and the panel face still carrying its
#: grain, at 0.8, 3, 6 and 12:
#:
#:     0.8   a reddish mottled wash across the window, clearly the hangar
#:           and plainly a stain
#:     3     most of it gone, a warm tint left along one side
#:     6     an even surface, nothing of the scene identifiable
#:     12    no visible difference from 6
#:
#: That set 6, and the reasoning was that the backdrop forced it: a
#: BlurFilter spreads the ALPHA channel as well as the colour, so the copy
#: unicum.Backdrop lays in the window is more transparent than the panels it
#: copied, and more of the hangar comes through than ever came through
#: before.
#:
#: SECOND READING, an hour after the grain came off every surface, at 6, 4,
#: 2.5 and 0.1. Six, 4 and 2.5 were called indistinguishable from one
#: another -- which the first reading had already shown without anyone
#: noticing, since everything from 3 upward is the flat part of this curve
#: and the entire usable range sits BELOW 2.5. At 0.1, with no scene blur
#: worth the name, the window was called better than any of them.
#:
#: So the stain the first reading measured was not the hangar coming
#: through. It was the hangar coming through a FACE THAT HAD TEXTURE. The
#: grain modulated the face's alpha pixel by pixel, every grain was its own
#: little aperture, and the scene recomposed itself through that screen as
#: matter rather than as light. Make the face uniform and the same scene at
#: the same strength reads as light. The radius was compensating for the
#: surface in FRONT of it, not for the backdrop behind it.
#:
#: And it is not a question of how much light the face passes, which is the
#: obvious objection: measured on the asset itself, the face's transmittance
#: was 0.550 before the grain came off and 0.550 after, to three decimals.
#: Only its DISTRIBUTION changed. 1.7% of the surface sat past 0.60 opacity
#: in strokes one to three pixels wide, and that trame is what the scene
#: recomposed through.
#:
#: Point one and not zero, so the field stays live and nearly off: the
#: mechanism remains wired and anyone who wants to try a value has a dial
#: rather than a dead branch. It is confined to the window's rectangle,
#: checked full screen -- the hangar outside the box is untouched, sharp to
#: the pixel at the boundary.
#:
#: Last, the intent, which governs this number more than any measurement
#: does and was never written down: the hangar is MEANT to read through the
#: glass. This is a translucent window over a live scene, not a cover over
#: one. A reading that scores "nothing of the scene identifiable" as the
#: goal is answering a different brief.
BLUR_RADIUS = 0.1

#: How long it takes to get there, so the glass fades in with the window
#: instead of snapping.
FADE_TIME = 0.3

#: The Flash pass, and the layer it works from. Ten, because the settings
#: window is registered at WindowLayer.TOP_WINDOW, read out of the running
#: client rather than assumed, and because of the ordering above: at
#: `__init__` time ten means everything ALREADY on that layer, which is the
#: ESC menu, and not this window.
#:
#: The client's own dialogs pass `layer - 1`. They can: they are built after
#: being attached, so they have to exclude themselves by layer. This one
#: excludes itself by being early.
#:
#: Not a free number either way. ElementBlurAdapter reads `numChildren` off
#: the container at this layer with no null check, so a layer nothing sits on
#: raises inside the client's own code.
OWN_LAYER = 10

#: How soft the Flash pass is, and NINE rather than the client's own default
#: of twenty, which is where the CSS's `backdrop-filter: blur(20px)` belongs
#: and what `_DEFAULT_UI_BLUR_RADIUS` is.
#:
#: Twenty is right for a backdrop-filter because a backdrop-filter only
#: touches what is behind ONE element. This filter is not confined: it covers
#: every container below the layer, which in the lobby is the whole
#: interface. At twenty the carousel, the left menu and the top bar are
#: smeared into mush, which is the thing this was asked not to do.
#:
#: The job it actually has to do is narrower: stop the ESC menu reading
#: through the glass. Watched on screen, opening the window at each value:
#:
#:     6    the lobby is nearly crisp, but Back to Game and Combat
#:          Intelligence are still legible through the settings text
#:     9    nothing behind the glass can be read, the lobby is softened
#:          rather than destroyed
#:     12   the same, with the lobby noticeably further gone
#:     20   the lobby is unreadable
#:
#: Nine is the smallest that does the job, and it is deliberately UNDER the
#: client's own range: its three explicit uiBlurRadius values are 35, 35 and
#: 50, on top of a default of 20. All three belong to dialogs that pass
#: `ownLayer = layer - 1` and mean to soften the whole screen behind
#: themselves. This one is not trying to do that.
#:
#: And it does not drift with the screen: a BlurFilter works in the stage's
#: own units, which are logical and already divided by the interface scale,
#: so the same nine covers the same letters on any resolution.
UI_RADIUS = 0
#: _DEFAULT_BLUR_ANIM_REPEAT_COUNT, how many frames the filter animates over.
UI_REPEAT = 10

#: AND THE ONE THAT DOES THE JOB THE OTHER TWO CANNOT: the radius of the real
#: backdrop, the copy of the interface that unicum.Backdrop takes, blurs and
#: puts inside the window. See as3/src/unicum/Backdrop.as for how, and why
#: neither of the client's own two blurs can be made to do it.
#:
#: 20 here IS the 20 of the client's CSS, and for once it is the right number
#: in the right unit. The lootbox stylesheet asks for `backdrop-filter:
#: blur(20px)` and this is the same thing in the same place: one element's
#: own backdrop, nothing else on the screen touched. The objection that
#: killed 20 for `uiBlurRadius` -- that a filter covering every container
#: below the layer smears the whole lobby -- does not apply to a copy clipped
#: to one window.
#:
#: A BlurFilter works in the stage's own units, which are already divided by
#: the interface scale, so this does not drift with the resolution the way
#: the scene rect does.
BACKDROP_RADIUS = 20

#: Whether to mask the sharp original out of the window's box.
#:
#: The step that actually answers the complaint -- the ammunition and the
#: equipment read through the glass -- and the only step here that reaches
#: into the client's own display list instead of adding to it. Masking a
#: layer container is not something the client does to itself; it masks
#: components. So it has a switch. Off, the blur is still there and the
#: sharp original reads faintly through the soft edges of the copy, which is
#: a known and much smaller fault than a lobby that has stopped taking
#: clicks.
BACKDROP_CUT = True

#: The frosting: `out = in * BACKDROP_GAIN + BACKDROP_LIFT`, applied to the
#: copy before it is blurred.
#:
#: WHY A BLUR ALONE IS NOT GLASS. A blur keeps the average brightness of what
#: is behind it and throws the peaks away. Measured on this window with a
#: screenshot either side, over the content area: luma 55.3 with the backdrop
#: against 55.4 without. Identical. And yet it reads duller, because every
#: highlight that gave the region its life has been spread out. The reflex is
#: to answer that by taking blur away; that puts the sharp lobby back and
#: solves nothing.
#:
#: What is missing is the SCATTERING. Real frosted glass does not only blur,
#: it compresses contrast and lifts the blacks, which is why a bright object
#: behind it becomes part of one even wash instead of a recognisable pale
#: blob. The blobs reported on 2026-12-04 as stains were exactly that: the
#: hangar's hexagonal loadout buttons, which read through SHARP before the
#: backdrop existed and which a blur alone turns into two pale smudges.
#:
#: Gain under one with a matching lift pivots the image about its middle:
#: darks rise, highlights come down, the average stays put and the region
#: reads lighter because its floor is higher.
BACKDROP_GAIN = 0.60
BACKDROP_LIFT = 55

#: How often to look at the window's box, and how many times. A second in
#: all, which covers the frames the client spends laying the window out and
#: the frames it spends re-centring it after a resolution change. Each look
#: is one external call into Flash and only while the window is open.
LOOK_AGAIN = 0.05
LOOKS = 20

#: How long after the Flash pass goes up a window has to turn up and claim
#: it. Generous: it only has to beat a view that is never coming.
ABANDON_AFTER = 5.0

#: A GUARD, and deliberately not sold as a fix for a demonstrated bug.
#:
#: getScaleByIndex has no upper bound: 2 ** (index - 1), or 2 ** (len - 2) for
#: the `auto` index, where len is how many steps the current screen offers. A
#: stored index left over from a bigger screen can therefore be far out of
#: range, and InterfaceScaleSetting.get does hand back the RAW uncorrected
#: index while a replay plays.
#:
#: But that raw index does not reach here. This reads
#: InterfaceScaleManager.get(), which is a cached value refreshed through
#: scaleChanged(), and a replay has no hangar space, so _hold has already
#: returned before any of this runs. The bound stays because it costs one
#: comparison and because a scale that cannot be true is a frosted patch
#: somewhere the window is not -- not because the path to it was found.
SCALE_LIMIT = 8.0


class WindowBlur(object):
    """One blur behind one open window, confined to that window's box."""

    def __init__(self, session):
        self._session = session
        self._blur = None
        self._rect = None
        self._view = None
        self._resetter = None
        #: Whether the Flash filter is ours to take down.
        self._veiled = False
        #: Bumped on every open and every reset, so a look still in flight
        #: from the previous one stops rather than fighting the new chain.
        self._generation = 0

    def install(self):
        # A client that does not have these two classes where this expects
        # them costs the blur and nothing else, which is the rule every other
        # surface of the mod already follows (unicum/minimap/names.py): an
        # ImportError let out of here takes down the whole restyle, and the
        # fake client of the checks has no settings window at all, so the
        # suite could not reach anything that runs after this line.
        try:
            from gui.Scaleform.daapi.view.common.settings.SettingsWindow import SettingsWindow
            # EXPERIMENT: close the ESC menu when it opens the settings, the
            # way the client's own manualClick already does, so the window has
            # the garage behind it instead of the menu's plates.
            from gui.Scaleform.daapi.view.lobby.LobbyMenu import LobbyMenu
        except ImportError:
            _logger.info('no settings window in this client, nothing is blurred behind it')
            return
        # __init__ for the Flash pass, which has to be on before the window
        # attaches; _populate for the box, which needs a view that exists.
        self._session.patch(SettingsWindow, '__init__', self._wrap_init)
        self._session.patch(LobbyMenu, 'settingsClick', self._wrap_settings_click)
        self._session.patch(SettingsWindow, '_populate', self._wrap_populate)
        self._session.patch(SettingsWindow, '_dispose', self._wrap_dispose)
        self._session.on_close(self._release)
        _logger.info('installed on the settings window, scene %s, flash %s at '
                     'layer %s', BLUR_RADIUS, UI_RADIUS, OWN_LAYER)
        # AND LIFT ANYTHING LEFT OVER, unconditionally, before anything else.
        # The Flash filter outlives the Python object that applied it. A
        # reload, a second install, or a view built and never disposed all
        # leave it up with no instance left that believes it owns it, and
        # `_veiled` only ever records what THIS object did. The symptom is a
        # lobby that stays softened with nothing left to sharpen it.
        #
        # unblurBackgroundViews is safe to call when nothing is blurred: the
        # AS3 guards it on its own helper being present.
        self._unveil(force=True)
        # Same for the backdrop, and it matters more here: a reload while the
        # window is open leaves its masks on the lobby's own layer
        # containers, and nothing but this call takes them off.
        self._drop_backdrop()

    def _wrap_settings_click(self, original):

        def settingsClick(menu, *args, **kwargs):
            result = original(menu, *args, **kwargs)
            try:
                menu.destroy()
                _logger.info('esc menu closed behind the settings window')
            except Exception:
                _logger.exception('could not close the esc menu')
            return result

        return settingsClick

    def _wrap_init(self, original):
        """Before the window is attached, which is the point. See the module."""

        def __init__(view, *args, **kwargs):
            result = original(view, *args, **kwargs)
            try:
                self._veil()
            except Exception:
                _logger.exception('could not soften what is behind the window')
            return result

        return __init__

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
            _logger.info('no hangar space, not blurring')
            return
        self._drop_scene()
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
            _logger.info('glass on %s, radius %s', box, BLUR_RADIUS)
        else:
            self._blur.changeRect(self._rect, box)
            _logger.debug('glass moved to %s', box)
        # And the half the engine cannot reach. Re-taken on every move of the
        # box, because the copy is a snapshot of one position: a window that
        # has been re-centred since would wear the backdrop of where it used
        # to be.
        self._raise_backdrop()

    # ------------------------------------------------------- the real backdrop

    def _raise_backdrop(self):
        """Copy the interface behind the window, blur the copy, put it in.

        The whole reason this file has an AS3 half. The engine's rect blurs
        the 3D scene and draws it UNDER the movie, so it never touches the
        lobby's own panels; the ammunition and the equipment read straight
        through a translucent window. unicum.Backdrop takes those panels'
        pixels, blurs them, and masks the sharp originals out of the window's
        box so they cannot show through the soft edges of the copy.
        """
        if not BACKDROP_RADIUS:
            return
        view = self._lobby_view()
        if view is None:
            return
        try:
            report = view.raiseBackdrop(int(BACKDROP_RADIUS), bool(BACKDROP_CUT),
                                        float(BACKDROP_GAIN), int(BACKDROP_LIFT))
        except Exception:
            _logger.exception('could not raise the backdrop')
            return
        _logger.info('backdrop: %s', report)

    def _drop_backdrop(self):
        view = self._lobby_view()
        if view is None:
            return
        try:
            report = view.dropBackdrop()
        except Exception:
            _logger.exception('could not drop the backdrop')
            return
        # INFO and not debug, deliberately. What can go wrong here is a layer
        # left masked, which is a hole in the interface, and the only record
        # that it was put back is this line.
        _logger.info('backdrop: %s', report)

    @staticmethod
    def _lobby_view():
        """The mod's own lobby view, if it is there and new enough.

        ASKED, not assumed. The two halves of this mod do not arrive
        together: Python reloads the moment a file is saved, the view only at
        the next client start. A Python half that made the window translucent
        while the running view was too old to put anything behind it would
        hand over a window with the lobby reading clean through it, which is
        exactly the complaint this is here to fix. A view that cannot answer
        raises, and raising means no.
        """
        from unicum.core.views import lobby_view
        view = lobby_view()
        if view is None:
            _logger.debug('no lobby view, no backdrop')
            return None
        try:
            if not view.takesBackdrop():
                return None
        except Exception:
            _logger.info('the loaded lobby view is too old to draw a backdrop')
            return None
        return view

    # -------------------------------------------------------- the Flash pass

    @staticmethod
    def _app():
        """The lobby's Scaleform application, or None outside the lobby."""
        from helpers import dependency
        from skeletons.gui.app_loader import IAppLoader
        from gui.app_loader.settings import APP_NAME_SPACE
        return dependency.instance(IAppLoader).getApp(APP_NAME_SPACE.SF_LOBBY)

    def _veil(self):
        """Soften the Scaleform views already under this window.

        Done by hand rather than through a CachedBlur, and the module docstring
        says why at length: this has to run before the window attaches, it has
        no rect to wait for, and registering a blur with the manager would
        switch off whatever was blurring underneath.
        """
        if not self._hangar():
            return
        app = self._app()
        if app is None:
            _logger.debug('no lobby app, not softening')
            return
        if not UI_RADIUS:
            # Off. Only the window's own box is softened, by the scene pass,
            # and nothing else on the screen changes at all.
            return
        self._unveil()
        app.blurBackgroundViews(OWN_LAYER, UI_REPEAT, UI_RADIUS)
        self._veiled = True
        # AND A DEAD MAN'S HANDLE. This runs at __init__; _populate is what
        # sets self._view, and a view that fails to load reaches neither
        # _populate nor _dispose. Without this the filter stays up until the
        # next open, with the whole lobby softened behind a window that never
        # appeared.
        self._session.callback(ABANDON_AFTER, self._abandoned)
        _logger.debug('flash blur on, layer %s, radius %s', OWN_LAYER, UI_RADIUS)

    def _abandoned(self):
        """Veiled, but no window ever arrived. Put the interface back."""
        if self._veiled and self._view is None:
            _logger.warning('the settings window never populated, lifting the '
                            'blur it was given')
            self._unveil(force=True)

    def _unveil(self, force=False):
        if not (self._veiled or force):
            return
        self._veiled = False
        app = self._app()
        if app is not None:
            app.unblurBackgroundViews()

    # ------------------------------------------------------------- teardown

    def _drop_scene(self):
        """Let go of the scene blur alone, leaving the Flash pass as it is."""
        # The backdrop first, while the view it hangs in is still there. It
        # lives inside the window and would go with it, but its masks do not:
        # those are on the lobby's own layer containers, and a layer left
        # masked is a hole in the interface that nothing else will close.
        self._drop_backdrop()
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

    def _release(self, _view=None):
        self._drop_scene()
        # force, for the same reason install() does: the flag only records
        # what THIS object did, and the filter is global.
        self._unveil(force=True)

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
