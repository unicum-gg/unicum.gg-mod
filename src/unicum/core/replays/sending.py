"""The half of the uploader that puts a replay on the wire.

A mixin rather than an object of its own, for the reason the battles package
gives: the queue, the failure counts and the quiet-until stamp are read and
written by both halves.

Two things decide the shape of every request here. The body goes out base64
inside JSON, because `fetchURL`'s binary safety is documented nowhere and a
replay is full of zero bytes; and one request carries at most 8000000 bytes of
body, measured against a listener on the loopback, so a longer replay is sent
in pieces the server parks until the last turns up.
"""
from __future__ import absolute_import

import base64
import hashlib
import json
import logging
import os
import time

from unicum.core import config
from unicum.core.runtime.lobby import in_the_lobby
from unicum.core.replays.store import QUEUE, forget, read_answer, save_queue

_logger = logging.getLogger('unicum.core.replays.sending')

#: The least time between two uploads. One file is 1.7 MB encoded.
_MIN_INTERVAL = 20.0

# The most the game's own HTTP layer will put on the wire, in bytes of body.
#
# MEASURED, against a listener on the loopback so that nothing stood between
# the two: 8000000 arrives whole, 8000001 arrives as a request with its
# headers, no body and no declared length, and no error on the way out. The
# server then answers `invalid_body`, which is exactly right from where it
# sits -- it really was handed an empty request -- and reads from here like
# the body was rejected rather than never sent. A round decimal number, not a
# power of two, which is why guessing at 8 MiB would have been wrong.
_MAX_POST_BYTES = 8000000

# `{"replay":"<base64>","sha256":"<64 hex>"}` around the file, and base64
# costs four bytes for every three. What is left is how big the file itself
# may be, about 5.7 MiB.
_ENVELOPE = len('{"replay":"","sha256":"%s"}' % ('0' * 64))
_MAX_PART_BYTES = ((_MAX_POST_BYTES - _ENVELOPE) // 4) * 3

# A replay longer than one request is sent in pieces, which the server parks
# beside the replay until the last turns up and then puts back together. Four
# is what the server accepts, and it is twice the twelve megabytes a replay is
# allowed to be in the first place.
_MAX_PARTS = 4
_MAX_REPLAY_BYTES = _MAX_PART_BYTES * _MAX_PARTS

#: How long a flush may be unanswered before another is allowed to start.
_BUSY_DEADLINE = 120.0

#: And when it rate limits us without saying for how long.
_QUOTA_BACKOFF = 900.0


class Sending(object):
    """The wire; see the module docstring."""

    def _free(self, now):
        if self._busy_since is None:
            return True
        if now - self._busy_since < _BUSY_DEADLINE:
            return False
        _logger.warning('a replay upload has been in flight for %.0fs; starting another',
                        now - self._busy_since)
        return True

    def _quiet_for(self, account):
        """Until when this account's replays are paused, 0 if not at all."""
        return self._quiet_until.get(account, 0.0) if account else 0.0

    def _pause(self, account, seconds):
        """Hold this account's replays a while, and no other account's.

        A rate limit or a closed archive answers the upload of ONE account,
        carried on the entry the response is about, so the account that owns
        it is paused and the rest of the computer is left alone. With no
        account named nothing is paused rather than everything.
        """
        if account:
            self._quiet_until[account] = time.time() + seconds

    def flush(self):
        if not self._queue or not self._sends():
            return
        now = time.time()
        if not self._free(now):
            return
        account = self._signed_in()
        if now < self._quiet_for(account):
            return
        if now - self._last_flush < _MIN_INTERVAL:
            return
        try:
            from helpers import isPlayerAccount
            if not isPlayerAccount():
                return
        except ImportError:
            return
        self._busy_since = now
        self._post()

    def _done(self):
        self._busy_since = None

    def _post(self):
        if not self._sends() or not self._queue:
            self._done()
            return
        # ONLY THIS ACCOUNT'S COPIES, SIGNED BY ITS OWN LINK, like the battle
        # the file belongs to (`battles/sending`). Both halves are read in one
        # breath so they cannot name different accounts, and a copy another
        # account made is left for that account to send.
        account, secret = self._link.credential() if self._link is not None else (None, None)
        if not account or not secret:
            self._done()
            return
        if time.time() < self._quiet_for(account):
            # This account is paused: a 429 or a closed archive set its deadline.
            # `_post` is reached from the drain continuation (`answered` calls it
            # once a replay is stored) as well as from `flush`, so the backoff is
            # checked here too. Without it, another account's answer arriving
            # while this one is signed in could start its upload before the pause
            # it was given had expired.
            self._done()
            return
        entry = self._next(account)
        if entry is None:
            self._done()
            return
        try:
            with open(entry['file'], 'rb') as handle:
                data = handle.read()
        except (IOError, OSError):
            # Our own copy is gone. Drop ONLY this entry -- the one we tried
            # to read -- not the front of the queue: `_next` picks the first
            # ready copy of THIS account, which need not be the head, and
            # popping the head would lose a replay we never touched, one
            # another account queued included. Wargaming's review flagged
            # exactly that on 2026-12-22.
            _logger.warning('the copy for battle %s is unreadable; dropping it',
                            entry.get('arenaUniqueId'))
            forget(entry)
            self._queue = [row for row in self._queue if row is not entry]
            save_queue(self._queue)
            self._done()
            return

        if len(data) > _MAX_REPLAY_BYTES:
            # Past what even four requests can carry, so it is said once and
            # let go of rather than carried around the queue for ever.
            _logger.warning('the replay of battle %s is %d KB, past the %d KB that '
                            '%d requests can carry; letting it go',
                            entry.get('arenaUniqueId'), len(data) // 1024,
                            _MAX_REPLAY_BYTES // 1024, _MAX_PARTS)
            forget(entry)
            self._queue = [row for row in self._queue if row is not entry]
            save_queue(self._queue)
            self._done()
            return

        parts = (len(data) + _MAX_PART_BYTES - 1) // _MAX_PART_BYTES
        self._send_part(entry, data, 0, max(1, parts))

    def _send_part(self, entry, data, index, parts):
        """One piece of a replay, and the next once the server has this one.

        Sent one at a time rather than all at once: the game's HTTP layer
        carries 8000000 bytes of body and no more, and a piece that failed
        while its siblings were in flight would leave the server holding half
        a file with nobody to say so.

        The hash is the WHOLE file's on every piece. It is what the server
        checks once it has put the pieces back together, and sending it with
        each one means a piece carries its own proof of what it belongs to.

        THE BOX IS READ HERE, NOT ONCE PER REPLAY.

        Four pieces of 5.7 MiB go out in series, each started by the answer to
        the one before, so a replay takes as long as the slowest of four round
        trips -- up to a minute each. `flush` and `_post` read the setting
        before the first piece, and until 2026-12-10 nothing read it again:
        unticking the box while a replay was in flight stopped the next
        replay and let the rest of this one go out. Wargaming's review refused
        the release over exactly that, and it was right to: a box that says
        stop has to stop what is already running, which is what the battle
        results have always done (`battles/sending.py`).

        `sends_replays` is one call for both boxes -- the replay's own and the
        battle results it rides in -- so either one being unticked stops here.
        """
        if not self._sends():
            _logger.info('the replay upload was turned off with piece %d of %d still '
                         'to go for battle %s; sending no more of it',
                         index + 1, parts, entry.get('arenaUniqueId'))
            self._done()
            return
        account, secret = self._link.credential() if self._link is not None else (None, None)
        if not secret or account != entry.get('account'):
            # The account that played this battle is no longer the one signed
            # in, or no longer linked. The pieces left would go out under
            # somebody else's link, which is the defect Wargaming's review
            # named on 2026-12-11: "If the account changed, stop the transfer
            # instead of sending the remaining data with the new account's
            # link." The copy stays for its own account to send.
            _logger.info('account %s no longer holds this client with piece %d of %d '
                         'to go for battle %s; the rest waits for it',
                         entry.get('account'), index + 1, parts, entry.get('arenaUniqueId'))
            self._done()
            return
        if not in_the_lobby():
            # The player queued up while this was going out. The mod says
            # nothing is sent during a battle, so the rest waits for the
            # garage rather than making that sentence false.
            _logger.info('a battle started with piece %d of %d still to go for '
                         'battle %s; the rest waits for the garage',
                         index + 1, parts, entry.get('arenaUniqueId'))
            self._done()
            return
        start = index * _MAX_PART_BYTES
        piece = data[start:start + _MAX_PART_BYTES]
        body = json.dumps({
            'replay': base64.b64encode(piece).decode('ascii'),
            'sha256': hashlib.sha256(data).hexdigest(),
        })

        def answered(response):
            code = getattr(response, 'responseCode', None)
            # A piece that is not the last is acknowledged and nothing else:
            # the server has parked it and is waiting for its siblings.
            if code == 200 and index < parts - 1:
                _logger.info('replay for battle %s: piece %d of %d is in',
                             entry.get('arenaUniqueId'), index + 1, parts)
                self._send_part(entry, data, index + 1, parts)
                return
            if code == 429:
                wait = _QUOTA_BACKOFF
                self._pause(entry.get('account'), wait)
                self._done()
                _logger.warning('rate limited on replays for account %s; quiet for %.0fs',
                                entry.get('account'), wait)
                return
            if code != 200:
                # Kept. A network that refused one upload is one the next
                # garage retries, and 422 (the body arrived damaged) is
                # precisely a case where the copy on disk is still good.
                self._done()
                # The code alone does not say which refusal it is: 400 is
                # both a missing `startedAt` and a body the server could not
                # read, and the two are fixed in different places.
                said = getattr(response, 'body', None)
                _logger.warning('replay upload stopped on HTTP %s for battle %s '
                                '(%d KB), %d still waiting; said %r',
                                code, entry.get('arenaUniqueId'), len(data) // 1024,
                                len(self._queue),
                                said[:200] if isinstance(said, basestring) else said)
                self._set_aside(entry, code)
                return
            answer = read_answer(getattr(response, 'body', None))
            if answer is None:
                self._done()
                _logger.warning('the server answered 200 with something that is not '
                                'a replay result; %d copy(ies) kept', len(self._queue))
                return
            kind, detail = answer
            if kind == 'refused' and detail in self.CLOSED:
                # The account that owns this upload, read off the entry rather
                # than off the client: the response arrives later and the
                # player may have switched accounts by now, but the refusal is
                # still about the account that submitted it.
                self._drop_all(detail, entry.get('account'))
                return
            if kind == 'refused' and detail in self.PENDING:
                self._retry(entry, detail)
                return
            if kind == 'refused' and detail in self.RETAKE:
                self._wrong_copy(entry)
                return
            if kind == 'stored' or detail in self.FINAL:
                forget(entry)
                self._queue = [row for row in self._queue
                               if row.get('arenaUniqueId') != entry.get('arenaUniqueId')]
                save_queue(self._queue)
                _logger.info('replay for battle %s %s, %d waiting',
                             entry.get('arenaUniqueId'),
                             'stored' if kind == 'stored' else detail,
                             len(self._queue))
                if self._queue:
                    self._post()
                else:
                    self._done()
                return
            # A refusal we have not met. Kept rather than guessed at.
            self._done()
            _logger.warning('replay for battle %s refused with an unknown reason (%s); kept',
                            entry.get('arenaUniqueId'), detail)

        self._last_flush = time.time()
        url = '%s/api/game/battles/%s/replay?startedAt=%d' % (
            config.API_BASE.rstrip('/'), entry['arenaUniqueId'],
            int(entry.get('startedAt') or 0))
        if parts > 1:
            # Left off entirely for a whole file, so a server that has never
            # heard of pieces answers the only question it knows.
            url += '&part=%d&parts=%d' % (index, parts)
        self._request(url, answered, body)

    def _request(self, url, answered, body):
        """Signed the one way the battle upload is signed: the account link."""
        # The link's secret, and nothing else. There used to be a fallback
        # here that asked the client for a Wargaming token and sent it with
        # the upload, for clients that had never linked. Wargaming's own
        # developer rules forbid it in as many words -- "It is strictly
        # prohibited to pass access token or any private user data to third
        # parties" -- and a moderator rejected a release over it on
        # 2026-12-08.
        secret = getattr(self._link, 'secret', None)
        if not secret:
            _logger.info('no linked account; replays wait for one')
            self._done()
            return
        self._fetch(url, answered, {'Authorization': 'Bearer %s' % secret}, body)

    def _fetch(self, url, answered, headers, body):
        headers = dict(headers)
        headers['Content-Type'] = 'application/json'
        # Longer than the API default: this body is 1.7 MB where every other
        # call the mod makes is a few KB, and a timeout here costs a replay
        # that no retry can recreate once the client has overwritten it.
        self._session.fetch(url, answered, headers=headers,
                            timeout=max(config.API_TIMEOUT, 60.0),
                            method='POST', post_data=body)
