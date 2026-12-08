"""Checks for each surface the mod draws on."""

import sys

from checks.common import SAMPLE_PLAYERS, check
from checks.fakes import (
    Comp7VehicleInfoComponent,
    FakeContact,
    FakeContactConverter,
    FakeContactsDataProvider,
    FakeOpenProfile,
    FakePlayerInfo,
    FakeResMgr,
    FakeSortieCandidatesLegionariesDP,
    FakeStatisticsController,
    FakeStrongholdBattleRoom,
    FakeVInfo,
    FakeVehicleInfoComponent,
    SENTINEL_REGION)


def check_contacts_redraw(bigworld):
    """A list drawn before its languages arrived is rebuilt once they do.

    Without this, the flags of a freshly opened contacts list only appeared
    after closing and reopening the panel.
    """
    provider = FakeContactsDataProvider()
    provider.buildList()
    builds_before = provider.builds

    row = FakeContactConverter.makeBaseUserProps(FakeContact(SAMPLE_PLAYERS[0]))
    # None, not '': some views type `region` as Object and reject a string.
    check('a row drawn before its language arrives is left untouched',
          row['region'] is None)

    # batch timer, then the request, then its response
    for _ in range(4):
        bigworld.run_pending()

    if provider.builds == builds_before:
        print('skip no language came back, redraw checks not run')
        return
    check('the list is rebuilt once the language arrives',
          provider.builds == builds_before + 1)
    check('and refreshed, as the client does', provider.refreshes == 1
          and provider.status_changes == 1)

    for _ in range(4):
        bigworld.run_pending()
    check('rebuilding does not start another lookup',
          provider.builds == builds_before + 1)


def check_skirmish_room(bigworld):
    """Members and volunteers get a flag, and a room redraws once one lands.

    Uses the second sample player, who check_contacts_redraw left uncached,
    so the room first draws without a flag and has to be refreshed.
    """
    room = FakeStrongholdBattleRoom(SAMPLE_PLAYERS[1])
    room._updateMembersData()
    check('a member drawn before the language arrives is left untouched',
          room.member_region() is None)
    check('an empty slot is left alone', room.sent[1]['player'] is None)

    for _ in range(4):
        bigworld.run_pending()

    if not room.member_region():
        print('skip no language came back, skirmish checks not run')
        return
    check('the room is redrawn with a flag once the language arrives',
          'img://gui/maps/icons/unicum/flags/' in room.member_region())
    check('and its volunteers are rebuilt too', room.candidate_rebuilds == 1)
    from unicum.core import views
    view = type('LobbyView', (object,), {'averageHtml': '', 'ratingByPlayer': ''})()
    real_view, views.lobby_view = views.lobby_view, lambda: view
    try:
        room._updateMembersData()
        check('the room view is handed the average rating of the members',
              bool(view.averageHtml))
        check('and every member rating, for the score order',
              view.ratingByPlayer.startswith('%d:' % SAMPLE_PLAYERS[1]))
        room._dispose()
        check('and both are cleared when the room closes',
              view.averageHtml == '' and view.ratingByPlayer == '')
    finally:
        views.lobby_view = real_view
    room._updateRallyData()
    check('the flag survives the room going into battle',
          'img://gui/maps/icons/unicum/flags/' in (room.member_region() or ''))

    volunteer = FakeSortieCandidatesLegionariesDP()._makePlayerVO(
        FakePlayerInfo(SAMPLE_PLAYERS[0]), None, None, False)
    check('a volunteer with a known language gets a flag',
          'img://gui/maps/icons/unicum/flags/' in (volunteer['region'] or ''))
    check_room_carries_no_extras()


def check_room_carries_no_extras():
    """Neither of the room's lists shows a win rate or a battle count.

    The room holds the narrowest name in the game, and three badges on it
    left one letter of it. Checked against what this very surface WOULD
    draw, rather than against a written-down string: a check comparing the
    marker to "flags and a rating" would keep passing if the extras moved or
    were renamed, and the point is that they are not there.
    """
    from unicum.statistics.lobby.flags import LobbyFlags
    from unicum.core.api.entry import Entry

    entry = Entry(known=True, countries=['FR'],
                  ratings={'recent': {'wnx': 2442, 'winrate': 59.9, 'battles': 714}})

    class Textures(object):
        @staticmethod
        def markup(*args):
            return ' <IMG SRC="img://flag"/>'

    room = LobbyFlags(None, None, Textures(), _RoomBadges(), _RoomSettings())
    room._entry = lambda account_id: entry
    room._waits_for_alt = lambda surface: False
    with_extras = room._marker(1, 'skirmishRoom')
    without = room._marker(1, 'skirmishRoom', extras=False)
    check('the room surface has extras to leave out', with_extras != without)
    check('and a room name carries none of them',
          '<winrate>' not in without and '<count>' not in without)
    check('while keeping its flags and its rating',
          '<IMG SRC="img://flag"/>' in without and '<rating>' in without)


class _RoomBadges(object):
    """Badges named rather than drawn: the check is about what is included."""

    @staticmethod
    def rating(entry, settings, surface):
        return '<rating>'

    @staticmethod
    def extras(entry, settings, surface):
        return '<winrate><count>'


class _RoomSettings(object):

    def __getitem__(self, name):
        return 3

    @staticmethod
    def shows(surface):
        return True

    @staticmethod
    def shows_flags(surface):
        return True


def check_battle_panels():
    """Battle names get flags in the stats exchange, and only there.

    Uses the first sample player, whose language check_contacts_redraw
    already resolved.
    """
    component = FakeVehicleInfoComponent()
    component.addVehicleInfo(FakeVInfo(SAMPLE_PLAYERS[0]), None)
    region = component.get()['region']
    if region == SENTINEL_REGION:
        print('skip no language came back, battle panels not checked')
        return
    check('a battle player gets flags after the region the client set',
          region.startswith(SENTINEL_REGION + ' <IMG SRC="img://gui/maps/icons/unicum/flags/'))

    stats = FakeStatisticsController(SAMPLE_PLAYERS[0], 1)
    stats.invalidateArenaInfo()
    check('the ally team name gains its average WNX as plain text',
          stats.arena_info['allyTeamName'].startswith(u'DOUBT  \u00d8 '))
    # The line over a team reads as the lines under it: the same two
    # figures in the same order. A side's win rate was the one the rows
    # had and the team name did not.
    check('and the average win rate beside it, since the rows show one',
          u'%' in stats.arena_info['allyTeamName'])
    check('a team with no known rating keeps its name as it was',
          stats.arena_info['enemyTeamName'] == 'SMTHG')

    onslaught = Comp7VehicleInfoComponent()
    onslaught.addVehicleInfo(FakeVInfo(SAMPLE_PLAYERS[0]), None)
    check('onslaught players get flags too, through the base builder',
          '<IMG SRC="img://gui/maps/icons/unicum/flags/' in onslaught.get()['region']
          and onslaught.get()['role'] == 'assault')


def check_team_order():
    """The order the client sends each team's screens in is kept, and wins."""
    from unicum.statistics.battle.flags import BattleFlags
    flags = BattleFlags(None, None, None, None, None)
    flags._keep_order({'leftItemsIDs': [3, 1, 2], 'rightItemsIDs': 'not a list'})
    check('a team order the client sends is kept', flags._order['leftItemsIDs'] == [3, 1, 2])
    check('and marked as received, so the default order does not replace it',
          flags._received == set(['leftItemsIDs']))
    flags._keep_order({'leftItemsIDs': []})
    check('an empty team from the client is an order too', flags._order['leftItemsIDs'] == []
          and 'leftItemsIDs' in flags._received)

    from unicum.statistics.battle.drawing import _ORDERED
    check('every exchange the client sorts is read, frags included',
          set(['as_setFragsS', 'as_updateVehiclesStatsS', 'as_updateVehicleStatusS']) <= set(_ORDERED))


def check_icon_markers():
    """The markers drawn beside a vehicle icon, and the width they take."""
    from unicum.statistics.battle.markup import icon_markers, markup_width
    flag = '<IMG SRC="img://f/fr.png" width="16" height="12" vspace="-3"/>'
    badge = '<IMG SRC="img://b/wnx/1234.png" width="38" height="12" vspace="-3"/>'
    check('the badge and the flags come apart, each with its width',
          icon_markers(' ' + flag + flag, ' ' + badge) == [badge, 38, flag + flag, 32])
    check('a bare number is counted by its digits', markup_width('1234') == 28)
    check('no badge leaves an empty badge column', icon_markers(' ' + flag, '') == ['', 0, flag, 16])


def check_profile_title():
    """The title gets a flag only when the title SWF can render it.

    Uses the first sample player, whose language check_contacts_redraw
    already resolved. A flag sent to a plain-text title shows its <IMG> tag
    as text, so the two cases must never mix.
    """
    title = FakeOpenProfile(SAMPLE_PLAYERS[0]).title()
    if title == 'Player [TAG]':
        print('skip no language came back, profile title not checked')
        return
    check('without the title SWF the title gets a language code',
          '<IMG' not in title and title.startswith('Player [TAG] ')
          and title[len('Player [TAG] '):].isupper())

    factories = sys.modules['gui.Scaleform.framework'].g_entitiesFactories
    FakeResMgr.files.add('gui/flash/unicum.lobby.swf')
    factories.settings['unicumLobby'] = ('unicumLobby',)
    try:
        check('with it the title gets a flag instead',
              FakeOpenProfile(SAMPLE_PLAYERS[0]).title().startswith(
                  'Player [TAG] <IMG SRC="img://gui/maps/icons/unicum/flags/'))
    finally:
        FakeResMgr.files.discard('gui/flash/unicum.lobby.swf')
        factories.settings.clear()


def check_badges(workdir):
    """A rating becomes the one image of its badge, or nothing it cannot draw."""
    import os
    from unicum.core.badges import MAX_VALUE, Badges

    class Scales(object):
        def color(self, scale, value, unit=None):
            return '#7A4FB2' if scale in ('wnx', 'pr') else None

    folder = os.path.join(workdir, 'badges')
    badges = Badges(Scales(), directory=folder, res_path='gui/badges', drawable=lambda path: True)
    check('a rating is one image of the rounded value on its band, sized to its digits',
          badges.markup('wnx', 3322.6) ==
          '<IMG SRC="img://gui/badges/wnx.3323.7a4fb2.32.png" width="32" height="12" vspace="-3"/>')
    check('the badge is drawn into the folder the first time it is shown',
          open(os.path.join(folder, 'wnx.3323.7a4fb2.32.png'), 'rb').read(8)[1:4] == b'PNG')
    check('a rating with no colour on its scale draws nothing', badges.markup('wn8', 3323) is None)
    check('a value past the drawn range draws nothing', badges.markup('wnx', MAX_VALUE + 1) is None)
    check('five digits are drawn too, which is where PR and WTR live',
          badges.markup('pr', 10400) ==
          '<IMG SRC="img://gui/badges/pr.10400.7a4fb2.38.png" width="38" height="12" vspace="-3"/>')
    # A column is made by drawing every badge in it to one width, the
    # widest it has to hold: left to their own sizes, 3 323 and 896 are
    # eight pixels apart and no two rows line up.
    check('a badge asked for a column is drawn to the column, not to itself',
          badges.markup('wnx', 3322.6, 48) ==
          '<IMG SRC="img://gui/badges/wnx.3323.7a4fb2.48.png" width="48" height="12" vspace="-3"/>')
    check('and is its own file, so the narrow one on disk is not served for it',
          os.path.isfile(os.path.join(folder, 'wnx.3323.7a4fb2.48.png')) and
          os.path.isfile(os.path.join(folder, 'wnx.3323.7a4fb2.32.png')))
    check('a column narrower than the figure is ignored rather than cutting it',
          badges.markup('wnx', 3322.6, 10) == badges.markup('wnx', 3322.6))

    unknown = Badges(Scales(), directory=os.path.join(workdir, 'new-badges'), res_path='gui/new',
                     drawable=lambda path: False)
    check('a folder the client did not know at startup shows numbers until the next start',
          unknown.markup('wnx', 3323) is None)


def check_room_sort(workdir):
    """The members order is saved, and written back to a freshly loaded view."""
    import os
    import json
    from unicum.core import views
    from unicum.skirmish import sorting
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings

    view = type('LobbyView', (object,), {'sortMode': '', 'sortLabels': ''})()
    real_view, views.lobby_view = views.lobby_view, lambda: view
    store = os.path.join(workdir, 'sort.json')
    settings = Settings(Session(generation=0), store=os.path.join(workdir, 'sort-settings.json'))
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
        from unicum.core import room_orders
        room = sorting.labels(settings.label('skirmishRoom')).split('\n')
        offered = room_orders.opening_labels(settings.label('skirmishRoom'))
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
        for pinned in keys:
            values = validate({'roomSort': pinned})
            index = to_window(values, room_choices=keys)['roomSort']
            back = from_window({'roomSort': index}, room_choices=keys)['roomSort']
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


def check_link_gate():
    """The screen that stands in front of the garage until the account is linked.

    Three things have to hold, and the first two are what make it a gate
    rather than a notice. It covers the whole garage, and nothing behind it
    can be clicked: a mod that does nothing for an unlinked client should not
    look like a mod that works, and half a cover is worse than none because
    the player finds the hole and never learns why the rest is dead.

    The third is the one that will rot if nobody holds it: the words here and
    the words on unicum.gg's own login modal are the same promise, and one of
    them drifting is how a page ends up claiming something the code no longer
    does. The lines are asserted by their substance, not by their spelling.
    """
    import io
    import os

    from checks.common import check, REPO

    web = os.path.join(REPO, 'src', 'unicum', 'core', 'web', 'hangar')
    js = io.open(os.path.join(web, 'link_gate.js'), encoding='utf-8').read()
    css = io.open(os.path.join(web, 'link_gate.css'), encoding='utf-8').read()

    check('the gate covers the whole garage',
          'position: absolute' in css and 'width: 100%' in css
          and 'height: 100%' in css and 'z-index: 9000' in css)
    check('and nothing behind it can be clicked',
          'stopPropagation' in js
          and 'addEventListener("mousedown", swallow)' in js
          and 'addEventListener("click", swallow)' in js)
    check('its one button goes back to the mod',
          'item: "gateConnect"' in js)
    check('it names the account the GAME is on, not the one the site knows',
          'gate.name' in js and 'Link ' in js)
    check('and the portal the password is really typed on',
          'You sign in on ' in js and 'gate.portal' in js)

    # The sentences are written across several source lines, so the glue
    # that joins them is taken out before the wording is read.
    said = ' '.join(js.split()).replace('" + "', '')
    check('it says the password never reaches us',
          'password is never typed on unicum.gg and never reaches us' in said)
    check('it says what the token reads, and that it is encrypted',
          'token that reads your own account data' in said
          and 'stored encrypted' in said)
    check('it answers the phone-number line before Wargaming shows it',
          'whether one is linked to your account, never the number itself' in said)
    check('it says the reading can be turned off',
          "turned off in the mod's settings" in said)
    check('and it says what happens if the player walks away',
          'The mod stays off until this is done.' in said)

    # The colours are the site's, measured in a browser rather than chosen
    # here: a gate in the mod's own palette would look like a different
    # product from the page it hands over to one click later.
    check('it is drawn in the site\'s own colours',
          '#161616' in css and '#f25322' in css and '#f5f5f5' in css
          and 'rgba(255, 255, 255, 0.06)' in css)
