# -*- coding: utf-8 -*-
"""What one marker above a vehicle says, and what it draws to say it.

The other half of name_markers.py, which hooks the client's marker manager
and runs the pass that redraws them all. This half is the answer for one
player, and splitting it out is not filing: it is the half that can be ASKED,
without a client, a battle, or a vehicle to hang a marker on.

Which is the point. Three things were wrong in here at once, in the one
surface the day's work had not touched, and not one of them could be seen in
a screenshot: a marker nobody had asked to see said ANO, a word standing in
for a rating took the player's flags down with it, and asking a player the
server will not name for their flags RAISED -- out of the pass that draws
every other marker on the screen, ten times a second, for as long as the
reader kept the one setting that got there first. What a marker says is a
question with an answer now, and tools/checks/absences.py asks it over every
state and every setting.
"""
from __future__ import absolute_import

from unicum.core.api.entry import Entry
from unicum.statistics.battle.markup import absent_word

#: A player the server will not name: their account id arrives as 0 and no
#: answer is ever coming, which is not the same as one that has not landed.
#:
#: An empty entry rather than a bare sentinel, so that every reader of it
#: ANSWERS instead of raising. Asking it for flags is asking what is known
#: about somebody nothing is known about, and `Entry()` already says none:
#: one `object()` cost a reader who had asked for flags and no rating every
#: marker on their screen, because the one that raised took the pass that
#: draws the rest with it.
ANONYMOUS = Entry()

#: The text shown until the images are in, or instead of them.
TEXT_COLOR = 0xFFFFFF

#: Pixels after the badge, and after each flag: as in the players panel.
_BADGE_SPACE = 4
_FLAG_SPACE = 2


def answer(flags, account_id):
    """The player's answer, ANONYMOUS when there can never be one, else None.

    A marker shows the same three states the players panel does, and for
    the same reason: a row with nothing on it says nothing about why.
    """
    from unicum.core.api.entry import PLAYERS
    if not flags._settings.shows('battle'):
        return None
    if not account_id:
        return ANONYMOUS
    return flags._lookup.get(PLAYERS, account_id)


def absent(flags, entry):
    """The word standing in for this marker's rating, or None to draw it.

    ANONYMOUS is folded into the entry by `answer()` rather than carried
    down here as an account id. Unfolded for `absent_word`, which asks
    the question every surface asks and is the only place answering it.
    """
    anonymous = entry is ANONYMOUS
    if anonymous:
        entry = None
    value = (None if entry is None
             else flags._settings.rating(entry, 'battle'))
    return absent_word(anonymous, entry, value,
                       flags._settings.metric('battle') is not None)


def data(flags, entry, shown):
    """What one marker is sent: nothing at all when it is not shown."""
    if not shown:
        return '', TEXT_COLOR, ''
    return text(flags, entry), TEXT_COLOR, images(flags, entry)


def codes(flags, entry):
    """The flags this marker draws: what the answer holds, if one has come."""
    settings = flags._settings
    if entry is None or not settings.shows_flags('battle'):
        return ()
    return tuple(entry.flags[:settings['maxFlags']])


def images(flags, entry):
    """The badge then the flags, as "path|width|height|space after" joined by ";".

    The view draws them in place of the text once they are all loaded.
    A flag the client cannot resolve is left out; a rating without a
    badge keeps the text alone.

    The badge is the rating's, or the word standing in for it. A word
    used to END the row, which put a player's flags behind whether their
    rating had arrived: the ones the site holds no figure for lost them
    for good, and the rest for as long as the answer took.
    """
    settings = flags._settings
    images = []
    word = absent(flags, entry)
    if word is not None:
        found = flags._badges.absent(word)
        if not found:
            # The flags alone would load, and the view hides the whole text
            # label as soon as any image lands: the player would be left with
            # their flags and no word, which is the state the words exist to
            # replace. Nothing drawn, so the text stands -- the same answer
            # the rating path gives one branch down.
            return ''
        images.append(found + (_BADGE_SPACE,))
    else:
        rating = settings.rating(entry, 'battle')
        if rating is not None:
            badge = flags._badges.image(settings.metric('battle'), rating)
            if badge is None:
                return ''
            images.append(badge + (_BADGE_SPACE,))
    for code in codes(flags, entry):
        flag = flags._textures.image(code)
        if flag is not None:
            images.append(flag + (_FLAG_SPACE,))
    return ';'.join('%s|%d|%d|%d' % image for image in images)


def text(flags, entry):
    """The rating, or its stand-in word, then the flags' codes, or ''."""
    settings = flags._settings
    parts = []
    word = absent(flags, entry)
    if word is not None:
        parts.append(word)
    else:
        rating = settings.rating(entry, 'battle')
        if rating is not None:
            parts.append('%d' % round(rating))
    parts.extend(codes(flags, entry))
    return u'  '.join(parts)
