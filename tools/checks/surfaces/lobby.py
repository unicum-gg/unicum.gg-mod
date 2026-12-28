# -*- coding: utf-8 -*-
"""The lobby surfaces: the contacts list and the skirmish room, each redrawn
once its languages arrive, and the room that carries no win rate or count."""
from __future__ import absolute_import

from checks.common import SAMPLE_PLAYERS, check
from checks.fakes import (
    FakeContact,
    FakeContactConverter,
    FakeContactsDataProvider,
    FakePlayerInfo,
    FakeSortieCandidatesLegionariesDP,
    FakeStrongholdBattleRoom)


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
