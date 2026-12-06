"""What the page may send as a vote, read rather than trusted.

Validated here and not at the endpoint's door only, for the reason every
other message from a page is: the panel is code the player has on disk and
can edit, and a body the site refuses costs a round trip to learn nothing.
The shape is the site's own (`TankRateBody`): two stars everybody answers,
seven axes for whoever wants them, a written opinion and the anonymous box.

Its own module because `garage.py` is the surface and this is the grammar of
one message; the file was at the limit the convention sets, and the two
halves have nothing to say to each other.
"""
from __future__ import absolute_import

import json

from unicum.core.reviews.api import AXES


def read_vote(text):
    """The vote in a panel message, or None when it is not one.

    The stars are whole, from one to five; an axis may also be absent; the
    written opinion is a string or null, which the site reads as "withdraw
    it". Anything else in the message is dropped rather than forwarded: the
    nickname and the account are the server's to decide, from the link.
    """
    try:
        raw = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    vote = {}
    for key in ('overall', 'fun'):
        star = _star(raw.get(key))
        if star is None:
            return None
        vote[key] = star
    for axis in AXES:
        if axis not in raw:
            continue
        star = _star(raw.get(axis))
        # Null is how the site is told to forget an axis, so it travels; a
        # value that is neither a star nor null is simply dropped.
        if star is not None or raw.get(axis) is None:
            vote[axis] = star
    if 'review' in raw:
        written = raw.get('review')
        if isinstance(written, basestring):
            vote['review'] = written
        elif written is None:
            vote['review'] = None
    if isinstance(raw.get('anonymous'), bool):
        vote['anonymous'] = raw['anonymous']
    return vote


def read_opening(text):
    """Which opening of the form a panel's message was drawn for, or None.

    The page sends it back with the vote because a click can be a frame ahead
    of the next drawing: the form the player is looking at is the one that was
    drawn, and only the page knows which opening that was. It is not part of
    the site's body and `read_vote` drops it, so it never leaves the client.
    """
    try:
        raw = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    opening = raw.get('opening')
    if isinstance(opening, bool) or not isinstance(opening, (int, float)):
        return None
    return int(opening) if int(opening) == opening else None


def _star(value):
    """One whole star from 1 to 5, or None for anything else."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    star = int(value)
    return star if star == value and 1 <= star <= 5 else None
