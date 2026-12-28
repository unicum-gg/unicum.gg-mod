# -*- coding: utf-8 -*-
"""The reload announcer's settings, owned by the mod.

Registered with the core when the mod installs, so the core carries nothing of
the announcer's choices. See `unicum/discord/settings.py` for the section
shape; this one is two dropdowns rather than switches, so it maps a value to
and from the index the window speaks in.
"""
from __future__ import absolute_import

from unicum.core import manifest

_MANIFEST = manifest.beside(__file__)
KEY = _MANIFEST['key']
LINKAGE = _MANIFEST['mod_id']
TITLE = u'unicum.gg [%s]' % _MANIFEST['label']

#: What is announced, in the order the dropdown lists them, and the words it
#: shows for each. `off` is the pack default; `first_default.py` lifts it to
#: `all` when the announcer is installed on its own.
_ANNOUNCE = ('off', 'all', 'magazine')
_ANNOUNCE_LABELS = (u'Never', u'Every gun', u'Autoloaders only')
#: The shortest reload announced, in seconds.
_FLOOR = ('5', '3', '0')
_FLOOR_LABELS = (u'5 seconds and longer', u'3 seconds and longer', u'Any reload')

_ANNOUNCE_TOOLTIP = ('{HEADER}Announce reloading{/HEADER}{BODY}Sends the "Reloading!" message to your '
                     'team by itself, as F8 does. Every gun announces after each shot; autoloaders '
                     'only, once a magazine is empty, which is far less talking.{/BODY}')
_FLOOR_TOOLTIP = ('{HEADER}Shortest reload announced{/HEADER}{BODY}The chat carries the same message '
                  'once every five seconds, so a gun that reloads faster than this would have had its '
                  'next announcement dropped. Five seconds is what that allows for; below it, reloads '
                  'are announced as often as the chat will take them, which is every other one on a '
                  'fast gun.{/BODY}')


def _value(raw, choices, default):
    return raw if raw in choices else default


def _announce(raw):
    """The announcing choice; True and False are what it was before it was one."""
    if raw is True:
        return 'all'
    if raw is False or raw is None:
        return 'off'
    return raw if raw in _ANNOUNCE else 'off'


def _index(value, choices):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < len(choices):
        return int(value)
    return None


class _Reload(object):
    KEY = KEY
    LINKAGE = LINKAGE
    TITLE = TITLE

    def defaults(self):
        return {'autoReload': 'off', 'reloadFloor': '5'}

    def validate(self, raw):
        return {'autoReload': _announce(raw.get('autoReload')),
                'reloadFloor': _value(raw.get('reloadFloor'), _FLOOR, '5')}

    def to_window(self, values, window, data=None):
        window['autoReload'] = _ANNOUNCE.index(values['autoReload'])
        window['reloadFloor'] = _FLOOR.index(values['reloadFloor'])

    def from_window(self, raw, data=None):
        changes = {}
        announced = _index(raw.get('autoReload'), _ANNOUNCE)
        if announced is not None:
            changes['autoReload'] = _ANNOUNCE[announced]
        floor = _index(raw.get('reloadFloor'), _FLOOR)
        if floor is not None:
            changes['reloadFloor'] = _FLOOR[floor]
        return changes

    def page(self, ctx, data=None):
        return [ctx['choice'](u'Announce reloading', 'autoReload', _ANNOUNCE_LABELS, _ANNOUNCE_TOOLTIP),
                ctx['choice'](u'Shortest reload announced', 'reloadFloor', _FLOOR_LABELS, _FLOOR_TOOLTIP)]

    def native(self, ctx, data=None):
        ctx['tab'](u'Reload')
        ctx['group'](0, u'Announce your reload')
        ctx['dropdown'](u'Announce reloading', 'autoReload', _ANNOUNCE_LABELS)
        ctx['dropdown'](u'Shortest reload announced', 'reloadFloor', _FLOOR_LABELS)


SECTION = _Reload()


#: What `Reader.reload_floor` falls back to when the key is missing or will not
#: read as a number: the pack default, the same one `defaults()` writes.
_DEFAULT_FLOOR = float(_FLOOR[0])


class Reader(object):
    """The announcer's three questions, answered from the settings store.

    Three methods on the core's own settings reader until the mod took its
    settings back (see this module's head): the core knows nothing of
    autoReload or reloadFloor now, so the code that turns those keys into
    answers lives here with the keys. It reads the store through the same
    `__getitem__` the rest of the mod uses -- `enabled` is the core's master
    switch, the two reload keys are the mod's own, present once the section is
    registered (products.py registers it before the announcer installs). A key
    that is somehow absent reads as announcing off rather than raising on the
    battle thread.
    """

    def __init__(self, settings):
        self._settings = settings

    def shows_auto_reload(self):
        """Whether reloads are announced at all."""
        try:
            return bool(self._settings['enabled']) and self._settings['autoReload'] != 'off'
        except KeyError:
            return False

    def reload_floor(self):
        """The shortest reload announced in seconds; 0 is every one.

        Spacing them is a separate guard: the chat cooldown."""
        try:
            return float(self._settings['reloadFloor'])
        except (TypeError, ValueError, KeyError):
            return _DEFAULT_FLOOR

    def announces_reload(self, magazine):
        """Whether this reload is announced: `magazine` for a clip or autoloader.

        A gun that fires one shell at a time reloads after every shot, which
        is a great deal of announcing; an autoloader only when its magazine
        runs out. So the two can be chosen apart.
        """
        if not self.shows_auto_reload():
            return False
        return self._settings['autoReload'] == 'all' or bool(magazine)
