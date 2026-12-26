# -*- coding: utf-8 -*-
"""Checks for the replay archive: what is copied, what is offered, and when.

The property worth protecting here is an ORDER, not a timing. A copy is made as
soon as the client's file exists, because the default setting writes every
battle to `replay_last_battle.wotreplay` and overwrites the one before it, but
the copy is not OFFERED until the battle's own results have reached the server:
a replay whose battle has no row yet is refused, and that refusal used to be
read as a verdict and delete the player's only copy. Three battles went that
way in one evening, on a race the replay won by two to seventeen seconds and
lost exactly once, by 137 milliseconds.
"""

import os
import shutil
import tempfile
import time

from checks.common import check


class _Session(object):
    """Enough of the session for the uploader, remembering what it was asked."""

    def __init__(self):
        self.subscribed = []
        self.scheduled = []
        self.fetched = []

    def subscribe(self, event, handler):
        self.subscribed.append(handler)
        return handler

    def callback(self, delay, func):
        self.scheduled.append((delay, func))

    def repeat(self, period, func):
        self.scheduled.append((period, func))

    def fetch(self, url, callback, **kwargs):
        self.fetched.append((url, callback, kwargs))


class _Settings(object):
    """The box, and the one listener the uploader registers on it.

    `on_change` is how unticking reaches the uploader at all: the real store
    notifies every listener on every change, and the uploader tells a falling
    edge from the rest. `tell()` is that notification, so a check can turn the
    box off the way a player does.
    """

    def __init__(self, sends=True):
        self.sends = sends
        self.listeners = []

    def sends_replays(self):
        return self.sends

    def on_change(self, listener):
        self.listeners.append(listener)

    def tell(self, sends):
        self.sends = sends
        for listener in list(self.listeners):
            listener()


class _Link(object):
    """The account signed in and the secret that belongs to it, together.

    One object for both, as `GameLink` hands them over, so a check cannot
    pass on a mod that reads the account from one place and the secret from
    another -- which is exactly the defect Wargaming's review named.
    """

    def __init__(self, account='7'):
        self.signed_in = account
        self._secrets = {'7': 'a-secret', '9': 'another-secret'}

    @property
    def secret(self):
        return self._secrets.get(self.signed_in)

    def credential(self):
        return self.signed_in, self._secrets.get(self.signed_in)

    def sign_in(self, account):
        self.signed_in = account


def _uploader(entries, wanted=None):
    """An uploader holding `entries`, with nothing of its own on disk."""
    from unicum.core.replays.uploader import Uploader
    up = Uploader(_Session(), _Settings(), _Link())
    up._queue = list(entries)
    up._wanted = dict(wanted or {})
    return up


def _copy(arena_id, started_at, tries=None, account='7'):
    entry = {'arenaUniqueId': arena_id,
             'startedAt': started_at,
             'account': account,
             'file': 'copy-%s' % arena_id}
    if tries is not None:
        entry['tries'] = tries
    return entry


def check_replays_follow_the_battles():
    """A replay is never sent without the battle it belongs to.

    It is sent AS PART of one: the battle is written down, that is what makes
    its file wanted, and the site asks for the file against the battle it
    already holds. So the two boxes are not independent, whatever the window
    shows, and the gate says so rather than leaving it to be rediscovered in
    `battles/reporter.offer`.

    The box keeps the player's own answer either way: putting the battles
    back puts the replays back as they left them.
    """
    from unicum.core.settings import Settings, validate

    def answering(uploads):
        settings = Settings.__new__(Settings)
        settings._values = validate({'uploads': {'7': uploads}})
        settings.account = lambda: '7'
        return settings

    check('an account that answered nothing sends neither',
          not answering({}).sends_replays() and not answering({}).sends_battles())
    check('the replays alone are not sent with the battles off',
          not answering({'battles': False, 'replays': True}).sends_replays())
    check('and the battles do not drag a refused replay back',
          not answering({'battles': True, 'replays': False}).sends_replays())
    check('the battles are not touched by the replay box',
          answering({'battles': True, 'replays': False}).sends_battles())


def check_replay_answers():
    """Which answers end a copy's life, and which only mean "not yet"."""
    from unicum.core.replays.uploader import Uploader

    # The regression this file exists for. `unknown_battle` in FINAL is what
    # deleted three replays: it is the server saying it holds no row for this
    # battle, which is a statement about when we asked and not about the battle.
    check('unknown_battle is not final',
          'unknown_battle' not in Uploader.FINAL)
    check('unknown_battle only means not yet',
          'unknown_battle' in Uploader.PENDING)
    # The ones that really are verdicts stay verdicts.
    check('a replay already stored is done with',
          'already_stored' in Uploader.FINAL)
    check('an archive that keeps nothing closes the whole queue',
          'not_collected' in Uploader.CLOSED and 'archive_full' in Uploader.CLOSED)
    # `not_this_battle` condemns the COPY, not the battle: the client rewrites
    # `replay_last_battle.wotreplay` between the id being read out of it and the
    # file being copied, so the copy can hold the next battle. It sat in FINAL,
    # and a copy taken a second too late lost the replay for good.
    check('a copy of the wrong battle is not the end of the battle',
          'not_this_battle' not in Uploader.FINAL
          and 'not_this_battle' in Uploader.RETAKE)
    families = (Uploader.FINAL, Uploader.PENDING, Uploader.CLOSED, Uploader.RETAKE)
    every = [one for family in families for one in family]
    check('no answer is read two ways at once',
          len(every) == len(set(every)))


def check_replay_wrong_copy():
    """A copy of another battle goes, and the battle is looked for again."""
    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        entry = _copy('7', now)
        up = _uploader([entry, _copy('8', now)])
        up._wrong_copy(entry)
        check('the wrong copy is dropped',
              [row['arenaUniqueId'] for row in up._queue] == ['8'])
        check('but the battle is wanted again, so the disk is searched afresh',
              up._wanted.get('7', {}).get('at') == now)
        # And still owed to the account that played it. Without the name the
        # file found next would be copied for whoever is signed in then, which
        # is what Wargaming's review asked for on 2026-12-11: "keep the
        # original account on any retry".
        check('and it is still owed to the account that played it',
              up._wanted.get('7', {}).get('account') == '7')
        bare = dict(_copy('11', now))
        bare.pop('account')
        up._queue = [bare]
        up._wrong_copy(bare)
        check('a wrong copy with no account on it is not looked for again',
              '11' not in up._wanted)
        check('and the pass ends rather than sending the same bytes again',
              up._busy_since is None)

        # Without a start time there is nothing to re-register under, and
        # inventing one would put a deadline on a battle we cannot date.
        bare = {'arenaUniqueId': '9', 'file': 'copy-9'}
        up = _uploader([bare])
        up._wrong_copy(bare)
        check('a copy with no start time is dropped and not re-wanted',
              up._queue == [] and up._wanted == {})
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_replay_confirmation():
    """A copy is offered only once its battle has been named by the server."""
    from unicum.core.replays.uploader import _AFTER_CONFIRMED

    now = int(time.time())
    up = _uploader([_copy('1', now), _copy('2', now)])

    check('nothing is offered before any battle is named', up._next() is None)
    check('and every copy is still there', len(up._queue) == 2)

    up.confirm(['2'])
    chosen = up._next()
    check('a named battle is offered from behind the queue head as well',
          chosen is not None and chosen['arenaUniqueId'] == '2')
    check('one unnamed battle does not park the copies behind it',
          len(up._queue) == 2)

    # The ids arrive off a JSON answer, where a 19-digit arena id may well have
    # come back as a number rather than as text.
    up.confirm([1])
    check('an id is the same id whether it arrives as text or as a number',
          up._next()['arenaUniqueId'] == '1')

    up = _uploader([_copy('9', now)], wanted={'9': now})
    up.confirm(['9'])
    check('a confirmation schedules the sending, not another collection',
          any(delay == _AFTER_CONFIRMED for delay, _ in up._session.scheduled))

    up = _uploader([], wanted={'9': now})
    up.confirm(['9'])
    check('a battle named before its copy exists schedules nothing yet',
          up._session.scheduled == [])


class _Answered(object):
    """The client's response object, cut to what `answered` reads off it."""

    def __init__(self, code=200, body=None):
        self.responseCode = code
        self.body = body


def check_replays_go_to_the_account_that_played_them():
    """A replay copied for one account is never sent under another's link.

    The same defect as the battles it rides with, on a file: the queue and the
    list of battles still wanted both outlive the session that filled them,
    and the upload is signed with the link of whoever is signed in when it
    goes out. The mod ships an account selector on the login screen, so the
    switch is one click.

    Driven account by account: what the session was asked to send is counted,
    and what is copied off disk is counted too.
    """
    # The client is in the garage here: `helpers.isPlayerAccount` is shared
    # between checks through sys.modules, and an upload refuses to continue
    # into a battle (`runtime/lobby.in_the_lobby`).
    import sys, types as _modules
    _helpers = sys.modules.get('helpers') or _modules.ModuleType('helpers')
    sys.modules['helpers'] = _helpers
    _helpers.isPlayerAccount = lambda: True
    import os
    import shutil
    import tempfile
    from unicum.core.replays.uploader import Uploader

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        session, link = _Session(), _Link('7')
        up = Uploader(session, _Settings(), link)
        up._queue = [_copy('1', now, account='7'), _copy('2', now, account='9')]
        up._known = set(['1', '2'])

        check('the account signed in sends its own copy',
              up._next('7').get('arenaUniqueId') == '1')
        check('and never the copy another account made',
              up._next('9').get('arenaUniqueId') == '2')

        # What a battle offered by one account is waited for under.
        up._wanted = {}
        up.offer('33', now)
        check('a battle is waited for under the account that played it',
              up._wanted.get('33', {}).get('account') == '7')
        link.sign_in('9')
        up.offer('44', now)
        check('and the next account signs its own the same way',
              up._wanted.get('44', {}).get('account') == '9')
        link.sign_in(None)
        up.offer('55', now)
        check('a battle offered with nobody signed in is not waited for',
              '55' not in up._wanted)

        # The collection pass: it must not copy somebody else's file for the
        # account that happens to be at the garage.
        link.sign_in('9')
        up._queue = []
        up._wanted = {'33': {'at': now, 'account': '7'}}
        up._collect()
        check('the pass leaves a battle of the other account waiting for it',
              '33' in up._wanted and up._queue == [])
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_box_off_drops_only_the_account_that_set_it():
    """One account turning the box off keeps another account's copies.

    Wargaming's review, 2026-12-23: "replay cleanup can remove pending
    uploads for other accounts on the same installation ... remove only the
    pending entries and staged copies belonging to the account whose sharing
    is disabled." The queue, the wanted list and the staged files all outlive
    the session that filled them and hold more than one account's battles, so
    the cleanup a falling box triggers has to name the account whose box fell
    and leave every other account's data exactly where it was.

    Both cleanup paths are driven here: `_on_setting`, which the falling box
    reaches through `on_change`, and the collector's own short-circuit when it
    finds the signed-in account's box already off.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.replays.uploader import Uploader

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        mine = os.path.join(workdir, 'copy-1')
        theirs = os.path.join(workdir, 'copy-2')
        for path in (mine, theirs):
            with open(path, 'wb') as handle:
                handle.write(b'replay')
        session, settings, link = _Session(), _Settings(), _Link('7')
        up = Uploader(session, settings, link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': now, 'account': '7', 'file': mine},
                     {'arenaUniqueId': '2', 'startedAt': now, 'account': '9', 'file': theirs}]
        up._wanted = {'33': {'at': now, 'account': '7'},
                      '44': {'at': now, 'account': '9'}}

        # Account 7, signed in, unticks the box.
        settings.tell(False)
        check('the box off drops the signed-in account\'s copy',
              [row['arenaUniqueId'] for row in up._queue] == ['2'])
        check('and deletes the signed-in account\'s staged file',
              not os.path.exists(mine))
        check('but the other account\'s copy is left on disk',
              os.path.exists(theirs))
        check('and the other account\'s queue entry is left in place',
              len(up._queue) == 1 and up._queue[0]['account'] == '9')
        check('the signed-in account\'s wanted battle is dropped',
              '33' not in up._wanted)
        check('the other account\'s wanted battle is kept',
              up._wanted.get('44', {}).get('account') == '9')

        # The collector's own sharing-off short-circuit scopes the same way.
        up._wanted = {'33': {'at': now, 'account': '7'},
                      '44': {'at': now, 'account': '9'}}
        up._collect()
        check('the collector drops only the signed-in account\'s wanted battles',
              list(up._wanted.keys()) == ['44'])

        # Nobody signed in: there is no owner to act for, so nothing is removed.
        link.sign_in(None)
        up._queue = [{'arenaUniqueId': '2', 'startedAt': now, 'account': '9', 'file': theirs}]
        up._wanted = {'44': {'at': now, 'account': '9'}}
        up._sending = True
        settings.tell(False)
        check('a falling box with no account signed in removes nothing',
              len(up._queue) == 1 and '44' in up._wanted and os.path.exists(theirs))
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_closed_archive_drops_only_that_account():
    """A full or closed archive for one account keeps another's copies.

    Wargaming's review, 2026-12-23: a refusal because the replay archive is
    full or the replay was not collected cleared the pending replays and staged
    copies of EVERY account on the computer, and paused them all. `_drop_all`
    now names the account that owned the refused upload (read off its entry, so
    a switch before the response lands does not move it), drops only that
    account's copies and wanted battles, and pauses only that account.
    """
    import os
    import shutil
    import tempfile

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        mine = os.path.join(workdir, 'copy-1')
        theirs = os.path.join(workdir, 'copy-2')
        for path in (mine, theirs):
            with open(path, 'wb') as handle:
                handle.write(b'replay')
        up = _uploader(
            [{'arenaUniqueId': '1', 'startedAt': now, 'account': '7', 'file': mine},
             {'arenaUniqueId': '2', 'startedAt': now, 'account': '9', 'file': theirs}],
            wanted={'33': {'at': now, 'account': '7'},
                    '44': {'at': now, 'account': '9'}})

        up._drop_all('archive_full', '7')
        check('the refused account\'s copy is dropped',
              [row['arenaUniqueId'] for row in up._queue] == ['2'])
        check('and its staged file is deleted', not os.path.exists(mine))
        check('the other account\'s copy is kept on disk', os.path.exists(theirs))
        check('the other account\'s queue entry is left in place',
              up._queue[0]['account'] == '9')
        check('the refused account\'s wanted battle is dropped', '33' not in up._wanted)
        check('the other account\'s wanted battle is kept',
              up._wanted.get('44', {}).get('account') == '9')
        check('only the refused account is paused',
              up._quiet_for('7') > time.time() and up._quiet_for('9') == 0.0)

        # A response with no account to attribute drops nothing at all.
        up2 = _uploader([{'arenaUniqueId': '5', 'startedAt': now, 'account': '9',
                          'file': theirs}], wanted={'44': {'at': now, 'account': '9'}})
        up2._drop_all('not_collected', None)
        check('a refusal with no account named drops nothing',
              len(up2._queue) == 1 and '44' in up2._wanted and up2._quiet_for('9') == 0.0)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_box_off_is_caught_after_an_account_switch():
    """A second account turning its box off after a switch still has its copies dropped.

    The falling edge used to be read from one shared flag: account 7 turning
    sharing off left it false, so when account 9 then signed in and turned its
    own box off, the uploader saw false following false, found no edge, and left
    9's staged copy on disk -- ready to upload if 9 re-enabled. CodeRabbit
    flagged it on 2026-12-23. The flag is per account now, defaulting to on, so
    9's own off is a falling edge whatever the account before it did.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.replays.uploader import Uploader

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        seven = os.path.join(workdir, 'copy-7')
        nine = os.path.join(workdir, 'copy-9')
        for path in (seven, nine):
            with open(path, 'wb') as handle:
                handle.write(b'replay')
        session, settings, link = _Session(), _Settings(), _Link('7')
        up = Uploader(session, settings, link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': now, 'account': '7', 'file': seven},
                     {'arenaUniqueId': '2', 'startedAt': now, 'account': '9', 'file': nine}]
        up._wanted = {'71': {'at': now, 'account': '7'},
                      '91': {'at': now, 'account': '9'}}

        # Account 7, signed in with the box on, turns it off: its own goes.
        settings.tell(False)
        check('the first account\'s copy is dropped on its own box off',
              [row['arenaUniqueId'] for row in up._queue] == ['2'] and not os.path.exists(seven))
        check('and the second account\'s copy is left alone', os.path.exists(nine))

        # Account 9 signs in with the box on, then turns it off. The shared flag
        # is still the first account's off; per account, 9 defaults to on, so
        # this is a falling edge for 9.
        link.sign_in('9')
        settings.sends = True
        settings.tell(False)
        check('the second account\'s copy is dropped when it turns its own box off',
              up._queue == [] and not os.path.exists(nine))
        check('and so is its wanted battle', '91' not in up._wanted)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_paused_account_does_not_send_on_the_drain():
    """A drain continuation does not restart a paused account's upload.

    `_post` is reached from `answered` when a replay is stored, not only from
    `flush`. The per-account backoff was checked in `flush` and `_collect` but
    not here, so another account's answer arriving while a paused account was
    signed in could start its upload before the pause expired. CodeRabbit
    flagged it on 2026-12-23.
    """
    import os
    import shutil
    import sys
    import tempfile
    import types as modules
    from unicum.core.replays.uploader import Uploader

    helpers = sys.modules.get('helpers') or modules.ModuleType('helpers')
    sys.modules['helpers'] = helpers
    helpers.isPlayerAccount = lambda: True

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        path = os.path.join(workdir, 'copy-1')
        with open(path, 'wb') as handle:
            handle.write(b'replay')
        session, link = _Session(), _Link('7')
        up = Uploader(session, _Settings(), link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': now, 'account': '7', 'file': path}]
        up._known = set(['1'])

        up._pause('7', 1000.0)
        up._post()
        check('a paused account sends no piece from the drain', session.fetched == [])
        check('and its copy is kept, not dropped', len(up._queue) == 1)

        # Pause over: the same drain sends.
        up._quiet_until = {}
        up._busy_since = None
        up._post()
        check('and once the pause is over the piece goes out', len(session.fetched) == 1)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_a_switch_stops_the_transfer():
    """Switching account mid-transfer stops it; it does not re-sign it.

    Wargaming's review, 2026-12-11: "Before sending another replay part or
    loadout batch, check that sharing is still enabled and that the same
    account is still signed in. If the account changed, stop the transfer
    instead of sending the remaining data with the new account's link."

    The piece after the switch is the one that mattered: the account was read
    when the replay was picked, and the link is read again for every request,
    so the remaining pieces of one account's replay went out signed by the
    next account's link.
    """
    import os
    import shutil
    import sys
    import tempfile
    import types as modules
    from unicum.core.replays import sending
    from unicum.core.replays.uploader import Uploader

    helpers = sys.modules.get('helpers') or modules.ModuleType('helpers')
    sys.modules['helpers'] = helpers
    helpers.isPlayerAccount = lambda: True

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    held = sending._MAX_PART_BYTES
    try:
        os.chdir(workdir)
        sending._MAX_PART_BYTES = 4
        path = os.path.join(workdir, 'copy-1')
        with open(path, 'wb') as handle:
            handle.write(b'0123456789')
        session, link = _Session(), _Link('7')
        up = Uploader(session, _Settings(), link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': int(time.time()),
                      'account': '7', 'file': path}]
        up._known = set(['1'])
        up._post()
        check('the first piece goes out under its own account',
              len(session.fetched) == 1
              and session.fetched[0][2]['headers']['Authorization'] == 'Bearer a-secret')
        session.fetched[0][1](_Answered())
        check('and so does the second', len(session.fetched) == 2)

        # The player signs out and in as somebody else mid-transfer.
        link.sign_in('9')
        session.fetched[1][1](_Answered())
        check('a switch stops the pieces that had not gone yet',
              len(session.fetched) == 2)
        check('the copy is kept for the account that played it',
              len(up._queue) == 1 and up._queue[0]['account'] == '7')

        # And an unlinked client sends nothing either.
        link.sign_in('7')
        up._busy_since = None
        link._secrets = {}
        up._post()
        check('an unlinked account sends no piece at all',
              len(session.fetched) == 2)
    finally:
        sending._MAX_PART_BYTES = held
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_nothing_is_sent_during_a_battle():
    """A transfer that began in the garage does not follow the player into a battle.

    The mod's own description says nothing is sent during a battle. Every
    upload checked that before it started and never again, and an upload does
    not finish where it starts: a replay goes out in up to four pieces, each
    begun by the answer to the one before. A player who queued up mid-upload
    took the client somewhere the promise says nothing is sent, and the rest
    went anyway.

    Wargaming's review on 2026-12-10: "remove the promise that nothing is sent
    during battle unless the sender enforces it". This is the sender enforcing
    it, so the sentence can stay.
    """
    import os
    import shutil
    import sys
    import tempfile
    import types as modules
    from unicum.core.replays import sending
    from unicum.core.replays.uploader import Uploader

    helpers = sys.modules.get('helpers') or modules.ModuleType('helpers')
    sys.modules['helpers'] = helpers
    in_garage = [True]
    helpers.isPlayerAccount = lambda: in_garage[0]

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    held = sending._MAX_PART_BYTES
    try:
        os.chdir(workdir)
        sending._MAX_PART_BYTES = 4
        path = os.path.join(workdir, 'copy-1')
        with open(path, 'wb') as handle:
            handle.write(b'0123456789')
        session, link = _Session(), _Link('7')
        up = Uploader(session, _Settings(), link)
        up._queue = [{'arenaUniqueId': '1', 'startedAt': int(time.time()),
                      'account': '7', 'file': path}]
        up._known = set(['1'])
        up._post()
        check('in the garage, the first piece goes out', len(session.fetched) == 1)
        session.fetched[0][1](_Answered())
        check('and the next follows it', len(session.fetched) == 2)

        # The player queues up while the rest is still to go.
        in_garage[0] = False
        session.fetched[1][1](_Answered())
        check('a battle stops the pieces that had not gone yet',
              len(session.fetched) == 2)
        check('and the pass ends rather than sitting in flight',
              up._busy_since is None)

        # Back in the garage, what was owed is still owed.
        in_garage[0] = True
        check('the copy is kept, not dropped', len(up._queue) == 1)
    finally:
        sending._MAX_PART_BYTES = held
        helpers.isPlayerAccount = lambda: True
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_replay_stops_mid_upload():
    """Unticking the box while a replay is going out stops the rest of it.

    The defect this stands guard over, refused by Wargaming's review on
    2026-12-10 in these words: "a replay can keep uploading after the player
    turns off replay sharing or battle-result sharing. Please recheck the
    sharing settings before sending each replay part and stop sending further
    parts as soon as either option is off."

    It was true. A replay goes out in up to four pieces, each started by the
    answer to the one before, and the box was read once per replay rather
    than once per piece. The window was as long as three round trips.

    Driven to the wire here, which nothing in this suite did before: the
    pieces are counted off the session's own record of what it was asked to
    send. The piece size is cut down to four bytes for the length of the
    check, so a ten byte file is three pieces instead of 17 MB.
    """
    # The client is in the garage here: `helpers.isPlayerAccount` is shared
    # between checks through sys.modules, and an upload refuses to continue
    # into a battle (`runtime/lobby.in_the_lobby`).
    import sys, types as _modules
    _helpers = sys.modules.get('helpers') or _modules.ModuleType('helpers')
    sys.modules['helpers'] = _helpers
    _helpers.isPlayerAccount = lambda: True
    from unicum.core.replays import sending
    from unicum.core.replays.store import QUEUE

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    held_size = sending._MAX_PART_BYTES
    try:
        os.chdir(workdir)
        sending._MAX_PART_BYTES = 4
        path = os.path.join(workdir, 'copy-1')
        with open(path, 'wb') as handle:
            handle.write(b'0123456789')
        entry = {'arenaUniqueId': '1', 'startedAt': int(time.time()),
                 'account': '7', 'file': path}
        session, settings = _Session(), _Settings()
        from unicum.core.replays.uploader import Uploader
        up = Uploader(session, settings, _Link())
        up._queue = [entry]
        # Named by the server, which is what `_next` waits for.
        up._known = set(['1'])
        up._post()
        check('a replay too big for one request goes out in pieces',
              len(session.fetched) == 1 and 'part=0&parts=3' in session.fetched[0][0])
        session.fetched[0][1](_Answered())
        check('and the next piece follows the answer to the one before',
              len(session.fetched) == 2 and 'part=1&parts=3' in session.fetched[1][0])

        # The moment that matters: the player unticks between two pieces.
        settings.tell(False)
        session.fetched[1][1](_Answered())
        check('unticking it stops the pieces that had not gone yet',
              len(session.fetched) == 2)
        check('and the pass ends rather than sitting in flight for ever',
              up._busy_since is None)
        check('the copy is dropped rather than kept for the next tick',
              up._queue == [] and not os.path.exists(path))
        check('which is written away, so a restart does not bring it back',
              not (os.path.exists(QUEUE) and 'copy-1' in open(QUEUE).read()))

        # The same guard covers the first piece, so a box unticked while a
        # replay waits in the queue sends nothing at all.
        quiet = _Settings(sends=False)
        session = _Session()
        up = Uploader(session, quiet, _Link())
        up._queue = [dict(entry)]
        up._known = set(['1'])
        up._post()
        check('and a replay whose box is already off sends no piece at all',
              session.fetched == [])
    finally:
        sending._MAX_PART_BYTES = held_size
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_replay_deadlines():
    """A copy nobody ever names is let go of, and only that one."""
    from unicum.core.replays.deciding import _CONFIRM_DEADLINE

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        old = now - int(_CONFIRM_DEADLINE) - 60
        up = _uploader([_copy('old', old), _copy('new', now)])
        check('nothing is offered while nothing is named', up._next() is None)
        check('a copy past its deadline is dropped, and it alone',
              [row['arenaUniqueId'] for row in up._queue] == ['new'])

        # The try counter cannot do this job: it only ever sees uploads that
        # happened, and a copy that is never offered is never counted.
        up = _uploader([_copy('old', old)])
        up.confirm(['old'])
        check('a named battle is offered however old it is',
              up._next() is not None)
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_replay_retries():
    """A "not yet" keeps the copy, counts the try, and gives up in the end."""
    from unicum.core.replays.deciding import _MAX_TRIES

    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        first, second = _copy('1', now), _copy('2', now)
        up = _uploader([first, second])
        up._retry(first, 'unknown_battle')
        check('a copy refused for now is kept', len(up._queue) == 2)
        check('the try is counted on the copy, so a restart remembers it',
              first.get('tries') == 1)
        check('and it goes to the back, so it cannot park the queue',
              [row['arenaUniqueId'] for row in up._queue] == ['2', '1'])
        check('the pass ends rather than asking again in the same second',
              up._busy_since is None)

        entry = _copy('3', now, tries=_MAX_TRIES - 1)
        up = _uploader([entry])
        up._retry(entry, 'unknown_battle')
        check('a copy nothing ever accepts is let go of on its last try',
              up._queue == [])
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def check_replay_disowning():
    """A battle refused for good takes its replay with it."""
    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    original = os.getcwd()
    try:
        os.chdir(workdir)
        now = int(time.time())
        up = _uploader([_copy('1', now), _copy('2', now)],
                       wanted={'1': now, '3': now})
        up.disown(['1', '3'])
        check('the copy of a refused battle goes',
              [row['arenaUniqueId'] for row in up._queue] == ['2'])
        check('and so does a file it had not got round to copying',
              up._wanted == {})

        up = _uploader([_copy('1', now)], wanted={'1': now})
        up.disown([])
        check('an answer that refused nothing disowns nothing',
              len(up._queue) == 1 and up._wanted == {'1': now})
    finally:
        os.chdir(original)
        shutil.rmtree(workdir, ignore_errors=True)


def _replay(path, blocks, stream=b'\x00' * 64):
    """A `.wotreplay` as the client lays it out: magic, count, sized blocks, stream."""
    import json
    import struct
    with open(path, 'wb') as handle:
        handle.write(b'\x12\x32\x34\x11')
        handle.write(struct.pack('<I', len(blocks)))
        for block in blocks:
            raw = json.dumps(block).encode('utf-8')
            handle.write(struct.pack('<I', len(raw)))
            handle.write(raw)
        handle.write(stream)


def check_replay_large_results():
    """A results block past 256 KB still names its battle.

    A Frontline battle's results run past the old fixed 256 KB window: sixty
    players, one record per tank each. The window cut the block off and the
    battle was never recognised, so not one Frontline replay was ever sent.
    """
    from unicum.core.replays.files import battle_in, header_blocks
    workdir = tempfile.mkdtemp(prefix='unicum-replays-')
    try:
        meta = {'mapName': 'epic_normandy', 'gameplayID': 'epic'}
        padding = 'x' * 600000
        big = os.path.join(workdir, 'big.wotreplay')
        _replay(big, [meta, [{'arenaUniqueID': 123456789, 'vehicles': {'1': padding}}]])
        check('a results block over 256 KB is read whole',
              battle_in(big) == '123456789')
        check('and both blocks come back, the stream left alone',
              len(header_blocks(big)) == 2)

        small = os.path.join(workdir, 'small.wotreplay')
        _replay(small, [meta, [{'arenaUniqueID': 42}]])
        check('a small one still reads', battle_in(small) == '42')

        running = os.path.join(workdir, 'running.wotreplay')
        _replay(running, [meta])
        check('a battle still in progress names nothing', battle_in(running) is None)

        cut = os.path.join(workdir, 'cut.wotreplay')
        with open(big, 'rb') as handle:
            whole = handle.read()
        with open(cut, 'wb') as handle:
            handle.write(whole[:300000])
        check('a file ending inside its results names nothing', battle_in(cut) is None)

        damaged = os.path.join(workdir, 'damaged.wotreplay')
        with open(damaged, 'wb') as handle:
            handle.write(b'\x12\x32\x34\x11\x01\x00\x00\x00\xff\xff\xff\xff')
        check('a size field asking for gigabytes is refused', header_blocks(damaged) == [])
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
