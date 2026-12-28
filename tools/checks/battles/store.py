# -*- coding: utf-8 -*-
"""The store on disk: which battles are still worth asking the client about,
what the server's answer lets the client forget, and the queue file itself."""
from __future__ import absolute_import

import os
import shutil
import tempfile

from checks.common import check


def check_battle_claims():
    """Which battles are still worth asking the client about, and which are spent.

    The gap these cover: the client only posts a battle's results when it SHOWS
    them, so a player who queues straight back up without the results window
    opening leaves a battle this module never hears of. Two of nine went that
    way in one afternoon. The arena id is therefore written down when the battle
    starts and the results are asked for at the garage.
    """
    from unicum.core.battles.store import (_CLAIM_DEADLINE, _MAX_CLAIMS, claimable,
                                      spent)

    now = 1000000.0
    played = {
        'fresh': {'at': now - 60, 'asked': 0},
        'asked': {'at': now - 120, 'asked': 2},
        'done': {'at': now - 180, 'asked': 1},
        'queued': {'at': now - 240, 'asked': 1},
        'old': {'at': now - _CLAIM_DEADLINE - 1, 'asked': 0},
        'exhausted': {'at': now - 300, 'asked': _MAX_CLAIMS},
    }
    wanted = claimable(played, ['done'], set(['queued']), now)

    check('a battle nobody showed us is asked about',
          'fresh' in wanted and 'asked' in wanted)
    check('a battle already answered for is not asked about again',
          'done' not in wanted)
    check('nor is one already waiting in the queue', 'queued' not in wanted)
    check('a battle too old to be ingested is left alone', 'old' not in wanted)
    check('and one asked about too often is given up on',
          'exhausted' not in wanted)
    # Oldest first, so a backlog drains in the order it was played rather than
    # letting the newest battle starve the rest.
    check('the oldest still-wanted battle goes first',
          wanted == ['asked', 'fresh'])

    gone = set(spent(played, ['done'], set(['queued']), now))
    check('what is written down is forgotten',
          'done' in gone and 'queued' in gone)
    check('so is what nobody will ever answer for',
          'old' in gone and 'exhausted' in gone)
    check('and what is still owed is kept',
          'fresh' not in gone and 'asked' not in gone)
    check('nothing is both worth asking about and spent',
          not (set(wanted) & gone))


def check_battle_answer():
    """What the server said, and what the client is therefore allowed to forget.

    This is where the worst defect of the first version lived: the client read
    counts, so an HTML error page served with a 200 parsed as "nothing was
    stored" and the whole queue -- the only copy of those battles -- was
    deleted in one flush.
    """
    from unicum.core.battles.store import read_answer, settled

    check('an answer naming what it did is read',
          read_answer('{"stored": ["1", "2"], "known": ["3"], "rejected":'
                      ' [{"arenaUniqueId": "9", "reason": "not_a_player"}]}')
          == (['1', '2'], ['3'], [('9', 'not_a_player')]))
    check('an answer that stored nothing is still an answer',
          read_answer('{"stored": [], "known": [], "rejected": []}') == ([], [], []))

    # Each of these used to read as "the server stored nothing", which the
    # caller acted on by emptying the queue.
    check('an HTML page served with a 200 is not an answer',
          read_answer('<html><body>Sign in</body></html>') is None)
    check('an empty body is not an answer', read_answer('') is None)
    check('nothing at all is not an answer', read_answer(None) is None)
    check('a JSON body that names none of the three lists is not an answer',
          read_answer('{"ok": true}') is None and read_answer('[]') is None)
    check('counts alone are not an answer, which is what they used to be',
          read_answer('{"stored": 2, "known": 1}') is None)

    one, two, three = ({'arenaUniqueId': '1'}, {'arenaUniqueId': '2'},
                       {'arenaUniqueId': '3'})
    check('only what the server named leaves the queue',
          settled([one, two, three], ['1']) == [two, three])
    # A battle the server has told us it will not take is one we would
    # otherwise offer for ever, so it is settled like an accepted one.
    check('a refused battle is settled too, not retried for ever',
          settled([one, two], ['1', '2']) == [])
    check('a battle the answer did not mention is kept',
          settled([one, two], []) == [one, two])


def check_battle_queue():
    """The file on disk: appended a line at a time, never rewritten on the event."""
    from unicum.core.battles.store import (QUEUE, _MAX_QUEUED, append_queued,
                                      load_queue, queued, save_queue)

    workdir = tempfile.mkdtemp(prefix='unicum-battles-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        check('an empty store reads as an empty queue', load_queue() == [])
        append_queued({'arenaUniqueId': '1', 'mapName': 'a', 'account': '7'})
        append_queued({'arenaUniqueId': '2', 'mapName': 'b', 'account': '7'})
        check('appended battles read back in order',
              [row['arenaUniqueId'] for row in load_queue()] == ['1', '2'])
        # Appending is what keeps this off the thread that draws the game: it
        # must not read or rewrite what is already there.
        check('appending leaves the earlier lines alone',
              open(QUEUE, 'rb').read().count(b'\n') == 2)
        with open(QUEUE, 'ab') as handle:
            handle.write(b'{"arenaUniqueId": "3", "mapN')
        check('a line torn by a crash costs only itself',
              [row['arenaUniqueId'] for row in load_queue()] == ['1', '2'])
        save_queue([{'arenaUniqueId': '2', 'account': '7'}])
        check('a rewrite keeps exactly what it was given',
              [row['arenaUniqueId'] for row in load_queue()] == ['2'])

        # A battle written before battles named their account cannot be
        # attributed, and sending it under whoever signs in next is the defect
        # the name exists for. It is dropped, and the file rewritten so the
        # next start does not read it again.
        append_queued({'arenaUniqueId': '9', 'mapName': 'c'})
        check('a battle with no account on it is let go of, not sent',
              [row['arenaUniqueId'] for row in load_queue()] == ['2'])
        check('and it is off the disk, not read again at every start',
              len(open(QUEUE, 'rb').read().splitlines()) == 1)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)

    one = {'arenaUniqueId': '1'}
    two = {'arenaUniqueId': '2'}
    check('a battle joins the queue', queued([], one) == [one])
    check('the same battle twice is still one battle', queued([one], dict(one)) == [one])
    check('the queue keeps its order', queued([one], two) == [one, two])

    full = [{'arenaUniqueId': str(n)} for n in range(_MAX_QUEUED)]
    fresh = {'arenaUniqueId': 'new'}
    check('a full queue stays at its cap and drops its oldest, never the newest',
          len(queued(full, fresh)) == _MAX_QUEUED
          and queued(full, fresh)[0] == {'arenaUniqueId': '1'}
          and queued(full, fresh)[-1] == fresh)
    check('a battle already queued costs nobody their place',
          queued(full, dict(full[0]))[0] == {'arenaUniqueId': '1'}
          and len(queued(full, dict(full[0]))) == _MAX_QUEUED)
