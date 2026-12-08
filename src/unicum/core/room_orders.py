"""The names the detachment member list's orders go by, in one place.

That list is sorted through a dropdown the AS3 draws
(as3/src/unicum/MembersSection.as), and its orders are named in two places: in
the room itself, and in the settings window where a player pins the order a
room opens in.

They used to be named twice over and differently. The room built its names
from the client's own strings and the rating the player had chosen, so it read
"By 30d WNX" in their language; the settings window carried a fixed English
list of its own, so the same order read "By unicum.gg rating" there. One list,
two vocabularies, and only one of them followed the player's language.

So the naming lives here and both callers ask for it. Here in the core rather
than in `skirmish/`, for two reasons: the settings window is the core's and
the core may not import a mod, and this needs nothing from that mod anyway --
only the client's own strings and the name of the rating the room shows.
"""
from __future__ import absolute_import

from gui.impl import backport
from gui.impl.gen import R

#: The room's six orders, in the dropdown's order. The same tuple the AS3
#: holds as MODES and `settings/defaults.py` holds inside ROOM_SORT_CHOICES,
#: which carries 'last' in front of them for the settings window.
ORDERS = ('default', 'vehicle', 'status', 'name', 'score', 'rating')

#: What the settings window calls "the order I last picked", which is not an
#: order of the room's and so has no name there.
LAST_PICKED = 'Last one I picked'

#: Stands in for the rating order when the room shows no rating. The room
#: drops that entry entirely then; the settings window keeps it, because the
#: value a player pinned is stored by index and a shorter list would move
#: every order after it onto somebody else's name.
NO_RATING = 'By unicum.gg rating'


def rating_label(settings, installed=None):
    """The rating the room shows, or None when nothing is there to fetch one.

    `Settings.label('skirmishRoom')` answers from the settings alone, and
    the settings say what a player ASKED for, not what they installed. The
    ratings in that room come from the Statistics archive, so without it no
    member ever gets a rating and the order that sorts by one can never do
    anything. It is left out rather than offered and named, in the room and
    in the settings window alike.

    `installed` is `unicum.installed()` unless a caller names it, which is
    the checks: they drive this without starting the mods.
    """
    if installed is None:
        from unicum import installed as what_is_up
        installed = what_is_up()
    if 'statistics' not in installed:
        return None
    return settings.label('skirmishRoom')


def room_labels(rating_label):
    """The six orders as the room names them, as a list.

    An empty entry is an order the room leaves out: 'score' without a rating
    to sort by. `rating_label` is `Settings.label('skirmishRoom')`, which is
    None exactly then.
    """
    sort = R.strings.prebattle.labels.sort
    client = [backport.text(resource())
              for resource in (sort.byOrder, sort.byVehicles, sort.byStatus, sort.byName)]
    score = u'By %s' % rating_label if rating_label else u''
    return client + [score, u'By rating']


def room_text(rating_label):
    """The same six, newline separated, which is how the AS3 reads them."""
    return u'\n'.join(room_labels(rating_label))


def opening_labels(rating_label):
    """The seven the settings window offers, in ROOM_SORT_CHOICES order.

    Always seven: the stored value is an index, so an order may never leave
    the list. The one the room would drop is named NO_RATING instead.
    """
    names = room_labels(rating_label)
    if not names[4]:
        names[4] = NO_RATING
    return [LAST_PICKED] + names
