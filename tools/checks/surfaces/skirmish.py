# -*- coding: utf-8 -*-
"""The skirmish surfaces: the members order saved and written back to a fresh
view, and the detachment sort the mod owns, with its options on the data
channel."""
from __future__ import absolute_import

from checks.common import check


def check_room_sort(workdir):
    """The members order is saved, and written back to a freshly loaded view."""
    import os
    import json
    from unicum.core import views
    from unicum.skirmish import sorting
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings

    from unicum.skirmish.settings import SECTION as skirmish_section
    from unicum.statistics.settings import SECTION as statistics_section

    view = type('LobbyView', (object,), {'sortMode': '', 'sortLabels': ''})()
    real_view, views.lobby_view = views.lobby_view, lambda: view
    store = os.path.join(workdir, 'sort.json')
    settings = Settings(Session(generation=0), store=os.path.join(workdir, 'sort-settings.json'))
    # roomSort is the skirmish mod's own setting now, so the store only carries
    # it once that section is registered -- which is what the mod does on
    # install. The rating a room is sorted by, and its name, are the Statistics
    # section's keys (metric, window, the skirmishRoom surface); the room sort
    # reads them straight off the store, so that section is registered too, as
    # a client with both archives has both.
    settings.add_section(skirmish_section)
    settings.add_section(statistics_section)
    try:
        # Closed below: its repeating poll must not outlive the check.
        session = Session(generation=0)
        sort = sorting.RoomSort(session, settings, store=store)
        sort.install()
        sort._poll()
        check('a fresh view gets the client order while nothing is saved',
              view.sortMode == 'default')
        check('the dropdown gets the client labels, then ours',
              view.sortLabels.split('\n') == ['client byOrder', 'client byVehicles', 'client byStatus',
                                              'client byName', 'By 30d WNX', 'By rating'])
        settings.update({'metric': 'wn8', 'window': 'total'})
        sort._poll()
        check('and follows the room rating chosen in the settings',
              view.sortLabels.split('\n')[4] == 'By WN8')
        settings.update({'skirmishRoom': {'rating': False}})
        sort._poll()
        check('and leaves that order out when the room shows no rating',
              view.sortLabels.split('\n')[4] == '')
        view.sortMode = 'score'
        sort._poll()
        check('a picked order is saved',
              sorting.RoomSort(Session(generation=0), settings, store=store)._mode == 'score')
        with open(store, 'wb') as handle:
            json.dump({'mode': 'wnx'}, handle)
        check('an order saved under its old name is still read',
              sorting.RoomSort(Session(generation=0), settings, store=store)._mode == 'score')

        # The setting: a pin wins over the saved order, and does not erase it.
        settings.update({'skirmishRoom': {'rating': True}})
        pinned = sorting.RoomSort(Session(generation=0), settings, store=store)
        check('with no pin, the room opens on the order the player picked',
              pinned._opening() == 'score')
        settings.update({'roomSort': 'name'})
        check('a pinned order wins over it', pinned._opening() == 'name')
        check('and the saved one is untouched, so dropping the pin gives it back',
              pinned._mode == 'score')
        settings.update({'roomSort': 'last'})
        check('which is what dropping the pin does', pinned._opening() == 'score')
        # 'score' is the one order that leaves the dropdown: pinning it while
        # the room shows no rating would select an entry that is not there.
        settings.update({'roomSort': 'score', 'skirmishRoom': {'rating': False}})
        check('a pin on the rating order is dropped when the room shows none',
              pinned._opening() == 'score' and pinned._mode == 'score')
        settings.update({'roomSort': 'vehicle'})
        check('any other pin still holds without a rating', pinned._opening() == 'vehicle')

        # The settings window offers the same six orders as the room, so it
        # has to call them the same things. It used to carry a fixed English
        # list of its own, so one order read "By 30d WNX" in the room and
        # "By unicum.gg rating" in the window, in a language the player had
        # not asked for.
        settings.update({'skirmishRoom': {'rating': True}, 'metric': 'wn8', 'window': 'total'})
        from unicum.skirmish import room_orders
        label = room_orders.rating_label(settings, installed={'core', 'statistics'})
        room = sorting.labels(label).split('\n')
        offered = room_orders.opening_labels(label)
        check('the settings window offers the orders the room names',
              offered[1:] == room)
        check('with the one the room has no name for in front',
              offered[0] == room_orders.LAST_PICKED and len(offered) == 7)
        check('and the rating order named after the rating, as in the room',
              offered[5] == 'By WN8')
        # An order the room is not offering is not offered here either. The
        # pin is answered as an INDEX, so the keys drop the same one: read
        # against the full tuple, every order after it would come back as
        # its neighbour, and a player who pinned By name would find
        # themselves pinned to something else.
        settings.update({'skirmishRoom': {'rating': False}})
        bare = room_orders.opening_labels(None)
        keys = room_orders.opening_choices(None)
        check('an order the room drops leaves the settings window too',
              len(bare) == 6 and 'score' not in keys and len(keys) == len(bare))
        from unicum.core.settings import validate
        from unicum.core.settings_window.codec import from_window, to_window
        # The section carries its orders through the data channel now, where
        # the window used to be handed `room_choices`: the same shorter list.
        data = {'skirmish': {'labels': bare, 'choices': keys}}
        for pinned in keys:
            values = validate({'roomSort': pinned}, [skirmish_section])
            index = to_window(values, sections=[skirmish_section], section_data=data)['roomSort']
            back = from_window({'roomSort': index}, sections=[skirmish_section],
                               section_data=data)['roomSort']
            if back != pinned:
                break
        check('and every pin still answers as itself through the shorter list',
              back == pinned and bare[keys.index('rating')] == 'By rating')

        # The settings say what a player ASKED for, not what they installed.
        # The ratings in that room come from the Statistics archive, so
        # without it the order that sorts by one can never do anything, and
        # offering it named after a rating nobody fetches is a promise the
        # mod cannot keep. `installed` is passed here rather than left to
        # unicum.installed(), which carries whatever an earlier check left
        # running and would make this pass by accident.
        settings.update({'skirmishRoom': {'rating': True}})
        check('the rating order is named while the archive that fills it is there',
              room_orders.rating_label(settings, installed={'core', 'statistics'}) == 'WN8')
        check('and is not offered at all without that archive',
              room_orders.rating_label(settings, installed={'core', 'skirmish'}) is None)
        check('so the room leaves it out and the window does too',
              room_orders.room_labels(None)[4] == ''
              and 'By unicum.gg rating' not in room_orders.opening_labels(None))
    finally:
        session.close()
        views.lobby_view = real_view


def check_skirmish_settings(workdir):
    """The detachment sort, owned by the mod, with its options on the data channel.

    The core carries no roomSort key now: the section validates it, the mod
    reads it straight from the store (sorting.py), and the dropdown is drawn
    from options the window hands the section through `section_data`. Without
    that data it falls back to a fixed English list, the one the core carried.
    """
    import os
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate
    from unicum.core.settings_window.codec import from_window, render_data, to_window
    from unicum.core.settings_window.native import native_page
    from unicum.skirmish.settings import SECTION, VAR

    check('the core on its own knows nothing of the detachment sort',
          'roomSort' not in validate({}))
    check('the section starts on the order the player last picked',
          SECTION.defaults() == {'roomSort': 'last'})
    check('a bad order keeps the default',
          SECTION.validate({'roomSort': 'name'})['roomSort'] == 'name'
          and SECTION.validate({'roomSort': 'nonsense'})['roomSort'] == 'last'
          and SECTION.validate({})['roomSort'] == 'last')

    store = os.path.join(workdir, 'skirmish-settings', 'settings.json')
    settings = Settings(Session(generation=0), store=store)
    settings.add_section(SECTION)
    check('registering the section brings the key into the store at its default',
          settings['roomSort'] == 'last')
    sections = settings.sections()

    # With no data, the fixed fallback: the index maps against the full tuple.
    window = to_window(settings.values(), sections=sections)
    check('with no data the default reads as index 0 and an index reads back',
          window[VAR] == 0
          and from_window({VAR: 2}, sections=sections) == {'roomSort': 'vehicle'})
    # The dynamic path: the data channel carries a shorter list (no rating
    # order), and an index reads back against THAT list, not the full tuple.
    data = {'skirmish': {'labels': ('Last one I picked', 'By vehicle'),
                         'choices': ('last', 'vehicle')}}
    settings.update({'roomSort': 'vehicle'})
    shortened = to_window(settings.values(), sections=sections, section_data=data)
    check('the data channel shortens the list and the index follows it',
          shortened[VAR] == 1
          and from_window({VAR: 1}, sections=sections, section_data=data) == {'roomSort': 'vehicle'})

    def tabs(page):
        return [line.split(u'\t')[1] for line in page.split(u'\n') if line.startswith(u'tab\t')]

    mine = native_page(settings.values(), installed={'core', 'skirmish'}, sections=sections)
    check('the native tab draws a Detachment sub-tab with the sort dropdown, with that archive',
          u'Detachment' in tabs(mine)
          and any(line.startswith(u'dropdown\t%s\t' % VAR) for line in mine.split(u'\n')))
    without = native_page(settings.values(), installed={'core', 'statistics'}, sections=sections)
    check('and nothing of it for a player without the archive',
          u'Detachment' not in tabs(without)
          and not any(line.startswith(u'dropdown\t%s\t' % VAR) for line in without.split(u'\n')))

    check('render_data keys each dynamic section by its mod', 'skirmish' in render_data(settings))
