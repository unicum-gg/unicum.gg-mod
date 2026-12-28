# -*- coding: utf-8 -*-
"""The detachment member list's sort, owned by the mod.

Registered with the core when the mod installs. One setting, `roomSort`: the
order a freshly opened detachment list starts in. Its dropdown is the one
dynamic one in the whole settings window: the orders are named by the room
itself, from the client's own strings and the rating the player chose
(room_orders.py, the mod's own since the section draws the dropdown rather than
the core). So this section carries its options through the data channel:
`data(settings)` builds them, and the window hands them back to
`to_window`/`from_window`/`page`/`native`. Without that data (the checks, or a
client that cannot answer) it falls back to a fixed English list, as the core
window once did.

The mod reads `roomSort` straight from the store (sorting.py).
"""
from __future__ import absolute_import

from unicum.core import manifest

from unicum.core.settings import ROOM_SORT_CHOICES

_MANIFEST = manifest.beside(__file__)
KEY = _MANIFEST['key']
LINKAGE = _MANIFEST['mod_id']
TITLE = u'unicum.gg [%s]' % _MANIFEST['label']

VAR = 'roomSort'
LABEL = 'Order the member list opens in'

#: The orders, in ROOM_SORT_CHOICES order, as a FALLBACK only: a live window is
#: handed the room's own names in the player's language (see the head), and
#: these are drawn solely when a caller passes no data, which is the checks.
_FALLBACK_LABELS = ('Last one I picked', "The game's own order", 'By vehicle',
                    'By status', 'By name', 'By unicum.gg rating', 'By personal rating')

_TOOLTIP = ('{HEADER}' + LABEL + '{/HEADER}{BODY}Which order a detachment member '
            'list is in when it opens. Last one I picked is the mod as it was: your choice is '
            'remembered and put back every time the client rebuilds the list. Pin an order '
            'instead and every room starts there. By unicum.gg rating reads after the rating '
            'you chose, and is skipped when the room shows no rating.{/BODY}')


def _index(value, options):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < len(options):
        return int(value)
    return None


class _Skirmish(object):
    KEY = KEY
    LINKAGE = LINKAGE
    TITLE = TITLE

    def defaults(self):
        return {'roomSort': 'last'}

    def validate(self, raw):
        wanted = raw.get('roomSort')
        return {'roomSort': wanted if wanted in ROOM_SORT_CHOICES else 'last'}

    def data(self, settings):
        """The orders as the ROOM names them, and the keys behind them.

        None on a client that cannot answer (no statistics archive, or the
        room strings unreachable), which drops the section back to the fixed
        labels and the full key tuple: the same fallback the core had.
        """
        try:
            from unicum.skirmish import room_orders
            label = room_orders.rating_label(settings)
            return {'labels': room_orders.opening_labels(label),
                    'choices': room_orders.opening_choices(label)}
        except Exception:
            return None

    def _choices(self, data):
        return (data or {}).get('choices') or ROOM_SORT_CHOICES

    def _labels(self, data):
        return (data or {}).get('labels') or _FALLBACK_LABELS

    def to_window(self, values, window, data=None):
        choices = self._choices(data)
        window[VAR] = choices.index(values['roomSort']) if values['roomSort'] in choices else 0

    def from_window(self, raw, data=None):
        choices = self._choices(data)
        ordered = _index(raw.get(VAR), choices)
        if ordered is not None:
            return {'roomSort': choices[ordered]}
        return {}

    def page(self, ctx, data=None):
        return [ctx['heading'](u'Detachment'),
                ctx['choice'](LABEL, VAR, self._labels(data), _TOOLTIP)]

    def native(self, ctx, data=None):
        ctx['tab'](u'Detachment')
        ctx['group'](0, u'The detachment member list')
        ctx['dropdown'](LABEL, VAR, self._labels(data))


SECTION = _Skirmish()
