# -*- coding: utf-8 -*-
"""The Discord mod's settings, owned by the mod, not the core.

Registered with the core's Settings store when the mod installs
(`discord.install`), so the core carries no word of Discord's switches: it
only iterates the sections that registered. A section declares the top-level
keys it owns (`discord` here), how to validate them, how they map to and from
the window, and its rows for both windows -- the modsSettingsApi page and the
game's own native tab.

One master switch and one per piece of the activity, all on/off. Removing a
switch or adding one is a one-line change here and nothing in the core.
"""
from __future__ import absolute_import

from unicum.core import manifest

_MANIFEST = manifest.beside(__file__)
KEY = _MANIFEST['key']
LINKAGE = _MANIFEST['mod_id']
TITLE = u'unicum.gg [%s]' % _MANIFEST['label']
HEADING = u'Discord'

#: Draw order: the master first, then one per piece of the activity.
_ORDER = ('enabled', 'tank', 'map', 'mode', 'score', 'kills', 'damage', 'health', 'platoon')

_LABELS = {
    'enabled': u'Discord presence',
    'tank': u'Show the tank',
    'map': u'Show the map',
    'mode': u'Show the mode',
    'score': u'Show the score',
    'kills': u'Show your kills',
    'damage': u'Show the damage',
    'health': u'Show the health left',
    'platoon': u'Show your platoon',
}


def _var(name):
    """The flat window variable for a switch: discordTank, and so on."""
    return 'discord' + name[0].upper() + name[1:]


class _Discord(object):
    """The Discord settings section. One instance, `SECTION`, is registered."""

    KEY = KEY
    LINKAGE = LINKAGE
    TITLE = TITLE

    def defaults(self):
        """Everything on, so a fresh install broadcasts the full card."""
        return {'discord': dict((name, True) for name in _ORDER)}

    def validate(self, raw):
        """The `discord` block as booleans, each on unless the file says False."""
        given = raw.get('discord') if isinstance(raw.get('discord'), dict) else {}
        return {'discord': dict((name, given[name] if isinstance(given.get(name), bool) else True)
                                for name in _ORDER)}

    def to_window(self, values, window, data=None):
        discord = values.get('discord') or {}
        for name in _ORDER:
            window[_var(name)] = bool(discord.get(name, True))

    def from_window(self, raw, data=None):
        chosen = dict((name, bool(raw[_var(name)])) for name in _ORDER
                      if isinstance(raw.get(_var(name)), bool))
        return {'discord': chosen} if chosen else {}

    def page(self, ctx, data=None):
        """Rows for the modsSettingsApi page: a heading and a checkbox a switch."""
        rows = [ctx['heading'](HEADING)]
        rows.extend(ctx['checkbox'](_LABELS[name], _var(name)) for name in _ORDER)
        return rows

    def native(self, ctx, data=None):
        """The same for the game's own settings tab: a sub-tab of checkboxes."""
        ctx['tab'](HEADING)
        ctx['group'](0, u'Discord presence')
        for name in _ORDER:
            ctx['checkbox'](_LABELS[name], _var(name))


SECTION = _Discord()
