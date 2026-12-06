# -*- coding: utf-8 -*-
"""The same offer, one screen earlier: the battle results.

The card after the battle and the card in the garage ask the same question,
so they share the gate and the refusal -- "not now" said on one is not asked
again by the other. But the results screen is about the battle it is showing,
not about whatever the carousel has selected behind it, so every button there
carries the tank it was drawn for and a click that names none is not acted
on."""
from __future__ import absolute_import

import json

from checks.common import check
from checks.reviews._helpers import _answer, _reviews, _select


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
