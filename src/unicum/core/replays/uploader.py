"""When a replay is collected, and what the battle report tells it.

Collection runs at the garage and reads the newest few files, because the file
wanted was written moments ago. Offers wait for the battle itself to be named
by the server: a replay offered before its own battle earns `unknown_battle`,
which is not a verdict on the replay but a statement about when we asked.
"""
from __future__ import absolute_import

import logging
import os
import time

from unicum.core.replays.deciding import Deciding
from unicum.core.replays.files import candidates, find
from unicum.core.replays.sending import Sending
from unicum.core.replays.store import (_MAX_QUEUED, forget, load_queue,
                                  load_wanted, save_queue, save_wanted, stash)

_logger = logging.getLogger('unicum.core.replays.uploader')

#: Seconds after reaching the garage before anything is collected or sent.
#:
#: Later than the results flush on purpose: the results are what matter, and
#: the garage is already the busiest moment in the client.
_START_DELAY = 40.0

# What the garage waits instead when the last pass was skipped for a battle.
# The file of battle N-1 keeps its name until battle N ends, so a skipped
# pass only loses it if the player starts another battle before the garage
# comes back round -- forty seconds is long enough for somebody clicking
# straight through, five is not.
_CATCH_UP_DELAY = 5.0

# How long after the battle is confirmed before its file is looked for.
#
# Not `_START_DELAY`. That one is forty seconds because the garage is the
# busiest moment in the client and the results are what matter; a
# confirmation arrives twenty-five seconds after the results, which is itself
# well after the garage has finished drawing, so the reason for waiting has
# already passed. Borrowing it put seventy seconds between the end of a
# battle and its replay being readable, for no reason anybody could name.
#
# And the work is small: measured on a real 0.97 MB replay under the client's
# own Python, 1 ms to read, 5 ms to base64, 2 ms to hash. Eight milliseconds,
# half a frame. Three seconds is only to get off the answer handler's own
# stack, not to spare the client anything.
_AFTER_CONFIRMED = 3.0


def _in_battle():
    """Whether a battle is on, so disk work can be left for the garage.

    Reads nothing but the attribute: the player object is the engine's, and
    this client is unforgiving about Python holding on to what belongs to it.
    """
    try:
        import BigWorld
        return getattr(BigWorld.player(), 'arena', None) is not None
    except Exception:
        return False


class Uploader(Sending, Deciding):

    # Whether the last collection pass gave way to a battle; see _on_garage.
    _skipped = False

    """Collects the file of each battle at the garage, and sends it."""

    #: Answers that mean this battle will never be wanted. The copy goes.
    FINAL = ('already_stored', 'not_a_player')
    #: Answers that mean no battle will be wanted for a while. Everything goes.
    CLOSED = ('not_collected', 'archive_full')
    #: Answers that only mean "not yet". The copy is kept and offered again.
    #
    # `unknown_battle` used to sit in FINAL, which is the bug this tuple
    # exists to fix. It is not a verdict on the battle, it is a statement
    # about WHEN we asked: the results are queued and sent on a timer that
    # starts when they land, the replay on one that starts at the garage, so
    # the replay normally asks first. Measured on one real session, the
    # replay arrived 17s, 2s and 2s before its own battle, and the one time
    # it won it won by 137ms. Deleting the player's only copy on the strength
    # of a tenth of a second lost three battles in one evening.
    PENDING = ('unknown_battle',)
    #: Answers that condemn the COPY but not the battle. Look again.
    #
    # `not_this_battle` means the bytes we sent hold another battle, which
    # is true and is our own doing: the client rewrites
    # `replay_last_battle.wotreplay` between the moment the id is read out
    # of it and the moment it is copied. The copy is wrong, the battle is
    # still owed, and the right file may still be on disk. It sat in FINAL,
    # so a copy taken a second too late lost the replay for good: battle
    # 90570953574329799 was refused at 01:19:07 and only stored at 01:38:42
    # because the battle happened to be reported a second time.
    RETAKE = ('not_this_battle',)

    def __init__(self, session, settings, link):
        self._session = session
        self._settings = settings
        self._link = link
        self._queue = load_queue()
        # Battles whose results have been reported but whose file has not been
        # looked for yet: {arenaUniqueId: startedAt}. Read back from disk, so a
        # client closed between the battle and the garage still collects it.
        self._wanted = load_wanted()
        # The battles the server has said it holds, told to us by the battle
        # reporter. Deliberately NOT persisted: the reporter reads its own
        # record of answered ids off disk at install and hands it straight
        # back, so a second copy here would be the same truth kept twice and
        # the two would disagree the first time one of them was not written.
        self._known = set()
        self._busy_since = None
        # Until when each account's replays are paused, by account id. A 429 or
        # a full/closed archive is one account's refusal (`_pause`, `_drop_all`),
        # never a reason to hold another account's uploads on a shared computer.
        self._quiet_until = {}
        self._last_flush = 0.0
        # What the box said when each account was last looked at, so
        # `_on_setting` can tell a falling edge from any other change of any
        # other setting. Kept PER ACCOUNT: `_sends` reads the account signed in
        # now, so a single flag would miss a second account turning its box off
        # after a switch -- it would read off following off and see no edge.
        # Seeded with the account signed in at install, if there is one.
        account = self._signed_in()
        self._sending = {account: self._sends()} if account else {}
        self._settings.on_change(self._on_setting)

    def _on_setting(self):
        """Unticking the box drops this account's copies, it does not park them.

        The same rule the battle results follow (`battles/reporter.py`), and
        for the same reason: `flush` refusing to send is not enough on its
        own. The copies this mod took of the player's replay files would sit
        in `mods/configs/unicum/replays/` and go out the moment somebody
        ticked the box again -- replays of battles played while the player had
        said no, sent because they later said yes. A box that says stop has to
        mean nothing is kept.

        Only this account's copies, though. The queue and the wanted list hold
        entries for every account that has played on this installation, each
        tagged with the account that owns it, and the box that just fell is one
        account's own. Deleting another account's staged file or dropping their
        pending replay because a neighbour said no would lose data they never
        asked us to drop, so the falling edge removes only the entries whose
        `account` is the one signed in now; every other account's stay as they
        were. With nobody signed in there is no owner to act for, so nothing is
        removed.

        The battles this account still waits for are dropped too. They are only
        a list of ids waiting for the garage, and keeping them would collect the
        files later, which is the same thing one step further back.

        Only the falling edge, and this account's own: every change of any
        setting is notified here, so this account's previous answer is what
        makes this a moment. Kept per account, and defaulting to on for an
        account not seen yet, so a second account turning its box off after a
        switch is still caught instead of read as off following the first
        account's off.
        """
        account = self._signed_in()
        if not account:
            # Nobody signed in: no account whose box to read, and none to act
            # for. The next change made while an account is signed in is the one
            # that matters.
            return
        sending = self._sends()
        was = self._sending.get(account, True)
        self._sending[account] = sending
        if was and not sending:
            mine = [entry for entry in self._queue if entry.get('account') == account]
            wanted_mine = [key for key, waiting in self._wanted.items()
                           if waiting.get('account') == account]
            if mine or wanted_mine:
                _logger.info('the replay upload was turned off for account %s; '
                             'dropping %d copy(ies) and %d battle(s) that had not '
                             'been collected', account, len(mine), len(wanted_mine))
                for entry in mine:
                    forget(entry)
                self._queue = [entry for entry in self._queue
                               if entry.get('account') != account]
                for key in wanted_mine:
                    del self._wanted[key]
                try:
                    save_queue(self._queue)
                    save_wanted(self._wanted)
                except Exception:
                    _logger.exception('the dropped replays would not be written away')

    def install(self):
        try:
            from PlayerEvents import g_playerEvents
            self._session.subscribe(g_playerEvents.onAccountShowGUI, self._on_garage)
        except ImportError:
            _logger.exception('no player events; replays are not collected')
            return
        # The garage may already be up: `onAccountShowGUI` fires when it
        # appears, so a module installed after that (every dev reload) would
        # hold what it is owed until the player next came back from a battle.
        self._session.callback(_START_DELAY, self._collect)
        _logger.info('installed, %d replay(s) waiting, %d wanted',
                     len(self._queue), len(self._wanted))

    def offer(self, arena_id, started_at, account=None):
        """Told by the battle reporter that this battle has been written down.

        Only remembered here. The file is not looked for until the garage: the
        client is still finishing the results screen, and reading a megabyte
        off disk on the thread that draws the game is not something to do while
        an animation is running.
        """
        if not arena_id or not started_at:
            return
        # The account that played it travels with it. Without a name the copy
        # is made for whoever happens to be signed in at the next garage, and
        # then sent under their link; `replays/store.load_wanted` says what
        # that cost. A battle offered with nobody signed in is not waited for.
        account = account or self._signed_in()
        if not account:
            _logger.info('battle %s was offered with no account signed in; '
                         'its replay is not waited for', arena_id)
            return
        self._wanted[str(arena_id)] = {'at': int(started_at), 'account': str(account)}
        save_wanted(self._wanted)

    def _signed_in(self):
        """The account signed in now, as the link reads it from the client."""
        try:
            return self._link.signed_in if self._link is not None else None
        except Exception:
            _logger.exception('could not read which account is signed in')
            return None

    def confirm(self, arena_ids):
        """Told which battles the server says it holds. Collection waits for this.

        A replay offered before its own battle earns `unknown_battle`, which is
        the server answering honestly about a row that does not exist yet. The
        file is good; only the question was early. So the file is not looked
        for at all until the reporter has heard the battle named, which turns a
        race decided by a tenth of a second into an order.

        Called with the whole record at install as well as with each answer,
        because the gap this closes is exactly the one a restart opens: a
        battle settled in a previous session is in no queue any more and will
        never be named again.
        """
        fresh = set(str(one) for one in arena_ids if one)
        if not fresh:
            return
        self._known |= fresh
        # `flush`, not `_collect`. The copy is made at the garage whatever the
        # server knows, because the client overwrites `replay_last_battle` with
        # the next battle and a copy that waited would be a copy of the wrong
        # battle or of nothing. Only the offer waits for this, so what a
        # confirmation unblocks is the sending.
        #
        # A battle confirmed before its copy exists needs no nudge: `_collect`
        # ends with its own `flush`, and by then this id is in `_known`.
        if any(str(row.get('arenaUniqueId')) in fresh for row in self._queue):
            try:
                self._session.callback(_AFTER_CONFIRMED, self.flush)
            except Exception:
                _logger.exception('could not schedule the replay upload')

    def disown(self, arena_ids):
        """Told which battles the server refused for good. Their files go.

        Kept apart from `confirm` on purpose. Both mean the server has spoken,
        but a refused battle will never have a row, so its replay would be
        offered six times and dropped on the sixth. Saying so now costs one
        line and saves six megabytes of upload.
        """
        gone = set(str(one) for one in arena_ids if one)
        if not gone:
            return
        for arena_id in [key for key in self._wanted if key in gone]:
            del self._wanted[arena_id]
            _logger.info('battle %s was refused for good; its replay is no '
                         'longer wanted', arena_id)
        for entry in [row for row in self._queue
                      if str(row.get('arenaUniqueId')) in gone]:
            forget(entry)
            self._queue.remove(entry)
        save_wanted(self._wanted)
        save_queue(self._queue)

    def _sends(self):
        try:
            return self._settings.sends_replays()
        except Exception:
            _logger.exception('could not read the replay setting')
            return False

    def _on_garage(self, *args):
        try:
            self._session.callback(
                _CATCH_UP_DELAY if self._skipped else _START_DELAY, self._collect)
        except Exception:
            _logger.exception('could not schedule the replay collection')

    def _collect(self):
        """Find and copy the files of the battles we were told about.

        Never while a battle is on. `candidates` lists the replay folder and
        stats part of it, and a player who keeps their replays has thousands
        of them: measured at 57 ms in one call, on the thread that draws the
        game, which is a frame dropped and then some. `offer` already says
        the copying waits for the garage; this is what makes it true on the
        path `install` takes, which fires once wherever the player happens to
        be -- a battle loading, or a mod reloaded mid-battle in development.

        Nothing is lost by returning: the battles stay in `_wanted` on disk,
        and `_on_garage` brings us back the moment the garage appears.
        """
        if _in_battle():
            self._skipped = True
            return
        self._skipped = False
        signed_in = self._signed_in()
        if not self._sends():
            # This account said no. Drop only the battles it was waiting on;
            # another account that has played on this installation keeps its
            # own, the same way the collection loop below leaves them be.
            self._wanted = {key: waiting for key, waiting in self._wanted.items()
                            if waiting.get('account') != signed_in}
            save_wanted(self._wanted)
            return
        if time.time() < self._quiet_for(signed_in):
            # KEPT, not forgotten. This branch is reached after a 429 for THIS
            # account, which means "ask again later" and nothing else: the files
            # are still on disk and the battles still want their replay. Emptying
            # the list here threw away every pending replay on the first rate
            # limit, and the quiet period is 15 minutes, so what was discarded
            # was whatever the player had just played. The pause is this
            # account's alone, so another account at the garage is not held by it.
            #
            # The case that DOES mean forget is a server that keeps no replays
            # for this account, and `_drop_all` says so itself: it clears this
            # account's list and pauses this account in the same breath.
            return
        # Listed once for the whole pass rather than once per battle: the
        # newest files on disk do not change while we read their headers.
        newest = candidates()
        for arena_id, waiting in list(self._wanted.items()):
            started_at, account = waiting['at'], waiting['account']
            if account != signed_in:
                # Somebody else's battle. Left waiting rather than copied for
                # the account that happens to be here: the box that decides
                # whether it may be kept is theirs, and so is the link that
                # would send it.
                continue
            del self._wanted[arena_id]
            if any(row.get('arenaUniqueId') == arena_id for row in self._queue):
                continue
            source = find(arena_id, newest)
            if source is None:
                # No file. By far the commonest outcome and not a failure: the
                # player may have recording off entirely.
                _logger.info('no replay on disk for battle %s', arena_id)
                continue
            target = stash(arena_id, source)
            if target is None:
                continue
            while len(self._queue) >= _MAX_QUEUED:
                dropped = self._queue.pop(0)
                _logger.warning('replay queue full at %d; dropping %s',
                                _MAX_QUEUED, dropped.get('arenaUniqueId'))
                forget(dropped)
            self._queue.append({'arenaUniqueId': arena_id,
                                'startedAt': started_at,
                                'account': account,
                                'file': target})
            _logger.info('replay kept for battle %s, %d waiting',
                         arena_id, len(self._queue))
        save_wanted(self._wanted)
        save_queue(self._queue)
        self.flush()
