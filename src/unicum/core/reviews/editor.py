"""The form itself: what it is open on, what it asks, and what it may send.

Apart from the offer (`garage.py`) because the two answer different questions.
The offer decides whether to speak about a tank at all, from the setting, the
site's threshold and what this account has already judged. This holds one
player's half-written opinion of one vehicle, which is a small state machine
with a request at each end, and almost every rule in it is about an answer
that arrives later than the click that asked for it.

WHAT MAKES IT FIDDLY, kept here because each of these was a bug first:

- the form is open on a tank while the carousel behind it can move, so what
  it draws and what it sends must be the tank it was opened on and never the
  selection;
- the same tank can be opened, closed and opened again, so an opening is
  counted: the first opening's answer must not land on the second, which no
  comparison of tank or account can tell apart;
- a vote can still be on the wire when the form is closed and reopened, so
  the form says SAVING there rather than offering a button that would be
  refused, and it does not ask the site what it holds until that vote has
  landed -- an answer given before it was stored describes the copy the vote
  is replacing;
- the click that sends can be a frame ahead of the next drawing, so the page
  names the opening it was drawn for and a vote from another one is dropped;
- the account can change under all of it, and an answer for the previous one
  is not an answer for this one.
"""
from __future__ import absolute_import

import logging

from unicum.core.reviews import wording
from unicum.core.reviews.vote import read_opening, read_vote

_logger = logging.getLogger('unicum.core.reviews.editor')

#: Where the editor stands: what the panel draws, and what it may send.
IDLE, LOADING, READY, SAVING, SAVED, FAILED = (
    'idle', 'loading', 'ready', 'saving', 'saved', 'failed')


class Editor(object):
    """One opinion being written, and the two requests around it."""

    def __init__(self, ratings, judged, publish):
        self._ratings = ratings
        self._judged = judged
        # The surface's own publish, called when an answer changes what the
        # form should draw: the panel is pushed to, it does not ask.
        self._publish = publish
        self._open = False
        # The vehicle the form is open on, which is not necessarily the one
        # selected now: a player who opens the form and then clicks another
        # tank in the carousel must not have their stars silently moved to it,
        # nor see this one's name over them.
        self._asked = None
        self._answer = None
        self._state = IDLE
        self._message = None
        # The votes on the wire, kept here and not in `_state`: closing the
        # form and opening it again resets what is drawn, and the request it
        # was waiting on is still out there. Each under the link that sent it,
        # because the next account to log in has everything still to say about
        # a tank whose vote the previous one is sending.
        self._sending = set()
        # Which opening of the form is the current one. A close and a reopen
        # on the same tank with the same link are indistinguishable otherwise,
        # and the first opening's answer -- or its failure -- would be applied
        # to the second one.
        self._opening = 0

    def editing(self):
        """The tank the form is open on right now, or None.

        The results card asks, because "the form is open in the garage" is only
        true while it is. It used to remember having asked instead, and a
        player who opened the form from that card and closed it without saving
        was shown a card that said the form was waiting -- with both its
        buttons hidden -- for as long as that tank was still offered.
        """
        return self.asked_id() if self._open else None

    def asked_id(self):
        """The tank the form last opened on, whether or not it is still open."""
        return (self._asked or {}).get('id')

    def tank(self):
        """The vehicle the form is open on, as the panel is given it."""
        return self._asked

    def share(self):
        """The form's half of the state the panel reads."""
        return {
            'open': self._open,
            'state': self._state,
            'message': self._message,
            # The tank the form is open on, with its name and its opening, so
            # it draws the one it will send to and never the one the carousel
            # moved to, and so a draft belongs to one opening of it.
            'editing': self._asked,
            'answer': self._answer,
            # What is already true of this vote, as opposed to `message`,
            # which is what just happened to it: a review still with a
            # moderator is the author's own business and nobody else is shown
            # it, so the form is the only place it can be said.
            'status': self._status(),
        }

    def open(self, vehicle):
        """Draw the form on this tank and ask the site what may be said."""
        self._open = True
        self._message = None
        self._opening += 1
        # A copy: `vehicle` is the cache's own dict, and the opening is this
        # form's and not that tank's.
        self._asked = dict(vehicle, opening=self._opening)
        self._answer = None
        if not self._ratings.secret:
            # Nothing to ask and nothing to send: the panel draws the link.
            self._state = IDLE
            return
        if self._wire(vehicle['id']) in self._sending:
            # A vote for this tank is still on the wire, so the question waits
            # for it. Asked now, it would race that vote, and an answer given
            # before the vote was stored is the copy the vote is replacing: the
            # form would hand the player back the text they have just sent
            # away, and their next edit would send it back. `save` asks.
            self._state = SAVING
            return
        self._state = LOADING
        self._read()

    def _read(self):
        """Ask the site what this account may say about the tank on the form.

        Once per opening, with one exception: a vote the form was reopened
        over held this back, and the vote settling is what asks for it. So it
        never moves the form out of SAVED or FAILED -- those are verdicts on
        that vote, and this read is the answer to a question asked after them.
        """
        asked = self.asked_id()
        secret = self._ratings.secret
        opening = self._opening

        def ours():
            if secret != self._ratings.secret:
                _logger.info('what may be said about %d answered for another account', asked)
                return False
            if opening != self._opening:
                # The player closed the form, or opened it again, while this
                # was on the wire. Counted rather than compared by tank: the
                # same tank opened twice is two forms.
                return False
            return True

        def answered(payload):
            if not ours():
                return
            self._answer = payload
            if self._state in (LOADING, SAVING):
                self._state = self._settled(asked)
            if not payload.get('linked'):
                # The secret was good enough to send and the site does not know
                # it any more: a link revoked on the website looks exactly like
                # this, and the player is told to make it again. The site says
                # which in `reason`, in the words every `/api/game` route
                # refuses with.
                self._message = wording.relink(payload.get('reason'))
            elif not payload.get('eligible'):
                self._message = wording.blocked(
                    payload.get('block'), payload.get('required'),
                    (payload.get('record') or {}).get('battles'))
            self._publish()

        def failed():
            if not ours():
                return
            if self._state in (LOADING, SAVING):
                # Recoverable on purpose: the form says what happened and
                # keeps its button, because the one thing it must not do is
                # wait on a 500 for as long as the player leaves it open. Not
                # over a vote's own verdict though: a read that failed after
                # the site took the vote would unsay the one thing the player
                # is waiting to read.
                self._state = FAILED
                self._message = wording.unanswered_read()
            self._publish()

        self._ratings.tank(asked, answered, failed)

    def close(self):
        self._open = False
        # The opening is over, so nothing it asked for may still apply.
        self._opening += 1
        self._asked = None
        self._answer = None
        self._state = IDLE
        self._message = None

    def save(self, text):
        """Send what the panel has, if it is a vote and nothing is in flight."""
        vote = read_vote(text)
        if vote is None:
            # Its size and not its text: this goes into `game.log`, which
            # players paste into bug reports, and what they wrote about a tank
            # -- anonymously, perhaps -- is not ours to put there.
            _logger.warning('the panel sent %d characters that are not a vote',
                            len(text or ''))
            return
        tank = self.asked_id()
        if tank is None:
            return
        opening = read_opening(text)
        if opening is not None and opening != self._opening:
            # The form that sent this is not the one open now: a click can be
            # a frame ahead of the next drawing, and the results card can open
            # this form on the tank just played in between. The stars belong
            # to the tank the player was looking at, so they are dropped
            # rather than cast at another one.
            _logger.info('a vote drawn for opening %s arrived under opening %d',
                         opening, self._opening)
            return
        wire = self._wire(tank)
        if wire in self._sending:
            # Said and not swallowed: the player has just pressed Send on a
            # form that looked ready, and a button that appears to do nothing
            # is the one thing this must never give them.
            self._state = SAVING
            self._message = wording.still_sending()
            return
        self._sending.add(wire)
        self._state = SAVING
        self._message = None
        secret = self._ratings.secret

        def answered(code, payload):
            self._sending.discard(wire)
            if secret != self._ratings.secret:
                # The account changed while this was on the wire. The site
                # recorded it against the account that sent it, and claiming
                # it for the one logged in now would stop the card offering a
                # tank this account has never judged.
                _logger.info('the rating of %d was answered after the account changed', tank)
                return
            if code == 200:
                # Remembered whatever the form is showing by now: the site took
                # the vote, so the card must stop offering this tank even if
                # the player has already clicked another one.
                self._judged.add(tank)
            if self.asked_id() != tank:
                # The form moved on while this was on the wire. The sentence
                # belongs to the tank it was sent for, and drawing it under
                # another tank's name is the one thing this must never do.
                _logger.info('the rating of %d was answered after the form moved on', tank)
                return
            if code == 200:
                self._state = SAVED
                self._message = wording.saved(payload)
            else:
                self._state = FAILED
                self._message = wording.refused(code, payload)
            if self._answer is None:
                # The form has never been told what it may say about this
                # tank: it was opened again over this very vote, or its own
                # read failed. Either way the site has just spoken, so this is
                # the moment to ask -- and what comes back is the copy the
                # site holds now, not the one this vote replaced.
                self._read()
            self._publish()

        self._ratings.rate(tank, vote, answered)

    def open_site(self, fallback):
        """The tank's Community tab in the player's browser: what everyone said.

        The tank the form is open on, when it is one: the results card opens
        the form on the tank just played while the carousel behind it can be
        sitting on another, and this button is on that form.
        """
        vehicle = self._asked or fallback
        if not vehicle:
            return
        from unicum.core.tank_button import open_url, tank_url
        open_url(tank_url(vehicle['id'], 'community', content='review-panel'))

    def disowned(self):
        """Whether the site has answered that it does not know this link.

        A link revoked on the website answers a read with `linked: false`
        while the client still holds its secret, and a form whose Send can
        only come back refused is worse than the button that would mend it.
        Only a 200 ever reaches `_answer`, so a read that failed never says
        this: a 403 from a proxy would otherwise unlink a good account.
        """
        answer = self._answer
        return bool(answer) and not answer.get('linked')

    def _wire(self, tank):
        """What a vote on the wire is remembered as: this link, and that tank."""
        return (self._ratings.secret, tank)

    def _settled(self, tank):
        """What the form shows once the site has answered its question.

        SAVING while a vote for that tank is still on the wire: the form can
        be closed on a vote in flight and opened again, and one that says
        READY there offers a button `save` can only refuse.
        """
        return SAVING if self._wire(tank) in self._sending else READY

    def _status(self):
        """Where the review this account already wrote stands, or None."""
        rating = (self._answer or {}).get('rating')
        if not isinstance(rating, dict):
            return None
        return wording.status(rating.get('reviewStatus'))
