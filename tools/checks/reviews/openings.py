# -*- coding: utf-8 -*-
"""One form per opening, one vote at a time.

The same tank can be opened, closed and opened again, and nothing but a count
of openings tells the two forms apart: an answer to the first must not land on
the second, and a vote still on the wire outlives the form it was sent from.
So the form says SAVING there rather than offering a button that can only be
refused, and it does not ask the site what it holds until that vote has
landed -- an answer given before it was stored is the copy the vote is about
to replace."""
from __future__ import absolute_import

from checks.common import check
from checks.reviews._helpers import _Response, _answer, _reviews, _select


def check_review_openings():
    """Each opening of the form is its own, and a vote in flight is visible."""
    reviews, session, _settings, _link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    ready = ('{"linked": true, "eligible": true, "required": 25, '
             '"record": {"battles": 168}, "reviewsOpen": true}')

    # Open, close, open the same tank again, and let the FIRST answer land.
    # Same tank, same link: nothing but the count of openings tells them apart.
    reviews.start()
    was = reviews._state_of(reviews._selected())['editing']['opening']
    _url, first, _kwargs = session.fetched.pop()
    reviews.on_item({'item': 'reviewClose'})
    reviews.start()
    first(_Response(500, ''))
    state = reviews._state_of(reviews._selected())
    check('a failure from an earlier opening does not reach the form open now',
          state['state'] == 'loading' and not state['message'])
    check('and each opening is named, so the page can drop its own old draft',
          state['editing']['opening'] != was)
    _answer(session, 200, ready)

    # A vote on the wire outlives the form it was sent from.
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 5, "fun": 5}'})
    session.fetched.pop()
    reviews.on_item({'item': 'reviewClose'})
    reviews.start()
    state = reviews._state_of(reviews._selected())
    check('a form reopened on a vote still in flight says it is sending',
          state['state'] == 'saving')
    # And asks the site nothing: that read would race the vote, and an answer
    # given before the vote was stored hands the player back the text they
    # have just sent away -- which their next edit would send back.
    check('and does not read what the vote is about to replace',
          not session.fetched)
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 1, "fun": 1}'})
    state = reviews._state_of(reviews._selected())
    check('and Send there says why instead of doing nothing at all',
          state['state'] == 'saving' and 'still on its way' in state['message']
          and not session.fetched)

    # A click can be a frame ahead of the next drawing: the page names the
    # opening it drew, and a vote from another one is not this tank's.
    reviews, session, _settings, _link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    reviews.start()
    _answer(session, 200, ready)
    drawn = reviews._state_of(reviews._selected())['editing']['opening']
    reviews.on_item({'item': 'reviewClose'})
    reviews.start()
    _answer(session, 200, ready)
    reviews.on_item({'item': 'reviewSave',
                     'text': '{"overall": 5, "fun": 5, "opening": %d}' % drawn})
    check('a vote drawn for an opening that is gone is not cast at this one',
          not session.fetched)
    now = reviews._state_of(reviews._selected())['editing']['opening']
    reviews.on_item({'item': 'reviewSave',
                     'text': '{"overall": 5, "fun": 5, "opening": %d}' % now})
    check('and the one the player is looking at goes out',
          len(session.fetched) == 1)

    # The list of what is judged can be read across a vote being accepted.
    reviews, session, _settings, _link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _url, late, _kwargs = session.fetched.pop()
    reviews.start()
    session.fetched.pop()
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 5, "fun": 5}'})
    _answer(session, 200, '{"ok": true, "review": "none"}')
    late(_Response(200, '{"linked": true, "required": 25, "ratings": []}'))
    check('a vote the site took while that list was on the wire is not forgotten',
          reviews._judged.holds(7169))

    # "What others said" is about the tank on the form, not the carousel.
    from unicum.core import tank_button
    opened = []
    was, tank_button.open_url = tank_button.open_url, opened.append
    try:
        reviews.start(7169)
        session.fetched.pop()
        _select(int_cd=5137, name=u'Tiger II', battles=300)
        reviews.on_item({'item': 'reviewSite'})
    finally:
        tank_button.open_url = was
    check('the page it opens is the one the form is on, not the one selected',
          len(opened) == 1 and '7169' in opened[0] and '5137' not in opened[0])


def check_review_sending():
    """One vote at a time, whatever the form is showing."""
    reviews, session, _settings, _link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    ready = ('{"linked": true, "eligible": true, "required": 25, '
             '"record": {"battles": 168}, "reviewsOpen": true}')
    reviews.start()
    _answer(session, 200, ready)
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 5, "fun": 5}'})
    check('a vote goes out once', len(session.fetched) == 1)
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 1, "fun": 1}'})
    check('and a second is refused while the first is on the wire',
          len(session.fetched) == 1)
    # The guard that was lost: closing the form reset the state it lived in,
    # so reopening released it and the same vote could be sent twice.
    reviews.on_item({'item': 'reviewClose'})
    reviews.start()
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 1, "fun": 1}'})
    check('closing the form and opening it again does not release that guard',
          len(session.fetched) == 1)
    _url, answer, _kwargs = session.fetched.pop()
    answer(_Response(200, '{"ok": true, "review": "queued"}'))
    # The read the reopened form was owed, held back while its vote was out:
    # the site has the vote now, so what it answers is the copy the form
    # should hold -- and the one the player gets back to edit.
    check('the vote landing is what asks the site what it now holds',
          len(session.fetched) == 1 and 'post_data' not in session.fetched[0][2])
    state = reviews._state_of(reviews._selected())
    _answer(session, 200, ready)
    after = reviews._state_of(reviews._selected())
    check('without unsaying the answer the player is waiting to read',
          'moderator' in state['message'] and after['state'] == 'saved'
          and after['message'] == state['message'])
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 2, "fun": 2}'})
    check('and a revision after the answer is sent', len(session.fetched) == 1)
    _url, answer, _kwargs = session.fetched.pop()
    answer(None)
    state = reviews._state_of(reviews._selected())
    check('a vote whose answer never came is not reported as refused',
          state['state'] == 'failed' and 'may or may not' in state['message'])
