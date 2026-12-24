"""The window itself: registering it, drawing it, and reading it back.

The only part here that touches the client. Everything the page says is in
`labels`, everything it looks like is in `page`, and everything it means is
in `codec`.
"""
from __future__ import absolute_import

import json
import logging

from unicum.core.settings_window.codec import apply_window, read_native, to_window
from unicum.core.settings_window.labels import (_GARAGE_SURFACES, linked_notice, CONNECT_VAR,
                                           DISCORD_URL, DISCORD_VAR, LINKAGE,
                                           LINKS, RESET_VAR, SOURCE_URL,
                                           SOURCE_VAR, SUPPORT_VAR)
from unicum.core.settings_window.native import native_page
from unicum.core.settings_window.page import (channel_label,
                                         preview_lines, surface_preview_lines,
                                         template)

_logger = logging.getLogger('unicum.core.settings_window.window')

#: One entry per mod, as (mod key, linkage, the name its line shows).
#:
#: The linkage is the mod id its archive carries (tools/mods.py), so the
#: window's own store keys a mod's page to the archive that brought it.
#: The names share a prefix on purpose: the sidebar sorts by name, so they sit
#: together instead of scattering through the other authors' mods.
PRODUCT_ENTRIES = (
    ('core', LINKAGE, u'unicum.gg [Main]'),
    ('statistics', LINKAGE + '.statistics', u'unicum.gg [Statistics]'),
    ('twitch', LINKAGE + '.twitch', u'unicum.gg [Twitch]'),
    ('reload', LINKAGE + '.reload', u'unicum.gg [Reload]'),
    ('skirmish', LINKAGE + '.skirmish', u'unicum.gg [Skirmish]'),
    ('minimap', LINKAGE + '.minimap', u'unicum.gg [Minimap]'),
    ('accounts', LINKAGE + '.accounts', u'unicum.gg [Accounts]'),
)
LINKAGES = frozenset(linkage for _key, linkage, _title in PRODUCT_ENTRIES)

def reset_defaults(settings):
    """Every setting back to its default, and a system message saying so."""
    from unicum.core.settings import DEFAULTS
    reset = json.loads(json.dumps(DEFAULTS))
    for section in settings.sections():
        reset.update(json.loads(json.dumps(section.defaults())))
    settings.update(reset)
    _logger.info('the settings were put back to their defaults')
    try:
        from gui import SystemMessages
        from gui.shared.notifications import NotificationPriorityLevel
        SystemMessages.pushMessage(u'unicum.gg: the settings are back to their defaults.',
                                   type=SystemMessages.SM_TYPE.Information,
                                   priority=NotificationPriorityLevel.MEDIUM)
    except Exception:
        _logger.debug('could not say that the settings were reset', exc_info=True)

def handle_button(var, settings, content):
    """What a button of either page does, apart from Twitch's Connect."""
    if var == RESET_VAR:
        reset_defaults(settings)
        return True
    return open_link(var, content)

def link_url(var, content):
    """Where a link button goes, or None for a variable that is not one."""
    from unicum.core import tank_button
    if var == SUPPORT_VAR:
        return tank_button.support_url(content)
    return {DISCORD_VAR: DISCORD_URL, SOURCE_VAR: SOURCE_URL}.get(var)

def open_link(var, content):
    """A link button's page in the player's browser; True if it was one."""
    url = link_url(var, content)
    if url is None:
        return False
    from unicum.core import tank_button
    tank_button.open_url(url)
    return True


class SettingsWindow(object):


    def __init__(self, session, settings, link=None):
        self._session = session
        self._settings = settings
        self._link = link
        self._chat = None
        # (channel followed, Twitch chat writable, game linked, account name,
        # card shown, supports the site, loadouts hidden, battles hidden, the
        # three send answers of the account signed in, the drawn battle rows,
        # the drawn garage row) as the page shows them. It has to match what `_register` unpacks and
        # what `_check_state` builds: `install` registers off this one, before
        # the link has answered anything. A field added to two of the three
        # and not to the seed took the whole mod down at every start.
        self._state = (u'', False, False, None, True, False, False, None, None, (), (), None)
        #: The linkages last registered, so the log says it once per change.
        self._shown = []
        #: How many templates are registered, so exactly that many event
        #: handlers come off again. setModTemplate adds both of its handlers
        #: on every call and the API never removes them, so five entries put
        #: five of each on, where `-=` takes one off at a time.
        self._registered = 0
        self._alive = True
        self._api = None
        # (badges, flag textures, settings) once the mod has built them.
        self._drawing = None

    def install(self):
        try:
            from gui.modsSettingsApi import g_modsSettingsApi
        except ImportError:
            _logger.info('modsSettingsApi not installed, settings.json only')
            return
        self._api = g_modsSettingsApi
        self._register()
        # The window's own refresh, and it has to be the window's: it used to
        # be armed inside follow_twitch, which only the Twitch mod calls.
        # A player without that archive got no poll at all, so the entries of
        # the mods installed after the core never appeared.
        self._session.repeat(2.0, self._check_state)
        self._session.on_close(self._remove)
        self._settings.on_change(self._on_settings)

    def follow_badges(self, badges, textures):
        """Hand over what the preview draws with, once the mod has built it.

        Separate from the constructor because the window is installed before
        the badges exist: it is one of the first things up, so that a client
        that fails later still has somewhere to turn the mod off.

        Guarded like `follow_twitch`: without modsSettingsApi there is no
        page to put a preview on, and `_check_state` would reach for an API
        that was never found.
        """
        self._drawing = (badges, textures, self._settings)
        if self._api is not None:
            self._check_state()

    def follow_twitch(self, chat):
        """Show the channel `chat` follows, and the account link, as they change."""
        self._chat = chat
        if self._api is not None:
            self._check_state()

    def _check_state(self):
        link = self._link
        linked = bool(link is not None and link.secret)
        state = (self._chat.channel if self._chat is not None else u'',
                 linked and link.twitch == 'ready', linked, link.name if linked else None,
                 self._card_shown(), self._supporter(), self._hidden(),
                 self._battles_hidden(), self._uploads(),
                 tuple(preview_lines(self._drawing)),
                 tuple(tuple(surface_preview_lines(self._drawing, surface))
                       for surface in _GARAGE_SURFACES),
                 # The mods the player has. They install AFTER the core, so
                 # the first registration is the core's alone and this is what
                 # brings the others in, one poll later.
                 self._installed_key())
        if state == self._state:
            return
        self._state = state
        # A new template replaces the page; its callbacks are added again, so
        # the ones already on the API's events come off first.
        self._unregister()
        self._register()

    def _card_shown(self):
        return not (self._link is not None and self._link.card_hidden)

    def _supporter(self):
        return bool(self._link is not None and self._link.supporter)

    def _hidden(self):
        return bool(self._link is not None and self._link.loadouts_hidden)

    def _battles_hidden(self):
        """None when no account is linked, the one case the box is left out."""
        if self._link is None or not self._link.secret:
            return None
        return bool(self._link.battles_hidden)

    def _uploads(self):
        """The signed-in account's three send answers, or None for no account.

        None leaves the rows out, which is the honest page for a client that
        sends none of the three anyway: every upload rides on the link, and
        an unlinked client has nothing to stop.
        """
        if self._link is None or not self._link.secret:
            return None
        return self._settings.uploads()

    def _installed(self):
        """Which mods are up, or None when the package root cannot say.

        Asked late and in a try for the reason settings_tab asks the same way:
        this window belongs to the core, and the core must draw even when that
        answer is missing. None means "show everything", which is what the page
        did before any of this.
        """
        try:
            from unicum import installed
            return installed()
        except Exception:
            _logger.exception('could not read which mods are installed')
            return None

    def _installed_key(self):
        """The installed mods as something a state tuple can compare."""
        installed = self._installed()
        return None if installed is None else tuple(sorted(installed))

    def _entries(self):
        """(linkage, title, mod) for each mod that has settings to show.

        The window lists a line per registered mod in its own sidebar, so a
        player who installed two archives sees two lines rather than one page
        holding the settings of three they do not have. A mod with nothing
        to configure registers nothing: an entry that opens on an empty page
        is worse than no entry.
        """
        installed = self._installed()
        legacy = [(linkage, title, key) for key, linkage, title in PRODUCT_ENTRIES
                  if installed is None or key in installed]
        extra = [(s.LINKAGE, s.TITLE, s.KEY) for s in self._settings.sections()
                 if installed is None or s.KEY in installed]
        return legacy + extra

    def _room_choices(self):
        """The keys behind `_room_orders`. See settings_tab.py."""
        try:
            from unicum.core import room_orders
            return room_orders.opening_choices(room_orders.rating_label(self._settings))
        except Exception:
            _logger.exception('could not read the detachment order keys')
            return None

    def _room_orders(self):
        """The detachment orders as the ROOM names them. See settings_tab.py."""
        try:
            from unicum.core import room_orders
            return room_orders.opening_labels(room_orders.rating_label(self._settings))
        except Exception:
            _logger.exception('could not read the detachment order names')
            return None

    def _register(self):
        (channel, writable, linked, name, card_shown, supporter, hidden,
         battles_hidden, uploads, _drawn, _garage_drawn, _products) = self._state
        values = self._settings.values()
        orders = self._room_orders()
        keys = self._room_choices()
        pushed = to_window(values, card_shown, hidden, battles_hidden, keys, uploads=uploads,
                           sections=self._settings.sections())
        shown = []
        for linkage, title, key in self._entries():
            page = template(values, channel, writable, card_shown, supporter, hidden,
                            battles_hidden, drawing=self._drawing, installed={key}, title=title,
                            room_orders=orders, room_choices=keys, uploads=uploads,
                            sections=self._settings.sections())
            if not (page['column1'] or page['column2']):
                continue
            self._api.setModTemplate(linkage, page, self._on_window, self._on_button)
            self._registered += 1
            # The API keeps its own copy of every value and sends it back as
            # the player's choice. For the card that copy can be stale (the
            # card's cross changes the truth without going through the
            # window), and an old "shown" coming back would undo the cross: so
            # it is set to the truth first. Every entry is given the whole
            # set; the API reads from it the variables its own page declares.
            self._api.updateModSettings(linkage, pushed)
            shown.append(linkage)
        # Said here rather than in install(), which runs while only the core is
        # up and could therefore only ever name the core, whether or not the
        # mods later arrived. They install after it and this is what
        # registers for them, so this is the only place that knows what the
        # window actually offers.
        if shown != self._shown:
            self._shown = shown
            _logger.info('modsSettingsApi entries: %s', ', '.join(shown))

    def _on_window(self, linkage, raw):
        if not self._alive or linkage not in LINKAGES or not isinstance(raw, dict):
            return
        apply_window(raw, self._settings, self._link, self._room_choices())

    def _on_button(self, linkage, var_name, value=None):
        if not self._alive or linkage not in LINKAGES:
            return
        if handle_button(var_name, self._settings, 'mods-list'):
            return
        if self._link is not None and var_name == CONNECT_VAR:
            self._link.connect(linked_notice)

    def _on_settings(self):
        """Keep the window in step with a hand edit of settings.json."""
        # The API answers with onSettingsChanged, which lands in _on_window
        # and is read back as the player's choice, so every site-owned box
        # goes out at its truth. Left to their defaults, the two hiding boxes
        # went out unticked and that answer read as a player asking for what
        # they had hidden to be shown again.
        pushed = to_window(self._settings.values(), self._card_shown(),
                           self._hidden(), self._battles_hidden(), self._room_choices(),
                           uploads=self._uploads(), sections=self._settings.sections())
        for linkage, _title, _key in self._entries():
            self._api.updateModSettings(linkage, pushed)

    def _remove(self):
        self._alive = False
        self._unregister()

    def _unregister(self):
        instance = getattr(self._api, '_ModsSettingsApi__instance', None)
        for name, handler in (('onSettingsChanged', self._on_window), ('onButtonClicked', self._on_button)):
            event = getattr(instance, name, None)
            for _ in range(self._registered):
                try:
                    event -= handler
                except Exception:
                    _logger.debug('could not unregister %s', name, exc_info=True)
                    break
        self._registered = 0
