# -*- coding: utf-8 -*-
"""The reporter on the wire: the patch on the client's own results and the
in-flight guard, what an announced battle does and must not do, and the blame
a refused body earns so one battle never stops the queue behind it."""
from __future__ import absolute_import

import os
import shutil
import tempfile

from checks.common import check
from checks.battles._helpers import (RESULTS, _Announcement, _FakeSession,
                                     _Link, _Settings, _with_arena_cache,
                                     _with_message_types, _with_player_account)


def check_announced_battles():
    """What happens when the server announces a battle, and when it must not.

    The point of these: asking the results cache the instant a battle is
    announced aims straight at the client's own request for the same battle.
    The cache serves one at a time and answers the loser `RES_COOLDOWN`, which
    is -5, and the client reads any negative code as failure and calls
    `hideBattleResults()`. Our request would close the player's results
    screen (issue #5), and the announcement lands about when that screen opens
    by itself.
    """
    from unicum.core.battles.claiming import _ANNOUNCED_DELAY, _is_battle_results
    from unicum.core.battles.reporter import Reporter

    # Random is 2; every other mode registers past the base enum while the
    # client starts, so 157 is as real a battle result type as 2 is.
    _with_message_types({1: 2, 22: 157, 43: 160})

    check('a random battle announcement is recognised',
          _is_battle_results(_Announcement(2, '111')))
    check('so is a mode that registered its own type',
          _is_battle_results(_Announcement(157, '222')))
    check('an unrelated service channel message is not',
          not _is_battle_results(_Announcement(5, '333')))
    check('nor is a message with no type at all',
          not _is_battle_results(object()))

    workdir = tempfile.mkdtemp(prefix='unicum-announced-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        session = _FakeSession()
        reporter = Reporter(session, _Settings(), link=None)

        reporter._on_announced(None, _Announcement(2, '444'))
        check('an announced battle is not asked for in the same breath',
              len(session.scheduled) == 1
              and session.scheduled[0][0] == _ANNOUNCED_DELAY)
        check('and nothing was asked of the client yet', not reporter._asking)

        # A battle already written down is not asked about when its
        # announcement turns up a second time.
        # A list, not a set: it is capped at _MAX_SETTLED and kept in order.
        reporter._settled.append('555')
        reporter._on_announced(None, _Announcement(2, '555'))
        session.scheduled[-1][1]()
        check('a battle already settled asks for nothing',
              '555' not in reporter._asking)

        # The one case that is both free and certain: the client already holds
        # the results, so the postResult patch has had them or is about to,
        # and no request of ours can close the player's screen. Faked at
        # `_client_has` because the real one needs the client's dependency
        # container, and what is under test is what the reporter does with
        # the answer rather than how it is obtained.
        import unicum.core.battles.claiming as module
        held = module._client_has
        module._client_has = lambda arena_id: True
        try:
            reporter._ask_cache('777')
            check('a battle the client already holds asks for nothing',
                  '777' not in reporter._asking)

            # And when it does not hold them, the account still has to be the
            # player: the announcement can arrive before the garage, and the
            # cache lives on the Account. That battle is left to `_claim`
            # rather than lost.
            module._client_has = lambda arena_id: False
            _with_player_account(False)
            reporter._ask_cache('888')
            check('an announcement before the garage is left to the next claim',
                  '888' not in reporter._asking)
        finally:
            module._client_has = held

        # Off means off here too: a player not sharing battles is not asked
        # about on the strength of an announcement.
        quiet = Reporter(_FakeSession(), _Settings(sends=False), link=None)
        quiet._ask_cache('666')
        check('sharing switched off asks for nothing', not quiet._asking)

        # And unticking the box drops what was waiting rather than parking
        # it: `flush` already refuses to send it, so left on disk it would
        # go out the moment somebody ticked the box again -- battles played
        # while the player had said no. But only THIS account's battles: the
        # queue holds rows for whoever played them on a shared client, and
        # another account's unsent battles are theirs to drop by their own no,
        # not this one's. `sending` already sends each row only to the account
        # that played it; the drop honours the same ownership.
        from unicum.core.battles.store import load_queue, save_queue
        settings = _Settings()
        turning = Reporter(_FakeSession(), settings, link=_Link('7'))
        turning._queue = [{'arenaUniqueId': '777', 'account': '7'},
                          {'arenaUniqueId': '888', 'account': '9'}]
        save_queue(turning._queue)
        settings.tell(True)
        check('a change that is not the box leaves the queue alone',
              len(turning._queue) == 2 and len(load_queue()) == 2)
        settings.tell(False)
        check('unticking the battles box drops this account\'s unsent battles',
              [row['arenaUniqueId'] for row in turning._queue] == ['888']
              and [row['arenaUniqueId'] for row in load_queue()] == ['888'])
        check('and leaves another account\'s for it to send under its own link',
              turning._queue == [{'arenaUniqueId': '888', 'account': '9'}])
        settings.tell(True)
        check('and ticking it back brings nothing of this account\'s back',
              [row['arenaUniqueId'] for row in turning._queue] == ['888'])
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_battle_reporter():
    """The patch on the client's own results, and the in-flight guard."""
    from unicum.core.battles.reporter import Reporter
    from unicum.core.battles.sending import _BUSY_DEADLINE, _seconds

    workdir = tempfile.mkdtemp(prefix='unicum-reporter-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        _with_arena_cache()
        session = _FakeSession()
        reporter = Reporter(session, _Settings(), link=None)

        # The client's own postResult, which every mode passes through and
        # whose return value requestResults reads as "were the results
        # posted". A wrapper that swallowed it, or that let our own work
        # raise, would make the client believe the battle never arrived.
        class FakeService(object):
            def postResult(self, result, needToShowUI=True):
                return 'the client answer'

        wrapped = reporter._wrap_post(FakeService.postResult.__func__
                                      if hasattr(FakeService.postResult, '__func__')
                                      else FakeService.postResult)
        service = FakeService()
        check('the client\'s own answer is handed back untouched',
              wrapped(service, RESULTS, True) == 'the client answer')
        check('one battle reached the queue through the patch',
              [row['arenaUniqueId'] for row in reporter._queue] == ['19011738950705142'])
        check('the same results again do not queue it twice',
              wrapped(service, RESULTS, True) == 'the client answer'
              and len(reporter._queue) == 1)

        # Results the extractor cannot read must not stop the client.
        check('unreadable results still let the client post',
              wrapped(service, None, True) == 'the client answer'
              and len(reporter._queue) == 1)

        # A battle the server has already answered for: the client reposts
        # when the player opens it from the notification centre.
        reporter._queue = []
        reporter._settled = ['19011738950705142']
        wrapped(service, RESULTS, True)
        check('a battle the server already took is not queued again',
              reporter._queue == [])

        # The in-flight guard. Every release of it lives in a callback, and
        # the WGNI token requester is a one-slot singleton shared with the
        # loadout upload, so one overlap used to stop this client for good.
        reporter._busy_since = None
        check('nothing in flight means free', reporter._free(1000.0) is True)
        reporter._busy_since = 1000.0
        check('a flush in flight blocks another', reporter._free(1001.0) is False)
        check('one that has run past the deadline does not block for ever',
              reporter._free(1000.0 + _BUSY_DEADLINE + 1) is True)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)

    check('the server\'s own Retry-After is preferred',
          _seconds({'Retry-After': '42'}) == 42
          and _seconds({'retry-after': 42}) == 42)
    check('a nonsense Retry-After falls back to our own wait',
          _seconds({'Retry-After': 'soon'}) is None
          and _seconds({'Retry-After': '0'}) is None
          and _seconds({'Retry-After': '999999'}) is None
          and _seconds(None) is None)


def check_battle_blame():
    """A refusal the body earned costs one battle, never the queue behind it.

    Measured, not imagined: one vehicle in one skirmish arrived without a
    `typeCompDescr`, the server refused the lot it travelled in with a 400,
    and because a 400 was handled like a dropped connection the same lot went
    out at every garage and was refused every time. Thirty-five innocent
    battles sat behind it for a day, and the only clue was a warning that did
    not even carry the server's reason.
    """
    from unicum.core.battles.reporter import Reporter
    from unicum.core.battles.sending import _BATCH, _PAYLOAD_FAULTS

    workdir = tempfile.mkdtemp(prefix='unicum-blame-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        _with_arena_cache()
        reporter = Reporter(_FakeSession(), _Settings(), link=None)

        # Standing in for the wire, and recording the queue each attempt saw.
        sent = []
        reporter._post = lambda: sent.append(len(reporter._queue))

        rows = [{'arenaUniqueId': str(n)} for n in range(1, 6)]
        reporter._queue = list(rows)
        reporter._settled = []

        # A batch refused as a unit says nothing about which battle did it, so
        # nothing may be dropped on that answer alone.
        reporter._blame(rows, 400, '{"error":"invalid_body"}')
        check('a refused batch costs no battle yet',
              [row['arenaUniqueId'] for row in reporter._queue]
              == ['1', '2', '3', '4', '5'])
        check('a refused batch narrows to one battle per request',
              reporter._batch == 1)
        check('and goes back out at once, not at the next garage', sent == [5])

        # Alone and still refused: this one is the cause, and no later garage
        # will take it. Keeping it would stop the four behind it for good.
        reporter._blame(rows[:1], 400, '{"error":"invalid_body"}')
        check('a battle refused on its own leaves the queue',
              [row['arenaUniqueId'] for row in reporter._queue]
              == ['2', '3', '4', '5'])
        check('it is written down so it is never declared again',
              reporter._settled == ['1'])
        check('the batch goes back to full size once it is gone',
              reporter._batch == _BATCH)
        check('and the battles behind it leave immediately', sent == [5, 4])

        # A battle with no id cannot be remembered, only dropped: `None` in
        # the settled list would match the next battle that has no id either.
        reporter._queue = [{'mapName': 'nowhere'}, {'arenaUniqueId': '9'}]
        reporter._settled = []
        reporter._blame([{'mapName': 'nowhere'}], 400, 'no id')
        check('a battle with no id is dropped without being remembered',
              reporter._queue == [{'arenaUniqueId': '9'}]
              and reporter._settled == [])

        # The whole point of the distinction. An outage is not the battles'
        # fault and must not cost a single one, which is why this is a list of
        # two codes and not a test on the 4xx range.
        check('an outage never blames the battles',
              not [code for code in (401, 403, 404, 429, 500, 502, 503)
                   if code in _PAYLOAD_FAULTS])
        check('a body refused for what it says, or for its size, does',
              400 in _PAYLOAD_FAULTS and 413 in _PAYLOAD_FAULTS)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)
