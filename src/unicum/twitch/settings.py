# -*- coding: utf-8 -*-
"""The Twitch chat's settings, owned by the mod, not the core.

The largest section, and the one that needed the protocol's two extensions:

  * a DATA CHANNEL carries the live channel and whether the chat can be written
    to (`data(settings)`), because the channel line is not a settings.json
    value -- it is what the linked account's chat follows -- and the section
    reads it off the chat and the game link the mod hands it (`follow`); and
  * a BUTTON CALLBACK, because the Connect line is an action, not a setting:
    the section declares the var (`buttons`) and acts on it (`on_button`),
    reaching the core's game link to open the link flow.

So the core carries no word of Twitch any more: not the four settings
(panel, battle-chat and the two text sizes), not the channel/Connect row, not
the legacy migration of the old `garage`/`battle` keys, and not the readers the
mod asks in battle. `config.LINKABLE` stays the core's: it is the realm's, not
the chat's, and the account card and the link flow read it too.

The mod reads its own settings through the module functions here
(`channel`/`shows_in_battle`/`shows_in_garage`/`shows_window_in_battle`), and
the panel's own drag logic through `panel_size`; see twitch/chat.py,
twitch/garage.py and twitch/window/.
"""
from __future__ import absolute_import

from unicum.core import manifest

import re

from unicum.core import config

_MANIFEST = manifest.beside(__file__)
KEY = _MANIFEST['key']
LINKAGE = _MANIFEST['mod_id']
TITLE = u'unicum.gg [%s]' % _MANIFEST['label']
HEADING = u'Twitch'

#: Where the chat panel shows, and the words the dropdown shows for each.
#: 'garage' was a tick box of its own and 'battle' lived inside the battle
#: chat's choice, so two settings once answered for the same window.
PANEL_CHOICES = ('off', 'garage', 'battle', 'both')
_PANEL_LABELS = ('Off', 'In the garage', 'In battle', 'In both')

#: LEGACY, read when an older settings.json is opened and written by nothing:
#: the battle-chat tick box was a four-way choice for a while that shared the
#: panel's places. 'chat' is the battle chat carrying the messages, 'window'
#: the panel over the battle, 'both' both.
_BATTLE_CHAT_CHOICES = ('off', 'chat', 'window', 'both')

#: The chat's text size steps, and their words. 'normal' changes nothing: the
#: panel adds no class and the battle lines carry no size of their own.
TEXT_SIZE_CHOICES = ('small', 'normal', 'large', 'larger')
_TEXT_SIZE_LABELS = ('Small', 'Normal', 'Large', 'Larger')

#: What the panel can be dragged to, in rem: wide enough for a name and a line
#: of chat, never larger than a big screen, whatever a hand-edited file says.
MIN_PANEL = (220, 120)
MAX_PANEL = (1600, 1200)

#: A Twitch login: what a channel name may be.
_TWITCH_CHANNEL = re.compile(r'^[a-z0-9_]{3,25}$')

#: The window variables and their labels.
PANEL_VAR = 'twitchPanel'
PANEL_TEXT_VAR = 'twitchPanelText'
BATTLE_CHAT_VAR = 'twitchBattleChat'
BATTLE_TEXT_VAR = 'twitchBattleText'
CONNECT_VAR = 'twitchConnect'

PANEL_LABEL = 'Chat panel'
BATTLE_CHAT_LABEL = 'Twitch chat in the battle chat'
PANEL_TEXT_LABEL = 'Chat text size in the panel'
BATTLE_TEXT_LABEL = 'Chat text size in the battle chat'

#: The whole `twitch` block as a fresh install has it. The panel positions and
#: sizes are the panel's own drag state, not window settings: they are kept
#: here so the block is one thing, written and read in one place.
DEFAULTS = {'channel': '', 'panel': 'garage', 'battleChat': True, 'garageCollapsed': False,
            'garagePosition': None, 'garageSize': None, 'battlePosition': None,
            'panelText': 'normal', 'battleText': 'normal'}

_PANEL_TOOLTIP = ('{HEADER}' + PANEL_LABEL + '{/HEADER}{BODY}Where the chat panel shows. In the '
                  'garage keeps it on the queue screen and the battle\'s loading screen too, '
                  'which are the same panel standing in for itself once the hangar is gone. In '
                  'battle keeps it up over the battle itself, drawn the same and draggable to a '
                  'place of its own, which is remembered apart from the garage\'s. While you are '
                  'aiming the game keeps the mouse to itself, so that one is there to read, not '
                  'to type in.{/BODY}')
_PANEL_TEXT_TOOLTIP = ("{HEADER}" + PANEL_TEXT_LABEL + "{/HEADER}{BODY}How big the chat lines are "
                       "drawn in the panel, in the garage and in the window over a battle, which are "
                       "the same panel. The panel keeps the size you gave it, so a larger text shows "
                       "fewer lines at once: drag the panel's corner for more room.{/BODY}")
_BATTLE_CHAT_TOOLTIP = ('{HEADER}' + BATTLE_CHAT_LABEL + '{/HEADER}{BODY}Puts each Twitch message in '
                        'the game\'s own chat, under the team\'s own lines, once the battle has '
                        'started. The panel is the other way to read it in battle, and it has a line '
                        'of its own, "' + PANEL_LABEL + '": the two are separate, and both at once '
                        'shows every message twice, which some players want.{/BODY}')
_BATTLE_TEXT_TOOLTIP = ("{HEADER}" + BATTLE_TEXT_LABEL + "{/HEADER}{BODY}How big the Twitch lines are "
                        "drawn in the game's own battle chat. Asked as a step up or down from the size "
                        "the game draws with, so it follows your interface scale instead of fighting "
                        "it. The Glitch and the viewer badges are images and keep their own size."
                        "{/BODY}")
_CONNECT_TOOLTIP = ('{HEADER}Twitch{/HEADER}{BODY}The channel is the one linked to your unicum.gg account. '
                    'Connect links this game to that account and your Twitch channel, in your browser: nothing '
                    'to type, you only confirm. Then the battle chat has a TO TWITCH receiver, and the garage '
                    'panel a field to write in your chat.{/BODY}')


def twitch_channel(value):
    """A Twitch channel name as typed, "#Name" or a channel URL, as its login; else ''."""
    if not isinstance(value, basestring):
        return ''
    login = value.strip().rstrip('/').split('/')[-1].lstrip('#').lower()
    return login if _TWITCH_CHANNEL.match(login) else ''


def panel_size(value):
    """[width, height] in rem the player resized the garage panel to, or None for its own."""
    if (isinstance(value, list) and len(value) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)):
        return [max(low, min(high, int(v)))
                for v, low, high in zip(value, MIN_PANEL, MAX_PANEL)]
    return None


def _position(value):
    """[left, top] in rem where the player dragged a panel, or None for its own place."""
    if (isinstance(value, list) and len(value) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)):
        return [max(0, min(10000, int(v))) for v in value]
    return None


def _bool(value, default):
    return value if isinstance(value, bool) else default


def _panel(twitch):
    """Where the chat panel shows, folding the two old keys into the one choice."""
    raw = twitch.get('panel')
    if raw in PANEL_CHOICES:
        return raw
    garage = _bool(twitch.get('garage'), DEFAULTS['panel'] in ('garage', 'both'))
    battle = twitch.get('battle') in ('window', 'both')
    if garage and battle:
        return 'both'
    return 'garage' if garage else ('battle' if battle else 'off')


def _battle_chat(twitch):
    """Whether the game's own battle chat carries the messages; `battle` held it once."""
    raw = twitch.get('battleChat')
    if isinstance(raw, bool):
        return raw
    legacy = twitch.get('battle')
    if legacy in _BATTLE_CHAT_CHOICES:
        return legacy in ('chat', 'both')
    return DEFAULTS['battleChat']


def _text_size(twitch, key):
    """One chat text size step, falling back to the one that changes nothing."""
    raw = twitch.get(key)
    return raw if raw in TEXT_SIZE_CHOICES else DEFAULTS[key]


def _index(value, options):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < len(options):
        return int(value)
    return None


def channel_label(channel, writable):
    """The channel line: the channel, with a nudge to Connect when it cannot be written to."""
    if not channel:
        return u'Channel: not linked'
    return u'Channel: %s' % channel if writable else u'Channel: %s (Connect to write in it)' % channel


# ------------------------------------------------------------ the mod's reads
def channel(settings, linked=''):
    """The Twitch channel to follow, or '' when there is none or the mod is off.

    The one typed in the settings wins; without one, `linked`, the channel the
    player linked to their account on unicum.gg.
    """
    if not settings['enabled']:
        return ''
    return settings['twitch']['channel'] or twitch_channel(linked)


def shows_in_battle(settings):
    """Whether the game's own battle chat carries the Twitch messages."""
    return settings['enabled'] and settings['twitch']['battleChat']


def shows_window_in_battle(settings):
    """Whether the chat panel stays up over the battle itself."""
    return settings['enabled'] and settings['twitch']['panel'] in ('battle', 'both')


def shows_in_garage(settings):
    """Whether the chat panel shows in the garage, and so in the queue."""
    return settings['enabled'] and settings['twitch']['panel'] in ('garage', 'both')


class _Twitch(object):
    KEY = KEY
    LINKAGE = LINKAGE
    TITLE = TITLE

    def __init__(self):
        # The live chat and game link, handed over at install (`follow`). The
        # channel line reads them; nothing of them is in settings.json.
        self._chat = None
        self._link = None

    def follow(self, chat, link):
        """Take the live chat and game link the mod installs."""
        self._chat = chat
        self._link = link

    def defaults(self):
        return {'twitch': dict(DEFAULTS)}

    def validate(self, raw):
        twitch = raw.get('twitch') if isinstance(raw.get('twitch'), dict) else {}
        return {'twitch': {'channel': twitch_channel(twitch.get('channel')),
                           'panel': _panel(twitch),
                           'battleChat': _battle_chat(twitch),
                           'garageCollapsed': _bool(twitch.get('garageCollapsed'),
                                                    DEFAULTS['garageCollapsed']),
                           'garagePosition': _position(twitch.get('garagePosition')),
                           'garageSize': panel_size(twitch.get('garageSize')),
                           'battlePosition': _position(twitch.get('battlePosition')),
                           'panelText': _text_size(twitch, 'panelText'),
                           'battleText': _text_size(twitch, 'battleText')}}

    def data(self, settings):
        """The live channel line's state: nothing in settings.json, all off the
        chat and the link, so a change to either re-registers the window."""
        channel_name = self._chat.channel if self._chat is not None else u''
        linked = bool(self._link is not None and self._link.secret)
        writable = linked and self._link.twitch == 'ready'
        return {'channel': channel_name, 'writable': writable, 'linkable': config.LINKABLE}

    def to_window(self, values, window, data=None):
        twitch = values['twitch']
        window[PANEL_VAR] = PANEL_CHOICES.index(twitch['panel'])
        window[PANEL_TEXT_VAR] = TEXT_SIZE_CHOICES.index(twitch['panelText'])
        window[BATTLE_TEXT_VAR] = TEXT_SIZE_CHOICES.index(twitch['battleText'])
        window[BATTLE_CHAT_VAR] = twitch['battleChat']

    def from_window(self, raw, data=None):
        twitch = {}
        panel = _index(raw.get(PANEL_VAR), PANEL_CHOICES)
        if panel is not None:
            twitch['panel'] = PANEL_CHOICES[panel]
        if isinstance(raw.get(BATTLE_CHAT_VAR), bool):
            twitch['battleChat'] = raw[BATTLE_CHAT_VAR]
        for var, key in ((PANEL_TEXT_VAR, 'panelText'), (BATTLE_TEXT_VAR, 'battleText')):
            step = _index(raw.get(var), TEXT_SIZE_CHOICES)
            if step is not None:
                twitch[key] = TEXT_SIZE_CHOICES[step]
        return {'twitch': twitch} if twitch else {}

    def page(self, ctx, data=None):
        channel_name = (data or {}).get('channel', u'')
        writable = (data or {}).get('writable', False)
        linkable = (data or {}).get('linkable', True)
        label = channel_label(channel_name, writable)
        return [ctx['heading'](HEADING),
                ctx['choice'](PANEL_LABEL, PANEL_VAR, _PANEL_LABELS, _PANEL_TOOLTIP),
                ctx['choice'](PANEL_TEXT_LABEL, PANEL_TEXT_VAR, _TEXT_SIZE_LABELS, _PANEL_TEXT_TOOLTIP),
                # Connect only while it has something to do: once the chat can be
                # written to, the line only says which channel it is.
                (ctx['label'](label, _CONNECT_TOOLTIP) if (writable or not linkable)
                 else ctx['button'](label, CONNECT_VAR, 'Connect', _CONNECT_TOOLTIP)),
                ctx['checkbox'](BATTLE_CHAT_LABEL, BATTLE_CHAT_VAR, _BATTLE_CHAT_TOOLTIP),
                ctx['choice'](BATTLE_TEXT_LABEL, BATTLE_TEXT_VAR, _TEXT_SIZE_LABELS, _BATTLE_TEXT_TOOLTIP)]

    def native(self, ctx, data=None):
        channel_name = (data or {}).get('channel', u'')
        writable = (data or {}).get('writable', False)
        linkable = (data or {}).get('linkable', True)
        ctx['tab'](HEADING)
        ctx['group'](0, HEADING)
        label = channel_label(channel_name, writable)
        if writable or not linkable:
            ctx['text'](label)
        else:
            ctx['button'](label, CONNECT_VAR, 'Connect')
        ctx['dropdown'](PANEL_LABEL, PANEL_VAR, _PANEL_LABELS)
        ctx['dropdown'](PANEL_TEXT_LABEL, PANEL_TEXT_VAR, _TEXT_SIZE_LABELS)
        ctx['checkbox'](BATTLE_CHAT_LABEL, BATTLE_CHAT_VAR)
        ctx['dropdown'](BATTLE_TEXT_LABEL, BATTLE_TEXT_VAR, _TEXT_SIZE_LABELS)

    def buttons(self):
        """The window variables this section acts on, rather than stores."""
        return (CONNECT_VAR,)

    def on_button(self, var):
        """Connect: open the account-and-Twitch link flow in the browser."""
        if var == CONNECT_VAR and self._link is not None:
            from unicum.core.settings_window.labels import linked_notice
            self._link.connect(linked_notice)


SECTION = _Twitch()
