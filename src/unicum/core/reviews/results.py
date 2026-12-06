"""The same offer, on the battle results screen, where the opinion is formed.

The garage card catches a player walking past their tank. This catches them
one screen earlier, at the moment they have just seen what that tank did,
which is where the judgement actually happens -- and it is the whole reason
this feature exists: the website's form is not badly made, it is simply never
in front of anybody at the moment they have an opinion.

It is the SAME offer, not a second one. `Reviews.offer()` decides, so the
setting, the site's own battle threshold, a tank already judged and a tank
waved away all count here exactly as they do in the garage, and "not now"
said here silences the garage card too.

IT IS ABOUT ONE BATTLE, NOT ABOUT THE CAROUSEL. The tank comes from the screen
being drawn, which the owner of the canvas names when it publishes, and never
from whatever the hangar has selected behind it. The first version took the
selection, on the grounds that a player coming back from a battle is sitting
in the tank they fought in -- true for the screen that opens by itself, and
false for one reopened from the notification centre a week later, which would
then have offered a tank that battle has nothing to do with. The two buttons
carry the tank they were drawn for as well, so a click that arrives after the
card has moved on is dropped rather than applied to another vehicle.

WHAT IT CANNOT DO, AND WHY THAT IS FINE. The form itself is in the hangar and
cannot be moved here: this screen is another view, and the editor would have
to be built a second time for it. So clicking opens the editor UNDER this
screen, already asking the site for what may be said about the tank, and the
player finds it open and loaded when they close the results. The card says so
rather than leaving them to wonder.

It draws through `core/results_canvas.py` and not through a view of its own,
because the results screen takes one child view and the Statistics archive
owns it. A player without that archive gets no prompt here; they still get
the garage card, which is the same offer thirty seconds later.
"""
from __future__ import absolute_import

import logging

from unicum.core import results_canvas, tank_button

_logger = logging.getLogger('unicum.core.reviews.results')

#: What this card's messages start with. Not `review`, which the garage half
#: already claims: `tank_button.item_handler` matches on the start of the
#: item, so the two must not be prefixes of one another.
PREFIX = 'resultsReview'

_SCRIPT = 'core/web/results/review_prompt.js'
_STYLE = 'core/web/results/review_prompt.css'


class Prompt(object):
    """The card on the results screen, and what its two buttons do."""

    def __init__(self, reviews):
        self._reviews = reviews
        # The tanks announced in the log, so a card drawn for a minute does
        # not say so sixty times -- and a set rather than one, because two
        # results screens can be open on two different battles.
        self._said = set()

    def install(self):
        results_canvas.follow_assets('review prompt', _SCRIPT, _STYLE)
        # A function and not a dict: the canvas' owner publishes per screen,
        # so the state is computed for the battle that screen is about. There
        # is nothing to push on a clock of our own.
        results_canvas.set_state(PREFIX, self._share)
        tank_button.follow_items(PREFIX, self.on_item)
        _logger.info('installed')

    def _share(self, screen):
        """This surface's share of that screen's state, under its own key.

        One key, `reviewPrompt`, because a contributor to the canvas owns the
        names it writes and nothing else: the merge is at the top level.
        """
        return {'reviewPrompt': self._card(screen)}

    def _card(self, screen):
        """What to draw on the results of one battle, by the tank it was fought in."""
        int_cd = (screen or {}).get('vehicle')
        if int_cd is None:
            # The owner of the canvas could not say which tank this screen is
            # about. Nothing is offered rather than something about the wrong
            # one; the garage card is the same offer a screen later.
            return {'show': False, 'tank': None, 'asked': False}
        vehicle = self._reviews.offer(int_cd)
        if vehicle is None:
            return {'show': False, 'tank': None, 'asked': False}
        if int_cd not in self._said:
            self._said.add(int_cd)
            _logger.info('offering the %s on the results screen', vehicle['name'])
        return {'show': True,
                'tank': vehicle,
                # Asked FROM the garage half rather than remembered here: the
                # card may only say the form is open while the form is open.
                'asked': self._reviews.editing() == int_cd}

    def on_item(self, args):
        """A button on one of those cards, carrying the tank it was drawn for."""
        item = args.get('item')
        int_cd = _tank(args.get('text'))
        if int_cd is None:
            _logger.warning('%r arrived without the tank it is about', item)
            return
        if item == 'resultsReviewRate':
            self._rate(int_cd)
        elif item == 'resultsReviewLater':
            self._reviews.dismiss(int_cd)

    def _rate(self, int_cd):
        """Open the form in the hangar, on the tank this screen is about.

        The editor is opened here and not when the screen closes, so the
        answer the site owes it -- what may be said, and what this account
        said last time -- travels while the player is still reading their
        credits. The form is ready by the time they see it.
        """
        vehicle = self._reviews.offer(int_cd)
        if vehicle is None:
            # The offer went away between the draw and the click: the tank was
            # judged from the garage, or the site stopped asking for it.
            _logger.info('asked to rate %d, which is no longer offered', int_cd)
            return
        _logger.info('opening the form on the %s from the results screen', vehicle['name'])
        self._reviews.start(int_cd)


def _tank(text):
    """The compact descriptor a card sent with its click, or None."""
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def install(reviews):
    """No session of its own: it owns no patch, no timer and no request.

    What it draws is pulled by the canvas' owner on that owner's clock, and
    everything it asks is the garage half's, which has the session.
    """
    prompt = Prompt(reviews)
    prompt.install()
    return prompt
