# -*- coding: utf-8 -*-
"""A failure is not an answer, and nothing crosses an account.

One unanswered read used to cost the feature the rest of the session: the
site's threshold stayed unknown, and nothing is offered without it. It has to
be asked for again, backing off, and a vote whose answer never came must not
be reported as a vote that was refused. The second half is whose everything
held is: a read or a vote answered after the player switches account is not an
answer for the new one, and a change that is only a nickname must not cost
them the tanks they have waved away."""
from __future__ import absolute_import

from checks.common import check
from checks.reviews._helpers import _Response, _answer, _clock, _reviews, _select


def check_review_recovery():
    """A failure is not an answer, and no answer crosses an account."""
    from unicum.core.reviews.mine import FIRST_RETRY

    reviews, session, _settings, link = _reviews()
    _select(battles=168)

    # The failure this whole class exists for: one unanswered read used to
    # leave the threshold unknown and the offer silent for the session.
    reviews._judged.ask()
    _answer(session, 500, '')
    check('a read that failed leaves nothing known, and nothing offered',
          not reviews._judged.known and not reviews._offer(reviews._selected()))
    reviews._judged.ask()
    check('and is not asked again in the same breath, which would be a flood',
          not session.fetched)
    _clock[0] += FIRST_RETRY + 1
    reviews._judged.ask()
    check('but is asked again once the wait is up',
          len(session.fetched) == 1)
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    check('and the offer comes back on its own, with no restart',
          reviews._judged.known and reviews._offer(reviews._selected()))

    # A 200 that does not carry the threshold is not an answer either.
    reviews, session, _settings, link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "ratings": []}')
    check('a 200 without the battle threshold is not an answer',
          not reviews._judged.known)
    _clock[0] += FIRST_RETRY + 1
    reviews._judged.ask()
    check('and it too is asked again', len(session.fetched) == 1)

    # The editor is recoverable rather than stuck on "asking...".
    reviews, session, _settings, link = _reviews()
    _select(battles=168)
    reviews.on_item({'item': 'reviewOpen'})
    _answer(session, 500, '')
    state = reviews._state_of(reviews._selected())
    check('a form whose question went unanswered says so and keeps its button',
          state['state'] == 'failed' and state['message'])

    # An answer for the account that is no longer logged in.
    reviews, session, _settings, link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _url, late, _kwargs = session.fetched.pop()
    link.secret = 'another-account'
    late(_Response(200, '{"linked": true, "required": 25, '
                        '"ratings": [{"tankId": 7169}]}'))
    check("a read answered after the account changed is not the new one's",
          not reviews._judged.known and not reviews._judged.holds(7169))

    reviews, session, _settings, link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    reviews.start()
    session.fetched.pop()
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 5, "fun": 5}'})
    _url, late, _kwargs = session.fetched.pop()
    link.secret = 'another-account'
    late(_Response(200, '{"ok": true, "review": "none"}'))
    check('and a vote answered after the switch is not judged for the new account',
          not reviews._judged.holds(7169))


def check_review_identity():
    """What is held belongs to one account, and survives everything else."""
    reviews, session, _settings, link = _reviews()
    _select(battles=168)
    reviews.install()
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    reviews.dismiss()
    check('a tank waved away is not offered again',
          not reviews._offer(reviews._selected()))

    # `on_change` fires for a nickname, a privacy switch, the card hidden.
    # None of those is a new account, and none may cost the player what they
    # have already said no to.
    for listener in link.listeners:
        listener()
    check('a change that is not the account keeps what was waved away',
          not reviews._offer(reviews._selected()) and reviews._judged.known)

    reviews.start()
    _answer(session, 200, '{"linked": true, "eligible": true, "required": 25, '
                          '"record": {"battles": 168}, "reviewsOpen": true}')
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 5, "fun": 5}'})
    session.fetched.pop()

    link.secret = 'another-account'
    for listener in link.listeners:
        listener()
    check('another account starts clean: nothing read, nothing waved away',
          not reviews._judged.known and not reviews._dismissed)
    # The guard on a vote in flight is that account's, not the tank's: the
    # next player to log in has everything still to say about it.
    reviews.start()
    session.fetched.pop()
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 1, "fun": 1}'})
    check('and may vote on a tank the account before it was still sending',
          len(session.fetched) == 1)
