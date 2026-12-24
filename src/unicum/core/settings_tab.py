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
from unicum.core.settings_window import codec, labels, native, window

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
        self._chat = None
        self._published = {}  # view name -> page it was last handed
        self._drawing = None  # (badges, flag textures, settings), once built
        # Window values changed but not yet applied, so the preview can show
        # them. Never saved: `_take` keeps them apart from what it applies.
        self._peek = {}
        self._failed = set()  # views whose properties could not be reached, logged once
        # The page as last described, and when. See `_cached_page`.
        self._page_cache = None
        self._page_at = 0.0
        # The room choices the cached page was drawn from. A reply names a
        # choice by its position in that list, so it has to be read against
        # the same one: see `_take`.
        self._page_choices = None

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

    def follow_badges(self, badges, textures):
        """Hand over what the preview draws with. See the API window's own.

        Nothing else to do: the tab republishes whenever the page text
        changes, and a preview that appears makes it change.
        """
        self._drawing = (badges, textures, self._settings)

    def follow_twitch(self, chat):
        """Show the channel `chat` follows on the Twitch sub-tab."""
        self._chat = chat

    def _room_choices(self):
        """The keys behind `_room_orders`, which the window answers by index."""
        try:
            from unicum.core import room_orders
            return room_orders.opening_choices(room_orders.rating_label(self._settings))
        except Exception:
            _logger.exception('could not read the detachment order keys')
            return None

    def _room_orders(self):
        """The detachment orders as the ROOM names them, for the pin dropdown.

        Asked for here rather than left to the window, so that one list is
        not called two different things in two places: the room builds these
        from the client's own strings and the rating the player chose, and
        this is the same call (`core/room_orders.py`).

        None on a client that cannot answer, which leaves the window its own
        English fallback rather than no dropdown at all.
        """
        try:
            from unicum.core import room_orders
            return room_orders.opening_labels(room_orders.rating_label(self._settings))
        except Exception:
            _logger.exception('could not read the detachment order names')
            return None

    def _previewing(self):
        """What the preview draws with: the store, or a shadow of it.

        A shadow while something is pending. It is a Settings with another
        values dict and nothing else -- no file, no session, no listeners --
        because every question the preview asks is answered out of that
        dict. It is never saved and never notifies: the moment Apply or
        Cancel settles the choice, `_peek` empties and this goes away.
        """
        if not self._peek or not self._drawing:
            return self._drawing
        try:
            merged = self._settings.values()
            _merge(merged, codec.from_window(self._peek, self._room_choices(),
                                             self._settings.sections()))
            shadow = Settings.__new__(Settings)
            shadow._values = validate(merged, self._settings.sections())
            badges, textures, _ = self._drawing
            return (badges, textures, shadow)
        except Exception:
            _logger.exception('could not preview the pending settings')
            return self._drawing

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
        self._page_choices = self._room_choices()
        link = self._link
        linked = bool(link is not None and link.secret)
        channel = self._chat.channel if self._chat is not None else u''
        card_shown = not (link is not None and link.card_hidden)
        return native.native_page(
            self._settings.values(), channel, linked and link.twitch == 'ready', card_shown,
            supporter=bool(link is not None and link.supporter),
            loadouts_hidden=bool(link is not None and link.loadouts_hidden),
            battles_hidden=link.battles_hidden if linked else None,
            uploads=self._settings.uploads() if linked else None,
            drawing=self._previewing(), installed=self._installed(),
            room_orders=self._room_orders(), room_choices=self._page_choices,
            sections=self._settings.sections())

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
                               self._page_choices
                               if self._page_choices is not None
                               else self._room_choices())
        # Each button once, however many times the message names it.
        for var in dict.fromkeys(buttons):
            window.handle_button(var, self._settings, 'settings-tab')
        if labels.CONNECT_VAR in buttons and self._link is not None:
            self._link.connect(labels.linked_notice)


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
    """
    for tab in _LIVE:
        try:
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
