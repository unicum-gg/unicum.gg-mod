"""What players think of a tank, collected where they form the opinion.

unicum.gg carries a community verdict on every vehicle -- two stars everybody
answers, seven axes for whoever wants them, and a written review a moderator
reads -- and it is cast on the website, which is the wrong place: a player
judges a tank in the game, minutes after the battle that formed the judgement.
The site's own form stays; this is the same vote, offered in the garage.

A core surface rather than a mod of its own, for the reason the account card
is one: it rests entirely on the account link, which the core carries, and it
draws on the hangar canvas, which the core owns.

- `api.py` the three game endpoints, and why a vote needs the link
- `played.py` the client's own battle count, which decides whether to ask
- `tanks.py` what the client says about a vehicle, until it says otherwise
- `mine.py` what this account has judged and what the site asks for
- `garage.py` the offer, the editor, and what comes back
- `results.py` the same offer on the battle results screen
- `vote.py` what the page may send, read rather than trusted
- `wording.py` what the player is told, by what the site answered
"""
from __future__ import absolute_import

from unicum.core.reviews.api import AXES, Ratings
from unicum.core.reviews.garage import PREFIX, Reviews


def install(session, settings, link):
    """The rating panel, the card that offers it, and the client that feeds them.

    One `Ratings` for both halves, as every other shared service: the results
    prompt asks the garage half what it would offer rather than deciding again,
    so there is one gate, one answer from the site and one place a tank is
    remembered as judged.
    """
    from unicum.core.reviews import garage, results
    reviews = garage.install(session, settings, link, Ratings(session, link))
    results.install(reviews)
    return reviews
