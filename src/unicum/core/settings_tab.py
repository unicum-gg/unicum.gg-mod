"""The unicum.gg tab of the game's own settings window, in the garage and in battle.

The tab is drawn by the mod's AS3 views (as3/src/unicum/SettingsTab.as, added
to the window by SettingsTabs.as), with the game's own controls, in one
sub-tab per installed mod: unicum.gg for the core, then Statistics, Twitch,
Reload and Minimap if their archives are there. It holds the very settings
of the modsSettingsApi page (settings_window/page.py), the same variables
with the same choices, and both write settings.json, so either shows what
the other changed.

The views are handed the page as text (settings_window.native.native_page) in their
`settingsTab` property, again whenever the settings or the Twitch link change.
What the player changes waits in the tab until Apply or OK, as the window's
own settings do, then comes back in `settingsTabOut` (settings_window.codec.read_native),
taken on the next tick and applied as the modsSettingsApi page's are; Cancel or
the window's cross drop it. The buttons act at once: Connect, and the ones
that only open a page.
"""
import logging
import time

from unicum.core import views
from unicum.core.settings import Settings, validate
from unicum.core.settings.validating import _merge
from unicum.core.settings_window import codec, native, window

_logger = logging.getLogger('unicum.core.settings_tab')

_TICK_SECONDS = 0.5

# How often the page is described again regardless, for the handful of things
# it reads that nothing hooks: see `_cached_page`.
_PAGE_SECONDS = 2.0


class SettingsTab(object):

    def __init__(self, session, settings, link=None):
        self._session = session
        self._settings = settings
        self._link = link
        self._published = {}  # view name -> page it was last handed
        # Window values changed but not yet applied, so the preview can show
        # them. Never saved: `_take` keeps them apart from what it applies.
        self._peek = {}
        self._failed = set()  # views whose properties could not be reached, logged once
        # The page as last described, and when. See `_cached_page`.
        self._page_cache = None
        self._page_at = 0.0
        # The per-section data the cached page was drawn from. A reply names a
        # choice by its position in that section's list, so it has to be read
        # against the same one: see `_take`.
        self._page_section_data = None
        # Bumped by `repaint` to force the AS3 side to redraw a page it would
        # otherwise take for identical. It rides at the head of the page text
        # as a line the tab's parser skips; see `_page`.
        self._rev = 0

    def install(self):
        self._session.repeat(_TICK_SECONDS, self._tick)
        self._settings.on_change(self._page_stale)
        _logger.info('installed')

    def _page_stale(self):
        """Describe the page again on the next tick."""
        self._page_cache = None

    def _cached_page(self):
        """The page, described again only when it can have changed.

        `_tick` runs twice a second for the whole session, battle included,
        and described the whole tab every time to find out whether anything
        had changed -- every control of every sub-tab, rebuilt to be compared
        with the identical text published half a second earlier. Measured at
        2.2 ms a pass, 4 ms of every second in battle, with the first pass of
        a battle at 89 ms.

        Two things make a fresh description necessary, and both are watched:
        a setting moved (`_page_stale`, through `on_change`) and the tab
        itself sending something back (`_take`). Everything else the page
        reads -- the Twitch channel, the link's state, what is installed,
        the rooms -- changes rarely and is not worth a hook, so a pass is
        made anyway every `_PAGE_SECONDS` to pick those up.
        """
        now = time.time()
        if self._page_cache is None or now - self._page_at >= _PAGE_SECONDS:
            self._page_cache = self._page()
            self._page_at = now
        return self._page_cache

    def _section_data(self):
        """Each registered section's per-render data, keyed by mod.

        Only the one dynamic section (skirmish) has any; `codec.render_data`
        builds it from the store. It is where the detachment order names that
        used to be `_room_orders`/`_room_choices` went, so that one list is
        still named the same here and in the room (core/room_orders.py).
        """
        return codec.render_data(self._settings)

    def _previewing_store(self):
        """The store the page is drawn from: the real one, or a shadow of it.

        A shadow while something is pending (`_peek`). It is a Settings with
        another values dict and the same sections and nothing else -- no file,
        no session, no listeners -- so the ratings preview, which rides in the
        Statistics section's render data, redraws the pending choice before it
        is applied. Never saved, never notifies: the moment Apply or Cancel
        settles it, `_peek` empties and this returns the real store again.

        The preview used to draw from a (badges, textures, settings) tuple the
        tab held; the badges are the section's own now, so the shadow carries
        only the values, and `codec.render_data` draws the preview from it.
        """
        if not self._peek:
            return self._settings
        try:
            merged = self._settings.values()
            _merge(merged, codec.from_window(self._peek, sections=self._settings.sections(),
                                             section_data=self._section_data()))
            shadow = Settings.__new__(Settings)
            shadow._values = validate(merged, self._settings.sections())
            # The same sections as the real store, so `render_data` asks each
            # of them for its data (the preview among it) off the shadow.
            shadow._sections = list(self._settings.sections())
            return shadow
        except Exception:
            _logger.exception('could not preview the pending settings')
            return self._settings

    def _installed(self):
        """The mods that are up. Asked of the package root, late and in a
        try: the tab is core, so it must draw even if that answer is missing."""
        try:
            from unicum import installed
            return installed()
        except Exception:
            _logger.exception('could not read which mods are installed')
            return None

    def _page(self):
        # Drawn from the previewing store, so a pending choice redraws the
        # ratings preview that rides in the Statistics section's render data.
        # The control positions stay the SAVED values (the first argument): the
        # tab's AS3 holds the player's pending selection itself, so republishing
        # with the saved index does not reset a dropdown mid-drag, and Cancel
        # returns it to what is on disk.
        self._page_section_data = codec.render_data(self._previewing_store())
        link = self._link
        linked = bool(link is not None and link.secret)
        card_shown = not (link is not None and link.card_hidden)
        page = native.native_page(
            self._settings.values(), card_shown,
            supporter=bool(link is not None and link.supporter),
            loadouts_hidden=bool(link is not None and link.loadouts_hidden),
            battles_hidden=link.battles_hidden if linked else None,
            uploads=self._settings.uploads() if linked else None,
            installed=self._installed(),
            sections=self._settings.sections(), section_data=self._page_section_data)
        # A revision line at the head, which the tab's AS3 parser skips: it
        # sits before the first `tab`, so `SettingsTabView.build` files it
        # under no sub-tab. Its one job is to make the text DIFFER after a
        # refused change. `SettingsTab.page` (AS3) ignores a text equal to the
        # last it was handed -- right for the twice-a-second tick, wrong for
        # the one case `repaint` exists for: a box the player ticked and the
        # site refused, where nothing moved, so the page would read identical
        # and the tick would stay on screen. `repaint` bumps `_rev`, the text
        # differs, the view rebuilds, and the box is drawn back at its truth.
        return u'rev\t%d\n%s' % (self._rev, page)

    def _tick(self):
        showing = (('lobby', views.lobby_view()), ('battle', views.battle_view()))
        # Replies first, and only then the page. A reply names a choice by
        # its position in the list the page was drawn from, so describing the
        # page again before reading them would replace that list under a
        # reply already waiting: a click on the entry the player saw would
        # then save whatever has since moved into its place.
        for name, flash in showing:
            if flash is None:
                continue
            try:
                self._take(flash)
            except Exception:
                self._blame(name)
        try:
            page = self._cached_page()
        except Exception:
            _logger.exception('could not describe the settings tab')
            return
        for name, flash in showing:
            if flash is None:
                self._published.pop(name, None)
                continue
            try:
                if self._published.get(name) != page:
                    flash.settingsTab = page
                    self._published[name] = page
            except Exception:
                self._blame(name)

    def _blame(self, name):
        """A view of an older build, without the tab's properties. Once each."""
        if name not in self._failed:
            self._failed.add(name)
            _logger.exception('no settings tab in the %s view', name)

    def _take(self, flash):
        # A call, not a property: the view's proxy reads a property once and
        # answers with that value ever after, so the tab's messages would
        # never arrive. The call hands them over and leaves none behind.
        try:
            text = flash.takeSettingsTabOut()
        except Exception:
            # A view of an older build: its property answers once per load.
            text = flash.settingsTabOut
        if not text:
            return
        # The tab said something, so what it shows can have moved.
        self._page_cache = None
        # A line for the log from the tab's AS3, which cannot write to it.
        for line in text.split(u'\n'):
            if line.startswith(u'log\tl\t'):
                _logger.info('tab: %s', line[len(u'log\tl\t'):])
        peeked = codec.read_peek(text)
        if peeked or u'peek\t\t\t' in text:
            # A settling line answers {}, which is the whole point of it.
            self._peek = dict(self._peek, **peeked) if peeked else {}
        raw, buttons = codec.read_native(text)
        if raw:
            # Applied for real, so nothing is pending any more: the tab says
            # so too, but the order the two lines arrive in is not worth
            # relying on.
            self._peek = {}
            # The list the page was drawn from, not today's. A reply names
            # a choice by its position, and that list can lose an entry with
            # no setting moving: stopping the statistics mod takes "By score"
            # out of the detachment order. Read against a shorter list, a
            # click on the entry the player actually saw saves the one that
            # moved up into its place.
            codec.apply_window(raw, self._settings, self._link,
                               self._page_section_data
                               if self._page_section_data is not None
                               else self._section_data())
        # Each button once, however many times the message names it. Connect
        # and the rest are routed by handle_button, section buttons included;
        # the link rides along for the developer-only Unlink button.
        for var in dict.fromkeys(buttons):
            window.handle_button(var, self._settings, 'settings-tab', self._link)


#: The tab in this load, for `repaint`. A list for the reason every other
#: shared handle in this mod is one: a hot reload empties a dead module's
#: globals, so a name bound at import time points at the old load for good.
_LIVE = []


def repaint():
    """Make the next tick hand the page over even if it has not changed.

    The tick only pushes a page that DIFFERS from the last one it pushed,
    which is right nearly always and wrong in exactly one case: a switch the
    player moved and the site refused. Nothing changed, so nothing is
    pushed, and the box stays ticked while the site says otherwise.

    Two layers dedupe an identical page -- this module's `_published`, and
    `SettingsTab.page` on the AS3 side -- and clearing the first is not
    enough, because the page the site holds is the one it always held, so
    the text is byte-for-byte what AS3 last saw and it rebuilds nothing. So
    the revision is bumped too: the page text then differs by that line
    alone, AS3 stops taking it for identical, the view rebuilds, and the box
    is drawn back at its truth. The cache is dropped so the next tick draws
    the page with the new revision in it.
    """
    for tab in _LIVE:
        try:
            tab._rev += 1
            tab._page_cache = None
            tab._published.clear()
        except Exception:
            _logger.exception('the settings tab would not be redrawn')


def install(session, settings, link=None):
    tab = SettingsTab(session, settings, link)
    tab.install()
    del _LIVE[:]
    _LIVE.append(tab)
    session.on_close(lambda: _LIVE.remove(tab) if tab in _LIVE else None)
    return tab
