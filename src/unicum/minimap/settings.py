# -*- coding: utf-8 -*-
"""The minimap labels' two settings, owned by the mod.

Registered with the core when the mod installs, so the core carries nothing of
the minimap's choices. Two settings: what is written beside a vehicle
(`minimapNames`, a flat key) and whether it waits for the extended info key
(`altOnly['minimap']`, one key of a dict the battle ratings also use). The
second is deep-merged into that shared dict by the store (`validating._merge`),
so registering the minimap does not wipe the ratings' own alt choices, nor they
its. The mod reads `minimapNames` straight from the store (names.py), and
`altOnly['minimap']` through the core's generic `alt_only`, which stays in the
core because every alt surface uses it.

See `unicum/reload/settings.py` for the section shape; this one is two
dropdowns, so it maps each value to and from the index the window speaks in.
"""
from __future__ import absolute_import

from unicum.core import manifest

_MANIFEST = manifest.beside(__file__)
KEY = _MANIFEST['key']
LINKAGE = _MANIFEST['mod_id']
TITLE = u'unicum.gg [%s]' % _MANIFEST['label']

#: What the minimap writes beside a vehicle, and the words the dropdown shows.
#: 'player' is the default, not the 'vehicle' the client already draws: a mod
#: called "Player names on Minimap" that showed the vehicle names would look
#: broken. 'vehicle' IS the client left alone.
NAME_CHOICES = ('vehicle', 'player', 'both')
_NAME_LABELS = ('Vehicle', 'Player', 'Vehicle and player')

#: Whether the label waits for the extended info key, as every rating surface
#: can. Stored as the bool the rest of `altOnly` holds: True waits (index 1).
_WHEN_LABELS = ('Always', 'While Alt is held')

#: The window variables. `altOnlyMinimap` is `codec._alt_key('minimap')`; it is
#: spelled out here rather than imported so the section needs nothing private
#: of the core window.
NAMES_VAR = 'minimapNames'
WHEN_VAR = 'altOnlyMinimap'

_NAME_LABEL = 'Minimap labels'
_WHEN_LABEL = 'Minimap labels: when'

_NAMES_TOOLTIP = ('{HEADER}Minimap labels{/HEADER}{BODY}What is written beside a vehicle on the minimap. '
                  'The game writes the vehicle; calling out a flank usually wants the player. This only '
                  'changes a label the game was already going to write, so it stays off entirely while '
                  "the game's own minimap names are turned off.{/BODY}")
_WHEN_TOOLTIP = ('{HEADER}' + _WHEN_LABEL + '{/HEADER}{BODY}Whether the label waits for the '
                 'extended info key, as every screen of the ratings can. While Alt is held puts the '
                 'vehicle back under each blip the moment you let go.{/BODY}')


def _names(raw):
    return raw if raw in NAME_CHOICES else 'player'


def _index(value, options):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < len(options):
        return int(value)
    return None


class _Minimap(object):
    KEY = KEY
    LINKAGE = LINKAGE
    TITLE = TITLE

    def defaults(self):
        return {'minimapNames': 'player', 'altOnly': {'minimap': True}}

    def validate(self, raw):
        alt = raw.get('altOnly') if isinstance(raw.get('altOnly'), dict) else {}
        wait = alt.get('minimap')
        return {'minimapNames': _names(raw.get('minimapNames')),
                'altOnly': {'minimap': wait if isinstance(wait, bool) else True}}

    def to_window(self, values, window, data=None):
        window[NAMES_VAR] = NAME_CHOICES.index(values['minimapNames'])
        window[WHEN_VAR] = 1 if values['altOnly']['minimap'] else 0

    def from_window(self, raw, data=None):
        changes = {}
        labelled = _index(raw.get(NAMES_VAR), NAME_CHOICES)
        if labelled is not None:
            changes['minimapNames'] = NAME_CHOICES[labelled]
        waited = _index(raw.get(WHEN_VAR), _WHEN_LABELS)
        if waited is not None:
            changes['altOnly'] = {'minimap': bool(waited)}
        return changes

    def page(self, ctx, data=None):
        return [ctx['heading'](u'Minimap'),
                ctx['choice'](_NAME_LABEL, NAMES_VAR, _NAME_LABELS, _NAMES_TOOLTIP),
                ctx['choice'](_WHEN_LABEL, WHEN_VAR, _WHEN_LABELS, _WHEN_TOOLTIP)]

    def native(self, ctx, data=None):
        ctx['tab'](u'Minimap')
        ctx['group'](0, u'The labels on the minimap')
        ctx['dropdown'](_NAME_LABEL, NAMES_VAR, _NAME_LABELS)
        ctx['dropdown'](_WHEN_LABEL, WHEN_VAR, _WHEN_LABELS)


SECTION = _Minimap()
