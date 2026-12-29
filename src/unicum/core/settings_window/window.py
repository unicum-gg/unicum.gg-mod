"""The window itself: registering it, drawing it, and reading it back.

The only part here that touches the client. Everything the page says is in
`labels`, everything it looks like is in `page`, and everything it means is
in `codec`.
"""
from __future__ import absolute_import

import json
import logging

from unicum.core.settings_window.codec import apply_window, render_data, to_window
from unicum.core.settings_window.labels import (DISCORD_URL, DISCORD_VAR, LINKAGE,
                                           RESET_VAR, SOURCE_URL,
                                           SOURCE_VAR, UNLINK_VAR)
from unicum.core.settings_window.page import template

_logger = logging.getLogger('unicum.core.settings_window.window')

#: One entry per mod drawn the legacy way, as (mod key, linkage, the name its
#: line shows). The core is the last one: Statistics was here until it became a
#: section like the others, registered with the store and listed by `_entries`
#: through `settings.sections()`, so the window holds no static entry for it.
#:
#: The linkage is the mod id its archive carries (tools/mods.py), so the
#: window's own store keys a mod's page to the archive that brought it.
#: The names share a prefix on purpose: the sidebar sorts by name, so they sit
#: together instead of scattering through the other authors' mods.
PRODUCT_ENTRIES = (
    ('core', LINKAGE, u'unicum.gg [Main]'),
)

def _is_ours(linkage):
    """Whether a linkage names one of the mod's pages: the core's, a legacy
    PRODUCT_ENTRIES one, or a registered section's. All share the `gg.unicum`
    prefix, so a section's own linkage is accepted without the window holding a
    static list the sections are not in -- which is what silently dropped every
    section's own settings when the API sent them back under their own page."""
    return linkage == LINKAGE or linkage.startswith(LINKAGE + '.')

def reset_defaults(settings):
    """Every setting back to its default, and a system message saying so."""
    from unicum.core.settings import DEFAULTS
    from unicum.core.settings.validating import _merge
    reset = json.loads(json.dumps(DEFAULTS))
    # Deep-merged, not a shallow update: two sections share the `altOnly` dict
    # (the minimap's one key beside the ratings' seven), and a plain `update`
    # would let whichever section is applied last replace the whole dict with
    # its single key -- leaving the others at their current value, not their
    # default, while Reset reports success.
    for section in settings.sections():
        _merge(reset, json.loads(json.dumps(section.defaults())))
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

def handle_button(var, settings, content, link=None):
    """What a button of either page does: the core's own, then a section's.

    A mod's section declares the vars it acts on rather than stores (`buttons`)
    and does the action (`on_button`): the Twitch Connect is the one such
    button, and this is why neither window names it any more.

    `link` is the account link, passed so the developer-only Unlink button can
    act on it. Both renderers draw that button only in a dev checkout
    (page.py / native.py gate it on `config.is_dev()`), so a released client
    never sends `UNLINK_VAR` and a None link here is simply nothing to unlink.
    """
    if var == RESET_VAR:
        reset_defaults(settings)
        return True
    if var == UNLINK_VAR:
        if link is not None:
            link.unlink()
        return True
    for section in settings.sections():
        if var in getattr(section, 'buttons', lambda: ())():
            section.on_button(var)
            return True
    return open_link(var, content)

def link_url(var, content):
    """Where a link button goes, or None for a variable that is not one.

    `content` is still taken because a button click reports which window
    asked, and both renderers pass it the same way for every link; the two
    links left have one address each and do not vary by it.
    """
    return {DISCORD_VAR: DISCORD_URL, SOURCE_VAR: SOURCE_URL}.get(var)

def open_link(var, content):
    """A link button's page in the player's browser; True if it was one."""
    url = link_url(var, content)
    if url is None:
        return False
    from unicum.core import tank_button
    tank_button.open_url(url)
    return True


#: The windows in this load, for `repaint`. A list for the reason
#: settings_tab keeps one: a hot reload empties a dead module's globals, so a
#: name bound at import time would point at the old load for good.
_LIVE = []


def repaint():
    """Push the site-held values back after a change the site refused.

    The modsSettingsApi window keeps its own copy of every value and draws
    the box from it, so a box the player ticked that the site then refused
    stays ticked until the truth is pushed again. `_check_state` does not
    catch it: nothing the window watches has moved, because the site holds
    the box where it already held it. So the values go out again here, the
    way a hand edit of settings.json sends them (`_on_settings`), and the
    box is drawn back at its truth. The settings_tab has its own `repaint`
    for the game's own tab, which draws from text and dedupes differently;
    `codec.apply_window` calls both.
    """
    for window in _LIVE:
        try:
            window._on_settings()
        except Exception:
            _logger.exception('the settings window would not be redrawn')


class SettingsWindow(object):


    def __init__(self, session, settings, link=None):
        self._session = session
        self._settings = settings
        self._link = link
        # (card shown, supports the site, loadouts hidden, battles hidden, the
        # three send answers of the account signed in, the mods installed, and
        # each section's live render data) as the page shows them. It has to
        # match what `_register` unpacks and what `_check_state` builds:
        # `install` registers off this one, before the link has answered
        # anything. A field added to the readers and not to the seed took the
        # whole mod down at every start. The Twitch channel, the link state and
        # the ratings preview used to have fields of their own here; they are
        # the sections' now and ride in the last field with the rest of the
        # sections' render data, so a change to any of it re-registers.
        self._state = (True, False, False, None, None, None, {})
        #: The linkages last registered, so the log says it once per change.
        self._shown = []
        #: How many templates are registered, so exactly that many event
        #: handlers come off again. setModTemplate adds both of its handlers
        #: on every call and the API never removes them, so five entries put
        #: five of each on, where `-=` takes one off at a time.
        self._registered = 0
        self._alive = True
        self._api = None

    def install(self):
        try:
            from gui.modsSettingsApi import g_modsSettingsApi
        except ImportError:
            _logger.info('modsSettingsApi not installed, settings.json only')
            return
        self._api = g_modsSettingsApi
        self._register()
        # The window's own refresh: a mod registers its section after the core
        # is up, and the Twitch channel, the link state and the ratings preview
        # change on their own, so the window polls and re-registers when
        # anything it draws has moved. The preview rides in each section's
        # render data (`_section_data`), so a metric change re-registers here.
        self._session.repeat(2.0, self._check_state)
        self._session.on_close(self._remove)
        self._settings.on_change(self._on_settings)
        del _LIVE[:]
        _LIVE.append(self)
        self._session.on_close(lambda: _LIVE.remove(self) if self in _LIVE else None)

    def _check_state(self):
        state = (self._card_shown(), self._supporter(), self._hidden(),
                 self._battles_hidden(), self._uploads(),
                 # The mods the player has. They install AFTER the core, so
                 # the first registration is the core's alone and this is what
                 # brings the others in, one poll later.
                 self._installed_key(),
                 # Each section's live render data (the Twitch channel, and the
                 # ratings preview that redraws with the metric), so a change to
                 # any of it re-registers the page.
                 self._section_data())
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

    def _section_data(self):
        """Each registered section's per-render data, keyed by mod.

        Only the one dynamic section (skirmish) has any; `codec.render_data`
        builds it from the store, which is where the detachment order names
        that used to be `_room_orders`/`_room_choices` went.
        """
        return render_data(self._settings)

    def _register(self):
        (card_shown, supporter, hidden,
         battles_hidden, uploads, _products, _data) = self._state
        values = self._settings.values()
        data = self._section_data()
        pushed = to_window(values, card_shown, hidden, battles_hidden, uploads=uploads,
                           sections=self._settings.sections(), section_data=data)
        shown = []
        for linkage, title, key in self._entries():
            page = template(values, card_shown, supporter, hidden,
                            battles_hidden, installed={key}, title=title,
                            uploads=uploads, sections=self._settings.sections(), section_data=data)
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
        if not self._alive or not _is_ours(linkage) or not isinstance(raw, dict):
            return
        apply_window(raw, self._settings, self._link)

    def _on_button(self, linkage, var_name, value=None):
        if not self._alive or not _is_ours(linkage):
            return
        handle_button(var_name, self._settings, 'mods-list', self._link)

    def _on_settings(self):
        """Keep the window in step with a hand edit of settings.json."""
        # The API answers with onSettingsChanged, which lands in _on_window
        # and is read back as the player's choice, so every site-owned box
        # goes out at its truth. Left to their defaults, the two hiding boxes
        # went out unticked and that answer read as a player asking for what
        # they had hidden to be shown again.
        pushed = to_window(self._settings.values(), self._card_shown(),
                           self._hidden(), self._battles_hidden(),
                           uploads=self._uploads(), sections=self._settings.sections(),
                           section_data=self._section_data())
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
