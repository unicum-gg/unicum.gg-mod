# -*- coding: utf-8 -*-
"""The battle ratings that wait for the extended-info (Alt) key, set per surface."""
from __future__ import absolute_import

from checks.common import check


def check_alt_only():
    """The battle ratings that wait for the extended info key, per surface."""
    from unicum.core.settings import validate
    from unicum.core.settings_window.codec import from_window, to_window
    # The `altOnly` keys the battle ratings wait behind are the Statistics
    # section's now (the minimap owns its own `minimap` key); the core carries
    # none of them, so the section is registered to drive this.
    from unicum.statistics.settings import SECTION as statistics_section
    S = (statistics_section,)

    check('the core alone carries no alt key at all',
          'altOnly' not in validate({}))
    values = validate({}, S)
    check('the ratings show without Alt by default',
          values['altOnly'] == {'markers': False, 'panel': False, 'tab': False, 'loading': False,
                                'results': False, 'skirmishRoom': False, 'stronghold': False})
    # The minimap labels wait for Alt by default too, but their key is the
    # minimap mod's now (checked in check_minimap_settings), deep-merged into
    # this dict when it registers; Statistics alone does not carry it.
    check('Statistics alone does not carry the minimap key', 'minimap' not in values['altOnly'])
    check('the skirmish room waits for Alt like a battle screen, the contacts never do',
          'skirmishRoom' in values['altOnly'] and 'stronghold' in values['altOnly']
          and 'contacts' not in values['altOnly'])
    values = validate({'altOnly': {'markers': True, 'panel': 'yes', 'loading': True}}, S)
    check('waiting for Alt is set per surface, a bad value keeps the default',
          values['altOnly'] == {'markers': True, 'panel': False, 'tab': False, 'loading': True,
                                'results': False, 'skirmishRoom': False, 'stronghold': False})
    window = to_window(values, sections=S)
    check('the Alt choices go to the window and back',
          window['altOnlyMarkers'] == 1 and window['altOnlyPanel'] == 0 and window['altOnlyLoading'] == 1
          and validate(dict(values, **from_window(window, sections=S)), S) == values)
