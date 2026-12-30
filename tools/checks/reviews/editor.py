# -*- coding: utf-8 -*-
"""The form: what it may send, what it is told, and what it refuses.

Nothing is sent under the wrong tank and no answer is invented. The grammar of
a vote is read rather than trusted (`vote.py` in the mod), every sentence the
player reads comes from the site's own verdict, and both ends of the length
rule are refused before a request goes out -- the site refuses them too, and a
button that lights up on a review the server will turn down costs the player
everything they wrote."""
from __future__ import absolute_import

import json

from checks.common import check
from checks.reviews._helpers import _Response, _answer, _reviews, _select


def check_review_vote():
    """What the panel sends is validated here, not taken on trust."""
    from unicum.core.reviews.vote import read_vote as _vote

    full = _vote('{"overall": 5, "fun": 4, "firepower": 3, "review": "%s", "anonymous": true}'
                 % ('word ' * 30))
    check('a vote keeps both stars, the axes, the text and the choice',
          full['overall'] == 5 and full['fun'] == 4 and full['firepower'] == 3
          and full['anonymous'] is True and full['review'].startswith('word'))
    check('a vote missing one of the two stars is not a vote',
          _vote('{"overall": 5}') is None and _vote('{"fun": 5}') is None)
    check('half a star is not a star', _vote('{"overall": 4.5, "fun": 4}') is None)
    check('six stars is not a star', _vote('{"overall": 6, "fun": 4}') is None)
    # `isinstance(True, int)` is true in Python, so a bare type check would
    # have read `true` as one star and sent it.
    check('true is not a star', _vote('{"overall": true, "fun": 4}') is None)
    forgotten = _vote('{"overall": 5, "fun": 5, "mobility": null}')
    check('an axis sent as null travels, because that is how one is unsaid',
          'mobility' in forgotten and forgotten['mobility'] is None)
    check('an axis that is neither a star nor null is dropped',
          'mobility' not in _vote('{"overall": 5, "fun": 5, "mobility": "lots"}'))
    check('a review left out is left out, which keeps whatever is published',
          'review' not in _vote('{"overall": 5, "fun": 5}'))
    check('an emptied review travels as null, which withdraws it',
          _vote('{"overall": 5, "fun": 5, "review": null}')['review'] is None)
    check('nothing that is not JSON is a vote',
          _vote('nonsense') is None and _vote(None) is None and _vote('[1, 2]') is None)
    check('a key the endpoint does not take never reaches it',
          'nickname' not in _vote('{"overall": 5, "fun": 5, "nickname": "someone else"}'))


def check_review_wording():
    """Every answer the site can give has its own sentence."""
    from unicum.core.reviews import wording

    lines = wording.REVIEW_OUTCOMES
    check('each of the six outcomes reads differently',
          len(set(lines.values())) == len(lines) == 6)
    check('a queued review is not announced as a published one',
          wording.saved({'review': 'queued'}) != wording.saved({'review': 'published'}))
    check('an outcome this build does not know still says the stars counted',
          wording.saved({'review': 'something new'}) == lines['none']
          and wording.saved(None) == lines['none'])
    short = wording.blocked('too_few_battles', 25, 12)
    check('too few battles says how many are needed and how many there are',
          '25' in short and '12' in short)
    check('and says only what it knows when it does not know the count',
          '25' in wording.blocked('too_few_battles', 25, None))
    check('a block this build does not know is still a sentence',
          wording.blocked('something new', 25) != '')
    check('a request that never arrived is told apart from one that was refused',
          wording.refused(None, None) != wording.refused(500, None))
    length = wording.refused(400, {'error': 'review_length', 'min': 80, 'max': 900})
    check('the length refusal names both bounds', '80' in length and '900' in length)
    check('a refusal for the battle count explains itself like the block does',
          wording.refused(403, {'error': 'not_eligible', 'block': 'too_few_battles',
                                'required': 25, 'battles': 3})
          == wording.blocked('too_few_battles', 25, 3))
    revoked = wording.refused(401, {'error': 'not_authenticated',
                                    'reason': 'bearer_unknown'})
    check('a revoked link points at the card that makes one',
          'card' in revoked)
    # Each reason names something about THIS client's proof, and they ask the
    # player for different things: one has never linked, one had its link
    # revoked, one has a unicum.gg account with no Wargaming account on it.
    # Collapsing them into "not linked" told two of the three nothing they
    # could act on.
    check('and a client that never linked is not told its link was revoked',
          wording.refused(401, {'error': 'not_authenticated',
                                'reason': 'no_proof'}) != revoked)
    check('while a reason this build does not know still says what to do',
          'card' in wording.refused(401, {'error': 'not_authenticated',
                                          'reason': 'something new'}))
    check('a refusal with no body at all still says something',
          wording.refused(500, None).endswith('(HTTP 500).'))
    check('a review already written has its standing said, and silence for none',
          wording.status('pending') and wording.status('none') is None)


def check_review_connect():
    """Linking from the form is the same door the account card opens.

    Not `link.connect` straight off, which is what this did: that call takes
    the sharing choice as an argument and defaults it to yes, so a click about
    writing a review would have answered -- for the player, silently -- a
    question the link screen exists to ask them.
    """
    from unicum.core.game_link import entry_window

    reviews, session, _settings, link = _reviews(secret=None)
    _select(battles=168)
    asked = []
    connected = []
    link.connect = lambda *args, **kwargs: connected.append(args)
    held = entry_window.ask
    entry_window.ask = lambda given, done=None, twitch=False: asked.append(given)
    try:
        reviews.on_item({'item': 'reviewConnect'})
    finally:
        entry_window.ask = held
    check('Connect opens the screen that says what linking does',
          asked == [link])
    check('and nothing answers the sharing question on the player\'s behalf',
          not connected)
    check('and an unlinked client was never going to ask the site anything',
          not session.fetched)


def check_review_editor():
    """Opening the form, and what becomes of what it sends."""
    reviews, session, _settings, _link = _reviews()
    _select(battles=168)

    reviews.on_item({'item': 'reviewOpen'})
    state = reviews._state_of(reviews._selected())
    check('the form opens on the selected tank and says it is asking',
          state['open'] and state['editing']['id'] == 7169
          and state['editing']['name'] == u'IS-7' and state['state'] == 'loading')
    url, kwargs = _answer(session, 200,
                          '{"linked": true, "eligible": true, "required": 25, '
                          '"record": {"battles": 168}, "reviewsOpen": true, '
                          '"reviewLength": {"min": 80, "max": 900}, '
                          '"rating": {"overall": 4, "fun": 5, "axes": [], "review": "mine", '
                          '"reviewStatus": "pending", "anonymous": false}}')
    check('what may be said about this tank is asked by id, on the game door',
          '/api/game/tanks/7169/rating' in url)
    check('with the link again', kwargs['headers']['Authorization'] == 'Bearer a-secret')
    state = reviews._state_of(reviews._selected())
    check('the answer reaches the form, with the stars already given',
          state['state'] == 'ready' and state['answer']['rating']['overall'] == 4)
    check('and a review still with a moderator is said so to its author',
          'moderator' in state['status'])

    reviews.on_item({'item': 'reviewSave',
                     'text': '{"overall": 5, "fun": 4, "review": null}'})
    state = reviews._state_of(reviews._selected())
    check('sending says it is sending, so the button can stop itself',
          state['state'] == 'saving')
    url, kwargs = _answer(session, 200, '{"ok": true, "review": "queued", "discordLinked": false}')
    import json as _json
    body = _json.loads(kwargs['post_data'])
    check('the vote goes to the rating door of that tank, as a POST',
          kwargs['method'] == 'POST'
          and url.endswith('/api/game/tanks/7169/rating'))
    check('carrying the stars, and nothing saying which tank: the path says it',
          body['overall'] == 5 and body['fun'] == 4 and 'tankId' not in body)
    state = reviews._state_of(reviews._selected())
    check('the player is told what became of the text they wrote',
          state['state'] == 'saved' and 'moderator' in state['message'])
    reviews.on_item({'item': 'reviewClose'})
    check('a tank just judged is not offered again in the same breath',
          not reviews._offer(reviews._selected()))


def check_review_length():
    """The form counts to the site's own rule, at both ends.

    Asserted on the source because the suite has no page to click: what the
    panel does with a 901st character cannot be run here, and the guard being
    there at all is what was missing -- only the short end was refused, so a
    review over the maximum left Send enabled and was refused by the server
    after the player had written the whole thing.
    """
    from unicum.core import resources

    source = resources.read('core/web/hangar/review_editor.js').decode('utf-8')
    check('the form refuses a review that is too long before sending it',
          'text.length > state.max' in source)
    check('and still refuses one that is too short',
          'text.length < state.min' in source)
    check('and the button is off for either, not only for the short one',
          '!short && !over' in source)
    # Both halves read the same two numbers, which the site sends: a button
    # lit by one rule and a Send refused by another is the worst of both, and
    # the maximum is the site's to change.
    check('and both read the bounds the site sent, so they cannot disagree',
          source.count('state.max') >= 4 and 'length.max || state.max' in source)
    # The probe that decides whether this client has a usable <textarea>
    # concludes from where focus landed, so it may not run on a hidden form:
    # asked while the site was still being read, it swapped in the fallback
    # div on clients whose textarea was fine.
    check('and the field is only probed once the form is on screen',
          'if (linked && eligible && state.focused !== state.editing)' in source)
    # A star changed under a vote already sent would be shown beside the
    # site's answer to the vote that did go out.
    check('and nothing is editable while a vote is on the wire',
          'field.lock(state.saving)' in source
          and source.count('if (state.saving) {') >= 3)


def check_review_relink():
    """A link the site no longer knows is a link to make again, not a form."""
    reviews, session, _settings, _link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    reviews.start()
    # A 200 saying the secret is unknown: the player revoked the link on the
    # website. The client still holds the secret, so nothing but this answer
    # can tell, and a form whose Send can only come back refused is worse
    # than the button that mends it.
    _answer(session, 200, '{"linked": false}')
    state = reviews._state_of(reviews._selected())
    check('a read that says the site has forgotten the link offers Connect',
          not state['linked'] and 'link' in state['message'].lower())

    # A failure says nothing of the kind, which is the rule everywhere here.
    reviews, session, _settings, _link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    reviews.start()
    _answer(session, 403, '')
    check('a read that failed does not unlink a good account',
          reviews._state_of(reviews._selected())['linked'])


def check_review_refusals():
    """A refused vote explains itself, and nothing is remembered as done."""
    reviews, session, _settings, _link = _reviews()
    _select(battles=30)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')

    reviews.on_item({'item': 'reviewOpen'})
    _answer(session, 200, '{"linked": true, "eligible": false, "block": "too_few_battles", '
                          '"required": 25, "record": {"battles": 3}, "reviewsOpen": true}')
    state = reviews._state_of(reviews._selected())
    check('a tank this account may not rate says why before anything is typed',
          '25' in state['message'] and '3' in state['message'])

    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 5, "fun": 5}'})
    _answer(session, 403, '{"error": "not_eligible", "block": "too_few_battles", '
                          '"required": 25, "battles": 3}')
    state = reviews._state_of(reviews._selected())
    check('a refused vote is a failure the player can read',
          state['state'] == 'failed' and '25' in state['message'])
    check('and the tank is not remembered as judged',
          not reviews._judged.holds(7169))

    # The guard this file exists for: an answer that arrives after the player
    # has moved the form onto another tank.
    reviews.on_item({'item': 'reviewSave', 'text': '{"overall": 1, "fun": 1}'})
    _url, late, _kwargs = session.fetched.pop()
    _select(int_cd=5137, name=u'Tiger II', battles=300)
    reviews.on_item({'item': 'reviewOpen'})
    session.fetched.pop()
    late(_Response(200, '{"ok": true, "review": "queued", "discordLinked": false}'))
    state = reviews._state_of(reviews._selected())
    check('a vote answered after the form moved on says nothing under the new tank',
          reviews._asked_id() == 5137 and state['state'] != 'saved'
          and not state['message'])
    check('and is still remembered as judged, because the site took it',
          reviews._judged.holds(7169))
