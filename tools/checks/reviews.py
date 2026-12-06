# -*- coding: utf-8 -*-
"""Checks for the ratings collected in the game.

Six properties are worth protecting here, and none of them is visible from
the game without a tank, an account and a battle count the site agrees with.

**Nothing is sent under the wrong tank.** The editor is open on a vehicle while
the player can still click another one in the carousel, and a vote carries no
name -- only an id -- so a draft that followed the selection would quietly
publish one tank's stars under another tank's row.

**No answer is invented.** The site distinguishes six outcomes for a written
review and four refusals; the mod says which, in words a player can act on, or
it says nothing.

**The offer never nags.** It only speaks for a tank this client can see has
been played enough, that the site says has not been judged, that the player has
not waved away, and only while the box in the settings is ticked.

**The two offers are one.** The card after the battle and the card in the
garage ask the same question, so they share the gate and the refusal: "not now"
said on one screen is not asked again on the other, and their messages must
never be read by each other's half. The card after the battle asks about the
battle, though, and not about whatever the carousel has selected behind it.

**A failure is not an answer.** One unanswered read used to cost the feature
the rest of the session: the threshold stayed unknown, and nothing is offered
without it. It has to be asked for again, and a vote whose answer never came
must not be reported as a vote that was refused.

**Nothing crosses an account.** A read or a vote on the wire when the player
switches account must not be believed for the new one, which would hand it the
previous account's ratings or stop it being asked about a tank it has never
judged.
"""

import sys

from checks.common import check


class _Item(object):
    def __init__(self, **fields):
        self.__dict__.update(fields)


class _Session(object):
    """Enough of the session for the rating client, remembering every ask."""

    def __init__(self):
        self.fetched = []
        self.scheduled = []
        self.subscribed = []

    def subscribe(self, event, handler):
        self.subscribed.append((event, handler))
        return handler

    def callback(self, delay, func):
        self.scheduled.append((delay, func))

    def repeat(self, period, func):
        self.scheduled.append((period, func))

    def fetch(self, url, callback, **kwargs):
        self.fetched.append((url, callback, kwargs))


class _Link(object):
    def __init__(self, secret='a-secret'):
        self.secret = secret
        self.listeners = []

    def on_change(self, callback):
        self.listeners.append(callback)


class _Settings(object):
    def __init__(self, prompt=True):
        self.prompt = prompt
        self.changes = []

    def shows_review_prompt(self):
        return self.prompt

    def update(self, changes):
        self.changes.append(changes)


class _Response(object):
    def __init__(self, code, body=''):
        self.responseCode = code
        self.body = body


#: int_cd -> (name, random battles), as the client would hold them.
_tanks = {}

#: Where the clock is for a surface built here, so a check can let a retry
#: come due without waiting fifteen real seconds for it.
_clock = [0.0]

#: Every vehicle cache built here, so `_select` can tell them all that the
#: client's numbers moved -- which is the only thing that makes one re-read.
_caches = []


class _Items(object):
    """Enough of the client's item cache to name a tank and count its battles."""

    def getItemByCD(self, int_cd):
        name, _battles = _tanks.get(int_cd, (None, None))
        return _Item(userName=name) if name else None

    def getVehicleDossier(self, int_cd):
        _name, battles = _tanks.get(int_cd, (None, None))
        if battles is None:
            return None
        return _Item(getRandomStats=lambda: _Item(getBattlesCount=lambda: battles))


def _reviews(prompt=True, secret='a-secret'):
    """A rating surface with nothing of the client behind it but a fake."""
    from unicum.core.reviews.api import Ratings
    from unicum.core.reviews.garage import Reviews
    from unicum.core.reviews.mine import Judged
    from unicum.core.reviews.tanks import Vehicles
    session = _Session()
    settings = _Settings(prompt)
    link = _Link(secret)
    ratings = Ratings(session, link)
    _clock[0] = 0.0
    vehicles = Vehicles(session)
    _caches.append(vehicles)
    reviews = Reviews(session, settings, link, ratings, vehicles,
                      Judged(ratings, now=lambda: _clock[0]))
    return reviews, session, settings, link


def _select(int_cd=7169, name=u'IS-7', battles=168):
    """Put a tank in the hangar, with a battle count the client reports."""
    from unicum.core.reviews import tanks
    sys.modules['CurrentVehicle'].g_currentVehicle = _Item(
        isPresent=lambda: True, item=_Item(intCD=int_cd, userName=name))
    _tanks[int_cd] = (name, battles)
    tanks._items = _Items
    for cache in _caches:
        cache._forget()


def _answer(session, code, body):
    """Answer the request the surface last made, as the client would."""
    url, callback, kwargs = session.fetched.pop()
    callback(_Response(code, body))
    return url, kwargs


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
    check('a revoked link points at the card that makes one',
          'card' in wording.refused(401, {'error': 'not_linked'}))
    check('a refusal with no body at all still says something',
          wording.refused(500, None).endswith('(HTTP 500).'))
    check('a review already written has its standing said, and silence for none',
          wording.status('pending') and wording.status('none') is None)


def check_review_offer():
    """The card speaks only when every reason not to is absent."""
    reviews, session, settings, _link = _reviews()
    _select(battles=168)
    vehicle = reviews._selected()

    check('nothing is offered before the site has said what it asks for',
          not reviews._offer(vehicle))
    # The one ask, which carries the threshold and what is already judged.
    reviews._judged.ask()
    url, kwargs = _answer(session, 200, '{"linked": true, "required": 25, "ratings": '
                                        '[{"tankId": 5137}]}')
    check('the list of what is judged is asked for on the game door',
          url.endswith('/api/game/tanks/ratings/mine'))
    check('and asked for with the link, which is the only thing that proves it',
          kwargs['headers']['Authorization'] == 'Bearer a-secret')
    check('a tank played enough and never judged is offered', reviews._offer(vehicle))

    _select(int_cd=5137, name=u'Tiger II', battles=300)
    check('a tank already judged is not offered again',
          not reviews._offer(reviews._selected()))
    _select(battles=24)
    check('a tank under the threshold the site named is not offered',
          not reviews._offer(reviews._selected()))
    _select(battles=None)
    check('nor one whose battles the client would not say',
          not reviews._offer(reviews._selected()))

    # Offered FIRST, or the assertion below would pass with a handler that
    # does nothing: this is the same tank the fixture just had under the
    # threshold, so it also says the count is re-read rather than remembered.
    _select(battles=168)
    check('that tank, played enough again, is offered once more',
          reviews._offer(reviews._selected()))
    reviews.on_item({'item': 'reviewDismiss'})
    check('a tank waved away stays quiet', not reviews._offer(reviews._selected()))

    settings.prompt = False
    _select(int_cd=1, name=u'Another', battles=99)
    check('with the box unticked nothing is offered at all',
          not reviews._offer(reviews._selected()))
    settings.prompt = True
    reviews.on_item({'item': 'reviewPromptOff'})
    check('and the panel turning it off is a settings change, not a flag of its own',
          settings.changes == [{'reviews': {'prompt': False}}])

    unlinked, _session, _settings, _link = _reviews(secret=None)
    _select(battles=168)
    check('an unlinked client is offered nothing, since it could send nothing',
          not unlinked._offer(unlinked._selected()))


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


def check_review_named():
    """A panel's click is about the tank that panel drew.

    The carousel moves under both cards, and twice a second is not fast
    enough to call a click safe: a card drawn for the IS-7 and clicked after
    the player moved to another tank would open the form on -- or silence --
    a tank it never showed. So the card names what it drew, and the tank
    menu, which is open over the tank it was opened on, names nothing and
    means the selection.
    """
    from unicum.core import resources

    source = resources.read('core/web/hangar/review_card.js').decode('utf-8')
    check('the garage card sends the tank it drew with its clicks',
          'state.tank = tank.id' in source and 'String(state.tank)' in source)

    reviews, session, _settings, _link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    _select(int_cd=5137, name=u'Tiger II', battles=300)
    reviews.on_item({'item': 'reviewOpen', 'text': '7169'})
    check('and the form opens on that tank, not on the one selected since',
          reviews.editing() == 7169)
    reviews.on_item({'item': 'reviewClose'})
    reviews.on_item({'item': 'reviewDismiss', 'text': '7169'})
    check('and its cross waves away that tank, not the one selected since',
          7169 in reviews._dismissed and 5137 not in reviews._dismissed)
    reviews.on_item({'item': 'reviewOpen'})
    check('while the tank menu names none and means the one it is open over',
          reviews.editing() == 5137)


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


def check_review_battles():
    """What the client is asked about a tank, and what it does when it cannot say."""
    from unicum.core.reviews.played import battles

    random_only = _Item(getVehicleDossier=lambda cd: _Item(
        getRandomStats=lambda: _Item(getBattlesCount=lambda: 168)))
    check('the random battles are the number the site counts too',
          battles(7169, random_only) == 168)

    total_only = _Item(getVehicleDossier=lambda cd: _Item(
        getTotalStats=lambda: _Item(getBattlesCount=lambda: 42)))
    check('a client that only answers from the total block is still read',
          battles(7169, total_only) == 42)

    bare = _Item(getVehicleDossier=lambda cd: None)
    check('a tank with no dossier is unknown, not zero', battles(7169, bare) is None)

    def raising(cd):
        raise AttributeError('a client build moved it')

    check('and a client that raises is unknown as well, not zero',
          battles(7169, _Item(getVehicleDossier=raising)) is None)
    check('a dossier whose count is not a number is unknown too',
          battles(7169, _Item(getVehicleDossier=lambda cd: _Item(
              getRandomStats=lambda: _Item(getBattlesCount=lambda: None)))) is None)


def check_review_results():
    """The card after the battle is the garage's own offer, one screen earlier."""
    import json

    from unicum.core import results_canvas
    from unicum.core.reviews.results import Prompt
    from unicum.core.tank_button import button

    reviews, session, settings, _link = _reviews()
    _select(battles=168)
    reviews.install()
    prompt = Prompt(reviews)
    prompt.install()
    # What the owner of that canvas knows and the core cannot: which battle
    # the screen being drawn is about.
    screen = {'vehicle': 7169}

    sources = results_canvas.asset_sources()
    check('the card draws through the canvas the core leaves for that screen',
          'core/web/results/review_prompt.js' in sources
          and 'core/web/results/review_prompt.css' in sources)
    check('and its two files are read for whoever composes that screen',
          'review prompt' in [name for name, _text in results_canvas.parts()]
          and any('UnicumReviewPrompt' in sheet for sheet in results_canvas.styles()))
    # The guard behind the second prefix: `item_handler` matches on the start
    # of the item, so a card named `review...` would have had its clicks
    # answered by the garage half, which would open the form and nothing else.
    check("neither half answers the other's messages",
          button.item_handler('resultsReviewRate') == prompt.on_item
          and button.item_handler('reviewOpen') == reviews.on_item)

    check('nothing is offered after a battle before the site has said what it asks',
          not prompt._card(screen)['show'])
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    state = prompt._card(screen)
    check('a tank played enough and never judged is offered where it was played',
          state['show'] and state['tank']['id'] == 7169 and not state['asked'])

    # The whole reason the screen names its own tank: the player has clicked
    # something else in the carousel behind it, or is reading a result from
    # last week while sitting in another tank.
    _select(int_cd=5137, name=u'Tiger II', battles=300)
    check('the card follows the battle on the screen, not the hangar carousel',
          prompt._card(screen)['tank']['id'] == 7169
          and prompt._card({'vehicle': 5137})['tank']['id'] == 5137)
    check('and a screen whose tank the owner could not read offers nothing',
          not prompt._card(None)['show']
          and not prompt._card({'vehicle': None})['show'])

    prompt.on_item({'item': 'resultsReviewRate', 'text': '7169'})
    check('clicking opens the form in the garage, on the tank of that screen',
          reviews._asked_id() == 7169
          and reviews._state_of(reviews._selected())['state'] == 'loading')
    check('and the card then says where the form went instead of asking again',
          prompt._card(screen)['asked'])
    # It used to remember having asked, for the whole session: a player who
    # closed the form without saving was left with a card that said the form
    # was waiting and hid both its buttons.
    reviews.on_item({'item': 'reviewClose'})
    check('and asks again once that form is closed, rather than for ever',
          prompt._card(screen)['show'] and not prompt._card(screen)['asked'])
    prompt.on_item({'item': 'resultsReviewRate', 'text': '7169'})
    check('a click that says nothing about its tank is not acted on',
          _unchanged(prompt, reviews, session))
    merged = json.loads(results_canvas.state_text(screen))
    check('what it publishes is its own share of that screen, named once',
          merged['reviewPrompt']['tank']['id'] == 7169)

    # The form's own answer, which this check is not about.
    session.fetched.pop()
    prompt.on_item({'item': 'resultsReviewLater', 'text': '7169'})
    _select(battles=168)
    check('"not now" said after the battle silences the garage card too',
          not reviews._offer(reviews._selected())
          and not prompt._card(screen)['show'])

    settings.prompt = False
    _select(int_cd=1, name=u'Another', battles=99)
    check('and with the box unticked the results screen stays quiet as well',
          not prompt._card({'vehicle': 1})['show'])


def _unchanged(prompt, reviews, session):
    """Whether a click with no tank in it left both halves alone.

    The request count as well as the state: with the form already open on the
    tank the screen is about, a click that fell back to it would read that
    tank again and change nothing anybody can see.
    """
    def held():
        return (reviews._asked_id(), sorted(reviews._dismissed), len(session.fetched))

    before = held()
    prompt.on_item({'item': 'resultsReviewRate', 'text': ''})
    prompt.on_item({'item': 'resultsReviewLater', 'text': None})
    return before == held()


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


def check_review_tanks():
    """The client's own numbers, kept but not forever."""
    from unicum.core.reviews import tanks

    session = _Session()
    _select(int_cd=7169, name=u'IS-7', battles=24)
    vehicles = tanks.Vehicles(session)
    _caches.append(vehicles)
    check('a vehicle is named and counted from the client itself',
          vehicles.of(7169) == {'id': 7169, 'name': u'IS-7', 'battles': 24})
    _tanks[7169] = (u'IS-7', 25)
    check('and kept, because both halves ask twice a second',
          vehicles.of(7169)['battles'] == 24)
    # The bug this replaced: the count was kept for as long as the tank stayed
    # selected, so a battle in it never moved the number the offer is measured
    # against -- on the one screen that exists to ask right after that battle.
    vehicles._forget()
    check('until the client says its own numbers moved, and then read again',
          vehicles.of(7169)['battles'] == 25)
    tanks._sync_event = lambda: 'onSyncCompleted'
    vehicles.install()
    check('which is what it subscribes to, and nothing else',
          session.subscribed == [('onSyncCompleted', vehicles._forget)])
    check('a tank the client will not name is still a tank, by its id',
          tanks.Vehicles(session).of(999)['name'] == '999')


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
