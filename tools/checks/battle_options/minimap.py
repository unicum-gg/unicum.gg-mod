# -*- coding: utf-8 -*-
"""The minimap labels' two settings, owned by the minimap mod."""
from __future__ import absolute_import

from checks.common import check


def check_minimap_settings(workdir):
    """The minimap labels' two settings, owned by the mod.

    The core carries no minimap key now. The flat `minimapNames` and the one
    `altOnly['minimap']` key belong to the section, which deep-merges the
    latter into the shared alt dict so the ratings' own alt choices survive it
    and the other way round. The mod reads `minimapNames` straight from the
    store (names.py), which this proves the section fills.
    """
    import os
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.native import native_page
    from unicum.minimap.settings import NAME_CHOICES, NAMES_VAR, SECTION, WHEN_VAR
    # The ratings' own alt keys share the `altOnly` dict with the minimap's one
    # key, so the Statistics section is registered beside the minimap's to prove
    # the deep-merge keeps both. The core on its own carries no alt key at all.
    from unicum.statistics.settings import SECTION as statistics_section

    core = validate({})
    check('the core on its own knows neither minimap key',
          'minimapNames' not in core and 'minimap' not in core.get('altOnly', {}))
    check('the section starts on the player name, behind Alt',
          SECTION.defaults() == {'minimapNames': 'player', 'altOnly': {'minimap': True}})
    check('a bad label keeps the player default, a bad wait keeps True',
          SECTION.validate({'minimapNames': 'nonsense'})['minimapNames'] == 'player'
          and SECTION.validate({'minimapNames': 'both'})['minimapNames'] == 'both'
          and SECTION.validate({'altOnly': {'minimap': False}})['altOnly'] == {'minimap': False}
          and SECTION.validate({})['altOnly'] == {'minimap': True})

    store = os.path.join(workdir, 'minimap-settings', 'settings.json')
    settings = Settings(Session(generation=0), store=store)
    settings.add_section(statistics_section)
    settings.add_section(SECTION)
    check('registering the section brings its keys in at their defaults',
          settings['minimapNames'] == 'player' and settings['altOnly']['minimap'] is True)
    check('and it is deep-merged, so the ratings\' own alt keys survive beside it',
          settings['altOnly']['markers'] is False and settings['altOnly']['skirmishRoom'] is False
          and 'minimap' in settings['altOnly'])
    sections = settings.sections()

    settings.update({'minimapNames': 'both', 'altOnly': {'minimap': False}})
    window = to_window(settings.values(), sections=sections)
    check('the two choices go to the window as indexes and read back',
          window[NAMES_VAR] == NAME_CHOICES.index('both') and window[WHEN_VAR] == 0
          and from_window({NAMES_VAR: 1}, sections=sections) == {'minimapNames': 'player'}
          and from_window({WHEN_VAR: 1}, sections=sections) == {'altOnly': {'minimap': True}})
    check('and a full round trip changes nothing, the ratings\' alt keys kept',
          validate(dict(settings.values(), **from_window(window, sections=sections)), sections)
          == settings.values())

    def tabs(page):
        return [line.split(u'\t')[1] for line in page.split(u'\n') if line.startswith(u'tab\t')]

    mine = native_page(settings.values(), installed={'core', 'minimap'}, sections=sections)
    check('the native tab draws a Minimap sub-tab with the two dropdowns, with that archive',
          u'Minimap' in tabs(mine)
          and any(line.startswith(u'dropdown\t%s\t' % NAMES_VAR) for line in mine.split(u'\n'))
          and any(line.startswith(u'dropdown\t%s\t' % WHEN_VAR) for line in mine.split(u'\n')))
    without = native_page(settings.values(), installed={'core', 'statistics'}, sections=sections)
    check('and nothing of it for a player without the archive',
          u'Minimap' not in tabs(without)
          and not any(line.startswith(u'dropdown\t%s\t' % NAMES_VAR) for line in without.split(u'\n')))
